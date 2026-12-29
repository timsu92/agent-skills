"""What codex-review.py and external-model.py, both beside this file, share.

A diagnostic written here starts with the name of the script that runs, which its caller gives as `program`.
"""
import argparse
import contextlib
import ctypes
import json
import math
import os
import select
import shutil
import signal
import subprocess
import sys
import time

INSIDE_CODEX_VARIABLES = ("CODEX_THREAD_ID", "CODEX_SESSION_ID")
SHELL_CANNOT_RUN = (126, 127)  # exit codes for "found but not executable" and "not found"
CONTAINER_MARKERS = ("/.dockerenv", "/run/.containerenv")
# systemd copies the container manager's name here (`lxc` in an LXC), readable for everybody.
SYSTEMD_CONTAINER = "/run/systemd/container"
FALLBACK_FILENAMES = 'project_doc_fallback_filenames=["CLAUDE.md"]'
READ_ONLY = 'sandbox_mode="read-only"'
TOTAL_LIMIT = 50 * 60  # seconds one call of a script may take in all, from its start
MIN_RETRY_TIME = 10 * 60  # seconds that must be left for the retry, after the wait for a usage limit's reset
LOGIN_TIMEOUT = 60  # seconds the login check may take
SANDBOX_PROBE_TIMEOUT = 60  # seconds the sandbox check may take
SANDBOX_PROBE = ["codex", "sandbox", "-c", READ_ONLY, "--", "true"]
SANDBOX_FIX = ("To let it start on Ubuntu 24.04 and later, install the packages bubblewrap and apparmor-profiles and "
               "load the AppArmor profile bwrap-userns-restrict. problem-router's manual has the commands: "
               "docs/manual/problem-router/problem-router.md in github.com/timsu92/agent-skills. Elsewhere, allow "
               "unprivileged user namespaces.")
CHECK_INTERVAL = 1  # seconds between two calls of run_bounded's `check`
APP_SERVER_TIMEOUT = 60  # seconds the whole limits query may take
ORPHAN_GRACE = 1  # seconds that nothing_left_running gives what still runs before it kills it
ORPHAN_LIMIT = 10  # seconds after which it gives up on what it can't kill, a program of another user
PRCTL = getattr(ctypes.CDLL(None), "prctl", None)  # only Linux has it
PR_SET_PDEATHSIG, PR_SET_CHILD_SUBREAPER = 1, 36
RETRY_MARGIN = 30  # seconds past the reset before the retry
RATE_LIMITED = "skipped rate-limited"
# The signals exit_on_signal held back, from start_in_own_session until the caller's release_held_signal()
# and while stop_group cleans up after a child, else None.
held_signals = None


def exit_on_signal(signum, frame):
    """Turn a SIGTERM or SIGHUP into SystemExit, so the cleanup in run_bounded, read_reset_time
    and the scripts runs. What they start has a session of its own and would otherwise outlive the wrapper.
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
def cleaning_up_on_termination():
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


def end_with_parent():
    """For Popen's `preexec_fn`: the program is killed when this process ends, however that happens. Without it, a
    program that this process can't stop any more, because it was killed itself, goes on for a while."""
    if PRCTL:
        PRCTL(PR_SET_PDEATHSIG, signal.SIGKILL, 0, 0, 0)


def children():
    """The pids of this process's children, from Linux's /proc."""
    found = set()
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            with open("/proc/%s/stat" % pid, "rb") as file:
                parent = file.read().rpartition(b")")[2].split()[1]  # the name before it may hold anything
        except OSError:
            continue
        if int(parent) == os.getpid():
            found.add(int(pid))
    return found


@contextlib.contextmanager
def nothing_left_running():
    """All that the `with` block started has ended after it, also a program in a session of its own whose parent has
    ended. What still runs gets ORPHAN_GRACE seconds, in which Codex's sandbox takes its mount points out of the
    worktree. Works only on Linux."""
    if not PRCTL:
        yield
        return
    PRCTL(PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0)  # an orphan becomes a child of this process
    before = children()
    try:
        yield
    finally:
        mask = signal.pthread_sigmask(signal.SIG_BLOCK, (signal.SIGTERM, signal.SIGHUP))
        try:
            started = time.monotonic()
            while (left := children() - before) and time.monotonic() - started < ORPHAN_LIMIT:
                for pid in left:
                    with contextlib.suppress(ProcessLookupError, PermissionError, ChildProcessError):
                        if time.monotonic() - started > ORPHAN_GRACE:
                            os.kill(pid, signal.SIGKILL)
                        os.waitpid(pid, os.WNOHANG)
                time.sleep(0.02)
        finally:
            PRCTL(PR_SET_CHILD_SUBREAPER, 0, 0, 0, 0)
            signal.pthread_sigmask(signal.SIG_SETMASK, mask)


def run_bounded(argv, timeout, input=None, check=None, **options):
    """subprocess.run that, over `timeout` seconds, kills the whole process group and raises
    TimeoutExpired. Codex starts children of its own, which would keep a pipe open and
    outlive a plain kill of Codex alone. `check` gets all of stdout so far every CHECK_INTERVAL
    seconds, and an exception from it ends the run in the same way."""
    if input is not None:
        options["stdin"] = subprocess.PIPE
    deadline = time.monotonic() + timeout
    process = start_in_own_session(argv, **options)
    with process:
        try:
            release_held_signal()
            while True:
                try:
                    stdout, stderr = process.communicate(
                        input, timeout=min(CHECK_INTERVAL, time_left(deadline)) if check else timeout)
                    break
                except subprocess.TimeoutExpired as expired:
                    if not check or not time_left(deadline):
                        raise
                    check(expired.output or b"")
                    input = None  # communicate goes on with the first call's, and refuses to get it again
        except BaseException:
            stop_group(process)
            raise
        return subprocess.CompletedProcess(argv, process.returncode, stdout, stderr)


def time_left(deadline):
    """Seconds until `deadline` (a time.monotonic() value), never negative."""
    return max(0.0, deadline - time.monotonic())


def codex_unavailable_reason(env, timeout):
    """Why Codex can't be used, or None when it can. Both scripts print the reason as it is in their
    status line, after `skipped`."""
    if any(env.get(name) for name in INSIDE_CODEX_VARIABLES):
        return "inside-codex"
    codex = shutil.which("codex", path=env.get("PATH", ""))
    if codex is None:
        return "not-installed"
    try:
        code = run_bounded([codex, "login", "status"], timeout, env=dict(env), stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE).returncode
    except subprocess.TimeoutExpired:
        return "timeout"
    except OSError:
        return "not-installed"
    if code in SHELL_CANNOT_RUN:  # a broken shim, which is no answer about the login
        return "not-installed"
    return None if code == 0 else "not-logged-in"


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


def sandbox_failed(stderr):
    """Codex's sandbox (bwrap) couldn't start, as on Ubuntu 24.04 without an AppArmor profile
    for it, or in a Docker container. Codex then exits 0 with prose saying its commands were
    blocked, which is no review and no answer. bwrap's own line is `bwrap: No permissions to
    create a new namespace, ...`, so only a line that starts with `bwrap:` counts."""
    return any(line.lstrip().startswith("bwrap:") for line in stderr.splitlines())


def probe_sandbox(timeout):
    """Run `true` in Codex's read-only sandbox, which costs no model run. Raises TimeoutExpired or OSError."""
    return run_bounded(SANDBOX_PROBE, timeout, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.PIPE, text=True, errors="replace")


def sandbox_cannot_start(timeout):
    """True only when probe_sandbox exits non-zero with a `bwrap:` line (see sandbox_failed), because
    codex-review.py then runs Codex without its sandbox. After exit 0 `true` ran inside it, so a
    `bwrap:` line is no failure. Any other failure is False, and the run itself then decides."""
    try:
        done = probe_sandbox(timeout)
    except (subprocess.TimeoutExpired, OSError):
        return False
    return done.returncode != 0 and sandbox_failed(done.stderr)


def joined(*diagnostics):
    return "\n".join(part for part in diagnostics if part)


def hit_usage_limit(exit_code, stderr, text):
    """A failed run whose stderr or text says `usage limit`, in any case. The match is loose on
    purpose, because Codex words the limit in several ways. The worst a false match costs is one
    limits query, a wait that leaves at least MIN_RETRY_TIME of TOTAL_LIMIT and one retry, never a
    wrong `ok`."""
    return exit_code != 0 and "usage limit" in (stderr + "\n" + text).lower()


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def choose_reset_time(result):
    """`resetsAt` out of an `account/rateLimits/read` result, or None. The windows are
    rateLimits.primary and rateLimits.secondary, when present. Those used up (usedPercent 100
    or more) are what blocks Codex, and all of them must reset, so the latest of them is
    chosen, and None when one of them has no readable resetsAt. When none is used up, the
    earliest resetsAt is, rather than nothing: nothing has shown that usedPercent reaches 100 when Codex refuses a run
    for its limit."""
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


def ask_limits(process, timeout, client):
    """Send `initialize`, `initialized` and `account/rateLimits/read` to a running
    `codex app-server` and return the `result` of the answer to the last, or None when it
    errors, closes or says nothing within `timeout` seconds. The server also sends
    notifications of its own, which are skipped."""
    deadline = time.monotonic() + timeout
    for message in ({"id": 1, "method": "initialize", "params": {"clientInfo": {"name": client, "version": "0"}}},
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


def read_reset_time(codex_path, env, timeout, client):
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
        return choose_reset_time(ask_limits(process, timeout, client))
    except OSError:
        return None
    finally:
        try:
            stop_group(process)
        finally:
            process.stdin.close()
            process.stdout.close()


def codex_reset_time(env, timeout, client):
    codex = shutil.which("codex", path=env.get("PATH", "")) or "codex"
    return read_reset_time(codex, env, timeout, client)


def run_within_limits(run, env, first_limit, deadline, program, reset_time=codex_reset_time):
    """Call `run(timeout)`, which returns (status, text, a diagnostic for stderr), with up to `first_limit`
    seconds. After a usage limit, wait for the reset and call it once more with all that is left until
    `deadline` (a time.monotonic() value), but only when that is at least MIN_RETRY_TIME. The retry's
    `skipped timeout` stays as it is. `reset_time(env, timeout, client)` returns when the limit resets as epoch
    seconds, or None when it can't tell."""
    status, text, diagnostic = run(min(first_limit, time_left(deadline)))
    if status != RATE_LIMITED:
        return status, text, diagnostic
    limited = diagnostic
    reset = reset_time(env, min(APP_SERVER_TIMEOUT, time_left(deadline)), os.path.splitext(program)[0])
    if reset is None:
        return RATE_LIMITED, "", limited + " and when it resets is unknown"
    wait = reset - time.time()
    slept = wait + RETRY_MARGIN if wait > 0 else 0
    left = time_left(deadline) - slept
    if left < MIN_RETRY_TIME:
        return RATE_LIMITED, "", limited + (", which resets in %d s, and %d s would be left for a retry after "
                                            "that, under the %d s it needs") % (max(wait, 0), max(left, 0), MIN_RETRY_TIME)
    if slept:
        time.sleep(slept)
    status, text, diagnostic = run(time_left(deadline))
    return status, text, joined(limited + ", waited %d s and ran it again" % slept, diagnostic)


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
