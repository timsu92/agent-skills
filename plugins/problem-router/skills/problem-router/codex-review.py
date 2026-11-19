#!/usr/bin/env python3
"""Asks Codex (OpenAI's CLI) for a second review, for problem-router's controller.

    codex-review.py check
    codex-review.py review (--base REF | --commit SHA) --spec PATH[#ANCHOR]... [--plan PATH]...
                           [--findings PATH [--brief PATH]]
    codex-review.py compare DESCRIPTION_FILE

`--findings` marks a re-review after a fix: the file is the list of findings that was fixed, and
`--brief` the fixer's task brief (only with `--findings`). Both must be existing files.

`compare` asks Codex (`codex exec`, answering in compare-schema.json beside this script) to compare an
implementer's approach with a reviewer's alternative. The description file is Markdown with three
second-level headings, each followed by text: `## spec` (the spec paragraphs, and ADR or manual paths
if any, by path with anchors), `## 實作者的做法` and `## reviewer 的替代做法`. Codex is told the file's path
and reads it and the paths in it itself, and the file's text never goes on the command line.

Every command prints the status on the first line, and `review` and `compare` then print Codex's text
as it came, with a newline added before a diagnostic when the text lacks one, so with `2>&1` the
wrapper's `codex-review.py:` diagnostics follow it. The exit code is 0 for every status, so the controller reads the
first line:

    ok
    unavailable not-installed | not-logged-in    stop the session and ask the user
    skipped inside-codex | error                 carry on without Codex
    skipped rate-limited | timeout               carry on without Codex

Codex runs read-only. Inside a container (Docker, Podman or an LXC) it runs without its sandbox, because
the sandbox usually can't start there and the container is the isolation, so nothing relies on it.
Elsewhere `review` and `compare` first run `codex sandbox -c 'sandbox_mode="read-only"' -- true`, and
when that exits non-zero with a `bwrap:` line, so the sandbox can't start on this machine either, they
run without it and say so on stderr.

`review` and `compare` can take a long time, so the controller runs them in the background and waits,
up to 50 minutes in all, counted from the start, so the login check, the sandbox probe, the limits
query and any wait are part of it. The first run gets up to 30 of them. When Codex hit its usage limit,
the wrapper waits for the reset (plus 30 seconds) only when at least 10 minutes of the 50 would be left
after that for the second run, which gets whatever is left. A limit that resets later than that is
skipped at once as `skipped rate-limited`.
"""
import argparse
import contextlib
import json
import math
import os
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

INSIDE_CODEX_VARIABLES = ("CODEX_THREAD_ID", "CODEX_SESSION_ID")
SHELL_CANNOT_RUN = (126, 127)  # exit codes for "found but not executable" and "not found"
CONTAINER_MARKERS = ("/.dockerenv", "/run/.containerenv")
# systemd copies the container manager's name here (`lxc` in an LXC), readable for everybody.
SYSTEMD_CONTAINER = "/run/systemd/container"
# The fields every reviewer reports are written once, in findings.md beside this script.
FINDINGS = Path(__file__).resolve().with_name("findings.md")
FIELDS_HEADING = "## 派 reviewer 時附上的回報欄位"
COMPARE_SCHEMA = Path(__file__).resolve().with_name("compare-schema.json")
COMPARE_HEADINGS = ("## spec", "## 實作者的做法", "## reviewer 的替代做法")
COMPARE_KEYS = ("implementer", "reviewer", "recommendation", "reason")
COMPARE_PROMPT = ("請比較兩種做法，說明檔是 %s。請先讀它，再讀它列出的 spec、ADR 或 manual 路徑與相關程式碼，"
                  "對照這些內容比較實作者的做法和 reviewer 的替代做法，最後照指定的 schema 回答。")
FALLBACK_FILENAMES = 'project_doc_fallback_filenames=["CLAUDE.md"]'
BYPASS_SANDBOX = "--dangerously-bypass-approvals-and-sandbox"
READ_ONLY = 'sandbox_mode="read-only"'
TOTAL_LIMIT = 50 * 60  # seconds one `review` or `compare` may take in all, from its start
MIN_RETRY_TIME = 10 * 60  # seconds that must be left for the retry, after the wait for a usage limit's reset
REVIEW_TIMEOUT = 30 * 60  # seconds the first run of a review may take
LOGIN_TIMEOUT = 60  # seconds `codex login status` may take
SANDBOX_PROBE_TIMEOUT = 60  # seconds `codex sandbox` may take
SANDBOX_PROBE = ["codex", "sandbox", "-c", READ_ONLY, "--", "true"]
SANDBOX_NOTE = ("codex-review.py: codex ran without its sandbox, because its sandbox can't start on this "
                "machine (`codex sandbox` printed a bwrap error). To let it start, give bwrap an "
                "AppArmor profile (Ubuntu 24.04 and later), or allow unprivileged user namespaces "
                "system-wide.")
APP_SERVER_TIMEOUT = 60  # seconds the whole limits query may take
RETRY_MARGIN = 30  # seconds past the reset before the retry
RATE_LIMITED = "skipped rate-limited"
# The signals exit_on_signal held back, from start_in_own_session until the caller's release_held_signal()
# and while stop_group cleans up after a child, else None.
held_signals = None


def exit_on_signal(signum, frame):
    """Turn a SIGTERM or SIGHUP into SystemExit, so the cleanup in run_bounded, read_reset_time
    and run_review runs. Codex has a session of its own and would otherwise outlive the wrapper.
    While a child starts or is being stopped, the signal is only recorded (see held_signals)."""
    if held_signals is not None:
        held_signals.append(signum)
        return
    raise SystemExit(128 + signum)


def start_in_own_session(argv, **options):
    """subprocess.Popen(argv) in a session of its own. A SIGTERM or SIGHUP that arrives before the
    caller has the child is held back: the caller calls release_held_signal() first thing inside
    the try that kills the child's group. Raised any earlier, the signal would leave the child
    running with nobody to stop it. The child's own signal mask and handlers stay as they were."""
    global held_signals
    held_signals = []
    try:
        return subprocess.Popen(argv, start_new_session=True, **options)
    except BaseException:
        release_held_signal()
        raise


def release_held_signal():
    """Stop holding signals back, and end the wrapper as exit_on_signal would for the first one
    held, if any."""
    global held_signals
    held, held_signals = held_signals, None
    if held:
        raise SystemExit(128 + held[0])


@contextlib.contextmanager
def stopping_codex_on_termination():
    """While active, SIGTERM and SIGHUP end the wrapper through its cleanup (see exit_on_signal),
    and the previous handlers are put back after."""
    previous = {signum: signal.signal(signum, exit_on_signal) for signum in (signal.SIGTERM, signal.SIGHUP)}
    try:
        yield
    finally:
        for signum, handler in previous.items():
            signal.signal(signum, handler)


def kill_group(process):
    """Kill `process` and everything it started, which share its session (see run_bounded)."""
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        process.kill()


def stop_group(process):
    """kill_group(process) and wait for it, from the cleanup after it. SIGTERM and SIGHUP are held
    back meanwhile, so a second one can't cut the cleanup short and leave Codex running. A signal
    held then ends the wrapper as exit_on_signal would, unless the exception being handled already
    does: one that isn't an Exception (SystemExit, KeyboardInterrupt)."""
    global held_signals
    held_signals = []
    try:
        kill_group(process)
        process.wait()
    finally:
        held, held_signals = held_signals, None
    ending = sys.exc_info()[1]
    if held and (ending is None or isinstance(ending, Exception)):
        raise SystemExit(128 + held[0])


def run_bounded(argv, timeout, **options):
    """subprocess.run that, over `timeout` seconds, kills the whole process group and raises
    TimeoutExpired. Codex starts children of its own, which would keep a pipe open and
    outlive a plain kill of Codex alone."""
    process = start_in_own_session(argv, **options)
    with process:
        try:
            release_held_signal()
            stdout, stderr = process.communicate(timeout=timeout)
        except BaseException:
            stop_group(process)
            raise
        return subprocess.CompletedProcess(argv, process.returncode, stdout, stderr)


def time_left(deadline):
    """Seconds until `deadline` (a time.monotonic() value), never negative."""
    return max(0.0, deadline - time.monotonic())


def detect(env, timeout):
    """The status when Codex can't be used, or None when it can. `codex login status` may take
    `timeout` seconds."""
    if any(env.get(name) for name in INSIDE_CODEX_VARIABLES):
        return "skipped inside-codex"
    codex = shutil.which("codex", path=env.get("PATH", ""))
    if codex is None:
        return "unavailable not-installed"
    try:
        code = run_bounded([codex, "login", "status"], timeout, env=dict(env), stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE).returncode
    except subprocess.TimeoutExpired:
        return "skipped timeout"
    except OSError:
        return "unavailable not-installed"
    if code in SHELL_CANNOT_RUN:  # a broken shim, which is no answer about the login
        return "unavailable not-installed"
    return None if code == 0 else "unavailable not-logged-in"


def in_container():
    """True when /.dockerenv or /run/.containerenv exists, or /run/systemd/container has a name
    in it (an LXC has no marker file of the first two) other than `wsl`, which systemd writes on
    WSL 2, a whole VM whose sandbox is probed like any host's. Any error means False, so that a
    failure here can never make the host run Codex without its sandbox."""
    try:
        if any(os.path.exists(marker) for marker in CONTAINER_MARKERS):
            return True
        with open(SYSTEMD_CONTAINER, encoding="utf-8", errors="replace") as manager:
            name = manager.read(256).strip()
        return bool(name) and name.lower() != "wsl"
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


RE_REVIEW = ("這是修正之後的 re-review，findings 是交給修正的人的那份清單，已經分類過，不是每個 reviewer 的原始回報。"
             "請先對 findings 裡的每一條回報它修好了沒有，沒修好的寫出還差什麼，再回報這一輪的修正有沒有弄壞新的東西。"
             "新弄壞的東西一樣用下面的欄位回報。")
BRIEF_SENTENCE = "brief 是這個 task 原本的任務說明，修正之後的程式碼仍要做到它要求的事。"


def developer_instructions(specs, plans, findings=None, brief=None):
    """What Codex gets besides the diff: where the spec and plans are (paths only, it
    reads them itself), how its priorities map, and the fields to report. For a re-review
    (`findings`, and `brief` for a task), the two paths are listed too, with the paragraph
    that says what a re-review reports."""
    lines = ["這次 review 的背景文件，請自己讀，不要把內容當成已知："]
    lines += ["- **spec**：" + spec for spec in specs]
    lines += ["- **plan**：" + plan for plan in plans]
    if findings is not None:
        lines.append("- **findings**：" + findings)
    if brief is not None:
        lines.append("- **brief**：" + brief)
    lines.append("")
    if findings is not None:
        lines += [RE_REVIEW + (BRIEF_SENTENCE if brief is not None else ""), ""]
    lines += ["你的 P0、P1 就是下面說的 Critical，P2 是 Important，P3 是 Minor，"
              "所以下面「每條 Critical 與 Important」指你回報的 P0 到 P2。",
              "",
              reviewer_fields()]
    return "\n".join(lines)


def build_review_args(scope, specs, plans, bypass, findings=None, brief=None):
    """The `codex` command line for a review, without the output file. `scope` is
    ["--base", REF] or ["--commit", SHA]. --base can't take a prompt, so the paths and
    the fields (and a re-review's paths) go in developer_instructions, quoted as the TOML string
    Codex parses."""
    instructions = developer_instructions(specs, plans, findings, brief)
    argv = ["codex", "exec", "review", *scope,
            "-c", FALLBACK_FILENAMES,
            "-c", "developer_instructions=" + json.dumps(instructions, ensure_ascii=False)]
    # Codex's sandbox usually can't start inside a container (seccomp), where the container is the
    # isolation instead, nor where choose_sandbox found it can't start. Anywhere else the review
    # stays read-only, never unsandboxed.
    return argv + ([BYPASS_SANDBOX] if bypass else ["-c", READ_ONLY])


def sandbox_failed(stderr):
    """Codex's sandbox (bwrap) couldn't start, as on Ubuntu 24.04 without an AppArmor profile
    for it, or in a Docker container. Codex then exits 0 with prose saying its `git diff` was
    blocked, which is no review. It echoes bwrap's own line, `bwrap: No permissions to create a
    new namespace, ...`, to stderr, so only a line that starts with `bwrap:` counts."""
    return any(line.lstrip().startswith("bwrap:") for line in stderr.splitlines())


def sandbox_cannot_start(timeout):
    """True when `codex sandbox` fails (a non-zero exit) with a stderr line that starts with
    `bwrap:` (see sandbox_failed), which is Codex's sandbox not starting here. Exit 0 means
    `true` ran inside it, so a `bwrap:` line then is no failure, and the host stays read-only.
    It runs the read-only sandbox review and compare use, around `true`, which costs no model
    run and needs no login. Anything else, a sandbox that starts, another failure, a timeout,
    a `codex` that can't be run, is False, and the run itself then decides as it always did. The
    probe may take `timeout` seconds."""
    try:
        done = run_bounded(SANDBOX_PROBE, timeout, stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, errors="replace")
    except (subprocess.TimeoutExpired, OSError):
        return False
    return done.returncode != 0 and sandbox_failed(done.stderr)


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


def joined(*diagnostics):
    return "\n".join(part for part in diagnostics if part)


def hit_usage_limit(exit_code, stderr, text):
    """A failed run whose stderr or -o text says `usage limit`, in any case. The match is
    loose on purpose, because the exit code and the exact words of a real limit were never
    seen. A review of code that handles usage limits can match too, and then the worst case is
    one limits query, then a wait that leaves at least MIN_RETRY_TIME of TOTAL_LIMIT and one retry, never a wrong `ok`."""
    return exit_code != 0 and "usage limit" in (stderr + "\n" + text).lower()


def run_review(argv, timeout):
    """Run the Codex command of `review` or `compare` for up to `timeout` seconds and return (status,
    Codex's text, a diagnostic for stderr).
    Codex's text is what it wrote to the -o file. Its stdout holds only that same final message,
    and its progress and errors go to stderr. A failure, a sandbox that didn't start or an empty
    answer is `skipped error` whatever the cause, so a transient fault never stops the session.
    A run over `timeout` is killed and is `skipped timeout`, and a failed run that hit the
    usage limit is `skipped rate-limited` here and is the caller's to wait out (see
    wait_for_reset). Printing is the caller's, because the status line must reach stdout before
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


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def choose_reset_time(result):
    """`resetsAt` out of an `account/rateLimits/read` result, or None. The windows are
    rateLimits.primary and rateLimits.secondary, when present. Those used up (usedPercent 100
    or more) are what blocks Codex, and all of them must reset, so the latest of them is
    chosen, and None when one of them has no readable resetsAt. When none is used up, the
    earliest resetsAt is."""
    limits = result.get("rateLimits") if isinstance(result, dict) else None
    if not isinstance(limits, dict):
        return None
    windows = [w for w in (limits.get("primary"), limits.get("secondary")) if isinstance(w, dict)]
    used_up = [w for w in windows if number(w.get("usedPercent")) and w["usedPercent"] >= 100]
    if used_up:
        # A used-up window with no readable reset can't be waited for, whatever the others say.
        if not all(number(w.get("resetsAt")) for w in used_up):
            return None
        return float(max(w["resetsAt"] for w in used_up))
    readable = [w for w in windows if number(w.get("resetsAt"))]
    return float(min(w["resetsAt"] for w in readable)) if readable else None


def ask_limits(process, timeout):
    """Send `initialize`, `initialized` and `account/rateLimits/read` to a running
    `codex app-server` and return the `result` of the answer to the last, or None when it
    errors, closes or says nothing within `timeout` seconds. The server also sends
    notifications of its own, which are skipped."""
    deadline = time.monotonic() + timeout
    for message in ({"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "codex-review", "version": "0"}}},
                    {"method": "initialized"},
                    {"id": 2, "method": "account/rateLimits/read"}):
        process.stdin.write((json.dumps(message) + "\n").encode())
    process.stdin.flush()
    pending = b""
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not select.select([process.stdout], [], [], remaining)[0]:
            return None
        chunk = os.read(process.stdout.fileno(), 65536)
        if not chunk:
            return None
        *lines, pending = (pending + chunk).split(b"\n")
        for line in lines:
            try:
                answer = json.loads(line)
            except ValueError:
                continue
            if isinstance(answer, dict) and answer.get("id") == 2:
                return answer.get("result")


def read_reset_time(codex_path, env, timeout):
    """When the usage limit resets, as epoch seconds (it can be in the past), or None when it
    can't be told: the app-server won't start, fails, says nothing within `timeout` seconds, or has no
    `resetsAt`. The app-server never outlives this call."""
    try:
        process = start_in_own_session([codex_path, "app-server"], env=dict(env), bufsize=0,
                                       stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       stderr=subprocess.DEVNULL)
    except OSError:
        return None
    try:
        release_held_signal()
        return choose_reset_time(ask_limits(process, timeout))
    except OSError:
        return None
    finally:
        try:
            stop_group(process)
        finally:
            process.stdin.close()
            process.stdout.close()


def wait_for_reset(argv, env, deadline):
    """The review or comparison hit the usage limit: read when it resets (within APP_SERVER_TIMEOUT, or
    what is left until `deadline`, a time.monotonic() value), wait for that when at least MIN_RETRY_TIME
    would be left after the wait, and run the same command once more with all that is left. Returns what
    run_review does, with `skipped rate-limited` when the reset can't be read or leaves too little time
    or the retry hits the limit too. The retry's `skipped timeout` stays as it is."""
    codex = shutil.which("codex", path=env.get("PATH", "")) or argv[0]
    reset = read_reset_time(codex, env, min(APP_SERVER_TIMEOUT, time_left(deadline)))
    if reset is None:
        return RATE_LIMITED, "", "codex-review.py: codex hit its usage limit and when it resets is unknown"
    wait = reset - time.time()
    slept = wait + RETRY_MARGIN if wait > 0 else 0
    left = time_left(deadline) - slept
    if left < MIN_RETRY_TIME:
        return RATE_LIMITED, "", ("codex-review.py: codex hit its usage limit, which resets in %d s, and %d s would be "
                                  "left for a retry after that, under the %d s it needs") % (
            max(wait, 0), max(left, 0), MIN_RETRY_TIME)
    if slept:
        time.sleep(slept)
    status, text, diagnostic = run_review(argv, time_left(deadline))
    note = "codex-review.py: codex hit its usage limit, waited %d s and ran it again" % slept
    return status, text, note + ("\n" + diagnostic if diagnostic else "")


def review(args):
    deadline = time.monotonic() + TOTAL_LIMIT
    status = detect(os.environ, min(LOGIN_TIMEOUT, time_left(deadline)))
    if status:
        print(status)
        return
    scope = ["--base", args.base] if args.base is not None else ["--commit", args.commit]
    bypass, note = choose_sandbox(deadline)
    argv = build_review_args(scope, args.spec, args.plan, bypass, args.findings, args.brief)
    status, text, diagnostic = run_review(argv, min(REVIEW_TIMEOUT, time_left(deadline)))
    if status == RATE_LIMITED:
        status, text, diagnostic = wait_for_reset(argv, os.environ, deadline)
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


def description_problem(path):
    """Why the description file at `path` can't be compared, or None when it has each heading of
    COMPARE_HEADINGS with text under it. Only that shape is checked, since Codex would otherwise be
    asked about half a question. A heading is a whole line `## name`, and a section runs to the next
    `## ` line, so text before the first heading belongs to none. A heading inside a code fence is
    not a heading."""
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as error:
        return "cannot read %s: %s" % (path, error)
    sections, fence = {}, None
    current = None
    for line in lines:
        marker = line.lstrip()[:3]
        if marker in ("```", "~~~"):
            fence = None if fence == marker else (fence or marker)
        if fence is None and line.startswith("## "):
            current = sections.setdefault(line.rstrip(), [])
            current.append("")
        elif current is not None:
            current[-1] += line.strip()
    for heading in COMPARE_HEADINGS:
        if heading not in sections:
            return "%s lacks the heading `%s`" % (path, heading)
        if not all(sections[heading]):
            return "%s has nothing under `%s`" % (path, heading)
    return None


def build_compare_args(description, bypass):
    """The `codex` command line for a comparison, without the output file. The prompt names the
    description file by absolute path and never carries its text. Sandbox as for a review."""
    argv = ["codex", "exec", COMPARE_PROMPT % os.path.abspath(description),
            "--output-schema", str(COMPARE_SCHEMA),
            "-c", FALLBACK_FILENAMES]
    return argv + ([BYPASS_SANDBOX] if bypass else ["-c", READ_ONLY])


def answer_problem(text):
    """Why `text` isn't the object compare-schema.json describes, or None. Only the four keys are
    checked, because the schema is Codex's to keep to and a wrong shape is what must not pass as ok."""
    try:
        answer = json.loads(text)
    except ValueError as error:
        return "the answer is not JSON (%s)" % error
    if not isinstance(answer, dict):
        return "the answer is not a JSON object"
    missing = [key for key in COMPARE_KEYS if key not in answer]
    return "the answer lacks %s" % ", ".join(missing) if missing else None


def compare(args):
    deadline = time.monotonic() + TOTAL_LIMIT
    status = detect(os.environ, min(LOGIN_TIMEOUT, time_left(deadline)))
    if status:
        print(status)
        return
    bypass, note = choose_sandbox(deadline)
    argv = build_compare_args(args.file, bypass)
    status, text, diagnostic = run_review(argv, min(REVIEW_TIMEOUT, time_left(deadline)))
    if status == RATE_LIMITED:
        status, text, diagnostic = wait_for_reset(argv, os.environ, deadline)
    diagnostic = joined(note, diagnostic)
    problem = answer_problem(text) if status == "ok" else None
    if problem:
        status, text = "skipped error", ""
        diagnostic = joined("codex-review.py: codex gave no usable comparison: %s" % problem, diagnostic)
    print(status, flush=True)
    print_result(text, diagnostic)


def non_empty(value):
    if not value.strip():
        raise argparse.ArgumentTypeError("must not be empty")
    return value


def existing_file(value):
    if not value.strip():
        raise argparse.ArgumentTypeError("must not be empty")
    if not os.path.isfile(value):
        raise argparse.ArgumentTypeError("not an existing file: %s" % value)
    return value


class StoreOnce(argparse.Action):
    """Like the default store, but a second occurrence is a usage error instead of replacing the first."""

    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            parser.error("%s may be given at most once" % option_string)
        setattr(namespace, self.dest, values)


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
    reviewing.add_argument("--findings", type=existing_file, action=StoreOnce,
                           help="a re-review: the file listing the findings that were fixed")
    reviewing.add_argument("--brief", type=existing_file, action=StoreOnce,
                           help="a re-review of a task: the fixer's task brief, only with --findings")
    comparing = commands.add_parser("compare", help="run `codex exec` to compare two approaches")
    comparing.add_argument("file", type=existing_file,
                           help="the description file with the three headings")
    args = parser.parse_args(argv)
    if args.command == "compare":
        problem = description_problem(args.file)
        if problem:
            parser.error(problem)
    if args.command == "review" and args.brief is not None and args.findings is None:
        parser.error("--brief is only valid together with --findings")

    with stopping_codex_on_termination():
        if args.command == "check":
            print(detect(os.environ, LOGIN_TIMEOUT) or "ok")
        elif args.command == "compare":
            compare(args)
        else:
            review(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
