#!/usr/bin/env python3
"""Asks a model outside Claude one question and saves its answer to a file, for problem-router's
external-model agent.

    external-model.py --tool codex|gemini --mode answer|write --cd DIR --prompt FILE --out FILE
                      [--model NAME] [--effort LEVEL]

The model works in DIR. It gets the prompt file's content as it is, and its answer goes to --out as it came,
with nothing added or cut. Only `--tool codex --mode answer` is supported so far. In that mode the model can
read files and can't change any.

stdout is one line, the status, and the exit code is 0 for every status:

    ok                                                          the answer is in --out
    skipped inside-codex | not-installed | not-logged-in        this tool can't be used here
    skipped rate-limited | timeout | error                      this run gave no answer
    blocked no-sandbox | unsupported-tool | unsupported-mode    what was asked for can't be done here

What there is to say about the reason goes to stderr. A wrong argument or a broken settings file is no
status but exit code 2.

An existing --out is removed before anything runs, so after a status the file is there only when that is
`ok`. A wrong argument leaves an existing --out alone.

--model and --effort win over the settings file, $XDG_CONFIG_HOME/problem-router/external-models.json (in
~/.config when that variable is unset or no absolute path), which wins over DEFAULTS below. Each part may be
left out:

    {"codex": {"model": "...", "effort": "..."}, "gemini": {"model": "...", "effort": "..."}}

A call takes up to 50 minutes in all, of which the first run gets up to 30. After a usage limit it waits for the
reset and runs once more, but only when at least 10 minutes would be left for that.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# Python adds this script's folder to its path by itself only when it runs the script directly and without
# safe-path mode. Bytecode is off because an installed plugin must not get a __pycache__.
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from external_cli import (FALLBACK_FILENAMES, LOGIN_TIMEOUT, RATE_LIMITED, SANDBOX_FIX, SANDBOX_PROBE_TIMEOUT,
                          TOTAL_LIMIT, detect, existing_file, hit_usage_limit, joined, non_empty, probe_sandbox,
                          run_bounded, run_within_limits, sandbox_failed, stopping_codex_on_termination, time_left)

PROGRAM = "external-model.py"
DEFAULTS = {"codex": {"model": "gpt-6.3-astra", "effort": "high"}}
TOOLS = ("codex", "gemini")
SETTINGS_KEYS = ("model", "effort")
ANSWER_TIMEOUT = 30 * 60  # seconds the first run may take
NO_SANDBOX = "blocked no-sandbox"
# Codex's sandbox holds only the commands the model runs. Each of these closes a way around it: what the user's
# config.toml starts (MCP servers, notify), the .rules files that let a command run outside, hooks.json, the
# connectors and plugins a ChatGPT login brings (they can write to GitHub and more), the image tool, which
# saves files, and asking for approval to leave the sandbox, which a config can have a model grant.
ANSWER_ONLY = ["--sandbox", "read-only", "--ignore-user-config", "--ignore-rules", "--disable", "hooks",
               "--disable", "apps", "--disable", "plugins", "--disable", "image_generation",
               "-c", 'approval_policy="never"']


def said(message):
    return "%s: %s" % (PROGRAM, message)


def login_store():
    """`-c` arguments that say where the user's Codex login is kept, when their config.toml does. Without
    them --ignore-user-config makes Codex look for auth.json, and a login in the keyring is not found."""
    home = os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex")
    try:
        config = Path(home, "config.toml").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    found = re.search(r"""^\s*cli_auth_credentials_store\s*=\s*["'](\w+)["']""", config, re.MULTILINE)
    return ["-c", 'cli_auth_credentials_store="%s"' % found[1]] if found else []


def build_answer_args(folder, model, effort):
    return ["codex", "exec", "--json", "--skip-git-repo-check", "--cd=" + os.path.abspath(folder),
            "--model=" + model, "-c", "model_reasoning_effort=" + json.dumps(effort, ensure_ascii=False),
            "-c", FALLBACK_FILENAMES, *ANSWER_ONLY, *login_store()]


def sandbox_stopped(item):
    """Whether a command the model ran failed because the sandbox didn't start. Then bwrap's message is all it
    printed. A command that got to run may print such a line too, from a log it read, or from a bwrap that it
    started itself, and a mistake here throws away a good answer."""
    lines = [line for line in str(item.get("aggregated_output")).splitlines() if line.strip()]
    return (bool(item.get("exit_code")) and bool(lines) and all(map(sandbox_failed, lines))
            and "bwrap" not in str(item.get("command")))


def read_events(stdout):
    """(the error messages as one text, whether the sandbox stopped a command) in what `codex exec --json`
    printed. The question, the answer and what commands print are left out of the text on purpose: they may
    quote the very words that a usage limit is recognised by."""
    errors, stopped = [], False
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        source = event.get("error") if event.get("type") == "turn.failed" else event
        if event.get("type") in ("error", "turn.failed") and isinstance(source, dict):
            errors.append(str(source.get("message")))
        item = event.get("item")
        if isinstance(item, dict) and item.get("type") == "command_execution":
            stopped = stopped or sandbox_stopped(item)
    return "\n".join(dict.fromkeys(errors)), stopped


def run_answer(argv, prompt, timeout):
    """Returns what run_within_limits asks of `run`, with the answer as bytes, so that it is saved as it came."""
    with tempfile.TemporaryDirectory() as tmp:
        last_message = Path(tmp) / "last-message"
        try:
            done = run_bounded([*argv, "-o", str(last_message), "-"], timeout, input=prompt,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except subprocess.TimeoutExpired:
            return "skipped timeout", b"", said("codex ran over %g s and was stopped" % timeout)
        except OSError as error:
            return "skipped error", b"", said("could not run codex: %s" % error)
        answer = last_message.read_bytes() if last_message.exists() else b""
    stderr = done.stderr.decode(errors="replace")
    errors, stopped = read_events(done.stdout.decode(errors="replace"))
    if hit_usage_limit(done.returncode, stderr, errors):
        return RATE_LIMITED, b"", said("codex hit its usage limit")
    if stopped or sandbox_failed(stderr):
        return NO_SANDBOX, b"", said("codex's sandbox stopped starting while it ran. " + SANDBOX_FIX)
    if done.returncode != 0 or not answer.strip():
        tail = "\n".join(joined(stderr, errors).splitlines()[-20:])
        return "skipped error", b"", said("codex gave no answer (exit %d)\n%s" % (done.returncode, tail))
    return "ok", answer, ""


def ask_codex(folder, prompt, model, effort):
    """Never runs Codex without its sandbox, inside a container either, because the sandbox is what keeps
    this mode from changing files."""
    deadline = time.monotonic() + TOTAL_LIMIT
    reason = detect(os.environ, min(LOGIN_TIMEOUT, time_left(deadline)))
    if reason:
        return "skipped " + reason, b"", ""
    timeout = min(SANDBOX_PROBE_TIMEOUT, time_left(deadline))
    try:
        probe = probe_sandbox(timeout)
    except subprocess.TimeoutExpired:
        return "skipped timeout", b"", said("`codex sandbox` ran over %g s and was stopped" % timeout)
    except OSError as error:
        return "skipped error", b"", said("could not run codex: %s" % error)
    if probe.returncode != 0:
        return NO_SANDBOX, b"", said("codex's sandbox can't start here, and this mode never runs without it. %s\n%s"
                                     % (SANDBOX_FIX, probe.stderr.strip()))
    argv = build_answer_args(folder, model, effort)
    return run_within_limits(lambda timeout: run_answer(argv, prompt, timeout), os.environ, ANSWER_TIMEOUT,
                             deadline, PROGRAM)


def settings_path():
    base = os.environ.get("XDG_CONFIG_HOME", "")
    # A relative path in this variable is to be ignored, says the XDG specification.
    base = base if os.path.isabs(base) else os.path.expanduser("~/.config")
    return Path(base, "problem-router", "external-models.json")


def read_settings(path):
    """Raises ValueError for an unknown name too, because a setting that is silently ignored looks like one
    that works."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as error:
        raise ValueError("%s: cannot read it: %s" % (path, error))
    try:
        settings = json.loads(text)
    except ValueError as error:
        raise ValueError("%s: not valid JSON: %s" % (path, error))
    check_names(settings, TOOLS, str(path))
    for tool, chosen in settings.items():
        where = "%s: %s" % (path, tool)
        check_names(chosen, SETTINGS_KEYS, where)
        for key, value in chosen.items():
            if not isinstance(value, str) or not value.strip():
                raise ValueError("%s.%s: must be a non-empty string" % (where, key))
    return settings


def check_names(value, names, where):
    if not isinstance(value, dict):
        raise ValueError("%s: must be a JSON object" % where)
    unknown = [name for name in value if name not in names]
    if unknown:
        raise ValueError("%s: unknown name %s, expected %s" % (where, ", ".join(unknown), " or ".join(names)))


def existing_folder(value):
    if not os.path.isdir(value):
        raise argparse.ArgumentTypeError("not an existing folder: %s" % value)
    return value


def same_file(one, other):
    """True through links as well, and for two names of a file that doesn't exist yet."""
    return (os.path.realpath(one) == os.path.realpath(other)
            or os.path.exists(one) and os.path.exists(other) and os.path.samefile(one, other))


def out_problem(out, prompt):
    """Why `out` can't be where the answer goes, or None. Call it before the old --out is removed, which may
    be the prompt file or the settings file."""
    folder = os.path.dirname(os.path.abspath(out))
    if os.path.exists(out) and not os.path.isfile(out):
        return "--out is not a regular file: %s" % out
    for name, path in (("prompt", prompt), ("settings", settings_path())):
        if same_file(out, path):
            return "--out is the %s file itself: %s" % (name, out)
    if not os.access(folder, os.W_OK | os.X_OK):
        return "--out is in a folder that doesn't exist or can't be written: %s" % folder
    return None


def read_prompt(path):
    """The prompt file's bytes. Raises ValueError for what Codex refuses: text that is empty or not UTF-8."""
    prompt = Path(path).read_bytes()
    try:
        text = prompt.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError("not UTF-8 text: %s" % error)
    if not text.strip():
        raise ValueError("it is empty")
    return prompt


def save(answer, out):
    """Write the answer to `out`, or leave no file there when that fails or a signal ends the script."""
    try:
        Path(out).write_bytes(answer)
    except BaseException:
        Path(out).unlink(missing_ok=True)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(prog=PROGRAM, description=__doc__.split("\n\n")[0])
    parser.add_argument("--tool", required=True, choices=TOOLS)
    parser.add_argument("--mode", required=True, choices=("answer", "write"),
                        help="answer: change no file; write: may write in the --cd folder")
    parser.add_argument("--cd", required=True, type=existing_folder, help="the folder the model works in")
    parser.add_argument("--prompt", required=True, type=existing_file, help="the file with the question")
    parser.add_argument("--out", required=True, type=non_empty, help="the file for the answer, there only after `ok`")
    parser.add_argument("--model", type=non_empty, help="instead of the settings file's or the default model")
    parser.add_argument("--effort", type=non_empty, help="instead of the settings file's or the default effort")
    args = parser.parse_args(argv)
    problem = out_problem(args.out, args.prompt)
    if problem:
        parser.error(problem)
    try:
        prompt = read_prompt(args.prompt)
    except (OSError, ValueError) as error:
        parser.error("--prompt %s: %s" % (args.prompt, error))
    try:
        Path(args.out).unlink(missing_ok=True)
    except OSError as error:
        parser.error("cannot remove the old --out: %s" % error)
    try:
        settings = read_settings(settings_path())
    except ValueError as error:
        parser.error(str(error))

    with stopping_codex_on_termination():
        if args.tool != "codex":
            status, answer, diagnostic = "blocked unsupported-tool", b"", said("--tool %s is not supported yet" % args.tool)
        elif args.mode != "answer":
            status, answer, diagnostic = "blocked unsupported-mode", b"", said("--mode %s is not supported yet" % args.mode)
        else:
            chosen = {**DEFAULTS["codex"], **settings.get("codex", {})}
            status, answer, diagnostic = ask_codex(args.cd, prompt, args.model or chosen["model"],
                                                   args.effort or chosen["effort"])
        if status == "ok":
            try:
                save(answer, args.out)
            except OSError as error:
                status, diagnostic = "skipped error", joined(diagnostic, said("could not write --out: %s" % error))
    print(status, flush=True)
    if diagnostic:
        print(diagnostic, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
