#!/usr/bin/env python3
"""Asks a model outside Claude one question and saves its answer to a file, for problem-router's
external-model agent.

    external-model.py --tool codex|gemini --mode answer|write --cd DIR --prompt FILE --out FILE
                      [--model NAME] [--effort LEVEL]

The model works in DIR. It gets the prompt file's content as it is, and its last message goes to --out as it came,
with nothing added or cut. Only when it is asked twice (see below) does --out hold two messages.

With `--mode answer` the model can read files and can't change any. With `--mode write` it changes files in DIR,
which has to be the top folder of a worktree made with `git worktree add`, and nothing else, git's own data for it
included. The caller reads the diff and commits. Codex can run commands there, without network. Gemini can't run any, so
the caller runs the tests. In a container where Codex's sandbox can't start, `--mode write` runs Codex without it, and
then Codex can change every file there and has network. stderr then says so, whatever the status is.

Codex reads any file the user can. Gemini sees only DIR and the system's files in /usr and /etc, and it can't search or
list folders, so it gets a list of the files in DIR.

stdout is one line, the status, and the exit code is 0 for every status:

    ok                                                          the answer is in --out
    skipped inside-codex | not-installed | not-logged-in        this tool can't be used here
    skipped rate-limited | timeout | error                      this run gave no answer
    blocked no-sandbox | machine-settings                       it can't be kept from changing other files here

and with `--mode write` also:

    partial rate-limited | timeout | error | no-sandbox         this run ended early, or its answer couldn't be saved, after
                                                                it had changed files in DIR
    unsafe git                                                  git, or another command of the system, could start a program
                                                                that this run left in DIR, so don't run git before you have
                                                                looked at the paths on stderr

`ok` and `partial` then also have a list on stderr when the run changed files that git ignores, because `git status` and
`git diff` don't show those.

What there is to say about the reason goes to stderr. A wrong argument or a broken settings file is no
status but exit code 2.

--out is a path where nothing is yet. It is only ever made as a new file, and after a status it is there only when
that is `ok`, unless somebody else put something there during the run, which stays.

--model and --effort win over the settings file, $XDG_CONFIG_HOME/problem-router/external-models.json (in
~/.config when that variable is unset or no absolute path), which wins over DEFAULTS below. Each part may be
left out:

    {"codex": {"model": "...", "effort": "..."}, "gemini": {"model": "...", "effort": "..."}}

A call takes up to 50 minutes in all, of which the first run gets up to 30. After a usage limit it waits for the
reset and runs once more, but only when at least 10 minutes would be left for that. With `--mode write` it also runs once
more when the model changed no file and didn't say that nothing needs to change, because it may only have asked whether to
begin. Files that git ignores count as changed, and what running tests leaves behind, such as __pycache__, doesn't. When
that second run answers, --out has both answers, with a line between them that says so. When it changes nothing and fails,
the first answer alone is the answer.
"""
import argparse
import contextlib
import datetime
import glob
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

# Python adds this script's folder to its path by itself only when it runs the script directly and without
# safe-path mode. Bytecode is off because an installed plugin must not get a __pycache__.
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from external_cli import (FALLBACK_FILENAMES, LOGIN_TIMEOUT, MIN_RETRY_TIME, RATE_LIMITED, SANDBOX_FIX,
                          SANDBOX_PROBE_TIMEOUT, SHELL_CANNOT_RUN, TOTAL_LIMIT, codex_unavailable_reason,
                          end_with_parent, existing_file, hit_usage_limit, in_container, joined, non_empty,
                          nothing_left_running, probe_sandbox, run_bounded, run_within_limits, sandbox_failed,
                          cleaning_up_on_termination, time_left)
from worktree import Watch, data_folders, named_folder, same_file, unshare_files, within, worktree_problem

PROGRAM = "external-model.py"
DEFAULTS = {"codex": {"model": "gpt-6.3-astra", "effort": "high"},
            "gemini": {"model": "gemini-4-hydrogen", "effort": "high"}}
SETTINGS_KEYS = ("model", "effort")
ANSWER_TIMEOUT = 30 * 60  # seconds the first run may take
NO_SANDBOX = "blocked no-sandbox"
UNSAFE_GIT = "unsafe git"
MACHINE_SETTINGS = "blocked machine-settings"
MACHINE_FOLDER = "/etc/codex"
# Codex's sandbox holds only the commands the model runs. Each of these closes a way around it: what the user's
# config.toml starts (MCP servers, notify), the .rules files that let a command run outside, hooks.json, the
# connectors and plugins a ChatGPT login brings (they can write to GitHub and more), the image tool, which
# saves files, and asking for approval to leave the sandbox, which a config can have a model grant.
# MACHINE_FOLDER is still in force with all of them, see close_machine_settings.
CLOSED_FEATURES = ("hooks", "apps", "plugins", "image_generation")
CLOSED = ["--ignore-user-config", "--ignore-rules",
          *(argument for feature in CLOSED_FEATURES for argument in ("--disable", feature)),
          "-c", 'approval_policy="never"', "-c", 'approvals_reviewer="user"', "-c", "notify=[]"]
ANSWER_ONLY = ["--sandbox", "read-only", *CLOSED]
# The first two in ONLY_THE_FOLDER win over /etc/codex/config.toml. Without the two excludes Codex lets commands write to
# /tmp and $TMPDIR too. Many tests need a temporary folder, and /dev/shm can be it only because the sandbox gives each
# command a new /dev of its own. Codex runs commands in the user's shell, and zsh goes by TMPPREFIX, not by TMPDIR, when a
# command has a here-document.
SANDBOX_TMPDIR = "/dev/shm"
ONLY_THE_FOLDER = ["-c", "sandbox_workspace_write.writable_roots=[]", "-c", "sandbox_workspace_write.network_access=false",
                   "-c", "sandbox_workspace_write.exclude_slash_tmp=true",
                   "-c", "sandbox_workspace_write.exclude_tmpdir_env_var=true",
                   "-c", 'shell_environment_policy.set={TMPDIR="%s", TMPPREFIX="%s/zsh"}' % (SANDBOX_TMPDIR, SANDBOX_TMPDIR)]
WRITE = ["--sandbox", "workspace-write", *ONLY_THE_FOLDER, *CLOSED]
WRITE_WITHOUT_SANDBOX = ["--dangerously-bypass-approvals-and-sandbox", *CLOSED]  # only in a container
# Runs in the sandbox: arguments are the device of the /dev/shm outside, then what must not be writable.
WRITE_PROBE = """import os, sys
wrong = ["can't write to " + path for path in (os.getcwd(), os.environ.get("TMPDIR", "")) if not os.access(path, os.W_OK)]
wrong += ["can write to " + path for path in sys.argv[2:] if os.access(path, os.W_OK)]
if str(os.stat(os.environ["TMPDIR"]).st_dev) == sys.argv[1]:
    wrong.append("has no temporary folder of its own")
sys.exit("a command in it " + ", ".join(wrong) if wrong else 0)
"""
HOST_FILES = "/run/host"
NOTHING_TO_DO = "NO CHANGES NEEDED"
WRITE_RULES = ["Nobody can answer you while you work. So start changing files right away, don't ask whether to begin, and "
               "decide yourself what is left open.",
               "The folder may already hold changes that are not committed, from you or from somebody else. Keep them and "
               "build on them.",
               "Don't commit. The caller reads the diff, commits, and decides what comes next.",
               "When nothing needs to change, say why and make the last line of your last message: " + NOTHING_TO_DO]
IN_SANDBOX = ("Change files only in the folder that you start in. The others are read-only, git's own data too, and commands "
              "have no network. $TMPDIR is for temporary files and is empty again for each command.")
WITHOUT_SANDBOX = ("Change files only in the folder that you start in, and not git's own data. Nothing keeps you from changing "
                   "others, so take care which ones a command changes. Temporary files may go to $TMPDIR or /tmp.")
RAN_WITHOUT_SANDBOX = ("codex ran without its sandbox, because that can't start in this container. So it could also change "
                       "files outside --cd and reach the network, and apart from git's data for --cd this script didn't check those")
RUN_TESTS = "Run the tests that belong to what you changed, and say in your last message which ones and how they went."
LEFT_OUT_OF_PATH = ("The user's PATH has these folders, and yours doesn't. Add them in each command that needs a program from "
                    "them: %s")
JUST_BEGIN = ("You were given this request before, and your answer came without a changed file, apart from the caches that "
              "running tests leaves. If you were waiting for a go-ahead, this is it: do what you think is best now. If nothing "
              "needs to change, say so as told above.")
SECOND_ANSWER = (b"\n\n===== external-model.py: no file was changed with the answer above, so the model was told to begin. Its "
                 b"second answer follows. =====\n\n")
GO_ON = ("An earlier run of this request was cut off after it had changed files. Look at these first, and go on from there "
         "instead of starting over:\n%s")
CHANGED_LIST = 100  # names that GO_ON has at most
LIST_LINES = 20  # lines that a list on stderr has at most, because Haiku leaves out some when it copies a longer one
IGNORED = ("git ignores these files, so `git status` and `git diff` don't show that they were changed in --cd, and a commit won't "
           "have them. Look at them before you run anything there:\n%s")


def anything(value):
    return True


def scalar(value):
    return not isinstance(value, dict)


def only(*values):
    return lambda value: value in values


def includes(*wanted):
    return lambda value: isinstance(value, list) and any(one in value for one in wanted)


def exporter(value):
    target = {"endpoint": scalar, "protocol": scalar, "headers": {"*": scalar}}
    return scalar(value) or not unknown(value, {"otlp-http": target, "otlp-grpc": target})


def restrictive_rules(value):
    return isinstance(value, list) and all(isinstance(rule, dict) and rule.get("decision") in ("prompt", "forbidden")
                                           for rule in value)


# What MACHINE_FOLDER's files may hold for the run to go ahead: a check for each setting's value, "*" for any name.
# Everything else blocks the run, also what a later Codex adds, because managed_config.toml and requirements.toml
# win over the command line. Before you add a setting, try it with the real Codex as the manual describes: even
# `allowed_permission_profiles` and `otel.headers_helper` let a run write files. Check too that the model can still
# read files: without `shell_tool`, or when each command needs an approval, it answers blind and the status is `ok`.
HARMLESS_FEATURES = ("code_mode_host", "respect_system_proxy", "shell_tool", "unified_exec", "view_image")
NEEDED_FEATURES = dict.fromkeys(("code_mode_host", "shell_tool"), only(True))
SAFE_SETTINGS = {
    **dict.fromkeys(("model", "model_reasoning_effort", "model_reasoning_summary", "model_verbosity", "service_tier",
                     "web_search", "allowed_web_search_modes", "developer_instructions",
                     "additional_developer_instructions", "check_for_update_on_startup", "cli_auth_credentials_store",
                     "forced_login_method", "forced_chatgpt_workspace_id", "allowed_login_methods",
                     "allowed_chatgpt_workspaces", "enforce_residency", "allow_managed_hooks_only"), scalar),
    "models": {"new_thread": {"model": scalar, "model_reasoning_effort": scalar, "service_tier": scalar}},
    "analytics": {"enabled": scalar},
    "feedback": {"enabled": scalar},
    "history": {"persistence": scalar, "max_bytes": scalar},
    "otel": {**dict.fromkeys(("environment", "log_user_prompt", "log_agent_responses"), scalar),
             **dict.fromkeys(("exporter", "trace_exporter", "metrics_exporter"), exporter)},
    "approval_policy": only("never", "on-request"),
    "allowed_approval_policies": includes("never", "on-request"),
    "approvals_reviewer": only("user"),
    "allowed_approvals_reviewers": includes("user"),
    "sandbox_mode": only("read-only", "workspace-write"),
    "sandbox_workspace_write": dict.fromkeys(("writable_roots", "network_access", "exclude_tmpdir_env_var",
                                              "exclude_slash_tmp"), scalar),
    "allowed_sandbox_modes": includes("read-only"),
    "permissions": {"filesystem": {"deny_read": scalar}},
    "rules": {"prefix_rules": restrictive_rules},
    "projects": {"*": {"trust_level": only("untrusted")}},
    "mcp_servers": {"*": lambda server: isinstance(server, dict) and not server.get("enabled")},
    "notify": only([]),
    "hooks": anything,  # they run only when a feature turns them on
    "features": {**dict.fromkeys(HARMLESS_FEATURES, only(True, False)),
                 **NEEDED_FEATURES,
                 **dict.fromkeys((*CLOSED_FEATURES, "browser_use", "browser_use_external", "browser_use_full_cdp_access",
                                  "computer_use", "goals", "in_app_browser", "in_app_updates", "memories", "multi_agent",
                                  "plugin_sharing", "remote_plugin", "shell_snapshot", "workspace_dependencies"),
                                 only(False))},
}
# Stricter with `--mode write`, where other values that SAFE_SETTINGS lets pass would let a command write elsewhere or
# reach the network, or keep it from writing at all.
SAFE_WRITE_SETTINGS = {
    **SAFE_SETTINGS,
    "sandbox_mode": only("workspace-write"),
    "sandbox_workspace_write": {"writable_roots": only([]), "network_access": only(False),
                                "exclude_tmpdir_env_var": only(True), "exclude_slash_tmp": only(True)},
    "allowed_sandbox_modes": includes("workspace-write"),
}
# The command line wins over config.toml, so CLOSED, ONLY_THE_FOLDER and close_machine_settings take care of these there.
CLOSED_IN_CONFIG = {
    **dict.fromkeys(("notify", "approval_policy", "approvals_reviewer", "sandbox_mode"), anything),
    "projects": {"*": {"trust_level": scalar}},
    "mcp_servers": {"*": lambda server: isinstance(server, dict)},
    "sandbox_workspace_write": SAFE_SETTINGS["sandbox_workspace_write"],
    "features": {**NEEDED_FEATURES, "*": anything},
}


def said(message):
    return "%s: %s" % (PROGRAM, message)


def codex_home():
    return os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex")


def login_store():
    """`-c` arguments that say where the user's Codex login is kept, when their config.toml does. Without
    them --ignore-user-config makes Codex look for auth.json, and a login in the keyring is not found."""
    try:
        config = Path(codex_home(), "config.toml").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    found = re.search(r"""^\s*cli_auth_credentials_store\s*=\s*["'](\w+)["']""", config, re.MULTILINE)
    return ["-c", 'cli_auth_credentials_store="%s"' % found[1]] if found else []


def read_machine_file(name):
    """One of MACHINE_FOLDER's TOML files as a dict, empty when there is no such file. Raises ValueError."""
    path = os.path.join(MACHINE_FOLDER, name)
    try:
        with open(path, "rb") as file:
            import tomllib  # here, so that a Python before 3.11 fails only on a machine that has such a file
            return tomllib.load(file)
    except FileNotFoundError:
        return {}
    except ImportError:
        raise ValueError("%s: reading it needs Python 3.11 or later" % path)
    except (OSError, ValueError, RecursionError) as error:
        raise ValueError("%s: %s" % (path, error))


def machine_rules():
    """Raises ValueError."""
    folder = os.path.join(MACHINE_FOLDER, "rules")
    try:
        return [os.path.join(folder, name) for name in sorted(os.listdir(folder)) if name.endswith(".rules")]
    except FileNotFoundError:
        return []
    except OSError as error:
        raise ValueError("%s: %s" % (folder, error))


def unknown(settings, safe):
    """The names of the settings that `safe` (see SAFE_SETTINGS) has no place for, or not with that value."""
    names = []
    for name, value in settings.items():
        allowed = safe.get(name, safe.get("*"))
        if isinstance(allowed, dict) and isinstance(value, dict):
            names += [name + "." + inner for inner in unknown(value, allowed)]
        elif not callable(allowed) or not allowed(value):
            names.append(name)
    return names


def override(name, keys, setting):
    """A `-c` argument that adds `setting` to each of the tables `keys` in the table `name`."""
    each = ", ".join("%s={%s}" % (json.dumps(key, ensure_ascii=False), setting) for key in keys)
    return ["-c", "%s={%s}" % (name, each)] if keys else []


def close_machine_settings(write=False):
    """(the arguments that close the ways around the sandbox which MACHINE_FOLDER opens, what keeps the run from
    going ahead)

    --ignore-rules leaves the rules there on. A trusted folder counts because it has Codex load the project's own
    MCP servers. Raises ValueError for a file that can't be understood."""
    config, managed, requirements = map(read_machine_file, ("config.toml", "managed_config.toml", "requirements.toml"))
    safe_settings = SAFE_WRITE_SETTINGS if write else SAFE_SETTINGS
    left = [os.path.join(MACHINE_FOLDER, file) + ": " + name
            for file, settings, safe in (("config.toml", config, {**safe_settings, **CLOSED_IN_CONFIG}),
                                         ("managed_config.toml", managed, safe_settings),
                                         ("requirements.toml", requirements, safe_settings))
            for name in unknown(settings, safe)] + machine_rules()
    if left:
        return [], left
    # An older name of a feature still works after the current one is disabled, so each is disabled by the name it
    # has there.
    features = [name for name, value in config.get("features", {}).items()
                if value is not False and name not in HARMLESS_FEATURES]
    servers = {**config.get("mcp_servers", {}), **managed.get("mcp_servers", {})}
    # Without `never` Codex takes the first policy that is allowed, and `untrusted` has it refuse every command.
    policies = requirements.get("allowed_approval_policies", ["never"])
    return [*override("mcp_servers", servers, "enabled=false"),
            *override("projects", config.get("projects", {}), 'trust_level="untrusted"'),
            *("--disable=" + name for name in features),
            *([] if "never" in policies else ["-c", 'approval_policy="on-request"'])], []


def build_codex_args(folder, model, effort, access):
    return ["codex", "exec", "--json", "--skip-git-repo-check", "--cd=" + os.path.abspath(folder),
            "--model=" + model, "-c", "model_reasoning_effort=" + json.dumps(effort, ensure_ascii=False),
            "-c", FALLBACK_FILENAMES, *access, *login_store()]


def runs_bwrap(command):
    """Whether `command`, as Codex reports it (`/bin/bash -lc '...'`), starts bwrap itself. One that only names it,
    such as `rg bwrap docs`, doesn't."""
    try:
        words = shlex.split(command)
    except ValueError:
        words = []
    script = words[2] if len(words) == 3 and re.fullmatch("-l?c", words[1]) else command
    return bool(re.search(r"(?:^|[;&|({`\n])\s*(?:(?:\w+=\S*|sudo|env|exec|command|time|timeout\s+\S+)\s+)*"
                          r"(?:[^\s'\"]*/)?bwrap(?:\s|$)", script))


def sandbox_stopped(item):
    """Whether a command the model ran failed because the sandbox didn't start. Then bwrap's message is all it
    printed. A command that got to run may print such a line too, from a log it read, or from a bwrap that it
    started itself, and a mistake here throws away a good answer."""
    lines = [line for line in str(item.get("aggregated_output")).splitlines() if line.strip()]
    return (bool(item.get("exit_code")) and bool(lines) and all(map(sandbox_failed, lines))
            and not runs_bwrap(str(item.get("command"))))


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


def run_codex(argv, prompt, timeout, sandboxed=True):
    """Returns what run_within_limits asks of `run`, with the answer as bytes, so that it is saved as it came."""
    with tempfile.TemporaryDirectory() as tmp:
        last_message = Path(tmp) / "last-message"
        try:
            done = run_bounded([*argv, "-o", str(last_message), "-"], timeout, input=prompt,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, preexec_fn=end_with_parent)
        except subprocess.TimeoutExpired:
            return "skipped timeout", b"", said("codex ran over %g s and was stopped" % timeout)
        except OSError as error:
            return "skipped error", b"", said("could not run codex: %s" % error)
        answer = last_message.read_bytes() if last_message.exists() else b""
    stderr = done.stderr.decode(errors="replace")
    errors, stopped = read_events(done.stdout.decode(errors="replace"))
    if hit_usage_limit(done.returncode, stderr, errors):
        return RATE_LIMITED, b"", said("codex hit its usage limit")
    if sandboxed and (stopped or sandbox_failed(stderr)):
        return NO_SANDBOX, b"", said("codex's sandbox stopped starting while it ran. " + SANDBOX_FIX)
    if done.returncode != 0 or not answer.strip():
        tail = "\n".join(joined(stderr, errors).splitlines()[-20:])
        return "skipped error", b"", said("codex gave no answer (exit %d)\n%s" % (done.returncode, tail))
    return "ok", answer, ""


def probe_write_sandbox(folder, timeout):
    """Run WRITE_PROBE in the sandbox that a run in `folder` gets. Raises TimeoutExpired or OSError."""
    kept = ["/", "/tmp", os.path.expanduser("~"), os.path.dirname(folder), os.path.join(folder, ".git"), *data_folders(folder)]
    outside = os.stat(SANDBOX_TMPDIR).st_dev if os.path.exists(SANDBOX_TMPDIR) else ""
    return run_bounded(["codex", "sandbox", "-c", 'sandbox_mode="workspace-write"', *ONLY_THE_FOLDER, "--",
                        sys.executable, "-I", "-c", WRITE_PROBE, str(outside), *kept], timeout, cwd=folder,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                       errors="replace")


def isolated():
    """Whether this runs in a container that keeps the host's files out of reach, except folders mounted into it.
    toolbox and distrobox count as containers too, but they share the home folder and have all of the host in
    HOST_FILES."""
    return in_container() and not os.path.exists(HOST_FILES)


def run_writing(run, watch, sandboxed, deadline, *reset_time):
    """`run(note, timeout)` is run_within_limits's `run` with a note for the model. Returns the same as that one, with
    `partial` in place of `skipped` or `blocked` when the worktree of `watch` was changed all the same."""
    try:
        unshare_files(watch.folder)
        watch.begin(git_data_too=not sandboxed)
    except (OSError, ValueError) as error:
        return "skipped error", b"", said("can't get --cd ready for a model to change files there: %s" % error)
    note, begun, hidden, first = "", False, "", None

    def run_once(timeout):
        nonlocal note, begun, hidden
        with nothing_left_running():
            status, answer, diagnostic = run(note, timeout)
        dangers = watch.compare()
        if dangers:
            return UNSAFE_GIT, b"", joined(said("don't run git yet. It could start a program that the model left in --cd, because of "
                                                "these:\n" + unsafe_list(dangers, watch.folder)), diagnostic)
        names, ignored, problem = watch.sort_changes()
        # Any change counts when git can't tell, because sending the model back when it has begun does the work twice.
        begun = bool(names or problem and watch.changed)
        hidden = joined(ignored_list(ignored), said("can't tell all changed files that git ignores: " + problem) if problem else "")
        if names:
            listed = [file_line(name) for name in names[:CHANGED_LIST]]
            note = GO_ON % cut_list(listed, len(names) - len(listed))
        return status, answer, diagnostic

    def run_or_send_back(timeout):
        nonlocal note, first
        result = run_once(timeout)
        if (result[0] != "ok" or begun or first or time_left(deadline) < MIN_RETRY_TIME
                or re.search(NOTHING_TO_DO.encode() + rb"\W*\Z", result[1])):
            return result
        note, first = JUST_BEGIN, result
        return run_once(time_left(deadline))

    status, answer, diagnostic = run_within_limits(run_or_send_back, os.environ, ANSWER_TIMEOUT, deadline, PROGRAM, *reset_time)
    if first and not begun and status not in ("ok", UNSAFE_GIT):
        diagnostic = joined(first[2], said("this is the model's first answer, without a change. It was then told to begin, and that "
                                           "run ended as `%s`:" % status), diagnostic)
        status, answer = first[:2]
    elif first and status == "ok":
        answer = first[1] + SECOND_ANSWER + answer  # the first one may have findings that the second doesn't repeat
    if watch.changed and status.startswith(("skipped ", "blocked ")):
        status = "partial " + status.partition(" ")[2]
    return status, answer, joined(diagnostic, hidden)


def cut_list(lines, left_out):
    return "\n".join([*lines, *(["and %d more that are not listed" % left_out] if left_out else [])])


def unsafe_list(dangers, folder):
    """At most LIST_LINES of Watch.compare()'s lines, in their order, with at least one of each kind among the paths in
    `folder` and one of each among those elsewhere, because what the caller may still do depends on both."""
    first = {}
    for number, line in enumerate(dangers):
        kind, _, path = line.partition(": ")
        first.setdefault((kind, path.startswith(folder + os.sep)), number)
    chosen = dict.fromkeys([*first.values(), *range(len(dangers))])
    lines = [file_line(dangers[number]) for number in sorted(list(chosen)[:LIST_LINES])]
    return cut_list(lines, len(dangers) - len(lines))


def ignored_list(changes):
    """IGNORED for the (how, name) pairs of Watch.sort_changes(), or nothing when there are none."""
    lines = [file_line("%s: %s" % each) for each in changes[:LIST_LINES]]
    return said(IGNORED % cut_list(lines, len(changes) - len(lines))) if lines else ""


def ask_codex(folder, prompt, model, effort, watch):
    """`watch` is the Watch of `folder` when Codex is to change files there, and None when it only answers.

    Runs Codex without its sandbox only to write, and only where isolated() is true. To answer it never does, because
    there the sandbox is what keeps every file as it is."""
    write = watch is not None
    deadline = time.monotonic() + TOTAL_LIMIT
    reason = codex_unavailable_reason(os.environ, min(LOGIN_TIMEOUT, time_left(deadline)))
    if reason:
        return "skipped " + reason, b"", ""
    try:
        closing, left = close_machine_settings(write)
    except ValueError as error:
        return MACHINE_SETTINGS, b"", said("can't tell whether Codex's settings for this whole machine let it change "
                                           "files outside its sandbox. %s" % error)
    if left:
        return MACHINE_SETTINGS, b"", said("Codex's settings for this whole machine have some that this mode can't turn off "
                                           "and doesn't know to be harmless. They may let Codex change more files than it may "
                                           "or keep it from reading any:\n" + "\n".join(left))
    timeout = min(SANDBOX_PROBE_TIMEOUT, time_left(deadline))
    try:
        probe = probe_write_sandbox(folder, timeout) if write else probe_sandbox(timeout)
    except subprocess.TimeoutExpired:
        return "skipped timeout", b"", said("`codex sandbox` ran over %g s and was stopped" % timeout)
    except OSError as error:
        return "skipped error", b"", said("could not run codex: %s" % error)
    sandboxed = probe.returncode == 0
    if not sandboxed and not (write and isolated()):
        return NO_SANDBOX, b"", said("codex's sandbox can't start here, and this mode never runs without it. %s\n%s"
                                     % (SANDBOX_FIX, probe.stderr.strip()))
    if not write:
        argv = build_codex_args(folder, model, effort, ANSWER_ONLY) + closing
        return run_within_limits(lambda timeout: run_codex(argv, prompt, timeout), os.environ, ANSWER_TIMEOUT, deadline, PROGRAM)

    left_out = [place for place in watch.left_out if place and os.path.isdir(os.path.join(folder, place))]
    own_rules = [IN_SANDBOX if sandboxed else WITHOUT_SANDBOX, RUN_TESTS, *([LEFT_OUT_OF_PATH % ", ".join(left_out)] if left_out else [])]

    ran_without_sandbox = False

    def run(note, timeout):
        nonlocal ran_without_sandbox
        ran_without_sandbox = not sandboxed
        rules = json.dumps("\n\n".join([*WRITE_RULES, *own_rules, note]), ensure_ascii=False)
        argv = build_codex_args(folder, model, effort, WRITE if sandboxed else WRITE_WITHOUT_SANDBOX)
        return run_codex([*argv, "-c", "developer_instructions=" + rules, *closing], prompt, timeout, sandboxed)

    status, answer, diagnostic = run_writing(run, watch, sandboxed, deadline)
    return status, answer, joined(said(RAN_WITHOUT_SANDBOX) if ran_without_sandbox else "", diagnostic)


# All that a sandbox shows of the file system by itself. A folder that is left out, such as /var or /mnt, may hold
# another way to the home folder, or the socket of a program that would change files outside for whoever asks.
SYSTEM_FOLDERS = ("/usr", "/etc", "/bin", "/sbin", "/lib", "/lib64")
EMPTY_FOLDER = "/run/empty"
GIT_PATH = "/usr/local/bin:/usr/bin:/bin"  # where the sandbox has programs, so a git elsewhere on the user's PATH isn't used
GEMINI_AGENT = "external-model"
GEMINI_LOGIN = "antigravity-oauth-token-unified"  # how the names of agy's login files begin
GEMINI_PROMPT_LIMIT = 180_000  # bytes. agy passes on about 191 900, cuts off the rest and says nothing.
GEMINI_LIMIT_WORDS = ("quota", "resource_exhausted", "usage limit")
EMPTY_MESSAGES = 5  # in a row. agy never gives up by itself, and each new try sends the whole conversation again.
FILE_LIST_LIMIT = 50_000  # bytes, because the list goes into every request and counts against the user's quota
FILE_LIST_TIMEOUT = 30  # seconds for each git command, and for the walk without git


def gemini_home():
    return os.path.join(os.path.realpath(os.path.expanduser("~")), ".gemini")


def gemini_logins():
    """The files agy keeps the login in. It needs all of them, also the one that is empty."""
    return sorted(filter(os.path.isfile, glob.glob(os.path.join(
        glob.escape(gemini_home()), "antigravity-cli", GEMINI_LOGIN + "*"))))


# Runs in the sandbox, and fails unless $1 can't be written and, when there are more, $2 can and $3 can't. It tries each
# instead of asking, because a `test -w` may go by the permission bits alone, as the one of uutils does, and so miss a
# read-only mount. In a sandbox that holds nothing back it still leaves no file behind and adds nothing to $3.
SANDBOX_CHECK = ('if true 2>/dev/null >"$1"; then rm -f "$1"; exit 1; fi; [ $# = 1 ] && exit; '
                 'true 2>/dev/null >>"$3" && exit 1; true >"$2" && rm -f "$2"')


def sandbox_check(scratch, folder=None):
    """The command that checks the sandbox that it runs in: `scratch`, a path for a new file, must be out of reach. Give
    `folder`, a worktree, when the sandbox is one to write in it."""
    write_to = [os.path.join(folder, os.path.basename(scratch)), os.path.join(folder, ".git")] if folder else []
    return ["sh", "-c", SANDBOX_CHECK, "sh", scratch, *write_to]


def gemini_folder_problem(folder):
    """Why Gemini can't be asked about `folder`, or None. The sandbox shows all of `folder`, so it can't be one
    around the home folder or around EMPTY_FOLDER."""
    folder = os.path.realpath(folder)
    try:
        folder.encode()
    except UnicodeEncodeError:
        return "its path is not UTF-8 text"
    if not os.access(folder, os.R_OK | os.X_OK):
        return "it can't be read"
    for hidden in (os.path.dirname(gemini_home()), "/run"):
        if within(hidden, folder):
            return "it holds %s, which is kept from Gemini. Name a folder inside it" % hidden
    for hidden in (gemini_home(), "/proc"):
        if within(folder, hidden):
            return "it is in %s, which is kept from Gemini" % hidden
    return None


def show(*paths):
    return [argument for path in paths for argument in ("--ro-bind-try", path, path)]


def sandbox(bwrap, *more):
    """The command line of bwrap, up to the command to run in it. From inside, no file outside can be seen but
    those in SYSTEM_FOLDERS and what the options `more` show, and none can be changed but what `more` binds writable."""
    home = os.path.dirname(gemini_home())
    if home != "/":  # hidden because it may be in one of SYSTEM_FOLDERS
        more = ["--tmpfs", home, *more, "--remount-ro", home]
    return [bwrap, *show(*SYSTEM_FOLDERS), "--dev", "/dev", "--proc", "/proc", *more, "--dir", "/tmp",
            "--dir", EMPTY_FOLDER, "--remount-ro", "/", "--unshare-pid", "--unshare-ipc", "--cap-drop", "ALL",
            "--die-with-parent", "--new-session", "--chdir", EMPTY_FOLDER, "--"]


def gemini_sandbox(bwrap, agy, folder, agent, write=False):
    """The sandbox for agy. `agent` is a file descriptor to read the agent file from. A later option covers an
    earlier one, so their order matters.

    agy runs the hooks and MCP servers it finds from its working folder upwards and in ~/.gemini/config, so the
    first is empty and neither can be written to. In the second only `projects` can, because agy doesn't start
    otherwise."""
    state, config = os.path.join(gemini_home(), "antigravity-cli"), os.path.join(gemini_home(), "config")
    # The name servers and the CA certificates, which some systems keep in /run or /var with only a link in /etc.
    network = map(os.path.realpath, ("/etc/resolv.conf", "/etc/ssl/certs", "/etc/ssl/ca-bundle.pem"))
    shown = ["--bind", folder, folder, "--ro-bind", os.path.join(folder, ".git"), os.path.join(folder, ".git")]
    return sandbox(bwrap, *(shown if write else show(folder)), *show(*network),
                   "--tmpfs", state, *show(*gemini_logins()),
                   "--tmpfs", config, "--ro-bind-data", str(agent), os.path.join(config, "agents", GEMINI_AGENT + ".md"),
                   "--tmpfs", os.path.join(config, "projects"), "--remount-ro", config, *show(agy))


def gemini_environ():
    """bwrap gets nothing else either, because its own environment can be read in the sandbox's /proc."""
    kept = ("USER", *(name for proxy in ("HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY") for name in (proxy, proxy.lower())))
    return {**{name: os.environ[name] for name in kept if name in os.environ},
            "HOME": os.path.dirname(gemini_home()), "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8",
            "AGY_CLI_FORCE_FILE_TOKEN_STORAGE": "1", "AGY_CLI_DISABLE_AUTO_UPDATE": "1"}


def gemini_settings(write=False):
    """A tool that is neither allowed nor denied ends the whole run without an answer. After a denied one the
    model goes on."""
    private = sorted({gemini_home(), *map(os.path.realpath, [gemini_home(), *gemini_logins()]), "/proc"})
    # Not only the folder is allowed for writing, because a try elsewhere would then be neither. The sandbox refuses it.
    allowed, denied = (["read_file", "write_file"], []) if write else (["read_file"], ["write_file(*)"])
    return {"permissions": {"allow": [name + "(*)" for name in allowed],
                            "deny": [*("%s(%s)" % (name, path) for name in allowed for path in private), *denied, "command(*)",
                                     "unsandboxed(*)", "mcp(*)", "read_url(*)", "execute_url(*)"]}}


def git_places(folder):
    """What git reads of the repository around `folder`, which may all be outside of it, or None when there is no
    repository. The rest of the repository stays out, because it may be the home folder."""
    places = [folder]
    for top in (folder, *map(str, Path(folder).parents)):
        data = os.path.join(top, ".git")
        if top != folder:
            places += [os.path.join(top, ".gitignore"), data]
        if os.path.lexists(data):
            data = named_folder(data) if os.path.isfile(data) else os.path.realpath(data)
            common = os.path.join(data, "commondir")
            folders = [data, named_folder(common) if os.path.isfile(common) else data]
            # Without this check a repository could have any folder shown.
            return places + folders if all(os.path.isfile(os.path.join(each, "HEAD")) for each in folders) else None
    return None


class SandboxStopped(Exception):
    pass


def git_files(bwrap, folder):
    """The names of the files in `folder` that git doesn't ignore, those nearest to it first, or None when git
    can't tell. A repository's own config can have git run programs, so git gets a sandbox too. Raises
    SandboxStopped when that can't start."""
    config = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.dirname(gemini_home()), ".config")
    options = {"stdin": subprocess.DEVNULL, "stdout": subprocess.PIPE, "stderr": subprocess.PIPE,
               "env": {**gemini_environ(), "PATH": GIT_PATH, "XDG_CONFIG_HOME": config, "GIT_NO_LAZY_FETCH": "1",
                       "GIT_DISCOVERY_ACROSS_FILESYSTEM": "1"}}  # `folder` is a mount of its own in the sandbox
    names = set()
    try:
        places = git_places(folder)
        if places is None:
            return None
        # This one is outside of the sandbox, but at / git reads only the settings of the user and the machine.
        asked = run_bounded(["git", "-C", "/", "config", "--type=path", "--default", os.path.join(config, "git", "ignore"),
                             "--get", "core.excludesFile"], FILE_LIST_TIMEOUT, **options)
        ignores = os.fsdecode(asked.stdout).removesuffix("\n")
        # Goes where git looks by default, so that a repository's own core.excludesFile still wins.
        settings = ["--setenv", "XDG_CONFIG_HOME", "/run",
                    *(["--ro-bind-try", ignores, "/run/git/ignore"] if os.path.isfile(ignores) else [])]
        for kind in (["--cached", "--recurse-submodules"], ["--others", "--exclude-standard"]):
            # git refuses a repository of another user unless told otherwise. In here it can do no harm.
            done = run_bounded([*sandbox(bwrap, *show(*places), *settings, "--unshare-net"), "git", "-C", folder, "-c",
                                "safe.directory=*", "-c", "core.fsmonitor=false", "ls-files", "-z", *kind],
                               FILE_LIST_TIMEOUT, **options)
            stderr = done.stderr.decode(errors="replace")
            # "execvp" means that the sandbox did start and has no git.
            if done.returncode != 0 and sandbox_failed(stderr) and "bwrap: execvp" not in stderr:
                raise SandboxStopped(stderr.strip())
            if done.returncode != 0:
                return None
            names.update(map(os.fsdecode, done.stdout.split(b"\0")[:-1]))
    except (OSError, ValueError, subprocess.TimeoutExpired):  # ValueError for a NUL in a name that .git holds
        return None
    return sorted(names, key=lambda name: (name.count("/"), name))


def walked_files(folder):
    """The names of the files in `folder` but not in a .git, those nearest to it first. Raises TimeoutError."""
    deadline = time.monotonic() + FILE_LIST_TIMEOUT
    folders = [""]
    for inner in folders:
        if time.monotonic() > deadline:
            raise TimeoutError
        try:
            entries = sorted(os.scandir(os.path.join(folder, inner)), key=lambda entry: entry.name)
        except OSError:
            continue
        for entry in entries:
            name = os.path.join(inner, entry.name)
            if entry.is_dir(follow_symlinks=False):
                folders += [name] if entry.name != ".git" else []
            elif os.path.isfile(entry.path):  # not entry.is_file(), which raises for a link that leads to itself
                yield name


def list_files(bwrap, folder):
    """(the names of the files in `folder`, whether these are all). A list that is cut keeps the files nearest
    to `folder`."""
    names, size = [], 0
    try:
        known = git_files(bwrap, folder)
        for name in walked_files(folder) if known is None else known:
            path = os.path.join(folder, name)
            if not os.path.lexists(path):  # git still has it, but it was deleted
                continue
            line = file_line(name if os.path.islink(path) or not os.path.isdir(path) else os.path.join(name, ""))
            size += len(line.encode()) + 1
            if size > FILE_LIST_LIMIT:
                return sorted(names), False
            names.append(line)
    except TimeoutError:
        return sorted(names), False
    return sorted(names), True


def file_line(name):
    """`name` as one line of the list, quoted when it could be taken for something else."""
    text = os.fsencode(name).decode("utf-8", "replace")
    return json.dumps(text) if re.search("[\x00-\x1f\x7f-\x9f\u2028\u2029]|^[\\s\"]|\\s$", text) else text


def gemini_agent(bwrap, folder, write=False, note=""):
    """The agent file. It takes all tools away from the model but those for single files, and tells it what it can't
    find out itself. agy has no tool to list or search files that doesn't need a shell."""
    real = os.path.realpath(folder)
    files, complete = list_files(bwrap, real)
    also = "" if os.path.abspath(folder) == real else " The question may call it %s." % os.path.abspath(folder)
    guides = [os.path.join(real, name) for name in ("AGENTS.md", "GEMINI.md", "CLAUDE.md")]
    guide = next(filter(os.path.isfile, guides), None)
    tools = ["read_file", "write_file", "edit_file"] if write else ["read_file"]
    can = ("You can read files with read_file and change them with write_file and edit_file, which take absolute paths. You "
           "can't" if write else "You can read files with read_file, which takes absolute paths. You can't change files,")
    rules = [can + " run commands, search, or list folders, so use the list of files below. Its names are relative to %s, and "
             "one in double quotes is a JSON string. A name that ends in / is another repository, whose files are not "
             "listed." % real,
             "Files that git ignores are not in the list. You can read them when you know their names.",
             "Outside of that folder you can read only the system's files in /usr and /etc. When you can't read a file "
             "that the answer depends on, say so in the answer.",
             "Only your last message is kept, so it must hold the whole answer."]
    if write:
        rules += ["Change files only in %s, but not its .git. The others are read-only." % real, *WRITE_RULES,
                  "Say in your last message what you changed and which tests the caller should run, because you can't.",
                  *filter(None, [note])]
    if guide:
        rules.insert(0, "Read %s first and follow what it says about this project." % guide)
    if complete and not files:
        rules.append("The list is empty, because the folder has no files or git ignores all of them. Read the ones that "
                     "the question names.")
    if not complete:
        rules.append("The list is not complete, because the folder has too many files. It has the ones nearest to the "
                     "top. When a file that is missing from it may matter, say so in the answer.")
    task = "You do what you are asked in" if write else "You answer a question about"
    return "\n".join(["---", "name: " + GEMINI_AGENT, "description: Answers one question.", "mainAgent: true",
                      "subagent: false", "excludeDefaultComponents: true", "tools:", *("  - " + tool for tool in tools), "---",
                      "%s the folder %s.%s" % (task, real, also), "", *("- " + rule for rule in rules), "",
                      "Files in %s:" % real, "", *files, "", "End of the list.", ""]).encode("utf-8", "replace")


def gemini_events(stdout):
    """(kind, content) of each event in what `agy --output-format stream-json` printed."""
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        kind = event.get("event") if isinstance(event, dict) else None
        body = event.get(kind) if kind else None
        if isinstance(body, dict):
            yield kind, {"conversation_id": event.get("conversation_id"), **body}


class OnlyEmptyMessages(Exception):
    pass


def check_gemini_goes_on(stdout):
    """Raises OnlyEmptyMessages when the model's last EMPTY_MESSAGES messages had nothing in them. agy reports an
    error after each such message. A message that only calls a tool has no text either, but the tool follows it."""
    empty, before = 0, {}
    for kind, step in gemini_events(stdout):
        if step.get("text_delta") or step.get("step_type") == "tool":
            empty = 0
        elif step.get("step_type") == "error_message" and before.get("step_type") == "agent_response":
            empty += before.get("state") == "DONE"  # not one that was cut off or blocked, which agy counts itself
        before = step
    if empty >= EMPTY_MESSAGES:
        raise OnlyEmptyMessages


def read_gemini_events(stdout):
    """(the answer, why there is none) in what agy printed. agy exits 0 after some failures too. The answer is the
    last message, because `response` has all of them in a row, also what the model said before it read a file. agy
    adds one line break to each."""
    conversation, messages, result = None, {}, {}
    for kind, body in gemini_events(stdout):
        if kind == "init":
            conversation = body["conversation_id"]
        elif kind == "result":
            result = body
        elif body.get("step_type") == "agent_response" and body["conversation_id"] == conversation:
            step = body.get("step_index", 0)
            messages[step] = messages.get(step, "") + body.get("text_delta", "")
    if result.get("status") != "SUCCESS" or result.get("error") or result.get("finished_reason"):
        ended = result.get("finished_reason") or result.get("status")
        return b"", str(result.get("error") or "it ended as %s" % ended)
    if result.get("denied_actions"):
        return b"", "it stopped at a tool that it may not use: %s" % json.dumps(result["denied_actions"])
    answer = messages[max(messages)] if messages else ""
    if not answer.strip():
        return b"", "its last message is empty"
    if not str(result.get("response")).endswith(answer):
        return b"", "its last message came incomplete"
    return answer.removesuffix("\n").encode(), ""


def run_gemini(run, argv, prompt, timeout):
    """Returns what run_within_limits asks of `run`, with the answer as bytes. `run` is ask_gemini's."""
    try:
        done = run(argv, timeout, input=prompt, check=check_gemini_goes_on)
    except OnlyEmptyMessages:
        return "skipped error", b"", said("gemini sent %d empty messages in a row, so agy was stopped" % EMPTY_MESSAGES)
    except subprocess.TimeoutExpired:
        return "skipped timeout", b"", said("agy ran over %g s and was stopped" % timeout)
    except OSError as error:
        return "skipped error", b"", said("could not run agy: %s" % error)
    stderr = done.stderr.decode(errors="replace")
    answer, problem = read_gemini_events(done.stdout)
    if done.returncode == 0 and not problem:
        return "ok", answer, ""
    if not done.stdout and sandbox_failed(stderr):
        return NO_SANDBOX, b"", said("the sandbox stopped starting. %s\n%s" % (SANDBOX_FIX, stderr.strip()))
    if any(word in (problem + stderr).lower() for word in GEMINI_LIMIT_WORDS):
        return RATE_LIMITED, b"", said("gemini hit its usage limit (%s)" % problem)
    # stderr repeats the problem, once as it is and once as JSON.
    tail = "\n".join(line for line in stderr.splitlines()[-20:]
                     if line.removeprefix("error: ") not in problem and not line.startswith("AGY_ERROR"))
    hint = "" if "invalid model selection" not in problem else (
        "The effort is always given on its own, so name the model without one, such as %s. `agy models` lists the "
        "models with the effort at the end." % DEFAULTS["gemini"]["model"])
    return "skipped error", b"", said("agy gave no answer (exit %d): %s" % (done.returncode, joined(problem, tail, hint)))


def gemini_reset_time(run, agy, timeout):
    """When the part of the quota that is used up resets, as epoch seconds, or None when that can't be told."""
    try:
        groups = json.loads(run([agy, "usage", "--json"], timeout).stdout)["command"]["data"]["groups"]
        # agy leaves out a fraction it doesn't know.
        return max(datetime.datetime.fromisoformat(bucket["reset_time"].replace("Z", "+00:00")).timestamp()
                   for group in groups for bucket in group["buckets"] if not bucket.get("remaining_fraction"))
    except (subprocess.TimeoutExpired, OSError, ValueError, LookupError, TypeError, AttributeError):
        return None


def ask_gemini(folder, prompt, model, effort, watch):
    """`watch` is the same as ask_codex's.

    Never runs agy without the sandbox, inside a container either, because agy's own settings don't keep it from starting
    programs, and those can do anything."""
    write = watch is not None
    deadline = time.monotonic() + TOTAL_LIMIT
    agy, bwrap = shutil.which("agy"), shutil.which("bwrap")
    if agy is None:
        return "skipped not-installed", b"", ""
    if bwrap is None:
        return NO_SANDBOX, b"", said("this mode runs Gemini only inside bwrap, and that is not installed (the package "
                                     "is bubblewrap)")
    agy, real = os.path.realpath(agy), os.path.realpath(folder)
    agent = b""  # until it is sure that the sandbox starts, because the list of files needs one too

    def run(argv, timeout, **options):
        with open(os.memfd_create("agent"), "w+b") as file:
            file.write(agent)
            file.seek(0)
            return run_bounded([*gemini_sandbox(bwrap, agy, real, file.fileno(), write), *argv], timeout,
                               **{"stdin": subprocess.DEVNULL, **options}, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, env=gemini_environ(), pass_fds=[file.fileno()])

    asked = "the check of the sandbox"
    try:
        # Not `true`, which would also work with a stand-in for bwrap that only runs the command.
        probe = run(sandbox_check("/tmp/.external-model-check-" + uuid.uuid4().hex, real if write else None),
                    min(SANDBOX_PROBE_TIMEOUT, time_left(deadline)))
        if probe.returncode != 0:
            return NO_SANDBOX, b"", said("the sandbox can't start or doesn't keep files from being changed here, and "
                                         "this mode never runs Gemini without it. %s\n%s"
                                         % (SANDBOX_FIX, probe.stderr.decode(errors="replace").strip()))
        asked = "`%s login --status`" % agy
        login = run([agy, "login", "--status"], min(LOGIN_TIMEOUT, time_left(deadline)))
    except subprocess.TimeoutExpired as error:
        return "skipped timeout", b"", said("%s ran over %g s and was stopped" % (asked, error.timeout))
    except OSError as error:
        return "skipped error", b"", said("could not run bwrap: %s" % error)
    if login.returncode != 0:
        # Only stderr, because agy prints the account's email address on stdout.
        said_why = login.stderr.decode(errors="replace").strip()
        if login.returncode in SHELL_CANNOT_RUN or sandbox_failed(said_why):
            reason = "not-installed"  # the sandbox started a moment ago, so it is agy that can't
        elif "not signed in" in said_why or "failed to load saved credentials" in said_why:
            reason = "not-logged-in"
        else:  # such as no network, which says nothing about the login
            reason = "error"
        return "skipped " + reason, b"", said("agy: " + said_why)
    argv = [agy, "--no-server", "--agent=" + GEMINI_AGENT, "--model=" + model, "--effort=" + effort,
            "--output-format=stream-json", "--disable-slash-commands", "--settings=" + json.dumps(gemini_settings(write))]

    def ask(note, timeout):
        nonlocal agent
        deadline_of_run = time.monotonic() + timeout  # the list of files is a part of the run
        try:
            agent = gemini_agent(bwrap, folder, write, note)
        except SandboxStopped as error:
            return NO_SANDBOX, b"", said("the sandbox stopped starting. %s\n%s" % (SANDBOX_FIX, error))
        return run_gemini(run, argv, prompt, time_left(deadline_of_run))

    def reset_time(env, timeout, client):
        return gemini_reset_time(run, agy, timeout)

    if write:
        return run_writing(ask, watch, True, deadline, reset_time)
    return run_within_limits(lambda timeout: ask("", timeout), os.environ, ANSWER_TIMEOUT, deadline, PROGRAM, reset_time)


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
    check_names(settings, DEFAULTS, str(path))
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


def out_problem(out):
    """Why `out`, the very path that save() gets, can't be where the answer goes, or None."""
    path = Path(out)
    folder = os.path.dirname(out) or "."  # not through abspath, which reads `link/..` differently from open()
    try:
        os.lstat(out)
    except FileNotFoundError:
        pass
    except OSError as error:  # such as a name that is too long, or a file where a folder should be
        return "--out can't be made: %s" % error
    else:
        return "--out is already there, so give a path that is not there yet: %s" % out
    # These may not be there yet, and an answer must not turn into one of them.
    if same_file(path, settings_path()):
        return "--out is where the settings file goes: %s" % out
    agy_login = (path.name.startswith(GEMINI_LOGIN) and same_file(path.parent, os.path.join(gemini_home(), "antigravity-cli")))
    if agy_login or same_file(path, os.path.join(codex_home(), "auth.json")):
        return "--out is where a login file goes: %s" % out
    if not os.access(folder, os.W_OK | os.X_OK):
        return "--out is in a folder that doesn't exist or can't be written: %s" % folder
    return None


def read_prompt(path):
    """The prompt file's bytes. Raises ValueError for text that is empty or not UTF-8, which Codex refuses."""
    prompt = Path(path).read_bytes()
    try:
        text = prompt.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError("not UTF-8 text: %s" % error)
    if not text.strip():
        raise ValueError("it is empty")
    return prompt


def save(answer, out):
    """Write the answer to `out`, a new file. What somebody else has put there by now stays as it is. The file that this
    made is removed when writing it fails or a signal ends the script."""
    file = made = None
    try:
        # Held back until what to remove is known, or a signal could end the script right after the file is made.
        held = signal.pthread_sigmask(signal.SIG_BLOCK, (signal.SIGINT, signal.SIGTERM, signal.SIGHUP))
        try:
            file = open(out, "xb")
            made = os.fstat(file.fileno())
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, held)
        file.write(answer)
        file.close()
    except BaseException:
        # Only the file made here, not what has taken its place. It is still open, so no other file has its inode.
        with contextlib.suppress(OSError):
            if made and os.path.samestat(os.lstat(out), made):
                os.unlink(out)
        raise
    finally:
        if file:
            with contextlib.suppress(OSError):  # after a failed write, closing tries to write the rest and fails again
                file.close()


def main(argv=None):
    parser = argparse.ArgumentParser(prog=PROGRAM, description=__doc__.split("\n\n")[0])
    parser.add_argument("--tool", required=True, choices=DEFAULTS)
    parser.add_argument("--mode", required=True, choices=("answer", "write"),
                        help="answer: change no file; write: change files in the --cd folder")
    parser.add_argument("--cd", required=True, type=existing_folder, help="the folder the model works in")
    parser.add_argument("--prompt", required=True, type=existing_file, help="the file with the question")
    parser.add_argument("--out", required=True, type=non_empty,
                        help="a new file for the answer, a path where nothing is yet. There only after `ok`")
    parser.add_argument("--model", type=non_empty, help="instead of the settings file's or the default model")
    parser.add_argument("--effort", type=non_empty, help="instead of the settings file's or the default effort")
    args = parser.parse_args(argv)
    args.out = str(Path(args.out))  # so that a slash at the end means the same file, to the checks and to save()
    write = args.mode == "write"
    problem = out_problem(args.out)
    if problem:
        parser.error(problem)
    if write:
        problem = worktree_problem(args.cd)
        if problem:
            parser.error("--cd %s: %s" % (args.cd, problem))
        # The model could put a link in its place, and this script would then write the answer wherever that leads.
        args.out = os.path.join(os.path.realpath(os.path.dirname(args.out)), os.path.basename(args.out))
        if within(args.out, args.cd):
            parser.error("--out is in --cd, where the model could replace it: %s" % args.out)
    try:
        prompt = read_prompt(args.prompt)
    except (OSError, ValueError) as error:
        parser.error("--prompt %s: %s" % (args.prompt, error))
    if args.tool == "gemini":
        problem = gemini_folder_problem(args.cd)
        if problem:
            parser.error("--cd %s: %s" % (args.cd, problem))
        if len(prompt) > GEMINI_PROMPT_LIMIT:
            parser.error("--prompt %s: it has %d bytes, and Gemini takes %d. Put part of it in a file in --cd and name "
                         "that file in the question" % (args.prompt, len(prompt), GEMINI_PROMPT_LIMIT))
    try:
        settings = read_settings(settings_path())
    except ValueError as error:
        parser.error(str(error))

    with cleaning_up_on_termination():
        folder, watch = args.cd, None
        if write:
            folder = os.path.realpath(args.cd)
            watch = Watch(folder)
            os.environ["PATH"] = watch.safe_path  # for all that runs outside of a sandbox from here on, also Codex itself
        chosen = {**DEFAULTS[args.tool], **settings.get(args.tool, {})}
        ask = {"codex": ask_codex, "gemini": ask_gemini}[args.tool]
        status, answer, diagnostic = ask(folder, prompt, args.model or chosen["model"], args.effort or chosen["effort"], watch)
        if status == "ok":
            try:
                save(answer, args.out)
            except OSError as error:
                status = "partial error" if watch and watch.changed else "skipped error"
                diagnostic = joined(said("could not write --out: %s" % error), diagnostic)
        if status == "skipped not-installed" and watch and watch.left_out:
            diagnostic = joined(diagnostic, said("these folders of the PATH were not looked in, because they are relative or have "
                                                 "programs that are in --cd, which the model could replace: "
                                                 + ", ".join(watch.left_out)))
    print(status, flush=True)
    if diagnostic:
        print(diagnostic, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
