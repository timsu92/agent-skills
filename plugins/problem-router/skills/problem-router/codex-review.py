#!/usr/bin/env python3
"""Asks Codex (OpenAI's CLI) for a second review, for problem-router.

    codex-review.py check
    codex-review.py review (--base REF | --commit SHA) --spec PATH[#ANCHOR]... [--findings PATH]

Codex reads each `--spec` itself, so that file must exist. `--findings` marks a re-review after a fix: the file is
the findings file of the round that was fixed, and it must exist too.

Every command prints the status on the first line, and `review` then prints Codex's text
as it came, with a newline added before a diagnostic when the text lacks one, so with `2>&1` the
wrapper's `codex-review.py:` diagnostics follow it. The exit code is 0 for every status, so the caller reads the
first line:

    ok
    skipped not-installed | not-logged-in | inside-codex | error | rate-limited | timeout

A `skipped` review is one to do without Codex, without asking anybody.

Codex runs read-only. Inside a container (Docker, Podman or an LXC) it runs without its sandbox, because
the sandbox usually can't start there and the container is the isolation, so nothing relies on it.
Elsewhere `review` first runs `codex sandbox -c 'sandbox_mode="read-only"' -- true`, and
when that exits non-zero with a `bwrap:` line, so the sandbox can't start on this machine either, it
runs without it and says so on stderr.

`review` can take a long time, so the caller runs it in the background and waits,
up to 50 minutes in all, counted from the start, so the login check, the sandbox probe, the limits
query and any wait are part of it. The first run gets up to 30 of them. When Codex hit its usage limit,
the wrapper waits for the reset (plus 30 seconds) only when at least 10 minutes of the 50 would be left
after that for the second run, which gets whatever is left. A limit that resets later than that is
skipped at once as `skipped rate-limited`.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# Python adds this script's folder to its path by itself only when it runs the script directly and without
# safe-path mode. Bytecode is off because an installed plugin must not get a __pycache__.
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from external_cli import (FALLBACK_FILENAMES, LOGIN_TIMEOUT, RATE_LIMITED, READ_ONLY, SANDBOX_FIX,
                          SANDBOX_PROBE_TIMEOUT, TOTAL_LIMIT, codex_unavailable_reason, existing_file,
                          hit_usage_limit, in_container, joined, non_empty, run_bounded, run_within_limits,
                          sandbox_cannot_start, sandbox_failed, cleaning_up_on_termination, time_left)

# The fields every reviewer reports are written once, in findings.md beside this script.
FINDINGS = Path(__file__).resolve().with_name("findings.md")
FIELDS_HEADING = "## 派 reviewer 時附上的回報欄位"
BYPASS_SANDBOX = "--dangerously-bypass-approvals-and-sandbox"
REVIEW_TIMEOUT = 30 * 60  # seconds the first run of a review may take
SANDBOX_NOTE = ("codex-review.py: codex ran without its sandbox, because its sandbox can't start on this "
                "machine (`codex sandbox` printed a bwrap error). " + SANDBOX_FIX)


def fail(message):
    print(message, file=sys.stderr)
    sys.exit(1)


def reviewer_fields():
    """The fenced block under FIELDS_HEADING in findings.md, as the controller pastes
    it for the subagent reviewers. Exits non-zero when it can't be found, because a
    review without it would silently lose the fields the controller classifies by."""
    where = "codex-review.py: the fenced block under %s in %s" % (FIELDS_HEADING, FINDINGS)
    try:
        lines = FINDINGS.read_text(encoding="utf-8").splitlines()
        lines = lines[lines.index(FIELDS_HEADING) + 1:]
    except (OSError, ValueError):
        fail(where + " is missing")
    block, fence = [], None
    for line in lines:
        if fence is None and line.startswith("## "):
            break
        if fence is None and line.startswith("```"):
            fence = line.rstrip()
        elif fence is not None and line.rstrip() == fence:
            break
        elif fence is not None:
            block.append(line)
    else:
        block = []
    if fence is None or not "".join(block).strip():
        fail(where + " is missing or empty")
    return "\n".join(block)


RE_REVIEW = ("這是修正之後的 re-review，findings 是交給修正的人的那份清單，已經分類過，不是每個 reviewer 的原始回報。"
             "請先對 findings 的〈要修〉那一節的每一條回報它修好了沒有，沒修好的寫出還差什麼，其他節不用回報。"
             "再回報這一輪的修正有沒有弄壞新的東西。新弄壞的東西一樣用下面的欄位回報。")


def developer_instructions(specs, findings=None):
    """What Codex gets besides the diff: where the specs are (paths only, it reads them itself),
    how its priorities map, and the fields to report. For a re-review (`findings`), that path is
    listed too, with the paragraph that says what a re-review reports."""
    lines = ["這次 review 的背景文件，請自己讀，不要把內容當成已知："]
    lines += ["- **spec**：" + spec for spec in specs]
    if findings is not None:
        lines.append("- **findings**：" + findings)
    lines.append("")
    if findings is not None:
        lines += [RE_REVIEW, ""]
    lines += ["你的 P0、P1 就是下面說的 Critical，P2 是 Important，P3 是 Minor，"
              "所以下面「每條 Critical 與 Important」指你回報的 P0 到 P2。",
              "",
              reviewer_fields()]
    return "\n".join(lines)


def build_review_args(scope, specs, bypass, findings=None):
    """The `codex` command line for a review, without the output file. `scope` is
    ["--base", REF] or ["--commit", SHA]. --base can't take a prompt, so the paths and
    the fields go in developer_instructions, quoted as the TOML string Codex parses."""
    instructions = developer_instructions(specs, findings)
    argv = ["codex", "exec", "review", *scope,
            "-c", FALLBACK_FILENAMES,
            "-c", "developer_instructions=" + json.dumps(instructions, ensure_ascii=False)]
    # Codex's sandbox usually can't start inside a container (seccomp), where the container is the
    # isolation instead, nor where choose_sandbox found it can't start. Anywhere else the review
    # stays read-only, never unsandboxed.
    return argv + ([BYPASS_SANDBOX] if bypass else ["-c", READ_ONLY])


def choose_sandbox(deadline):
    """(whether Codex runs without its sandbox, the note for stderr about it, or ""). Inside a
    container it does, because the container is the isolation and no probe is needed. Elsewhere
    it does only when the sandbox can't start, so that the run isn't wasted as `skipped error`. The
    probe has SANDBOX_PROBE_TIMEOUT seconds, or what is left until `deadline`."""
    if in_container():
        return True, ""
    if sandbox_cannot_start(min(SANDBOX_PROBE_TIMEOUT, time_left(deadline))):
        return True, SANDBOX_NOTE
    return False, ""


def run_review(argv, timeout):
    """Run the Codex command of `review` for up to `timeout` seconds and return (status,
    Codex's text, a diagnostic for stderr).
    Codex's text is what it wrote to the -o file. Its stdout holds only that same final message,
    and its progress and errors go to stderr. A failure, a sandbox that didn't start or an empty
    answer is `skipped error` whatever the cause, so a transient fault never stops the session.
    A run over `timeout` is killed and is `skipped timeout`, and a failed run that hit the
    usage limit is `skipped rate-limited` here and is the caller's to wait out (see
    run_within_limits). Printing is the caller's, because the status line must reach stdout before
    anything reaches stderr."""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "last-message.txt"
        try:
            # The -o file holds only the final message, and stdout would carry the same text
            # again. Left unpiped (DEVNULL), stdout can't fill up and block a background run.
            # Progress and errors go to stderr, so only its tail and the -o file matter, and
            # a background Codex must not wait on an open stdin.
            done = run_bounded([*argv, "-o", str(out)], timeout, stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                               errors="replace")
        except subprocess.TimeoutExpired:
            return "skipped timeout", "", "codex-review.py: codex ran over %g s and was stopped" % timeout
        except OSError as error:
            return "skipped error", "", "codex-review.py: could not run %s: %s" % (argv[0], error)
        text = out.read_text(encoding="utf-8", errors="replace") if out.exists() else ""
    if hit_usage_limit(done.returncode, done.stderr, text):
        return RATE_LIMITED, "", "codex-review.py: codex hit its usage limit"
    if done.returncode != 0 or sandbox_failed(done.stderr) or not text.strip():
        tail = "\n".join(done.stderr.splitlines()[-20:])
        return "skipped error", "", "codex-review.py: codex gave no result (exit %d)\n%s" % (
            done.returncode, tail)
    return "ok", text, ""


def codex_status(timeout):
    reason = codex_unavailable_reason(os.environ, timeout)
    return reason and "skipped " + reason


def review(args):
    deadline = time.monotonic() + TOTAL_LIMIT
    status = codex_status(min(LOGIN_TIMEOUT, time_left(deadline)))
    if status:
        print(status)
        return
    scope = ["--base", args.base] if args.base is not None else ["--commit", args.commit]
    bypass, note = choose_sandbox(deadline)
    argv = build_review_args(scope, args.spec, bypass, args.findings)
    status, text, diagnostic = run_within_limits(lambda timeout: run_review(argv, timeout), os.environ,
                                                 REVIEW_TIMEOUT, deadline, "codex-review.py")
    diagnostic = joined(note, diagnostic)
    # Flushed first: stdout to a pipe or file is block-buffered, stderr is not, and the
    # controller reads both as one stream.
    print(status, flush=True)
    print_result(text, diagnostic)


def print_result(text, diagnostic):
    """Codex's text on stdout, then the diagnostic on stderr. Merged into one file (`> file 2>&1`),
    the diagnostic must start its own line, so text without a trailing newline gets one."""
    print(text, end="", flush=True)
    if diagnostic:
        if text and not text.endswith("\n"):
            print(flush=True)
        print(diagnostic, file=sys.stderr)


class StoreOnce(argparse.Action):
    """Like the default store, but a second occurrence is a usage error instead of replacing the first."""

    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            parser.error("%s may be given at most once" % option_string)
        setattr(namespace, self.dest, values)


def existing_spec(value):
    """A `--spec` value, `PATH` or `PATH#ANCHOR`. A relative path starts from the current folder, where Codex
    runs too."""
    parts = non_empty(value).split("#")
    # Any `#` may be the one that starts the anchor, because a file's or a folder's name may hold one.
    if not any(os.path.isfile("#".join(parts[:end])) for end in range(1, len(parts) + 1)):
        raise argparse.ArgumentTypeError("no such file: %s" % value)
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="is Codex installed, logged in, and not the host process")
    reviewing = commands.add_parser("review", help="run `codex exec review` over a diff")
    scope = reviewing.add_mutually_exclusive_group(required=True)
    scope.add_argument("--base", type=non_empty, help="review the changes since this ref")
    scope.add_argument("--commit", type=non_empty, help="review this one commit")
    reviewing.add_argument("--spec", action="append", required=True, type=existing_spec,
                           help="a saved spec or ticket, with #anchor if it has one, repeatable")
    reviewing.add_argument("--findings", type=existing_file, action=StoreOnce,
                           help="a re-review: the findings file of the round that was fixed")
    args = parser.parse_args(argv)

    with cleaning_up_on_termination():
        if args.command == "check":
            print(codex_status(LOGIN_TIMEOUT) or "ok")
        else:
            review(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
