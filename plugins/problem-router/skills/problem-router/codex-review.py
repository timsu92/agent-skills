#!/usr/bin/env python3
"""Asks Codex (OpenAI's CLI) for a second review, for problem-router's controller.

    codex-review.py check
    codex-review.py review (--base REF | --commit SHA) --spec PATH[#ANCHOR]... [--plan PATH]...

Both print the status on the first line, and `review` then prints Codex's text
as it came. The exit code is 0 for every status, so the controller reads the
first line:

    ok
    unavailable not-installed | not-logged-in    stop the session and ask the user
    skipped inside-codex | error                 carry on without Codex
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

INSIDE_CODEX_VARIABLES = ("CODEX_THREAD_ID", "CODEX_SESSION_ID")
SHELL_CANNOT_RUN = (126, 127)  # exit codes for "found but not executable" and "not found"
CONTAINER_MARKERS = ("/.dockerenv", "/run/.containerenv")
# The fields every reviewer reports are written once, in findings.md beside this script.
FINDINGS = Path(__file__).resolve().with_name("findings.md")
FIELDS_HEADING = "## 派 reviewer 時附上的回報欄位"
FALLBACK_FILENAMES = 'project_doc_fallback_filenames=["CLAUDE.md"]'
BYPASS_SANDBOX = "--dangerously-bypass-approvals-and-sandbox"
READ_ONLY = 'sandbox_mode="read-only"'


def detect(env):
    """The status when Codex can't be used, or None when it can."""
    if any(env.get(name) for name in INSIDE_CODEX_VARIABLES):
        return "skipped inside-codex"
    codex = shutil.which("codex", path=env.get("PATH", ""))
    if codex is None:
        return "unavailable not-installed"
    try:
        code = subprocess.run([codex, "login", "status"], env=dict(env), stdin=subprocess.DEVNULL,
                              capture_output=True).returncode
    except OSError:
        return "unavailable not-installed"
    if code in SHELL_CANNOT_RUN:  # a broken shim, which is no answer about the login
        return "unavailable not-installed"
    return None if code == 0 else "unavailable not-logged-in"


def in_container():
    """True when /.dockerenv or /run/.containerenv exists. Any error means False, so
    that a failure here can never make the host run Codex without its sandbox."""
    try:
        return any(os.path.exists(marker) for marker in CONTAINER_MARKERS)
    except Exception:
        return False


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


def developer_instructions(specs, plans):
    """What Codex gets besides the diff: where the spec and plans are (paths only, it
    reads them itself), how its priorities map, and the fields to report."""
    lines = ["這次 review 的背景文件，請自己讀，不要把內容當成已知："]
    lines += ["- **spec**：" + spec for spec in specs]
    lines += ["- **plan**：" + plan for plan in plans]
    lines += ["",
              "你的 P0、P1 就是下面說的 Critical，P2 是 Important，P3 是 Minor，"
              "所以下面「每條 Critical 與 Important」指你回報的 P0 到 P2。",
              "",
              reviewer_fields()]
    return "\n".join(lines)


def build_review_args(scope, specs, plans, container):
    """The `codex` command line for a review, without the output file. `scope` is
    ["--base", REF] or ["--commit", SHA]. --base can't take a prompt, so the paths and
    the fields go in developer_instructions, quoted as the TOML string Codex parses."""
    argv = ["codex", "exec", "review", *scope,
            "-c", FALLBACK_FILENAMES,
            "-c", "developer_instructions=" + json.dumps(developer_instructions(specs, plans), ensure_ascii=False)]
    # Codex's sandbox can't start inside a container (seccomp), where the container is the
    # isolation instead. Anywhere else the review stays read-only, never unsandboxed.
    return argv + ([BYPASS_SANDBOX] if container else ["-c", READ_ONLY])


def sandbox_failed(stderr):
    """Codex's sandbox (bwrap) couldn't start, as on Ubuntu 24.04 without an AppArmor profile
    for it, or in an LXC. Codex then exits 0 with prose saying its `git diff` was blocked,
    which is no review. It echoes bwrap's own line, `bwrap: No permissions to create a new
    namespace, ...`, to stderr, so only a line that starts with `bwrap:` counts."""
    return any(line.lstrip().startswith("bwrap:") for line in stderr.splitlines())


def run_review(argv):
    """Run the review command and return (status, Codex's text, a diagnostic for stderr).
    Codex's text is what it wrote to the -o file, not its stdout, which is progress. A
    failure, a sandbox that didn't start or an empty answer is `skipped error` whatever the
    cause, so a transient fault never stops the session. Printing is the caller's, because
    the status line must reach stdout before anything reaches stderr."""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "last-message.txt"
        try:
            # Stdout is Codex's progress and is never used, and a background Codex must not
            # wait on an open stdin. Only stderr's tail and the -o file matter.
            done = subprocess.run([*argv, "-o", str(out)], stdin=subprocess.DEVNULL,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                                  errors="replace")
        except OSError as error:
            return "skipped error", "", "codex-review.py: could not run %s: %s" % (argv[0], error)
        text = out.read_text(encoding="utf-8", errors="replace") if out.exists() else ""
    if done.returncode != 0 or sandbox_failed(done.stderr) or not text.strip():
        tail = "\n".join(done.stderr.splitlines()[-20:])
        return "skipped error", "", "codex-review.py: codex review gave no result (exit %d)\n%s" % (
            done.returncode, tail)
    return "ok", text, ""


def review(args):
    status = detect(os.environ)
    if status:
        print(status)
        return
    scope = ["--base", args.base] if args.base is not None else ["--commit", args.commit]
    argv = build_review_args(scope, args.spec, args.plan, in_container())
    status, text, diagnostic = run_review(argv)
    # Flushed first: stdout to a pipe or file is block-buffered, stderr is not, and the
    # controller reads both as one stream.
    print(status, flush=True)
    print(text, end="", flush=True)
    if diagnostic:
        print(diagnostic, file=sys.stderr)


def non_empty(value):
    if not value.strip():
        raise argparse.ArgumentTypeError("must not be empty")
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="is Codex installed, logged in, and not the host process")
    reviewing = commands.add_parser("review", help="run `codex exec review` over a diff")
    scope = reviewing.add_mutually_exclusive_group(required=True)
    scope.add_argument("--base", type=non_empty, help="review the changes since this ref")
    scope.add_argument("--commit", type=non_empty, help="review this one commit")
    reviewing.add_argument("--spec", action="append", required=True, type=non_empty,
                           help="a spec's path, with #anchor if it has one, repeatable")
    reviewing.add_argument("--plan", action="append", default=[], type=non_empty,
                           help="a plan's path, repeatable")
    args = parser.parse_args(argv)

    if args.command == "check":
        print(detect(os.environ) or "ok")
    else:
        review(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
