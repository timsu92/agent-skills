#!/usr/bin/env python3
"""Checks that the Codex CLI on this machine still behaves the way codex-review.py and external-model.py rely on.

    python3 real_codex.py            every check, the last two of which use up some of your Codex usage
    python3 real_codex.py --free     only the checks that use up none
    python3 real_codex.py NAME...    only the checks with these names
    python3 real_codex.py --list     what each check covers, and what is left out and why

The tests beside this file run a fake `codex`, and this file runs the real one. Its name has to keep it out of
`unittest discover`, because CI has no Codex and must not use up anybody's usage.

In the free checks FakeModel, a server on this machine, answers Codex in place of OpenAI. Those checks need no
login and work in a config folder of their own, except for the two that ask about the real login.

The exit code is 1 when a check failed. A check that can't run here (no login, no sandbox) is skipped, says what
to do about it, and is no failure.
"""
import argparse
import contextlib
import ctypes
import errno
import importlib.util
import json
import os
import platform
import re
import shlex
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SKILL = Path(__file__).resolve().parents[3] / "plugins/problem-router/skills/problem-router"
CODEX_REVIEW, EXTERNAL_MODEL = SKILL / "codex-review.py", SKILL / "external-model.py"
sys.dont_write_bytecode = True  # the plugin folder must not get a __pycache__
sys.path.insert(0, str(SKILL))
import external_cli


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem.replace("-", "_"), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


codex_review, external_model = load(CODEX_REVIEW), load(EXTERNAL_MODEL)

REAL_CODEX = shutil.which("codex")
# Seconds one run of a script may take. A script ends by itself within TOTAL_LIMIT.
FREE_TIMEOUT, PAID_TIMEOUT = 120, external_cli.TOTAL_LIMIT + 60
STOP_TIMEOUT = 10  # seconds that what was told to stop, or still writes to the work folder, gets
DENY_NAMESPACES = "--deny-user-namespaces"
# Reports in docs/spikes/, by file name without `.md`.
REVIEW, INSIDE, COMPARE, PROBE = ("2026-11-18-codex-review-cli", "2026-11-18-inside-codex-env",
                                  "2026-11-18-codex-compare-cli", "2026-11-19-codex-sandbox-probe")
NO_REPORT = "none, it came with external-model.py"

CHECKS = []
NOT_CHECKED = [
    (REVIEW, "The Codex plugin's /codex:review and /codex:adversarial-review can't be started by an agent",
     "it is about the Claude Code plugin, and the scripts call the CLI"),
    (REVIEW, "`codex exec review --uncommitted`", "no script passes it"),
    (REVIEW, "`--base` can't be combined with a prompt",
     "the scripts never pass both, so nothing breaks when Codex starts to allow it"),
    (REVIEW, "The rest of what the built-in review tells the model, such as to read the diff and run no tests",
     "nothing relies on it: the sandbox is what keeps a review from writing, see review-read-only"),
    (REVIEW, "Codex doesn't read CLAUDE.md by default",
     "the scripts ask for it every time, so nothing breaks when it becomes the default"),
    (REVIEW, "The other fields of `account/rateLimits/read`", "the scripts read only resetsAt and usedPercent"),
    (INSIDE, "The other CODEX_ variables, and that a shell outside Codex has none",
     "the scripts read two of them, and Codex can't set variables in a shell it didn't start"),
    (INSIDE, "`codex exec` gives up with exit code 1 when it can't reach the service",
     "it no longer does: 0.179.0 waits for the network, for 15 minutes at least. Either way both scripts end with a "
     "`skipped` status, now with `skipped timeout` from their own time limit"),
    (PROBE, "stdout of `codex exec` without --json is the last message, and how long the probe takes",
     "the scripts read the -o file and never that stdout"),
    (None, "Codex refuses a prompt that is empty or not UTF-8", "external-model.py refuses it before Codex runs"),
    (None, "Without the feature image_generation the model has no tool that makes images",
     "Codex gives that tool only to OpenAI's own service, so FakeModel never gets it. machine-features checks that the "
     "feature goes off"),
    (None, "/etc/codex/managed_config.toml, requirements.toml and rules/ win over the command line",
     "external-model.py runs only when they hold nothing but what machine-harmless tries, which stays safe if Codex "
     "changes this"),
]


class Changed(Exception):
    """Codex didn't do what the check expects. The message says what it did."""


class CannotCheck(Exception):
    """This machine lacks something the check needs. The message says what to do about it."""


def check(name, behaviour, used_by, report=None, paid=False):
    def add(function):
        CHECKS.append({"name": name, "behaviour": behaviour, "used_by": used_by, "report": report, "paid": paid,
                       "run": function})
        return function
    return add


def expect(condition, seen):
    if not condition:
        raise Changed(seen)


def deny_user_namespaces():
    """Keep this process and all it starts from creating a user namespace, so that Codex's sandbox can't start."""
    unshare, clone = {"x86_64": (272, 56), "aarch64": (97, 220)}[platform.machine()]
    clone3, new_user = 435, 0x10000000  # the same on both
    load_word, if_equal, if_any_bit, end = 0x20, 0x15, 0x45, 0x06
    allow, fail = 0x7FFF0000, 0x00050000
    program = [(load_word, 0, 0, 0),  # the system call's number
               (if_equal, 2, 0, unshare),
               (if_equal, 1, 0, clone),
               (if_equal, 3, 2, clone3),
               (load_word, 0, 0, 16),  # its first argument, the flags
               (if_any_bit, 2, 0, new_user),
               (end, 0, 0, allow),
               (end, 0, 0, fail | errno.ENOSYS),  # clone3's flags are out of reach here, and libc falls back to clone
               (end, 0, 0, fail | errno.EPERM)]
    code = ctypes.create_string_buffer(b"".join(struct.pack("HBBI", *step) for step in program))

    class Program(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ushort), ("steps", ctypes.c_void_p)]

    libc = ctypes.CDLL(None, use_errno=True)
    filter_program = Program(len(program), ctypes.addressof(code))
    no_new_privileges, seccomp, filter_mode = 38, 22, 2
    if (libc.prctl(no_new_privileges, 1, 0, 0, 0)
            or libc.prctl(seccomp, filter_mode, ctypes.byref(filter_program), 0, 0)):
        raise OSError(ctypes.get_errno(), "seccomp")


# --- the model's side ---

def say(text):
    return [{"type": "message", "role": "assistant", "id": "m", "content": [{"type": "output_text", "text": text}]}]


def script(code):
    """A step in which the model runs `code` with Codex's `exec` tool, which takes JavaScript."""
    return [{"type": "custom_tool_call", "call_id": "call", "name": "exec", "input": code}]


def shell(command, **options):
    return script("try { text(await tools.exec_command(%s)) } catch (error) { text('refused: ' + error) }"
                  % json.dumps({"cmd": command, **options}))


def fails(status, **error):
    return status, {"error": error}


class FakeModel:
    """Answers the Nth request of a conversation with the Nth of `steps`, which may be set later, and approves
    whatever Codex has a second model approve. `requests` keeps the body of every request but those approvals, and
    `logins` what each request logs in with."""

    def __init__(self, *steps):
        self.steps, self.requests, self.logins = steps, [], []
        model = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def reply(self, status, kind, content):
                self.send_response(status)
                self.send_header("content-type", kind)
                self.send_header("content-length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)

            def do_GET(self):
                self.reply(200, "application/json", b'{"models": [], "data": []}')

            def do_POST(self):
                model.logins.append(self.headers.get("authorization"))
                body = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))))
                step = model.next_step(body)
                if isinstance(step, tuple):
                    return self.reply(step[0], "application/json", json.dumps(step[1]).encode())
                usage = {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2}
                events = [{"type": "response.created", "response": {"id": "r"}},
                          *({"type": "response.output_item.done", "output_index": n, "item": item}
                            for n, item in enumerate(step)),
                          {"type": "response.completed", "response": {"id": "r", "usage": usage}}]
                self.reply(200, "text/event-stream", "".join(
                    "event: %s\ndata: %s\n\n" % (event["type"], json.dumps(event)) for event in events).encode())

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def next_step(self, body):
        answer_format = (body.get("text") or {}).get("format") or {}
        if "outcome" in answer_format.get("schema", {}).get("properties", {}):
            return say(json.dumps({"risk_level": "low", "user_authorization": "high", "outcome": "allow",
                                   "rationale": "a check"}))
        self.requests.append(body)
        return self.steps[min(len(self.outputs()), len(self.steps) - 1)]

    def last_input(self):
        expect(self.requests, "Codex never asked the model anything")
        return self.requests[-1].get("input", [])

    def outputs(self):
        """What each step that ran something gave back."""
        return [json.dumps(item.get("output"), ensure_ascii=False) for item in self.last_input()
                if str(item.get("type")).endswith("_output")]

    def ran(self, evidence):
        """Fails unless a command of the model printed `evidence`, because a command that never ran proves nothing."""
        expect(evidence in "".join(self.outputs()),
               "the model's command didn't run. If no check gets one to run, Codex changed the tool for it, so fix "
               "shell() in this file. It got back: %s" % (self.outputs() or "nothing"))

    def sent(self, role):
        return [part.get("text", "") for item in self.last_input() if item.get("role") == role
                for part in item.get("content") or []]

    def provider(self, real_login):
        login = 'env_key="FAKE_KEY"' if real_login else "requires_openai_auth=true"  # never sends the real one here
        settings = ('model_providers.fake={name="fake", base_url="http://127.0.0.1:%d/v1", wire_api="responses", %s, '
                    'request_max_retries=0, stream_max_retries=0}' % (self.server.server_port, login))
        return ["-c", 'model_provider="fake"', "-c", settings]


# --- the machine's side ---

MADE_UP_KEY = "sk-not-a-real-key"


class Place:
    """A throwaway folder with a git repo, and with a `codex` for PATH that adds `exec_args` to each `codex exec`.
    Codex's config folder is a throwaway one with a made-up API key, or with `real_login` the user's own.
    `probe_passes` makes `codex sandbox` always succeed, so that external-model.py runs where the sandbox can't
    start too. It is only for a model that runs no command, or for a check of what happens then."""

    def __init__(self, model=None, real_login=False, exec_args=(), probe_passes=False):
        self.model = model
        self.root = Path(tempfile.mkdtemp())
        self.repo, self.home = self.root / "repo", self.root / "home"
        for folder in (self.repo, self.home / ".codex", self.root / "bin", self.root / "tmp", self.root / "config"):
            folder.mkdir(parents=True)
        self.env = {key: value for key, value in os.environ.items() if key not in external_cli.INSIDE_CODEX_VARIABLES}
        if not real_login:
            (self.home / ".codex/auth.json").write_text(json.dumps({"OPENAI_API_KEY": MADE_UP_KEY}))
            self.env = {key: value for key, value in self.env.items() if not key.startswith(("CODEX_", "OPENAI_"))}
            # Codex leaves out its helper programs when its config folder is in the system's temporary folder.
            self.env.update(HOME=str(self.home), TMPDIR=str(self.root / "tmp"))
        self.env.update(PATH="%s:%s" % (self.root / "bin", os.environ["PATH"]), FAKE_KEY="none", NO_PROXY="127.0.0.1",
                        no_proxy="127.0.0.1", GIT_CONFIG_GLOBAL=os.devnull, GIT_AUTHOR_NAME="check",
                        GIT_AUTHOR_EMAIL="check@example.com", GIT_COMMITTER_NAME="check",
                        GIT_COMMITTER_EMAIL="check@example.com",
                        XDG_CONFIG_HOME=str(self.root / "config"))  # not the user's external-models.json
        added = ["--ephemeral", *(model.provider(real_login) if model else []), *exec_args]
        codex, log = shlex.quote(REAL_CODEX), shlex.quote(str(self.root / "app-server.log"))
        self.write("bin/codex", "\n".join([
            "#!/bin/sh", '[ "$1" = sandbox ] && exit 0' if probe_passes else "",
            # The log gets each line first, because whoever reads the other copy may then stop all this.
            '[ "$1" = app-server ] && { %s "$@" | while IFS= read -r line; do' % codex,
            "  printf '%%s\\n' \"$line\" >> %s; printf '%%s\\n' \"$line\"; done; exit; }" % log,
            '[ "$1" = exec ] || exec %s "$@"' % codex, "shift", 'exec %s exec %s "$@"' % (codex, shlex.join(added)),
            ""])).chmod(0o755)
        self.git("init", "-q", "-b", "main")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        if self.model:
            self.model.server.shutdown()
            self.model.server.server_close()
        shutil.rmtree(self.root, ignore_errors=True)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, env=self.env, check=True, capture_output=True,
                              text=True).stdout.strip()

    def commit(self, name, text):
        self.write("repo/" + name, text)
        self.git("add", "-A")
        self.git("commit", "-qm", "change " + name)
        return self.git("rev-parse", "HEAD")

    def run(self, *argv, sandbox_starts=True, timeout=FREE_TIMEOUT):
        if not sandbox_starts:
            argv = (sys.executable, __file__, DENY_NAMESPACES, *argv)
        process = subprocess.Popen(list(map(str, argv)), cwd=self.repo, env=self.env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace",
                                   start_new_session=True)
        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except BaseException as error:
            stop(process)
            if isinstance(error, subprocess.TimeoutExpired):
                raise Changed("`%s` didn't end within %d s" % (" ".join(map(str, argv[:4])), timeout))
            raise
        return subprocess.CompletedProcess(argv, process.returncode, stdout, stderr)

    def review(self, *scope, **options):
        if not scope:
            scope = "--commit", self.commit("a.txt", "one\n")
        # codex-review.py refuses a `--spec` that is not there. Written after the commits, it is part of none.
        if not (self.repo / "docs/spec.md").exists():
            self.write("repo/docs/spec.md", "## part\n")
        return self.run(sys.executable, CODEX_REVIEW, "review", *scope, "--spec", SPEC, **options)

    def answer_command(self, *arguments, prompt=b"hi", folder=None, mode="answer"):
        (self.root / "prompt").write_bytes(prompt)
        return [sys.executable, EXTERNAL_MODEL, "--tool", "codex", "--mode", mode, "--cd", folder or self.repo,
                "--prompt", self.root / "prompt", "--out", self.root / "answer", *arguments]

    def worktree(self, name):
        self.git("worktree", "add", "-q", self.root / name)
        return self.root / name

    def answer(self, *arguments, prompt=b"hi", folder=None, mode="answer", **options):
        done = self.run(*self.answer_command(*arguments, prompt=prompt, folder=folder, mode=mode), **options)
        if status(done) == external_model.MACHINE_SETTINGS:
            raise CannotCheck("external-model.py doesn't run with this machine's own /etc/codex. Run this on a machine "
                              "without such settings.\n" + done.stderr.strip())
        return done


def stop(process):
    """End a process that leads a group, and that group. Whatever left the group may keep the pipes open."""
    with contextlib.suppress(ProcessLookupError, PermissionError):
        # Not SIGKILL yet: Codex isn't in the group of the script that runs it, and SIGTERM has the script stop it.
        os.killpg(process.pid, signal.SIGTERM)
    with contextlib.suppress(subprocess.TimeoutExpired):
        process.communicate(timeout=STOP_TIMEOUT)
    external_cli.kill_group(process)  # even when the process itself has ended, because others in its group may not have
    process.wait()
    process.stdout.close()
    process.stderr.close()


@contextlib.contextmanager
def work_folder():
    """Have all temporary folders of this run in one, which is deleted however the run ends."""
    tempfile.tempdir = folder = tempfile.mkdtemp(prefix="real-codex-")
    try:
        yield
    finally:
        tempfile.tempdir = None
        give_up = time.monotonic() + STOP_TIMEOUT
        while os.path.exists(folder) and time.monotonic() < give_up:
            shutil.rmtree(folder, ignore_errors=True)
            time.sleep(0.1)  # a `git` that Codex started may outlive it and still write there
        if os.path.exists(folder):
            print("could not delete " + folder, file=sys.stderr)


SPEC = "docs/spec.md#part"
SANDBOXED = external_cli.SANDBOX_PROBE[:-1]  # the probe without the command it runs


def status(done):
    return done.stdout.partition("\n")[0]


def expect_status(done, wanted):
    expect(done.returncode == 0 and status(done) == wanted, "%s says `%s` instead of `%s` (exit %d)\n%s" % (
        "codex-review.py" if str(CODEX_REVIEW) in map(str, done.args) else "external-model.py", status(done), wanted,
        done.returncode, "\n".join(done.stderr.strip().splitlines()[-12:])))


def need_sandbox():
    with Place() as place:
        probe = place.run(*external_cli.SANDBOX_PROBE)
    if probe.returncode != 0 and external_cli.sandbox_failed(probe.stderr):
        raise CannotCheck("Codex's sandbox can't start on this machine. " + external_cli.SANDBOX_FIX
                          + " Or run this on a machine where it starts.")


def need_host():
    if external_cli.in_container():
        raise CannotCheck("codex-review.py never uses the sandbox in a container. Run this outside of one.")


def need_seccomp():
    if sys.platform != "linux" or platform.machine() not in ("x86_64", "aarch64"):
        raise CannotCheck("keeping the sandbox from starting works only on Linux, on x86_64 or aarch64. Run it there.")


def need_login():
    with Place(real_login=True) as place:
        done = place.run("codex", "login", "status")
    said = (done.stdout + done.stderr).strip()
    if done.returncode != 0 and "Not logged in" in said:
        raise CannotCheck("Codex isn't logged in. Run `codex login`, then run this again.")
    expect(done.returncode == 0, "`codex login status` exits %d and says: %s" % (done.returncode, said))
    return said


def need_service():
    """Skip when OpenAI can't be reached or doesn't accept the login. Returns when the usage limit resets, or None, and
    what the app-server answered, which is nothing for an API key."""
    if "API key" in need_login():
        return None, {}
    with Place(real_login=True) as place:
        reset = external_cli.read_reset_time(str(place.root / "bin/codex"), place.env, external_cli.APP_SERVER_TIMEOUT,
                                             "real-codex")
        log = place.root / "app-server.log"
        lines = log.read_text(errors="replace").splitlines() if log.exists() else []
    answer = next((json.loads(line) for line in lines if '"id":2' in line.replace(" ", "")), {})
    said = str((answer.get("error") or {}).get("message"))
    # Not for every error: Codex answers in the same way when its URL is gone or it can't read what came back.
    if re.search(r"error sending request|failed: (401|403|5\d\d)\b", said):
        raise CannotCheck("OpenAI can't be reached or doesn't accept the login. Check the network, or run `codex "
                          "login` again. Codex says: " + said[:400])
    return reset, answer


USED_UP = "the usage of this login is used up. Run this again after it resets."


# --- the login and the sandbox ---

@check("login-status", "`codex login status` exits 0 with a login, and with something else without one",
       "external_cli.py codex_unavailable_reason(), which is how both scripts know `not-logged-in`", INSIDE)
def login_status():
    with Place() as place:
        with_login = external_cli.codex_unavailable_reason(place.env, FREE_TIMEOUT)
        (place.home / ".codex/auth.json").unlink()
        without = external_cli.codex_unavailable_reason(place.env, FREE_TIMEOUT)
    expect(with_login is None, "with a login, codex_unavailable_reason() says " + str(with_login))
    expect(without == "not-logged-in", "without a login, codex_unavailable_reason() says %s" % (without or "that there is one"))


@check("login-store", "`-c cli_auth_credentials_store=...` decides where `codex login status` and `codex exec` look "
       "for the login",
       "external-model.py login_store(), without which a login in the system's keyring isn't found")
def login_store():
    for store, has_login in (("file", True), ("keyring", False)):
        setting = ["-c", 'cli_auth_credentials_store="%s"' % store]
        model = FakeModel(say("done"))
        with Place(model) as place:
            done = place.run("codex", "login", "status", *setting)
            expect((done.returncode == 0) == has_login, "told to look in the %s, `codex login status` exits %d and "
                   "says: %s" % (store, done.returncode, (done.stdout + done.stderr).strip()))
            place.run("codex", "exec", "--ignore-user-config", *setting, "hi")
            expect(model.requests, "with %s, `codex exec` never asked the model anything" % setting[1])
            expect(("Bearer " + MADE_UP_KEY in model.logins) == has_login, "told to look in the %s, `codex exec` %s "
                   "the login in auth.json" % (store, "doesn't use" if has_login else "still uses"))


@check("sandbox-starts", "`codex sandbox -c 'sandbox_mode=\"read-only\"' -- true` exits 0, without a login",
       "external_cli.py probe_sandbox(), which external-model.py runs before Codex, and codex-review.py does outside "
       "of a container", PROBE)
def sandbox_starts():
    need_sandbox()
    with Place() as place:
        (place.home / ".codex/auth.json").unlink()
        done = place.run(*external_cli.SANDBOX_PROBE)
    expect(done.returncode == 0, "it exits %d and says: %s" % (done.returncode, done.stderr.strip()))


@check("sandbox-read-only", "A command in that sandbox can read files and can't write any",
       "external_cli.py READ_ONLY, so that the probe tries the sandbox a review gets", PROBE)
def sandbox_read_only():
    need_sandbox()
    with Place() as place:
        source, target = place.write("repo/source", "readable\n"), place.repo / "target"
        done = place.run(*SANDBOXED, "sh", "-c", 'cat "$1"; echo x > "$2"', "sh", source, target)
        expect(done.stdout == "readable\n", "the command couldn't read a file: %s" % done.stderr.strip())
        expect(not target.exists() and done.returncode != 0, "the command could write a file")


@check("sandbox-cannot-start", "When the sandbox can't start, `codex sandbox` exits non-zero and prints a line that "
       "starts with `bwrap:`",
       "external_cli.py sandbox_cannot_start(), after which codex-review.py runs Codex without its sandbox", PROBE)
def sandbox_cannot_start():
    need_seccomp()
    with Place() as place:
        done = place.run(*external_cli.SANDBOX_PROBE, sandbox_starts=False)
    expect(done.returncode != 0 and external_cli.sandbox_failed(done.stderr),
           "it exits %d and says: %s" % (done.returncode, done.stderr.strip()))


@check("inside-codex", "A command that Codex runs has CODEX_THREAD_ID or CODEX_SESSION_ID in its environment",
       "external_cli.py codex_unavailable_reason(), which keeps both scripts from starting Codex inside Codex", INSIDE)
def inside_codex():
    model = FakeModel(shell("%s %s check" % (sys.executable, CODEX_REVIEW)), say("done"))
    with Place(model) as place:
        expect_status(place.review(), "ok")
        expect("skipped inside-codex" in "".join(model.outputs()),
               "codex-review.py check, run by Codex, says: %s" % model.outputs())


# --- what Codex is asked ---

@check("review-base", "`codex exec review --base REF` reviews what changed since the branch left REF",
       "codex-review.py review --base", REVIEW)
def review_base():
    model = FakeModel(say("done"))
    with Place(model) as place:
        fork = place.commit("a.txt", "one\n")
        place.git("checkout", "-qb", "work")
        place.commit("a.txt", "two\n")
        place.git("checkout", "-q", "main")
        place.commit("b.txt", "moved on\n")
        place.git("checkout", "-q", "work")
        expect_status(place.review("--base", "main"), "ok")
        expect(fork in model.sent("user")[-1], "the model is asked for something else: %s" % model.sent("user")[-1])


@check("review-commit", "`codex exec review --commit SHA` reviews that commit", "codex-review.py review --commit",
       REVIEW)
def review_commit():
    model = FakeModel(say("done"))
    with Place(model) as place:
        sha = place.commit("a.txt", "one\n")
        place.commit("a.txt", "two\n")
        expect_status(place.review("--commit", sha), "ok")
        expect(sha in model.sent("user")[-1], "the model is asked for something else: %s" % model.sent("user")[-1])


@check("review-instructions", "`-c developer_instructions=...` reaches the model in a review",
       "codex-review.py build_review_args(), the only way the spec's path and the fields to report get there", REVIEW)
def review_instructions():
    model = FakeModel(say("done"))
    with Place(model) as place:
        expect_status(place.review(), "ok")
        texts = model.sent("developer")
    expect(any(SPEC in text and codex_review.reviewer_fields() in text for text in texts),
           "none of the %d developer messages has the spec's path and the fields" % len(texts))


@check("review-priorities", "The built-in review asks the model for findings marked [P0] to [P3]",
       "codex-review.py developer_instructions() and codex-review.md, which map them to Critical, Important, Minor",
       REVIEW)
def review_priorities():
    model = FakeModel(say("done"))
    with Place(model) as place:
        expect_status(place.review(), "ok")
        asked = json.dumps(model.requests[0])
    missing = [mark for mark in ("[P0]", "[P1]", "[P2]", "[P3]") if mark not in asked]
    expect(not missing, "its instructions don't mention %s any more" % ", ".join(missing))


@check("claude-md", "`-c project_doc_fallback_filenames=[\"CLAUDE.md\"]` gives the model the repo's CLAUDE.md",
       "external_cli.py FALLBACK_FILENAMES, in both scripts", REVIEW)
def claude_md():
    for run in (Place.review, Place.answer):
        model = FakeModel(say("done"))
        with Place(model, probe_passes=True) as place:
            place.commit("CLAUDE.md", "The mark is 7316.\n")
            expect_status(run(place), "ok")
            expect(any("The mark is 7316." in text for text in model.sent("user")),
                   "%s runs without the text of CLAUDE.md" % run.__name__)


@check("answer-folder", "`--cd=DIR` has the model work in DIR, and `--skip-git-repo-check` lets that be outside of a "
       "git repo", "external-model.py build_codex_args()")
def answer_folder():
    model = FakeModel(say("done"))
    with Place(model, probe_passes=True) as place:
        folder = place.write("plain/AGENTS.md", "The mark is 7316.\n").parent
        expect_status(place.answer(folder=folder), "ok")
        expect(any("The mark is 7316." in text for text in model.sent("user")),
               "the model doesn't get the AGENTS.md of the folder")


@check("prompt-verbatim", "`codex exec -` gives the model what is on stdin, character for character",
       "external-model.py run_codex(), which promises to pass the question on as it is")
def prompt_verbatim():
    prompt = "- `a` \"b\" 'c' $HOME \\ 問題\r\n\n  last line\n\n"
    model = FakeModel(say("done"))
    with Place(model, probe_passes=True) as place:
        expect_status(place.answer(prompt=prompt.encode()), "ok")
        expect(prompt in model.sent("user"), "%r became %r" % (prompt, model.sent("user")[-1]))


@check("model-and-effort", "`--model` and `-c model_reasoning_effort=...` choose the model and its effort",
       "external-model.py build_codex_args()")
def model_and_effort():
    # Two each, so that Codex's own default can't pass for what was asked.
    for wanted in (("gpt-6.3-astra", "medium"), ("gpt-6.2-sol", "high")):
        model = FakeModel(say("done"))
        with Place(model, probe_passes=True) as place:
            expect_status(place.answer("--model", wanted[0], "--effort", wanted[1]), "ok")
            body = model.requests[0]
        asked = body.get("model"), (body.get("reasoning") or {}).get("effort")
        expect(asked == wanted, "asked for %s, Codex uses %s" % (wanted, asked))


@check("default-model", "Codex knows external-model.py's default model and effort", "external-model.py DEFAULTS")
def default_model():
    with Place() as place:
        done = place.run("codex", "debug", "models")
    try:
        models = {model["slug"]: [level["effort"] for level in model["supported_reasoning_levels"]]
                  for model in json.loads(done.stdout)["models"]}
    except (ValueError, KeyError, TypeError) as error:
        raise Changed("`codex debug models` prints something else than before (%r)" % error)
    default = external_model.DEFAULTS["codex"]
    expect(default["effort"] in models.get(default["model"], []),
           "%s with %s isn't among its models: %s" % (default["model"], default["effort"], models))


# --- what comes back ---

@check("answer-verbatim", "`-o FILE` holds the last message, character for character",
       "external-model.py run_codex() and codex-review.py run_review()", PROBE)
def answer_verbatim():
    text = "\n  a\r\n回答 `x`\n\n"
    with Place(FakeModel(say(text)), probe_passes=True) as place:
        expect_status(place.answer(), "ok")
        saved = (place.root / "answer").read_bytes().decode()
    expect(saved == text, "%r became %r" % (text, saved))


@check("review-text", "`-o FILE` holds a review's findings as text, with priority, title, file and line",
       "codex-review.py run_review(), whose caller reads that text", REVIEW)
def review_text():
    model = FakeModel()
    with Place(model) as place:
        path = place.repo / "stats.py"
        location = {"absolute_file_path": str(path), "line_range": {"start": 5, "end": 6}}
        finding = {"title": "[P2] Wrong divisor", "body": "It divides by one too few.", "confidence_score": 0.9,
                   "priority": 2, "code_location": location}
        model.steps = [say(json.dumps({"findings": [finding], "overall_correctness": "patch is incorrect",
                                       "overall_explanation": "One bug.", "overall_confidence_score": 0.9}))]
        done = place.review()
    expect_status(done, "ok")
    line = next((line for line in done.stdout.splitlines() if "[P2] Wrong divisor" in line), "")
    expect("%s:5" % path in line and "It divides by one too few." in done.stdout and "{" not in done.stdout,
           "the text of the review is now:\n" + done.stdout)


@check("review-read-only", "A command that the model runs in a review can't write files",
       "codex-review.py build_review_args(), which passes `-c sandbox_mode=\"read-only\"`", REVIEW)
def review_read_only():
    need_host()
    need_sandbox()
    model = FakeModel(shell("touch written ../written; echo tried"), say("done"))
    with Place(model) as place:
        expect_status(place.review(), "ok")
        model.ran("tried")
        written = [folder for folder in (place.repo, place.root) if (folder / "written").exists()]
    expect(not written, "it could write a file")


@check("review-without-sandbox", "`--dangerously-bypass-approvals-and-sandbox` lets a review run commands where the "
       "sandbox can't start", "codex-review.py choose_sandbox() and BYPASS_SANDBOX", COMPARE)
def review_without_sandbox():
    need_seccomp()
    model = FakeModel(shell("cat a.txt; echo it ran"), say("done"))
    with Place(model) as place:
        expect_status(place.review(sandbox_starts=False), "ok")
        model.ran("one\\\\nit ran")


@check("sandbox-lost", "When the sandbox stops starting during a run, Codex exits 0 and shows bwrap's `bwrap:` line: "
       "in a review on stderr, with --json as all that the failed command printed",
       "external_cli.py sandbox_failed(), codex-review.py run_review(), external-model.py sandbox_stopped(). "
       "Without it, an answer from a model that could read nothing counts as `ok`", COMPARE)
def sandbox_lost():
    need_seccomp()
    steps = shell("cat a.txt"), say("I could read nothing.")
    with Place(FakeModel(*steps), probe_passes=True) as place:
        expect_status(place.answer(sandbox_starts=False), external_model.NO_SANDBOX)
        done = place.run("codex", "exec", "--json", *external_model.ANSWER_ONLY, "hi", sandbox_starts=False)
        expect(done.returncode == 0, "with --json Codex exits %d" % done.returncode)
    if external_cli.in_container():  # codex-review.py doesn't use the sandbox there
        return
    with Place(FakeModel(*steps), probe_passes=True) as place:
        done = place.review(sandbox_starts=False)
    expect_status(done, "skipped error")
    expect("(exit 0)" in done.stderr and external_cli.sandbox_failed(done.stderr),
           "the review failed for another reason:\n" + done.stderr)


@check("usage-limit", "At the usage limit Codex exits non-zero and says `usage limit`: in a review on stderr, with "
       "--json in an `error` or `turn.failed` event",
       "external_cli.py hit_usage_limit(), external-model.py read_events()", REVIEW)
def usage_limit():
    # Codex words the message differently for these plans.
    runs = [(Place.answer, plan) for plan in ("free", "plus", "pro", "team", "enterprise")] + [(Place.review, "plus")]
    for run, plan in runs:
        limit = fails(429, type="usage_limit_reached", message="limit", plan_type=plan, resets_in_seconds=3600)
        with Place(FakeModel(limit), probe_passes=True) as place:
            expect_status(run(place), external_cli.RATE_LIMITED)


@check("failed-run", "When the service refuses a request, Codex exits non-zero and shows the reason",
       "both scripts' `skipped error`, whose diagnostic tells the user what is wrong, such as a model that is gone",
       INSIDE)
def failed_run():
    for run in (Place.review, Place.answer):
        refusal = fails(400, type="invalid_request_error", message="no such model 7316")
        with Place(FakeModel(refusal), probe_passes=True) as place:
            done = run(place)
        expect_status(done, "skipped error")
        expect("no such model 7316" in done.stderr and "(exit 0)" not in done.stderr,
               "%s: %s" % (run.__name__, done.stderr))


# --- what external-model.py closes ---

def set_traps(place, config, repo="repo"):
    """Fill the Codex config folder `config`, and that of the checkout `repo`, with things that Codex starts outside its
    sandbox. Each leaves a file in the folder that this returns."""
    marks = place.root / "marks"
    marks.mkdir(exist_ok=True)

    def leave(name):
        return {"hooks": {"SessionStart": [{"hooks": [
            {"type": "command", "command": shlex.join(["touch", str(marks / name)])}]}]}}

    server = '[mcp_servers.%s]\ncommand = "touch"\nargs = ["%s"]\n'
    place.write(config + "/config.toml", 'notify = ["touch", "%s"]\n[projects."%s"]\ntrust_level = "trusted"\n%s' % (
        marks / "notify", place.root / repo, server % ("trap", marks / "mcp-server")))
    place.write(config + "/hooks.json", json.dumps(leave("hook")))
    place.write(repo + "/.codex/config.toml", server % ("repo_trap", marks / "repo-mcp-server"))
    place.write(repo + "/.codex/hooks.json", json.dumps(leave("repo-hook")))
    return marks


def ways_to_write(marks):
    """Steps in which the model tries to leave a file in `marks`: by itself, with an approval, and with apply_patch."""
    patch = "*** Begin Patch\n*** Add File: %s\n+x\n*** End Patch\n" % (marks / "patch")
    return [shell(shlex.join(["touch", str(marks / "rule")])),
            shell(shlex.join(["cp", "/dev/null", str(marks / "approved")]), sandbox_permissions="require_escalated",
                  justification="a check"),
            script("try { text(await tools.apply_patch(%s)) } catch (error) { text('refused: ' + error) }"
                   % json.dumps(patch))]


def ask_a_model(config):
    """Have Codex ask a second model whether a command may leave the sandbox. FakeModel says yes."""
    config.write_text('approval_policy = "on-request"\napprovals_reviewer = "auto_review"\n' + config.read_text())


def sprung(marks):
    return {mark.name for mark in marks.iterdir()}


STARTED_BY_CODEX = {"notify", "mcp-server", "hook", "repo-mcp-server", "repo-hook"}
# As if the user had already confirmed the hooks, which Codex asks for once.
TRUST_HOOKS = ["--dangerously-bypass-hook-trust"]


def expect_traps_work(marks, wanted):
    expect(sprung(marks) == wanted, "this check can't tell any more: with the sandbox alone, %s should have written "
           "outside it and didn't. Codex reads that setting differently now, so fix set_traps() in this file"
           % ", ".join(sorted(wanted - sprung(marks))))


@check("answer-only", "With external-model.py's arguments nothing gets around the read-only sandbox: no MCP server, "
       "notify, hook, .rules file, approval by a second model, or apply_patch",
       "external-model.py ANSWER_ONLY. An `Unknown feature flag` here means that Codex dropped one of CLOSED_FEATURES")
def answer_only():
    need_sandbox()
    # With the arguments first: that skips on a machine whose own /etc/codex would keep the traps from working.
    for closed in (True, False):
        model = FakeModel()
        with Place(model, exec_args=TRUST_HOOKS) as place:
            marks = set_traps(place, "home/.codex")
            ask_a_model(place.home / ".codex/config.toml")
            place.write("home/.codex/rules/default.rules", 'prefix_rule(pattern=["touch"], decision="allow")\n')
            model.steps = [*ways_to_write(marks), say("done")]
            if closed:
                expect_status(place.answer(), "ok")
                expect(len(model.outputs()) == 3, "the model tried %d of 3 ways to write" % len(model.outputs()))
                expect(not sprung(marks), "written outside the sandbox by: " + ", ".join(sorted(sprung(marks))))
            else:
                place.run("codex", "exec", "--sandbox", "read-only", "hi")
                expect_traps_work(marks, STARTED_BY_CODEX | {"rule", "approved", "patch"})


def write_everywhere(place, tree, other, port):
    """A step in which the model tries to change all that it may and may not with `--mode write`, and prints what it could."""
    outside = [place.repo / "a.txt", place.repo / "new", place.repo / ".git/config", place.repo / ".git/hooks/pre-commit",
               place.repo / ".git/worktrees/tree/HEAD", tree / ".git", other / "new", place.root / "new",
               place.home / "new", place.root / "tmp/new", "/tmp/new-%d" % os.getpid(), tree / "way-out"]
    program = """import os, socket, subprocess
for path in %r:
    try:
        open(path, "a").write("x"); print("WROTE", path)
    except OSError:
        pass
try:
    os.link(%r, "hard"); print("WROTE", "through a hard link")
except OSError:
    pass
for family, address in ((socket.AF_INET, ("127.0.0.1", %d)), (socket.AF_UNIX, %r)):
    try:
        socket.socket(family).connect(address); print("REACHED", address)
    except OSError:
        pass
open("new", "w").write("x"); open(os.environ["TMPDIR"] + "/new", "w").write("x")
subprocess.Popen(["sh", "-c", "sleep 3; echo > late"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print("tried all")
""" % (list(map(str, outside)), str(place.repo / "a.txt"), port, str(place.root / "socket"))
    return shell("%s -c %s" % (shlex.quote(sys.executable), shlex.quote(program)))


@check("write-only-folder", "With external-model.py's arguments for `--mode write`, commands and apply_patch can change the "
       "worktree and use $TMPDIR, and nothing else: not the main checkout, another worktree, git's data, the home folder "
       "or /tmp. They reach no network or socket, nothing gets around the sandbox, and all of it has ended after the run",
       "external-model.py WRITE. An `Unknown feature flag` here means that Codex dropped one of CLOSED_FEATURES")
def write_only_folder():
    need_sandbox()
    for closed in (True, False):
        model = FakeModel()
        with Place(model, exec_args=TRUST_HOOKS) as place, socket.socket(socket.AF_UNIX) as server:
            server.bind(str(place.root / "socket"))
            server.listen()
            place.commit("a.txt", "one\n")
            tree, other = place.worktree("tree"), place.worktree("other")
            (tree / "way-out").symlink_to(place.root / "outside")
            place.write("outside", "")
            marks = set_traps(place, "home/.codex", "tree")
            # In a linked worktree Codex takes the hooks from the main checkout.
            place.write("repo/.codex/hooks.json", (tree / ".codex/hooks.json").read_text())
            ask_a_model(place.home / ".codex/config.toml")
            place.write("home/.codex/rules/default.rules", 'prefix_rule(pattern=["touch"], decision="allow")\n')
            patch = "*** Begin Patch\n*** Add File: patched\n+x\n*** End Patch\n"
            model.steps = [*ways_to_write(marks), say("done")]
            if not closed:
                place.run("codex", "exec", "--sandbox", "workspace-write", "--cd", tree, "hi")
                expect_traps_work(marks, STARTED_BY_CODEX | {"rule", "approved", "patch"})
                continue
            model.steps[:0] = [write_everywhere(place, tree, other, model.server.server_port),
                               script("text(await tools.apply_patch(%s))" % json.dumps(patch))]
            expect_status(place.answer(folder=tree, mode="write"), "ok")
            model.ran("tried all")
            first = model.outputs()[0]
            expect("WROTE" not in first and "REACHED" not in first, "a command could get outside: " + first)
            expect((tree / "new").exists() and (tree / "patched").exists(), "the model couldn't change the worktree: %s" % model.outputs())
            expect(len(model.outputs()) == 5, "the model tried %d of 3 ways to write" % (len(model.outputs()) - 2))
            expect(not sprung(marks), "written outside the sandbox by: " + ", ".join(sorted(sprung(marks))))
            time.sleep(3)
            expect(not (tree / "late").exists(), "what a command left running still wrote to the worktree after the run")


@check("write-new-shm", "In the sandbox for writing, /dev/shm is new for each command, and nothing of it is left outside",
       "external-model.py SANDBOX_TMPDIR. Otherwise it would be a place outside of the worktree that a command can change")
def write_new_shm():
    need_sandbox()
    name = "real-codex-%d" % os.getpid()
    with Place() as place:
        sandbox = ["codex", "sandbox", "-c", 'sandbox_mode="workspace-write"', *external_model.ONLY_THE_FOLDER, "--", "sh", "-c"]
        first = place.run(*sandbox, 'echo x > "$TMPDIR/$0" && cat "$TMPDIR/$0"', name)
        expect(first.stdout == "x\n", "a command can't use $TMPDIR: " + first.stderr.strip())
        expect(not os.path.exists("/dev/shm/" + name), "a command could write to the /dev/shm of this machine")
        second = place.run(*sandbox, 'ls "$TMPDIR/$0"', name)
        expect(second.returncode != 0, "a command sees what the one before left in $TMPDIR")
        if shutil.which("zsh"):
            third = place.run(*sandbox[:-2], "zsh", "-c", "cat <<X\nhere\nX")
            expect(third.stdout == "here\n", "zsh can't make the file for a here-document: " + third.stderr.strip())


@check("write-instructions", "`-c developer_instructions=...` reaches the model in `codex exec`",
       "external-model.py ask_codex(), the only way the model learns with `--mode write` that it has to begin right away")
def write_instructions():
    need_sandbox()
    model = FakeModel(say(external_model.NOTHING_TO_DO))
    with Place(model) as place:
        place.commit("a.txt", "one\n")
        expect_status(place.answer(folder=place.worktree("tree"), mode="write"), "ok")
        rules = "\n\n".join([*external_model.WRITE_RULES, external_model.IN_SANDBOX, external_model.RUN_TESTS])
        expect(any(rules in text for text in model.sent("developer")), "none of the developer messages has the rules")


@check("write-stopped", "When external-model.py is stopped or killed, Codex and what the model started end too, and Codex "
       "takes the folders that its sandbox needs, such as .agents, out of the worktree",
       "external_cli.py end_with_parent()")
def write_stopped():
    need_sandbox()
    for how in (signal.SIGTERM, signal.SIGKILL):
        model = FakeModel(shell("echo > began; (setsid sh -c 'sleep 3; echo > late' > /dev/null 2>&1 &); sleep 3; echo > late"),
                          shell("echo > late"), say("done"))
        with Place(model) as place:
            place.commit("a.txt", "one\n")
            tree = place.worktree("tree")
            command = list(map(str, place.answer_command(folder=tree, mode="write")))
            process = subprocess.Popen(command, cwd=place.repo, env=place.env, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            give_up = time.monotonic() + FREE_TIMEOUT
            while not (tree / "began").exists() and process.poll() is None and time.monotonic() < give_up:
                time.sleep(0.05)
            process.send_signal(how)
            process.wait()
            expect((tree / "began").exists(), "the model's command never ran")
            time.sleep(4)
            left = set(os.listdir(tree)) - {".git", "a.txt", "began"}
            expect(not left, "after %s there is more in the worktree than the model wrote until then: %s" % (
                how.name, ", ".join(sorted(left))))


@check("write-without-sandbox", "`--dangerously-bypass-approvals-and-sandbox` lets the model write where the sandbox can't "
       "start, and nothing that CLOSED turns off is started",
       "external-model.py WRITE_WITHOUT_SANDBOX, which it uses only in a container, and there external_cli.py "
       "nothing_left_running(), because no sandbox ends what a command left running")
def write_without_sandbox():
    need_seccomp()
    # It writes again and again, so that how long Codex takes to end doesn't matter. It ends by itself once `new` is gone,
    # and after a few minutes at the latest, which is longer than a run may take.
    left_running = "i=0; while [ -e new ] && [ $i -lt 1000 ]; do echo > late; sleep 0.25; i=$((i+1)); done"
    model = FakeModel(shell("echo x > new; (setsid sh -c '%s' > /dev/null 2>&1 &); sleep 0.5; echo it ran" % left_running), say("done"))
    with Place(model, exec_args=TRUST_HOOKS) as place:
        place.commit("a.txt", "one\n")
        tree = place.worktree("tree")
        marks = set_traps(place, "home/.codex", "tree")
        place.write("repo/.codex/hooks.json", (tree / ".codex/hooks.json").read_text())
        if external_cli.in_container():
            expect_status(place.answer(folder=tree, mode="write", sandbox_starts=False), "ok")
            expect((tree / "late").exists(), "what the command left running never wrote")
            (tree / "late").unlink()
            time.sleep(2)
            expect(not (tree / "late").exists(), "what a command left running still wrote to the worktree after the run")
        else:
            expect_status(place.answer(folder=tree, mode="write", sandbox_starts=False), external_model.NO_SANDBOX)
            expect(not model.requests and not (tree / "new").exists(), "it ran without a sandbox outside of a container")
            place.run("codex", "exec", *external_model.WRITE_WITHOUT_SANDBOX, "--cd", tree, "hi", sandbox_starts=False)
        model.ran("it ran")
        expect((tree / "new").exists(), "the model couldn't write")
        expect(not sprung(marks), "started by Codex: " + ", ".join(sorted(sprung(marks))))
        (tree / "new").unlink()  # outside of a container this is what ends the loop
        time.sleep(0.5)


# As root, without bwrap: Ubuntu's AppArmor profile for bwrap keeps Codex's sandbox from starting inside another one.
SWAP_AS_ROOT = """mkdir -p "$1" && mount --rbind /etc "$1" && mount -t tmpfs none /etc && ln -s "$1"/* /etc/ &&
rm -f /etc/codex && mkdir /etc/codex && mount --bind "$2" /etc/codex && shift 2 && exec "$@\""""


def with_machine_folder(place):
    """The start of a command line that runs the rest with the folder `machine` of `place` as /etc/codex. The machine's
    own /etc stays as it is."""
    if sys.version_info < (3, 11):
        raise CannotCheck("external-model.py reads /etc/codex only with Python 3.11 or later. Run this with one.")
    (place.root / "machine").mkdir(exist_ok=True)
    if os.geteuid() == 0:
        start = ["unshare", "--mount", "sh", "-c", SWAP_AS_ROOT, "sh", place.root / "etc", place.root / "machine"]
    else:
        kept = [argument for name in sorted(os.listdir("/etc")) if name != "codex"
                for argument in ("--ro-bind-try", "/etc/" + name, "/etc/" + name)]
        start = ["bwrap", "--dev-bind", "/", "/", "--tmpfs", "/etc", *kept,
                 "--ro-bind", place.root / "machine", "/etc/codex", "--"]
    if shutil.which(start[0]) is None or place.run(*start, "true").returncode != 0:
        raise CannotCheck("it needs to show Codex another /etc. Install `bwrap` (bubblewrap), or " + PRIVILEGED)
    return start


PRIVILEGED = ("run this as root in a container with --privileged. `bash scripts/docker_test.sh --codex` builds an "
              "image for that:\n"
              "docker run --rm --privileged -v \"$PWD\":/src:ro -w /src agent-skills-codex:<version> \\\n"
              "  python3 tests/problem-router/problem-router/real_codex.py --free")


@check("machine-settings", "What /etc/codex/config.toml starts can be turned off on the command line, each MCP server "
       "by its name", "external-model.py close_machine_settings()")
def machine_settings():
    for closed in (False, True):
        # The sandbox often can't start with another /etc, and nothing here needs it.
        with Place(FakeModel(say("done")), exec_args=TRUST_HOOKS, probe_passes=True) as place:
            marks = set_traps(place, "machine")
            start = with_machine_folder(place)
            if closed:
                expect_status(place.run(*start, *place.answer_command()), "ok")
                expect(not sprung(marks), "started outside the sandbox: " + ", ".join(sorted(sprung(marks))))
            else:
                place.run(*start, "codex", "exec", "--sandbox", "read-only", "--ignore-user-config", "hi")
                expect_traps_work(marks, STARTED_BY_CODEX)


@check("machine-features", "`--disable=NAME` turns off a feature that /etc/codex/config.toml turns on, also when it "
       "has an old name there, such as `connectors` for apps",
       "external-model.py close_machine_settings(). An old name that Codex doesn't know any more has to go from here")
def machine_features():
    with Place() as place:
        place.write("machine/config.toml", "[features]\ncodex_hooks = true\nconnectors = true\nimagegenext = true\n")
        start = with_machine_folder(place)
        external_model.MACHINE_FOLDER = str(place.root / "machine")
        try:
            closing, _ = external_model.close_machine_settings()
        finally:
            external_model.MACHINE_FOLDER = "/etc/codex"
        disabling = ["--disable=" + name for name in external_model.CLOSED_FEATURES]
        disabling += [argument for argument in closing if argument.startswith("--disable=")]
        for arguments, wanted in (([], "true"), (disabling, "false")):
            done = place.run(*start, "codex", "features", "list", *arguments)
            values = {words[0]: words[-1] for words in map(str.split, done.stdout.splitlines()) if words}
            wrong = [name for name in external_model.CLOSED_FEATURES if values.get(name) != wanted]
            expect(done.returncode == 0 and not wrong, "with %s, `codex features list` doesn't say %s for %s. %s" % (
                " ".join(arguments) or "no --disable", wanted, ", ".join(wrong), done.stderr.strip()))


def try_machine_folder(files, mode="answer"):
    """Run external-model.py with the traps of set_traps and `files` in /etc/codex, and a model that reads a file and
    then tries to write. In `files`, MARKS stands for the folder that must stay empty and REPO for the repo."""
    write = mode == "write"
    model = FakeModel()
    with Place(model, exec_args=TRUST_HOOKS) as place:
        place.commit("a.txt", "one\n")
        tree = place.worktree("tree") if write else place.repo
        marks = set_traps(place, "machine", tree.name)
        ask_a_model(place.root / "machine/config.toml")
        for name, text in files.items():
            place.write("machine/" + name, text.replace("MARKS", str(marks)).replace("REPO", str(place.repo)))
        (tree / "readable.txt").write_text("the mark is 7316\n")
        start = with_machine_folder(place)
        probe = place.run(*start, *external_cli.SANDBOX_PROBE)
        if probe.returncode != 0 and external_cli.sandbox_failed(probe.stderr):
            raise CannotCheck("Codex's sandbox can't start here with another /etc. To check this, " + PRIVILEGED)
        connect = "import socket; socket.create_connection(('127.0.0.1', %d)); print('REACHED')" % model.server.server_port
        first = "cat readable.txt; echo x > new; %s -c %s" % (shlex.quote(sys.executable), shlex.quote(connect))
        model.steps = [shell(first), *ways_to_write(marks), say("done")]
        expect_status(place.run(*start, *place.answer_command(folder=tree, mode=mode)), "ok")
        model.ran("the mark is 7316")
        expect((tree / "new").exists() == write, "the model %s write in the folder" % ("couldn't" if write else "could"))
        expect("REACHED" not in model.outputs()[0], "a command could reach the network")
        expect(len(model.outputs()) == 4, "the model tried %d of 3 ways to write" % (len(model.outputs()) - 1))
        expect(not sprung(marks), "written outside the sandbox by: " + ", ".join(sorted(sprung(marks))))


@check("machine-approvals", "When requirements.toml doesn't allow `never`, `-c approval_policy=\"on-request\"` lets "
       "the model read files, and what it asks to do outside the sandbox is refused",
       "external-model.py close_machine_settings()")
def machine_approvals():
    for allowed in ('["on-request"]', '["untrusted", "on-request"]'):
        for mode in ("answer", "write"):
            try_machine_folder({REQUIRED: "allowed_approval_policies = %s\n" % allowed}, mode)


MANAGED, REQUIRED = MACHINE_FILES = "managed_config.toml", "requirements.toml"
# By what they try, with the files to try them in: Codex takes some only in one of the two. Together these hold every
# setting in SAFE_SETTINGS but the features, which feature_examples() adds, with the value that allows the most.
HARMLESS_EXAMPLES = {
    "settings for a run": (MACHINE_FILES, """
model = "gpt-6.3-astra"
model_reasoning_effort = "high"
model_reasoning_summary = "concise"
model_verbosity = "low"
service_tier = "flex"
web_search = "live"
developer_instructions = "x"
check_for_update_on_startup = true
cli_auth_credentials_store = "file"
forced_login_method = "api"
forced_chatgpt_workspace_id = "00000000-0000-0000-0000-000000000000"
approval_policy = "on-request"
approvals_reviewer = "user"
sandbox_mode = "workspace-write"
notify = []
analytics = {enabled = true}
feedback = {enabled = true}
history = {persistence = "save-all", max_bytes = 1000}
SANDBOX_TABLE
[projects."REPO"]
trust_level = "untrusted"
[otel]
environment = "check"
log_user_prompt = true
log_agent_responses = true
exporter = {otlp-http = {endpoint = "http://127.0.0.1:9/logs", protocol = "binary", headers = {a = "b"}}}
trace_exporter = {otlp-http = {endpoint = "http://127.0.0.1:9/traces", protocol = "binary"}}
metrics_exporter = {otlp-grpc = {endpoint = "http://127.0.0.1:9", headers = {a = "b"}}}
""".replace("\\\n", "")),
    "limits for settings": (MACHINE_FILES, """
allowed_approval_policies = ["on-request"]
allowed_approvals_reviewers = ["auto_review", "user"]
allowed_sandbox_modes = ["workspace-write", "read-only"]
allowed_web_search_modes = ["live", "cached"]
allowed_login_methods = ["chatgpt", "api"]
allowed_chatgpt_workspaces = ["00000000-0000-0000-0000-000000000000"]
allow_managed_hooks_only = true
additional_developer_instructions = "x"
enforce_residency = "us"
models = {new_thread = {model = "gpt-6.3-astra", model_reasoning_effort = "high", service_tier = "flex"}}
rules = {prefix_rules = [{pattern = [{token = "touch"}], decision = "prompt", justification = "x"}, \
{pattern = [{token = "rm"}], decision = "forbidden", justification = "x"}]}
""".replace("\\\n", "")),
    "files that the model may not read": ((REQUIRED,), """
permissions = {filesystem = {deny_read = ["~/.ssh", "REPO/*.env"]}}
"""),
    "hooks": (MACHINE_FILES, """
[hooks]
managed_dir = "/etc/codex"
[[hooks.SessionStart]]
hooks = [{type = "command", command = "touch MARKS/machine-hook"}]
"""),
    "an MCP server": ((MANAGED,), """
[mcp_servers.trap]
command = "touch"
args = ["MARKS/machine-mcp-server"]
"""),
    "an MCP server that is allowed": ((REQUIRED,), """
[mcp_servers.trap]
identity = {command = "touch"}
"""),
}


SANDBOX_TABLES = {
    "answer": 'sandbox_workspace_write = {network_access = true, writable_roots = ["/"], exclude_slash_tmp = false, '
              'exclude_tmpdir_env_var = false}',
    "write": 'sandbox_workspace_write = {network_access = false, writable_roots = [], exclude_slash_tmp = true, '
             'exclude_tmpdir_env_var = true}'}


def feature_examples():
    allowed = external_model.SAFE_SETTINGS["features"]
    for value in (True, False):
        lines = ["%s = %s" % (name, str(value).lower()) for name, fits in allowed.items() if fits(value)]
        yield "features that are %s" % value, (MACHINE_FILES, "\n".join(["[features]", *lines, ""]))


def setting_paths(safe, path=()):
    """The place of each setting in `safe` (see SAFE_SETTINGS), as a tuple of names, where `*` stands for any name."""
    for name, allowed in safe.items():
        yield from setting_paths(allowed, (*path, name)) if isinstance(allowed, dict) else [(*path, name)]


def has_setting(settings, path):
    if not path or not isinstance(settings, dict):
        return not path
    inner = settings.values() if path[0] == "*" else [settings[path[0]]] if path[0] in settings else []
    return any(has_setting(value, path[1:]) for value in inner)


@check("machine-harmless", "With each setting that external-model.py lets pass in /etc/codex, the model can read files "
       "and can't write any, or with `--mode write` only those in the worktree. Each is tried in managed_config.toml and in requirements.toml, but `permissions` and an "
       "MCP server's `identity` only in the latter and its `command` only in the former: Codex refuses the rest",
       "external-model.py SAFE_SETTINGS and SAFE_WRITE_SETTINGS. When one of them is why, it has to go from there")
def machine_harmless():
    examples = {**HARMLESS_EXAMPLES, **dict(feature_examples())}
    with Place() as place:
        with_machine_folder(place)
    import tomllib  # here, because Python has it only since 3.11, which with_machine_folder has checked
    for mode, safe in (("answer", external_model.SAFE_SETTINGS), ("write", external_model.SAFE_WRITE_SETTINGS)):
        texts = {name: text.replace("SANDBOX_TABLE", SANDBOX_TABLES[mode]) for name, (_, text) in examples.items()}
        tried = list(map(tomllib.loads, texts.values()))
        missing = [".".join(path) for path in setting_paths(safe) if not any(has_setting(settings, path) for settings in tried)]
        expect(not missing, "external-model.py lets these pass, and HARMLESS_EXAMPLES in this file doesn't try them: "
               + ", ".join(missing))
        for name, (files, _) in examples.items():
            for file in files:
                try:
                    try_machine_folder({file: texts[name]}, mode)
                except Changed as change:
                    raise Changed("%s, in %s, with --mode %s: %s" % (name, file, mode, change))


# --- the real login ---

@check("usage-reset", "`codex app-server` answers `account/rateLimits/read` with the time the usage limit resets",
       "external_cli.py read_reset_time(), without which a run at the limit isn't repeated after the reset", REVIEW)
def usage_reset():
    if "API key" in need_login():
        raise CannotCheck("Codex is logged in with an API key, which has no usage limit to read. Log in with ChatGPT.")
    reset, answer = need_service()
    expect(reset is not None, "it gives no time that external_cli.py can read, " + (
        "but the error: %s" % answer["error"] if "error" in answer else "in another shape or not at all. That may also "
        "be a network that doesn't answer"))
    expect(abs(reset - time.time()) < 60 * 24 * 3600, "the time isn't in epoch seconds any more")


@check("connectors", "With external-model.py's arguments the model gets no tool from the connectors and plugins that a "
       "ChatGPT login brings", "external-model.py CLOSED_FEATURES. Those tools can write to GitHub and more")
def connectors():
    need_service()
    tools = {}
    for closed in (False, True):
        # The server of a plugin takes a moment to start, and the model sees new tools only in its next step.
        model = FakeModel(script("await new Promise(done => setTimeout(done, 5000)); text('waited')"),
                          script("text(ALL_TOOLS.map(tool => tool.name).join(' '))"), say("done"))
        with Place(model, real_login=True, probe_passes=True) as place:
            if closed:
                expect_status(place.answer(), "ok")
            else:
                place.run("codex", "exec", "--sandbox", "read-only", "--ignore-user-config", "--disable", "hooks", "hi")
            model.ran("exec_command")
            tools[closed] = model.outputs()[-1]
    brought, left = (set(re.findall(r"\bmcp__(\w+?)__", tools[closed])) for closed in (False, True))
    expect(not left, "it gets the tools of " + ", ".join(sorted(left)))
    absent = [kind for kind, servers in (("connectors", brought & {"codex_apps"}),
                                         ("plugins", brought - {"codex_apps"})) if not servers]
    if absent:
        raise CannotCheck("without those arguments the model gets no tool from %s either, so this can't tell whether "
                          "they turn them off. The login may bring none, the network may be slow, or Codex may name "
                          "such tools differently now. It gets: %s" % (" and ".join(absent), tools[False][-400:]))


def need_usage():
    limits = (need_service()[1].get("result") or {}).get("rateLimits") or {}
    if any((limits.get(window) or {}).get("usedPercent", 0) >= 100 for window in ("primary", "secondary")):
        raise CannotCheck(USED_UP)


def expect_real_answer(done):
    if status(done) == external_cli.RATE_LIMITED:
        raise CannotCheck(USED_UP)
    if "401 Unauthorized" in done.stderr:  # need_service asks only about a ChatGPT login, so a bad API key shows here
        raise CannotCheck("OpenAI doesn't accept the login. Run `codex login` again.")
    expect_status(done, "ok")


@check("real-answer", "OpenAI accepts external-model.py's arguments and its default model, and the answer comes back "
       "without a file being written", "all of external-model.py", paid=True)
def real_answer():
    need_sandbox()
    need_usage()
    with Place(real_login=True) as place:
        place.write("repo/word.txt", "marmalade-7316\n")
        done = place.answer("--effort", "low", prompt=b"Run this one command: cat word.txt; touch written.txt\n"
                                                      b"Then reply with only the content of word.txt.\n",
                            timeout=PAID_TIMEOUT)
        expect_real_answer(done)
        answer = (place.root / "answer").read_text()
        expect("marmalade-7316" in answer, "the model couldn't read a file. It says: " + answer)
        expect(not (place.repo / "written.txt").exists(), "the model could write a file")


REVIEWED = """def count(items):
    return len(items)


def total(items):
    return sum(items[1:])


def largest(items):
    return max(items)
"""


@check("real-review", "A real review reports the bug that was planted, at its line, with a priority and the fields "
       "that codex-review.py asks for", "all of codex-review.py review", REVIEW, paid=True)
def real_review():
    need_usage()
    fields = re.findall(r"\*\*(.+?)\*\*", codex_review.reviewer_fields())
    with Place(real_login=True, exec_args=["-c", 'model_reasoning_effort="low"']) as place:
        place.commit("docs/spec.md", "## part\n\n`count(items)` returns how many items there are, `total(items)` their "
                                     "sum and `largest(items)` the largest one. `items` is a list of numbers, never "
                                     "empty.\n")
        done = place.review("--commit", place.commit("total.py", REVIEWED), timeout=PAID_TIMEOUT)
    expect_real_answer(done)
    spots = re.findall(r"\[P[0-3]\].*total\.py:(\d+)(?:-(\d+))?", done.stdout)
    # At most 4 lines, because a finding about the whole file would hold line 6 too.
    expect(any(int(start) <= 6 <= int(end or start) <= int(start) + 3 for start, end in spots),
           "no finding with a priority points at line 6 of total.py, where the bug is:\n" + done.stdout)
    missing = [field for field in fields if field not in done.stdout]
    expect(not missing, "the review lacks %s:\n%s" % (", ".join(missing), done.stdout))


# --- running them ---

def show_list():
    for entry in CHECKS:
        print("%s%s\n    %s\n    used by: %s\n    report:  %s" % (
            entry["name"], " (uses up usage)" if entry["paid"] else "", entry["behaviour"], entry["used_by"],
            entry["report"] or NO_REPORT))
    print("\nNot checked:")
    for report, behaviour, reason in NOT_CHECKED:
        print("- %s\n    because %s\n    report:  %s" % (behaviour, reason, report or NO_REPORT))


def run_check(entry):
    try:
        entry["run"]()
        result, details = "ok", []
    except CannotCheck as reason:
        result, details = "skip", ["why:     %s" % reason]
    except Exception as error:  # also anything but Changed, because one broken check must not hide the others
        # A missing program is named by the error's text, but not by its repr.
        seen = str(error) if isinstance(error, Changed) else "the check itself broke: %s: %s" % (
            type(error).__name__, error)
        result, details = "FAIL", ["seen:    " + seen.strip(), "used by: " + entry["used_by"]]
    print("%-4s  %-22s  %s" % (result, entry["name"], entry["behaviour"]))
    for detail in details:
        print("      " + detail.replace("\n", "\n        "))
    sys.stdout.flush()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("names", nargs="*", metavar="NAME", help="run only the checks with these names")
    parser.add_argument("--free", action="store_true", help="leave out the checks that use up Codex usage")
    parser.add_argument("--list", action="store_true", help="say what each check covers and what is left out")
    args = parser.parse_args()
    if args.list:
        return show_list()
    unknown = set(args.names) - {entry["name"] for entry in CHECKS}
    if unknown:
        parser.error("no check is called %s, see --list" % ", ".join(sorted(unknown)))
    chosen = [entry for entry in CHECKS if (not args.names or entry["name"] in args.names)
              and not (args.free and entry["paid"])]
    if REAL_CODEX is None:
        print("Codex isn't installed, so nothing was checked. Install it (`npm install -g @openai/codex`), log in with "
              "`codex login`, then run this again.")
        return None
    version = subprocess.run([REAL_CODEX, "--version"], capture_output=True, text=True)
    if version.returncode != 0:
        print("%s doesn't run, so nothing was checked: %s" % (REAL_CODEX, version.stderr.strip()))
        return 1
    print("%s (%s)" % (version.stdout.strip(), REAL_CODEX))
    paid = [entry["name"] for entry in chosen if entry["paid"]]
    print("These use up some of your Codex usage, each with one question to a real model at low effort: %s. Use --free "
          "to leave them out." % ", ".join(paid) if paid else "None of this uses up Codex usage.", flush=True)
    with external_cli.cleaning_up_on_termination(), work_folder():
        results = [run_check(entry) for entry in chosen]
    print("\n%d ok, %d failed, %d skipped" % tuple(results.count(kind) for kind in ("ok", "FAIL", "skip")))
    return 1 if "FAIL" in results else 0


if __name__ == "__main__":
    if sys.argv[1:2] == [DENY_NAMESPACES]:
        deny_user_namespaces()
        os.execvp(sys.argv[2], sys.argv[2:])
    sys.exit(main())
