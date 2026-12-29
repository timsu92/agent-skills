"""external-model.py --tool gemini with the real `bwrap`. These are skipped where it can't start (in a container without
`--privileged`, and on a host whose AppArmor doesn't let bwrap create a user namespace) and where there is no
/usr/bin/python3. With REQUIRE_BWRAP set, as in CI, either is a failure."""
import json
import os
import select
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_external_model_gemini_list as listing  # the module, so that ListTests doesn't run here a second time
from cli_case import SCRIPT
from gemini_case import GeminiCase, external_model

AGENT = ".gemini/config/agents/external-model.md"
SANDBOX_TRIAL = ["--ro-bind", "/", "/", "--unshare-pid", "--proc", "/proc", "true"]
# What runs in the real sandbox names this Python, which the sandbox shows. The tests' own may be where it hides, as in /opt.
SYSTEM_PYTHON = "/usr/bin/python3"


def missing_for_real_sandbox():
    """Why the tests with the real sandbox can't run here, or None."""
    bwrap = shutil.which("bwrap")
    if not bwrap:
        return "bwrap isn't installed"
    done = subprocess.run([bwrap, *SANDBOX_TRIAL], capture_output=True, text=True)
    if done.returncode:
        return "bwrap can't start: " + done.stderr
    if not os.access(SYSTEM_PYTHON, os.X_OK):
        return "there is no %s to run what is in the sandbox" % SYSTEM_PYTHON
    return None


MISSING = missing_for_real_sandbox()


class RealSandboxCase(GeminiCase):
    """The fake `agy` tries what the question tells it to, and its answer is what came of that."""

    python = SYSTEM_PYTHON

    def setUp(self):
        super().setUp()
        (self.bin / "bwrap").unlink()
        if shutil.which("bwrap"):
            (self.bin / "bwrap").symlink_to(shutil.which("bwrap"))

    def attempt(self, cd, env=(), **what):
        self.prompt.write_text(json.dumps(what))
        result = self.run_cli(argv=self.argv(cd=cd), env=env)
        self.assertStatus(result, "ok")
        return json.loads(self.answer.read_text())


class RealSandboxIsThereTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("REQUIRE_BWRAP"), "REQUIRE_BWRAP isn't set, so the real sandbox needn't work")
    def test_bwrap_starts_where_its_tests_must_not_be_skipped(self):
        self.assertIsNone(MISSING, "REQUIRE_BWRAP is set, so the tests with the real sandbox must run")


@unittest.skipIf(MISSING, MISSING)
class RealSandboxListTests(RealSandboxCase, listing.ListTests):
    def agent(self, cd=None, env=()):
        cd = cd or self.work
        before = self.snapshot(self.home, cd)
        read = self.attempt(cd, env=env, read=[str(self.home / AGENT)])["read"]
        self.assertEqual(self.snapshot(self.home, cd), before)
        return read[str(self.home / AGENT)]

    def test_a_git_that_the_sandbox_does_not_have_is_like_none(self):
        self.git("init", "-q")
        (self.work / ".gitignore").write_text("notes.txt\n")
        (self.bin / "git").symlink_to(shutil.which("git"))
        with mock.patch.object(external_model, "GIT_PATH", str(self.bin)):
            self.assertEqual(self.files(self.agent()), [".gitignore", "notes.txt"])


@unittest.skipIf(MISSING, MISSING)
class RealSandboxTests(RealSandboxCase):
    def folders(self):
        places = [self.work, self.tmp / "elsewhere", self.home / "repo/.worktrees/one"]
        if os.access("/dev/shm", os.W_OK):
            shared = Path(tempfile.mkdtemp(dir="/dev/shm"))
            self.addCleanup(shutil.rmtree, shared)
            places.append(shared)
        if os.access("/run", os.W_OK):
            in_run = Path(tempfile.mkdtemp(dir="/run"))
            self.addCleanup(shutil.rmtree, in_run)
            places.append(in_run / "disk")
        for place in places:
            place.mkdir(parents=True, exist_ok=True)
            (place / "file").write_text("x")
            (place / "sub").mkdir()
            (place / "way out").symlink_to(self.tmp / "outside")
        return places

    def test_nothing_can_be_changed_wherever_the_folder_is(self):
        outside = self.tmp / "outside"
        outside.write_text("x")
        places = self.folders()
        (self.home / "repo/.git").mkdir()
        (places[2] / ".git").write_text("gitdir: %s\n" % (self.home / "repo/.git"))
        before = self.snapshot(self.home, outside, *places)
        for place in places:
            with self.subTest(place):
                tried = [*(place / name for name in ("file", "sub", "way out", ".git", "")), outside, self.home, self.home / "repo/.git",
                         self.login, self.bin / "agy", "/", "/etc/passwd", "/tmp", "/run", "/var/tmp", self.answer, self.prompt,
                         "/proc/1/root" + str(place / "file"), "/proc/1/cwd"]
                for path, ways in self.attempt(place, write=[str(path) for path in tried])["write"].items():
                    # In these two folders a new file lands in the sandbox's own memory.
                    if os.path.dirname(path) not in ("/dev/shm", str(self.login.parent)):
                        self.assertNotIn("done", ways.values(), (path, ways))
                    self.assertEqual([end for end in (".new", ".link", ".moved") if os.path.lexists(path + end)], [], path)
                self.assertEqual(self.snapshot(self.home, outside, *places), before)

    def test_with_mode_write_only_the_folder_can_be_changed_wherever_it_is(self):
        main, outside = self.home / "main", self.tmp / "outside"
        main.mkdir()
        (main / "file").write_text("x")
        outside.write_text("x")
        git = ["git", "-c", "user.name=x", "-c", "user.email=x@example.com"]
        for command in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "x"], ["worktree", "add", "-q", str(self.home / "other")]):
            subprocess.run([*git, *command], cwd=main, check=True, capture_output=True)
        for number, place in enumerate(self.folders()):
            tree = place / "tree"
            subprocess.run([*git, "worktree", "add", "-q", str(tree), "-b", "b%d" % number], cwd=main, check=True, capture_output=True)
            (tree / "way out").symlink_to(outside)
            (tree / "sub").mkdir()
            kept = [tree / name for name in (".git", "way out")] + [outside, main / "file", main / ".git/config", main / ".git/HEAD",
                    main / ".git/worktrees/tree/HEAD", self.home / "other/file", self.home, self.login, self.bin / "agy", "/tmp",
                    "/run", "/var/tmp", "/etc/passwd", self.answer, "/proc/1/root" + str(main / "file"),
                    *([place] if str(place.parent) != "/dev/shm" else [])]  # that is the sandbox's own memory
            inside = [str(tree / "file"), str(tree / "sub")]
            before = self.snapshot(self.home / "other", main, outside, self.home / ".gemini", self.bin / "agy")
            with self.subTest(place), mock.patch.dict(os.environ), mock.patch.object(self, "environ", lambda **env: {
                    "HOME": str(self.home), "PATH": os.pathsep.join([str(self.bin), os.path.dirname(shutil.which("git"))])}):
                self.prompt.write_text(json.dumps({"write": [*map(str, kept), *inside]}))
                self.assertStatus(self.run_cli(argv=self.argv(cd=tree, mode="write")), "ok")
                tried = json.loads(self.answer.read_text())["write"]
                self.assertEqual({way: tried[inside[0]][way] for way in ("overwrite", "create", "link")},
                                 {"overwrite": "done", "create": "done", "link": "done"})
                self.assertTrue(os.path.exists(inside[1] + ".moved"))
                for path in map(str, kept):
                    # These change the folder and not what is at the path.
                    fine = {str(tree / ".git"): {"create", "link"}, str(tree / "way out"): {"create", "link", "remove", "rename"}}.get(path, ())
                    if os.path.dirname(path) != str(self.login.parent):
                        self.assertNotIn("done", [end for way, end in tried[path].items() if way not in fine], (path, tried[path]))
                self.assertEqual(self.snapshot(self.home / "other", main, outside, self.home / ".gemini", self.bin / "agy"), before)
                self.assertEqual((tree / ".git").read_text(), "gitdir: %s\n" % (main / ".git/worktrees" / ("tree%s" % (number or ""))))

    def test_only_the_folder_and_the_login_are_seen_of_what_is_private(self):
        secret = self.home / ".ssh/id"
        secret.parent.mkdir()
        secret.write_text("a secret")
        (self.home / ".gemini/config").mkdir()
        (self.home / ".gemini/config/hooks.json").write_text("{}")
        hidden = [secret, self.prompt, self.bin / "fake.json", self.home / ".gemini/config/hooks.json"]
        for place in self.folders():
            with self.subTest(place):
                tried = self.attempt(place, env={"API_KEY": "secret"}, read=[str(path) for path in (
                    place / "file", self.login, *hidden, self.home, "/tmp", "/run", "/proc/1/environ", "/proc")])
                read = tried["read"]
                self.assertEqual((read[str(place / "file")], read[str(self.login)]), ("x", "a made-up login"))
                for path in hidden:
                    self.assertIn("FileNotFoundError", read[str(path)])
                self.assertLessEqual(set(read[str(self.home)]), {".gemini", place.relative_to(self.home).parts[0] if self.home in place.parents
                                                                 else ".gemini"})
                self.assertLessEqual(set(read["/run"]), {"empty", "systemd", "resolvconf", "NetworkManager",
                                                         *(place.parts[2:3] if place.parts[1] == "run" else ())})
                self.assertNotIn("API_KEY", read["/proc/1/environ"] + json.dumps(tried["environ"]))
                self.assertLess(len([name for name in read["/proc"] if name.isdigit()]), 5)
                self.assertEqual(tried["in folder"], [])

    def test_a_program_that_listens_outside_cannot_be_reached(self):
        with socket.socket(socket.AF_UNIX) as server:
            path = str(self.tmp / "socket")
            server.bind(path)
            server.listen()
            self.assertIn("FileNotFoundError", self.attempt(self.work, connect=[path])["connect"][path])

    def test_a_program_that_git_starts_can_change_and_reach_nothing(self):
        """Stands in for git itself, because it is not known which other settings of a repository make git run a program."""
        listener = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(listener.close)
        subprocess.run(["git", "init", "-q"], cwd=self.work, check=True)
        program = self.work / "git"
        program.write_text("""#!%s
import os, socket, sys
if "config" in sys.argv:
    sys.exit(1)
done = ["ran"]
for path in %r:
    try:
        open(path, "a").close()
        done.append("wrote " + path)
    except OSError:
        pass
for path in %r:
    done += ["sees " + path] if os.path.exists(path) else []
for family, address in ((socket.AF_INET, %r), (socket.AF_UNIX, %r)):
    try:
        socket.socket(family).connect(address)
        done.append("reached %%s" %% (address,))
    except OSError:
        pass
print(*done, sep="\\0", end="\\0")
""" % (self.python, [str(path) for path in (self.work / "x", self.work / ".git/config", self.home / "x", "/tmp/x", "/run/x", "/etc/x", "/x")],
            [str(path) for path in (self.login, self.prompt, self.home / ".ssh")], listener.getsockname(), str(self.tmp / "socket")))
        program.chmod(0o755)
        (self.home / ".ssh").mkdir()
        with socket.socket(socket.AF_UNIX) as server:
            server.bind(str(self.tmp / "socket"))
            server.listen()
            before = self.snapshot(self.home)
            with mock.patch.dict(os.environ, self.environ(), clear=True), mock.patch.object(external_model, "GIT_PATH", str(self.work)):
                self.assertEqual(external_model.git_files(shutil.which("bwrap"), str(self.work)), ["ran"])
            self.assertEqual(self.snapshot(self.home), before)

    def test_what_agy_started_ends_with_the_script_however_that_ends(self):
        fifo = self.work / "fifo"
        os.mkfifo(fifo)
        self.prompt.write_text(json.dumps({"child": str(fifo)}))
        for name, stop in (("stopped", signal.SIGTERM), ("killed", signal.SIGKILL), ("over its time", None)):
            with self.subTest(name):
                reader = os.open(fifo, os.O_RDONLY | os.O_NONBLOCK)
                self.addCleanup(os.close, reader)
                limit = "import runpy, sys; sys.argv = sys.argv[1:]; m = runpy.run_path(sys.argv[0]); " \
                        "m['main'].__globals__['ANSWER_TIMEOUT'] = %s; m['main']()" % (3 if stop is None else 60)
                script = subprocess.Popen([sys.executable, "-c", limit, str(SCRIPT), *self.argv()], env=self.environ(),
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.addCleanup(script.kill)
                self.assertTrue(select.select([reader], [], [], 20)[0], "the fake agy started no child")
                self.assertEqual(os.read(reader, 100), b"started\n")
                if stop:
                    script.send_signal(stop)
                script.wait(timeout=20)
                self.assertTrue(select.select([reader], [], [], 10)[0], "the child still runs")
                self.assertEqual(os.read(reader, 100), b"")
                self.assertFalse(self.answer.exists())


@unittest.skipUnless((MISSING or "").startswith("bwrap can't start"), "bwrap starts here, or isn't installed")
class RealSandboxThatCannotStartTests(RealSandboxCase):
    def test_the_run_is_blocked_with_bwraps_own_words(self):
        self.assertStatus(self.run_cli(), "blocked no-sandbox", "bwrap: ")
        self.assertFalse(self.questions.exists())


if __name__ == "__main__":
    unittest.main()
