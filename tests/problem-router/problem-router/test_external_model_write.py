"""external-model.py --mode write, with the fake `codex` and real worktrees. The fake has no sandbox, so what these
tests show is what the script asks for, what it checks before and after a run, and the status it reports. That the real
sandbox holds is checked by real_codex.py and, for Gemini, by
test_external_model_gemini_real_sandbox.py."""
import contextlib
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import tomllib
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_external_model import BWRAP, LIMIT, SCRIPT, ModelCase, command, external_cli, external_model, failure, still_runs
from cli_case import FAKES, MINUTE

IN_CONTAINER = mock.patch.object(external_cli, "CONTAINER_MARKERS", ("/",))
ON_HOST = mock.patch.multiple(external_cli, CONTAINER_MARKERS=(), SYSTEMD_CONTAINER="/nonexistent")


class WriteCase(ModelCase):
    def setUp(self):
        super().setUp()
        # Not in setUp's own temporary folder by its given name, which may hold a link.
        self.main, self.work = Path(os.path.realpath(self.tmp), "main"), Path(os.path.realpath(self.tmp), "tree")
        self.repository(self.main, "code.py", "tools/clean.sh", "hooks/readme")
        self.git("worktree", "add", "-q", str(self.work), "-b", "work", cwd=self.main)
        ON_HOST.start()
        self.addCleanup(ON_HOST.stop)
        no_host_files = mock.patch.object(external_model, "HOST_FILES", str(self.tmp / "no host files"))
        no_host_files.start()
        self.addCleanup(no_host_files.stop)

    def git(self, *argv, cwd=None):
        return subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@example.com", "-c", "protocol.file.allow=always", *argv],
                              cwd=cwd or self.work, check=True, capture_output=True, text=True, env={**os.environ, "HOME": str(self.home)}).stdout

    def repository(self, folder, *names):
        for name in names:
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_text("x\n")
        self.git("init", "-q", "-b", "main", cwd=folder)
        self.git("add", "-A", cwd=folder)
        self.git("commit", "-qm", "x", cwd=folder)
        return folder

    def argv(self, tool="codex", mode="write", **more):
        return super().argv(tool=tool, mode=mode, **more)

    def environ(self, installed=True, **env):
        environ = super().environ(installed, **{"FAKE_CODEX_EXEC_TEXT": "NO CHANGES NEEDED", **env})
        # The script reads git's settings, and the folder with the fake has no git.
        return {**environ, "PATH": os.pathsep.join([environ["PATH"], os.path.dirname(shutil.which("git"))])} if installed else environ

    def instructions(self, call):
        found = [value for flag, value in zip(call, call[1:]) if flag == "-c" and value.startswith("developer_instructions=")]
        self.assertEqual(len(found), 1, call)
        return tomllib.loads(found[0])["developer_instructions"]


class AccessTests(WriteCase):
    ONLY_THE_FOLDER = {"writable_roots": [], "network_access": False, "exclude_slash_tmp": True, "exclude_tmpdir_env_var": True}

    def settings(self, call):
        """What the -c arguments of `call` set, as one TOML file would."""
        found = {}
        for flag, value in zip(call, call[1:]):
            if flag == "-c":
                for name, inner in tomllib.loads(value).items():
                    found[name] = {**found[name], **inner} if isinstance(inner, dict) and name in found else inner
        return found

    def test_codex_may_write_only_in_the_folder_and_every_way_around_the_sandbox_is_closed(self):
        for in_container in (False, True):
            with self.subTest(in_container=in_container), mock.patch.object(external_cli, "CONTAINER_MARKERS", ("/",) if in_container else ()):
                result = self.run_cli()
                self.assertStatus(result, "ok")
                call = self.exec_call(result)
                pairs = list(zip(call, call[1:]))
                self.assertIn(("--sandbox", "workspace-write"), pairs)
                self.assertIn("--cd=%s" % self.work, call)
                settings = self.settings(call)
                self.assertEqual(settings["sandbox_workspace_write"], self.ONLY_THE_FOLDER)
                self.assertEqual(settings["shell_environment_policy"], {"set": {"TMPDIR": "/dev/shm", "TMPPREFIX": "/dev/shm/zsh"}})
                self.assertEqual((settings["approval_policy"], settings["approvals_reviewer"], settings["notify"]), ("never", "user", []))
                for feature in ("hooks", "apps", "plugins", "image_generation"):
                    self.assertIn(("--disable", feature), pairs)
                self.assertTrue({"--ignore-user-config", "--ignore-rules"} < set(call))
                self.assertFalse([arg for arg in call if "bypass" in arg or arg.startswith("--add-dir")])

    def test_the_sandbox_that_is_tried_first_is_the_one_that_the_run_gets(self):
        result = self.run_cli()
        probe = next(call for call in result.calls if call[0] == "sandbox")
        settings = self.settings(probe[:probe.index("--")])
        self.assertEqual(settings.pop("sandbox_mode"), "workspace-write")
        run = self.settings(self.exec_call(result))
        self.assertEqual(settings, {name: run[name] for name in ("sandbox_workspace_write", "shell_environment_policy")})
        tried = probe[probe.index("--") + 1:]
        for kept in ("/", "/tmp", self.home, self.work.parent, self.work / ".git", self.main / ".git", self.main / ".git/worktrees/tree"):
            self.assertIn(str(kept), tried)

    def probe(self, *kept, cwd, tmpdir, outside="none"):
        done = subprocess.run([sys.executable, "-I", "-c", external_model.WRITE_PROBE, outside, *map(str, kept)], cwd=cwd,
                              env={**os.environ, "TMPDIR": str(tmpdir)}, capture_output=True, text=True)
        return done.returncode, done.stderr

    @unittest.skipIf(os.geteuid() == 0, "root can write anywhere")
    def test_a_sandbox_that_lets_a_command_write_elsewhere_or_not_at_all_does_not_pass(self):
        closed, writable = self.tmp / "closed", self.tmp / "open"
        closed.mkdir(0o555)
        writable.mkdir()
        self.assertEqual(self.probe(closed, "/nonexistent", cwd=self.work, tmpdir=writable), (0, ""))
        for name, said, options in (("elsewhere", "can write to %s" % writable, {"kept": [closed, writable], "cwd": self.work, "tmpdir": writable}),
                                    ("not there", "can't write to %s" % closed, {"kept": [], "cwd": closed, "tmpdir": writable}),
                                    ("no TMPDIR", "can't write to %s" % closed, {"kept": [], "cwd": self.work, "tmpdir": closed}),
                                    ("TMPDIR of the machine", "no temporary folder of its own",
                                     {"kept": [], "cwd": self.work, "tmpdir": writable, "outside": str(writable.stat().st_dev)})):
            with self.subTest(name):
                code, err = self.probe(*options.pop("kept"), **options)
                self.assertEqual(code, 1)
                self.assertIn(said, err)

    def test_without_a_sandbox_nothing_is_written_except_in_a_container(self):
        no_sandbox = {"FAKE_CODEX_SANDBOX_EXIT": "1", "FAKE_CODEX_SANDBOX_STDERR": BWRAP}
        result = self.run_cli(**no_sandbox)
        self.assertStatus(result, "blocked no-sandbox")
        self.assertEqual(self.execs(result), [])
        self.assertIn(BWRAP.strip(), result.err)
        with IN_CONTAINER:
            result = self.run_cli(**no_sandbox)
            self.assertStatus(result, "ok")
            call = self.exec_call(result)
            self.assertIn("--dangerously-bypass-approvals-and-sandbox", call)
            self.assertNotIn("--sandbox", call)
            self.assertIn(("--disable", "hooks"), list(zip(call, call[1:])))
            told, sandboxed = self.instructions(call), self.instructions(self.exec_call(self.run_cli()))
            self.assertIn("Change files only in the folder that you start in", told)
            for untrue in ("read-only", "no network", "empty again"):
                self.assertNotIn(untrue, told)
                self.assertIn(untrue, sandboxed)
            with self.subTest("a container that shares the host's files"), mock.patch.object(external_model, "HOST_FILES", str(self.tmp)):
                result = self.run_cli(**no_sandbox)
                self.assertStatus(result, "blocked no-sandbox")
                self.assertEqual(self.execs(result), [])

    def test_a_run_without_the_sandbox_says_so_once_whatever_the_status(self):
        no_sandbox = {"FAKE_CODEX_SANDBOX_EXIT": "1", "FAKE_CODEX_SANDBOX_STDERR": BWRAP}
        said = "external-model.py: codex ran without its sandbox"
        with IN_CONTAINER:
            for status, steps in (("ok", ({"text": "Shall I begin?"}, {"text": "done"})),
                                  ("skipped error", ({"exit": 1},)),
                                  ("partial error", ({"exit": 1, "sh": "echo > new"},)),
                                  ("unsafe git", ({"sh": "mkdir -p a/.git"},))):
                with self.subTest(status):
                    result = self.run_steps(*steps, **no_sandbox)
                    self.assertStatus(result, status)
                    self.assertEqual(len(self.execs(result)), 2 if status == "ok" else 1)
                    self.assertTrue(result.err.startswith(said), result.err)
                    self.assertEqual(result.err.count(said), 1)
                    subprocess.run("rm -rf new a", shell=True, cwd=self.work, check=True)
        result = self.run_cli()
        self.assertStatus(result, "ok")
        self.assertNotIn("without its sandbox", result.err)

    def test_a_machine_that_widens_or_narrows_the_sandbox_blocks_the_run(self):
        table = "sandbox_workspace_write."
        for text, ok in (('sandbox_mode = "workspace-write"', True), ('sandbox_mode = "read-only"', False), (table + 'writable_roots = ["/srv"]', False),
                         (table + "writable_roots = []", True), (table + "network_access = true", False), (table + "network_access = false", True),
                         (table + "exclude_slash_tmp = false", False), (table + "exclude_slash_tmp = true", True),
                         (table + "exclude_tmpdir_env_var = false", False), (table + "made_up = 1", False),
                         ('allowed_sandbox_modes = ["read-only"]', False), ('allowed_sandbox_modes = ["read-only", "workspace-write"]', True)):
            for name in ("managed_config.toml", "requirements.toml"):
                with self.subTest(name, text=text):
                    self.machine.mkdir(exist_ok=True)
                    (self.machine / name).write_text(text)
                    result = self.run_cli()
                    self.assertStatus(result, "ok" if ok else "blocked machine-settings")
                    self.assertEqual(len(self.execs(result)), ok)
                    (self.machine / name).unlink()
        # The command line wins over this file.
        (self.machine / "config.toml").write_text('sandbox_mode = "read-only"\n[sandbox_workspace_write]\nwritable_roots = ["/"]\nnetwork_access = true\n')
        self.assertStatus(self.run_cli(), "ok")


class FolderTests(WriteCase):
    def assertRefused(self, cd, *said):
        self.assertUsageError(self.run_cli(argv=self.argv(cd=cd)), "--cd", *said)
        self.assertFalse(self.answer.exists())

    def test_what_is_no_worktree_of_its_own_is_a_usage_error(self):
        plain, apart = self.tmp / "plain", self.tmp / "apart"
        plain.mkdir()
        self.git("clone", "-q", "--separate-git-dir", str(self.tmp / "data"), str(self.main), str(apart))
        self.git("submodule", "add", "-q", str(self.main), "vendor")
        (self.work / "folder").mkdir()
        (self.tmp / "nul").mkdir()
        (self.tmp / "nul/.git").write_text("gitdir: /a\0b")
        for cd, said in ((self.main, "main checkout"), (plain, "not the top folder"), (self.work / "folder", "not the top folder"),
                         (self.work / "vendor", "submodule"), (apart, "`git worktree add` didn't make"), (self.tmp / "nul", "didn't make")):
            for tool in ("codex", "gemini"):
                with self.subTest(cd, tool=tool):
                    self.assertUsageError(self.run_cli(argv=self.argv(cd=cd, tool=tool)), "--cd", said, "git worktree add")
                    self.assertFalse(self.answer.exists())

    def test_a_worktree_that_holds_something_else_that_must_stay_as_it_is_is_a_usage_error(self):
        inner = self.work / "trees/inner"
        self.git("worktree", "add", "-q", str(inner))
        self.assertRefused(self.work, "another checkout", str(inner))
        self.assertStatus(self.run_cli(argv=self.argv(cd=inner)), "ok")
        shutil.rmtree(inner)
        self.assertStatus(self.run_cli(), "ok")  # git still has it in its list
        (self.work / "home").mkdir()
        with mock.patch.object(self, "home", self.work / "home"):
            self.assertRefused(self.work, "the home folder")
        moved = self.work / "main"
        self.main.rename(moved)
        (self.work / ".git").write_text("gitdir: %s\n" % (moved / ".git/worktrees/tree"))
        self.assertRefused(self.work, "git's own data")

    def test_a_worktree_with_changes_or_reached_through_a_link_or_with_the_question_in_it_is_fine(self):
        (self.work / "code.py").write_text("changed\n")
        (self.work / "new").write_text("x")
        question, link = self.work / "question.md", self.tmp / "link"
        question.write_text("a question\n")
        link.symlink_to(self.work)
        result = self.run_cli(argv=self.argv(cd=link, prompt=question))
        self.assertStatus(result, "ok")
        self.assertIn("--cd=%s" % self.work, self.exec_call(result))

    def test_an_answer_that_would_land_in_the_worktree_is_a_usage_error(self):
        outside, into = self.tmp / "outside", self.tmp / "into"
        outside.mkdir()
        (self.work / "way out").symlink_to(outside)
        into.symlink_to(self.work)
        for out in (self.work / "answer.md", self.work / "tools/answer.md", into / "answer.md", into / "tools/../answer.md"):
            with self.subTest(out):
                self.assertUsageError(self.run_cli(argv=self.argv(out=out)), "--out", "in --cd")

    def test_a_slash_at_the_end_of_out_is_dropped_here_too(self):
        self.assertStatus(self.run_cli(argv=self.argv(out="%s/" % self.answer)), "ok")

    def test_the_answer_goes_where_out_led_to_before_the_run(self):
        """The model can change where a link in the worktree leads."""
        outside, victim = self.tmp / "outside", self.tmp / "victim"
        for folder in (outside, victim):
            folder.mkdir()
        (self.work / "way out").symlink_to(outside)
        self.answer = outside / "answer.md"
        result = self.run_cli(argv=self.argv(out=self.work / "way out/answer.md"), FAKE_CODEX_EXEC_SEQUENCE=json.dumps(
            [{"text": "x", "sh": "rm 'way out'; ln -s '%s' 'way out'" % victim}]))
        self.assertStatus(result, "ok")
        self.assertEqual(os.listdir(victim), [])

    def test_a_folder_where_git_does_not_work_is_skipped_error(self):
        no_git = self.tmp / "no git"  # the fake codex and the Python that runs it, and nothing else
        no_git.mkdir()
        (no_git / "codex").symlink_to(FAKES / "codex")
        (no_git / "python3").symlink_to(sys.executable)
        result = self.run_cli(installed=False, PATH=str(no_git))
        self.assertStatus(result, "skipped error", "No such file or directory: 'git'")
        self.assertEqual(self.execs(result), [])
        (self.main / ".git/config").write_text("[broken")
        result = self.run_cli()
        self.assertStatus(result, "skipped error")
        self.assertIn("git config", result.err)
        self.assertEqual(self.execs(result), [])


class HalfwayTests(WriteCase):
    def test_a_run_that_ended_early_is_partial_only_when_it_changed_something(self):
        limited = {"exit": 1, "stdout": failure(LIMIT)}
        for reason, step in (("error", {"exit": 1}), ("error", {"text": ""}), ("rate-limited", limited),
                             ("timeout", {"sleep": 30}), ("no-sandbox", {"stdout": command(BWRAP, 1)})):
            for number, script in enumerate(("echo y > new", "echo y >> code.py", "rm code.py", "chmod +x code.py", "mkdir empty")):
                if number and reason != "error":
                    continue
                with self.subTest(reason, sh=script), mock.patch.object(external_model, "ANSWER_TIMEOUT", 1.0 if reason == "timeout" else 60):
                    self.assertStatus(self.run_steps({"text": "x", **step, "sh": script}), "partial " + reason)
                    self.git("checkout", "-q", ".")
                    self.git("clean", "-qfdx")
            with self.subTest(reason, sh=None), mock.patch.object(external_model, "ANSWER_TIMEOUT", 1.0 if reason == "timeout" else 60):
                self.assertStatus(self.run_steps({"text": "x", **step, "sh": "cat code.py; echo > x; rm x"}),
                                  ("blocked " if reason == "no-sandbox" else "skipped ") + reason)

    def run_limited(self, *steps):
        now = time.time()
        with mock.patch.object(external_cli, "RETRY_MARGIN", 0):
            return self.run_steps(*steps, FAKE_CODEX_RATE_LIMITS=json.dumps({"rateLimits": {"primary": {"usedPercent": 100, "resetsAt": now - 1}}}))

    def test_after_a_usage_limit_the_model_is_told_what_it_has_changed_so_far(self):
        cut_off = {"exit": 1, "stdout": failure(LIMIT), "sh": "echo y > tools/new; echo y >> code.py; echo y > \"$(printf 'two\\nlines')\""}
        result = self.run_limited(cut_off, {"text": "done"})
        self.assertStatus(result, "ok")
        first, second = map(self.instructions, self.execs(result))
        self.assertNotIn("cut off", first)
        self.assertTrue(second.endswith("cut off after it had changed files. Look at these first, and go on from there instead of "
                                        'starting over:\ncode.py\n"two\\nlines"\ntools/new'), second)
        self.assertEqual(result.prompts, ["a question\n"] * 2)
        result = self.run_limited({**cut_off, "sh": "true"}, {"text": "done NO CHANGES NEEDED"})
        self.assertNotIn("cut off", self.instructions(self.execs(result)[1]))

    def test_a_long_list_of_changes_is_cut(self):
        cut_off = {"exit": 1, "stdout": failure(LIMIT), "sh": "for i in $(seq 300); do echo > deep-$i; done; mkdir a; echo > a/b"}
        result = self.run_limited(cut_off, {"text": "done"})
        told = self.instructions(self.execs(result)[1])
        self.assertEqual(told.count("deep-"), 100)
        self.assertNotIn("a/b", told)

    def told_after_a_limit(self, script):
        """The names that the second run is told have been changed, after `script` and a new file deep in the worktree."""
        script += "; mkdir -p src/a/b; echo > src/a/b/deep.py"
        result = self.run_limited({"exit": 1, "stdout": failure(LIMIT), "sh": script}, {"text": "done"})
        return self.instructions(self.execs(result)[1]).partition("instead of starting over:\n")[2].split("\n")

    def test_many_ignored_files_do_not_push_the_others_off_the_list(self):
        (self.main / ".git/info/exclude").write_text("venv/\ndist/\n__pycache__/\n")
        many = "for i in $(seq 100 249); do echo > %s/$i; done"
        cached = "; mkdir -p tools/__pycache__; echo > tools/__pycache__/x"
        with self.subTest("a new folder that holds a cache too"):
            script = "mkdir -p venv/__pycache__; echo > venv/__pycache__/x; " + many % "venv" + cached
            self.assertEqual(self.told_after_a_limit(script), ["src/a/b/deep.py", "venv/"])
            self.git("clean", "-qfdx")
        with self.subTest("a folder that was there"):
            (self.work / "dist").mkdir()
            (self.work / "dist/old").write_text("x")
            told = self.told_after_a_limit(many % "dist" + cached)
            self.assertEqual(told, ["src/a/b/deep.py", *("dist/%d" % i for i in range(100, 199)), "and 51 more that are not listed"])

    def test_the_list_says_how_many_are_left_out_when_git_cannot_tell_what_it_ignores(self):
        (self.main / ".git/info/exclude").write_text("venv/\n")
        index = self.main / ".git/worktrees/tree/index"
        told = self.told_after_a_limit("mkdir venv; for i in $(seq 100 249); do echo > venv/$i; done; echo junk > '%s'" % index)
        self.assertEqual((len(told), told[-1]), (101, "and 51 more that are not listed"))

    def test_a_second_run_that_is_cut_off_too_is_partial(self):
        result = self.run_limited({"exit": 1, "stdout": failure(LIMIT), "sh": "echo > new"}, {"exit": 1})
        self.assertStatus(result, "partial error")

    def test_an_answer_that_cannot_be_saved_does_not_hide_what_was_changed(self):
        for script, status in (("echo > new", "partial error"), ("true", "skipped error")):
            with self.subTest(script):
                self.answer = self.tmp / "answers/answer.md"
                self.answer.parent.mkdir()
                result = self.run_steps({"text": "done NO CHANGES NEEDED", "sh": script + "; rmdir '%s'" % self.answer.parent})
                self.assertStatus(result, status)
                self.assertIn("could not write --out", result.err)

    def test_stopping_the_script_stops_codex_however_it_is_stopped(self):
        for how in (signal.SIGTERM, signal.SIGKILL):
            with self.subTest(how):
                for leftover in (self.stdin, self.pidfile):
                    leftover.unlink(missing_ok=True)
                script = subprocess.Popen([sys.executable, str(SCRIPT), *self.argv()], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                          env=self.environ(FAKE_CODEX_EXEC_SLEEP="60"))
                self.addCleanup(script.stdout.close)
                self.addCleanup(script.kill)
                deadline = time.monotonic() + 30
                while not self.stdin.exists() and time.monotonic() < deadline:
                    time.sleep(0.02)
                script.send_signal(how)
                script.wait(timeout=30)
                self.assertEqual(script.stdout.read(), b"")
                self.assertFalse(self.answer.exists())
                deadline = time.monotonic() + 5
                while time.monotonic() < deadline and any(map(still_runs, self.pidfile.read_text().split())):
                    time.sleep(0.02)
                self.assertLess(time.monotonic(), deadline, "codex still runs")


class BeginTests(WriteCase):
    ASKS = {"text": "I would change code.py. Shall I begin?"}

    def both(self, first, second):
        """What --out holds after the model was told to begin."""
        return b"%s\n\n===== external-model.py: no file was changed with the answer above, so the model was told to begin. " \
               b"Its second answer follows. =====\n\n%s" % (first.encode(), second.encode())

    def ignore(self, *patterns):
        (self.main / ".git/info/exclude").write_text("".join(pattern + "\n" for pattern in patterns))

    def test_both_answers_are_kept_byte_for_byte_when_the_model_is_told_to_begin(self):
        first = "- I found X in code.py.\r\nShall I fix it?\n\n"
        for second, script in (("NO CHANGES NEEDED", "true"), ("fixed it\n", "echo y >> code.py")):
            with self.subTest(second):
                self.assertStatus(self.run_steps({"text": first}, {"text": second, "sh": script}), "ok")
                self.assertEqual(self.answer.read_bytes(), self.both(first, second))
                self.git("checkout", "-q", ".")

    def test_a_change_to_a_file_that_git_ignores_is_a_beginning(self):
        self.ignore("installed/")
        package = self.work / "installed/package.js"
        package.parent.mkdir()
        for script, left in (("echo y >> installed/package.js", "x\ny\n"), ("echo y > installed/package.js", "y\n"),
                             ("echo y > installed/new", "x\n"), ("rm installed/package.js", None)):
            with self.subTest(script):
                package.parent.mkdir(exist_ok=True)
                package.write_text("x\n")
                result = self.run_steps({"text": "done", "sh": script})
                self.assertStatus(result, "ok")
                self.assertEqual(len(self.execs(result)), 1)
                self.assertEqual(self.answer.read_text(), "done")
                self.assertEqual(package.read_text() if package.exists() else None, left)
                self.assertIn("installed/", result.err)
                self.git("clean", "-qfdx")

    def test_what_running_the_tests_leaves_behind_is_no_beginning(self):
        caches = ("__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache")
        for ignored in (True, False):
            for cache in caches:
                for folder in (cache, "tools/%s/deep" % cache, "made/anew/%s" % cache):
                    with self.subTest(folder, ignored=ignored):
                        self.ignore(*(caches if ignored else ()))
                        script = "mkdir -p %s; echo > %s/x" % (folder, folder)
                        result = self.run_steps({**self.ASKS, "sh": script}, {"text": "done", "sh": "echo > new"})
                        self.assertStatus(result, "ok")
                        self.assertEqual(len(self.execs(result)), 2)
                        if ignored:  # but the caller still hears of it
                            self.assertIn("made/" if folder.startswith("made/") else cache, result.err)
                        self.git("clean", "-qfdx")

    def test_when_git_cannot_tell_what_it_ignores_any_change_is_a_beginning(self):
        index = self.main / ".git/worktrees/tree/index"
        kept = index.read_bytes()
        for script, runs in (("mkdir -p __pycache__; echo > __pycache__/x", 1), ("true", 2)):
            with self.subTest(script):
                index.write_bytes(kept)
                result = self.run_steps({"text": "done", "sh": "%s; echo junk > '%s'" % (script, index)}, {"text": "again"})
                self.assertStatus(result, "ok", *(["can't tell all changed files"] if runs == 1 else []))
                self.assertEqual(len(self.execs(result)), runs)
                index.write_bytes(kept)
                self.git("clean", "-qfdx")

    def test_after_a_usage_limit_the_model_is_told_of_the_ignored_files_it_changed(self):
        self.ignore("installed/", "__pycache__/")
        (self.work / "installed").mkdir()
        (self.work / "installed/package.js").write_text("x\n")
        script = "echo y >> installed/package.js; mkdir __pycache__; echo > __pycache__/x"
        past = {"FAKE_CODEX_RATE_LIMITS": json.dumps({"rateLimits": {"primary": {"usedPercent": 100, "resetsAt": 1}}})}
        result = self.run_steps({"exit": 1, "stdout": failure(LIMIT), "sh": script}, {"text": "done"}, **past)
        self.assertStatus(result, "ok")
        self.assertTrue(self.instructions(self.execs(result)[1]).endswith("instead of starting over:\ninstalled/package.js"))

    def test_a_model_that_only_asks_whether_to_begin_is_told_to_begin(self):
        result = self.run_steps(self.ASKS, {"text": "changed it", "sh": "echo y >> code.py"})
        self.assertStatus(result, "ok")
        self.assertEqual(self.answer.read_bytes(), self.both(self.ASKS["text"], "changed it"))
        first, second = map(self.instructions, self.execs(result))
        self.assertIn("don't ask whether to begin", first)
        self.assertNotIn("this is it", first)
        self.assertIn("without a changed file, apart from the caches that running tests leaves", second)
        self.assertIn("If you were waiting for a go-ahead, this is it", second)
        self.assertEqual(result.prompts, ["a question\n"] * 2)
        self.assertEqual([call[call.index("--sandbox") + 1] for call in self.execs(result)], ["workspace-write"] * 2)

    def test_what_changes_only_gits_own_data_is_no_beginning_and_a_cache_is_still_a_change(self):
        self.repository(self.work / "nested", "x")
        self.assertEqual(len(self.execs(self.run_steps({**self.ASKS, "sh": "echo x > nested/.git/COMMIT_EDITMSG"}))), 2)
        # A run that failed says so.
        self.assertStatus(self.run_steps({"exit": 1, "sh": "mkdir __pycache__; echo x > __pycache__/y.pyc"}), "partial error")

    def test_it_is_told_so_only_once(self):
        result = self.run_steps(self.ASKS, {"text": "Shall I really?"})
        self.assertStatus(result, "ok")
        self.assertEqual(len(self.execs(result)), 2)
        self.assertEqual(self.answer.read_bytes(), self.both(self.ASKS["text"], "Shall I really?"))

    def test_a_model_that_changed_something_or_says_that_nothing_needs_to_change_is_not_sent_back(self):
        for step in ({**self.ASKS, "sh": "echo y >> code.py"}, {"text": "It is right already.\n\nNO CHANGES NEEDED"},
                     {"text": "Fine as it is.\n**NO CHANGES NEEDED.**\n"}):
            with self.subTest(step):
                result = self.run_steps(step)
                self.assertStatus(result, "ok")
                self.assertEqual(len(self.execs(result)), 1)
                self.assertEqual(self.answer.read_text(), step["text"])
                self.git("checkout", "-q", ".")

    def test_it_is_not_sent_back_when_too_little_time_is_left_or_when_the_run_failed(self):
        with mock.patch.object(external_model, "TOTAL_LIMIT", 9 * MINUTE):
            self.assertEqual(len(self.execs(self.run_steps(self.ASKS))), 1)
        self.assertEqual(len(self.execs(self.run_steps({"exit": 1}))), 1)

    def test_the_first_answer_stays_when_the_model_changes_nothing_and_fails_after_that(self):
        left = {"sh": "mkdir -p .pytest_cache; echo '*' > .pytest_cache/.gitignore"}
        for step, reason in (({"exit": 1}, "skipped error"), ({"stdout": command(BWRAP, 1), "text": "x"}, "blocked no-sandbox"),
                             ({"exit": 1, **left}, "skipped error")):
            with self.subTest(step):
                result = self.run_steps(self.ASKS, step)
                self.assertStatus(result, "ok")
                self.assertEqual(len(self.execs(result)), 2)
                self.assertEqual(self.answer.read_text(), self.ASKS["text"])
                self.assertIn("that run ended as `%s`" % reason, result.err)
        for script in ("echo > new", "echo x > .gitignore; echo > installed", "mkdir .cache; echo '*' > .cache/.gitignore"):
            with self.subTest(script):
                self.assertStatus(self.run_steps(self.ASKS, {"exit": 1, "sh": script}), "partial error")
                self.git("clean", "-qfdx")
        self.git("clean", "-qfdx")
        self.assertStatus(self.run_steps(self.ASKS, {"exit": 1, "sh": "mkdir -p a/.git"}), "unsafe git")

    def test_a_usage_limit_after_that_is_waited_for_and_the_model_is_told_to_begin_again(self):
        past = {"FAKE_CODEX_RATE_LIMITS": json.dumps({"rateLimits": {"primary": {"usedPercent": 100, "resetsAt": 1}}})}
        result = self.run_steps(self.ASKS, {"exit": 1, "stdout": failure(LIMIT)}, {"text": "changed it", "sh": "echo > new"}, **past)
        self.assertStatus(result, "ok")
        self.assertEqual(self.answer.read_bytes(), self.both(self.ASKS["text"], "changed it"))
        self.assertIn("this is it", self.instructions(self.execs(result)[2]))

    def test_an_answer_that_changes_nothing_is_what_answer_mode_asks_for(self):
        result = self.run_cli(argv=self.argv(mode="answer"), FAKE_CODEX_EXEC_SEQUENCE=json.dumps([self.ASKS]))
        self.assertStatus(result, "ok")
        self.assertIn(("--sandbox", "read-only"), list(zip(self.exec_call(result), self.exec_call(result)[1:])))


class GitDataTests(WriteCase):
    def assertUnsafe(self, script, *named, **options):
        with self.subTest(script):
            result = self.run_steps({"text": "done", "sh": script}, {"text": "a second run"}, **options)
            self.assertStatus(result, "unsafe git")
            self.assertEqual(len(self.execs(result)), 1)
            for words in named:
                self.assertIn(words + "\n", result.err + "\n")
            return result

    def assertSafe(self, script, **options):
        with self.subTest(script):
            result = self.run_steps({"text": "done", "sh": script}, **options)
            self.assertStatus(result, "ok")
            return result

    def clean(self):
        subprocess.run("find . -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +", shell=True, cwd=self.work, check=True)
        self.git("checkout", "-q", ".")

    def test_new_data_for_git_is_found_wherever_it_is(self):
        for script, found in (("mkdir -p a/b/.git", "a/b/.git"), ("mkdir a; echo 'gitdir: ../data' > a/.git", "a/.git"),
                              ("mkdir a; ln -s /nowhere a/.git", "a/.git"), ("mkdir -p a/objects a/refs; echo x > a/HEAD", "a"),
                              ("mkdir a; echo x > a/HEAD; echo ../b > a/commondir", "a"), ("mkdir -p '.x/ y/.git'", ".x/ y/.git")):
            self.assertUnsafe(script, "new: %s" % (self.work / found))
            self.clean()

    def test_it_is_found_in_what_git_ignores(self):
        (self.main / ".git/info/exclude").write_text("ignored\n")
        self.assertUnsafe("mkdir -p ignored/.git", "new: %s" % (self.work / "ignored/.git"))

    def test_what_only_looks_a_bit_like_it_is_fine(self):
        self.assertSafe("mkdir -p .github/workflows a/objects b/refs git; echo x > .gitignore; echo x > a/HEAD; echo x > .gitmodules; "
                        "echo x > .gitattributes; ln -s /etc c")

    def test_a_submodule_that_was_there_is_fine_until_it_is_changed(self):
        self.git("submodule", "add", "-q", str(self.main), "vendor")
        self.assertSafe("git status; git -C vendor status; echo y >> vendor/code.py; echo y > vendor/new")
        self.assertUnsafe("echo 'gitdir: ../data' > vendor/.git", "changed: %s" % (self.work / "vendor/.git"))

    def test_a_repository_that_was_in_the_worktree_is_fine_until_what_git_runs_from_it_is_changed(self):
        nested, bare = self.work / "nested", self.work / "bare"
        self.repository(nested, "x")
        self.git("submodule", "add", "-q", str(self.main), "objects", cwd=nested)
        self.git("clone", "-q", "--bare", str(self.main), str(bare))
        self.assertSafe("cd nested; echo y > y; git add y; git -c user.name=x -c user.email=x@example.com commit -qm y; git checkout -qb z; git gc -q; git status")
        for name, script in (("nested/.git/config", "echo >> $0"), ("nested/.git/hooks/post-index-change", "echo > $0"), ("nested/.git/new", "mkdir $0"),
                             ("nested/.git/hooks/index", "echo > $0"),
                             ("nested/.git/modules/objects/config", "echo >> $0"),
                             ("nested/.git/modules/objects/config", "echo >> $0; echo > nested/.git/modules/HEAD"),
                             ("nested/.git/objects/../info/attributes", "echo > $0"), ("bare/config", "echo >> $0")):
            self.assertUnsafe("sh -c '%s' %s" % (script, name), "changed: %s" % os.path.normpath(self.work / name))
        self.assertUnsafe("mv nested/.git away", "gone: %s" % (self.work / "nested/.git"))

    def test_a_change_that_puts_the_old_time_back_is_noticed(self):
        self.repository(self.work / "nested", "x")
        config = self.work / "nested/.git/config"
        self.assertUnsafe("touch -r {0} stamp; dd if=/dev/zero of={0} bs=1 count=1 conv=notrunc 2>/dev/null; touch -r stamp {0}".format(config),
                          "changed: %s" % config)

    def test_what_somebody_else_does_in_the_repository_is_fine_and_what_git_could_run_is_not(self):
        nested = self.repository(self.work / "nested", "x") / ".git"
        usual = ("MERGE_HEAD", "MERGE_MSG", "MERGE_MODE", "AUTO_MERGE", "CHERRY_PICK_HEAD", "REVERT_HEAD", "BISECT_LOG", "shallow",
                 "index.lock", "config.lock", "packed-refs.lock", "gc.pid")
        for data in (nested, self.main / ".git"):
            with IN_CONTAINER:
                self.assertSafe("cd '%s'; for name in %s; do echo x > $name; done" % (data, " ".join(usual)), FAKE_CODEX_SANDBOX_EXIT="1")
                for script in ("mkdir -p rebase-merge; echo 'exec x' > rebase-merge/git-rebase-todo", "mkdir modules.lock", "echo > hooks/index.lock"):
                    self.assertUnsafe("cd '%s'; %s" % (data, script), FAKE_CODEX_SANDBOX_EXIT="1")
                    subprocess.run("rm -rf rebase-merge modules.lock hooks/index.lock", shell=True, cwd=data, check=True)

    def test_a_long_list_of_dangers_is_cut_and_still_has_one_of_each_kind(self):
        self.git("config", "core.hooksPath", "hooks")
        # A new repository comes first in the list, and the file that git's settings name comes after all of them.
        result = self.assertUnsafe("for i in $(seq 10 59); do mkdir -p $i/.git; done; echo y >> hooks/readme",
                                   "named in git's settings, and changed: %s" % (self.work / "hooks/readme"))
        lines = result.err.partition("because of these:\n")[2].splitlines()
        self.assertEqual(lines[:-2], ["new: %s" % (self.work / str(number) / ".git") for number in range(10, 29)])
        self.assertEqual((len(lines), lines[-1]), (21, "and 31 more that are not listed"))

    def test_a_cut_list_of_dangers_still_shows_that_the_main_checkout_was_changed(self):
        tree = self.main.parent / "main-wt"  # its paths come before those of main/.git
        self.git("worktree", "add", "-q", str(tree), "-b", "second", cwd=self.main)
        self.repository(tree / "nested", "x")
        with IN_CONTAINER:
            result = self.assertUnsafe("for i in $(seq 30); do echo x > nested/.git/new$i; done; echo >> '%s/.git/config'" % self.main,
                                       "changed: %s" % (self.main / ".git/config"), argv=self.argv(cd=tree), FAKE_CODEX_SANDBOX_EXIT="1")
        lines = result.err.partition("because of these:\n")[2].splitlines()
        self.assertEqual((len(lines), lines[-1]), (21, "and 11 more that are not listed"))

    def test_a_path_with_a_line_break_stays_on_one_line(self):
        self.assertUnsafe("mkdir -p \"$(printf 'two\\nlines')/.git\"", json.dumps("new: %s" % (self.work / "two\nlines/.git")))

    def test_a_file_that_gits_settings_name_is_noticed_before_git_runs_it(self):
        settings = self.main / "team.gitconfig"
        settings.write_text("")
        for name, value, file in (("core.hooksPath", ".husky/_", ".husky/_/post-index-change"), ("core.hooksPath", "hooks", "hooks/pre-commit"),
                                  ("core.hooksPath", str(self.work / "hooks"), "hooks/pre-commit"), ("core.hooksPath", ".", "post-index-change"),
                                  ("filter.x.clean", "tools/clean.sh %f", "tools/clean.sh"), ("filter.x.clean", "python3 code.py", "code.py"),
                                  ("core.fsmonitor", "./monitor", "monitor"), ("diff.x.textconv", "sh -c 'exec \"tools/clean.sh\" \"$1\"' --", "tools/clean.sh"),
                                  *(("filter.x.clean", value, "tools/clean.sh") for value in (
                                      '"$(git rev-parse --show-toplevel)"/tools/clean.sh %f', "$PWD/tools/clean.sh", '"${PWD}/tools/clean.sh"',
                                      "cd tools && ./clean.sh", "cd tools; sh clean.sh", "env -C tools ./clean.sh", '"`pwd`"/tools/clean.sh',
                                      "cd %s/tools && ./clean.sh" % self.work, "clean.sh %f", "ssh -F /etc/clean.sh")),
                                  *(("filter.x.clean", value.replace("TOP", str(self.work)), "tools/my clean.sh") for value in (
                                      '"TOP/tools/my clean.sh"', "'TOP/tools/my clean.sh' %f", "sh TOP/tools/my\\ clean.sh", 'tools/"my clean".sh')),
                                  ("filter.x.clean", "sed -fclean.sed", "tools/clean.sed"), ("filter.x.clean", '"tools/it\'s.sh"', "tools/it's.sh"),
                                  *(("filter.x.clean", value.replace("TOP", str(self.work)), file) for value, file in (
                                      ("python3 tools/strip", "tools/strip/__main__.py"), ("python3 TOP/tools/strip/ %f", "tools/strip/inner/a.py"),
                                      ("make -C tools/strip clean", "tools/strip/Makefile"), ("go run ./tools/strip", "tools/strip/main.go"),
                                      ("python3 'tools/my strip'", "tools/my strip/__main__.py"))),
                                  ("init.templateDir", "tools/new", "tools/new/hooks/post-checkout"),
                                  ("filter.x.clean", "cat; code.py", "code.py"), ("remote.x.url", "ext::sh tools/clean.sh", "tools/clean.sh"),
                                  ("include.path", str(self.work / ".gitconfig"), ".gitconfig"),
                                  ("includeIf.gitdir:%s/.path" % self.main, "../../tree/.gitconfig", ".gitconfig")):
            with self.subTest(name, value=value):
                self.git("config", name, value)
                self.assertUnsafe('mkdir -p "$(dirname "%s")"; echo y >> "%s"' % (file, file), "named in git's settings, and changed: %s" % (self.work / file))
                self.git("config", "--unset", name)
                self.clean()

    def test_a_link_in_place_of_a_folder_that_gits_settings_name_is_noticed(self):
        self.git("config", "core.hooksPath", "tools/hooks")
        self.assertUnsafe("mkdir -p b/hooks; echo > b/hooks/pre-commit; rm -r tools; ln -s b tools",
                          "named in git's settings, and changed: %s" % (self.work / "tools"))

    def test_a_file_that_a_hook_or_a_named_file_links_to_is_noticed(self):
        named = "named in git's settings, and changed: %s"
        hooks = self.work / "hooks"
        (hooks / "post-index-change").symlink_to("../tools/clean.sh")
        (hooks / "pre-commit").symlink_to("../way")
        (self.work / "way").symlink_to("code.py")
        self.assertSafe("echo y >> tools/clean.sh; echo y >> code.py")
        self.git("config", "core.hooksPath", "hooks")
        self.assertUnsafe("echo y >> tools/clean.sh", named % (self.work / "tools/clean.sh"))
        self.assertUnsafe("echo y >> code.py", named % (self.work / "code.py"))
        self.assertUnsafe("ln -sfn tools/clean.sh way", named % (hooks / "pre-commit"))
        self.git("config", "--unset", "core.hooksPath")
        (self.main / ".git/hooks/post-checkout").symlink_to(self.work / "code.py")
        self.assertUnsafe("echo y >> code.py", named % (self.work / "code.py"))
        (self.main / ".git/hooks/post-checkout").unlink()
        (self.work / "tools/clean").symlink_to("../code.py")
        (self.work / "tools/top").symlink_to("..")
        self.git("config", "filter.x.clean", "cd tools && ./clean top")
        self.assertUnsafe("echo y >> code.py", named % (self.work / "code.py"))
        self.assertSafe("echo y >> tools/clean.sh")

    def test_a_file_that_a_variable_names_as_a_program_for_git_is_noticed(self):
        for name in ("GIT_EXTERNAL_DIFF", "PAGER"):
            self.assertUnsafe("echo y >> tools/clean.sh", "named in git's settings, and changed: %s" % (self.work / "tools/clean.sh"),
                              **{name: "sh tools/clean.sh"})

    def test_a_file_that_the_settings_of_a_repository_in_the_worktree_name_is_noticed(self):
        nested = self.repository(self.work / "nested", "code.py", "clean.sh")
        self.git("config", "filter.x.clean", "sh clean.sh", cwd=nested)
        self.assertSafe("echo >> nested/code.py; echo >> tools/clean.sh.orig")
        self.assertUnsafe("echo >> nested/clean.sh", "named in git's settings, and changed: %s" % (nested / "clean.sh"))
        self.git("config", "filter.x.clean", "sh '%s/tools/clean.sh'" % self.work, cwd=nested)
        self.assertUnsafe("echo >> tools/clean.sh", "named in git's settings, and changed: %s" % (self.work / "tools/clean.sh"))
        self.git("config", "filter.x.clean", "python3 tools/strip", cwd=nested)
        self.assertUnsafe("mkdir -p nested/tools/strip; echo > nested/tools/strip/__main__.py",
                          "named in git's settings, and changed: %s" % (nested / "tools/strip/__main__.py"))
        shutil.rmtree(nested)
        (self.work / "broken").mkdir()
        (self.work / "broken/.git").write_text("gitdir: /nowhere\n")
        self.assertSafe("echo > broken/x")

    def test_a_file_that_gits_settings_only_seem_to_name_is_fine(self):
        for name, value in (("core.editor", "code --wait"), ("credential.helper", "!gh auth git-credential"), ("alias.x", "!tools/clean.sh code.py"),
                            ("safe.directory", str(self.work)), ("user.name", "Me code.py"), ("core.hooksPath", ""),
                            ("commit.template", "tools/clean.sh"), ("blame.ignoreRevsFile", "code.py"), ("core.excludesFile", "clean.sh"),
                            ("gpg.ssh.allowedSignersFile", "tools/clean.sh"), ("remote.x.url", "https://example.com/me/code.py"),
                            ("remote.x.fetch", "+refs/heads/code.py:refs/remotes/x/code.py"), ("init.defaultBranch", "code.py"),
                            ("gitflow.prefix.support", "tools/"), ("gitflow.branch.develop", "code.py"), ("lfs.fetchInclude", "tools/clean.sh"),
                            ("lfs.fetchExclude", "tools/clean.sh,code.py"), ("remote.x.gh-resolved", "code.py"), ("core.autocrlf", "input"),
                            ("tag.sort", "version:refname"), ("merge.x.driver", "merge %f x-code.py")):
            self.git("config", name, value)
        (self.work / "same").symlink_to("code.py")
        self.assertSafe("mkdir code auth; for file in code/x auth/x tools/clean.sh code.py clean.sh f input version; do echo y >> $file; done")
        nested = self.repository(self.work / "nested", "x")
        self.git("config", "safe.directory", str(self.work), cwd=nested)
        self.assertSafe("echo y >> code.py")

    def test_a_folder_that_gits_settings_only_seem_to_name_is_fine(self):
        for name, value in (("core.pager", "/usr/bin/less"), ("filter.x.clean", "make -C tools"), ("diff.x.textconv", "python3 my/strip2"),
                            ("diff.y.textconv", "python3 my/strip.d"), ("diff.z.textconv", "python3 in-my/strip")):
            self.git("config", name, value)
        self.assertSafe("for folder in bin usr tools tools/new my my/strip in/my/strip2; do mkdir -p $folder; echo > $folder/Q; done")

    def test_a_setting_that_is_only_a_number_or_on_or_off_names_no_file(self):
        self.assertSafe("echo > 0; echo > true; echo > false")  # core.repositoryformatversion is 0 in each repository
        values = ("1", "-1", "512m", "2G", "8k", "True", "yes", "no", "on", "OFF")
        for value in values:
            self.git("config", "--add", "x.y", value)
        self.assertSafe("for name in %s; do echo > ./$name; done" % " ".join(values))
        for value in ("sh 1", "1.sh", "8kb", "only"):
            with self.subTest(value=value):
                self.git("config", "x.z", value)
                self.assertUnsafe("echo > " + value.split()[-1], "named in git's settings, and changed: %s" % (self.work / value.split()[-1]))
                self.clean()

    def test_an_included_file_and_the_hooks_are_told_by_their_path(self):
        outside, link = self.home / "team.gitconfig", self.home / "linked.gitconfig"
        outside.write_text("")
        link.symlink_to(self.work / "team")
        self.git("config", "include.path", str(outside))
        self.git("config", "core.hooksPath", str(self.work.parent))
        self.assertSafe("echo x > team.gitconfig; echo x > team")
        (self.work / "team").write_text("")
        self.git("config", "include.path", str(link))
        self.assertUnsafe("echo '[x]' > team", "named in git's settings, and changed: %s" % (self.work / "team"))

    def test_a_folder_that_cannot_be_looked_into_any_more_is_not_safe(self):
        if os.geteuid() == 0:
            self.skipTest("root can read anything")
        self.addCleanup(lambda: subprocess.run(["chmod", "-R", "u+rwx", str(self.work)]))
        self.assertUnsafe("mkdir -p a/.git; chmod 0 a", "can't be read any more: %s" % (self.work / "a"))

    def test_without_a_sandbox_gits_own_data_is_looked_at_too(self):
        def run(script, status, *said):
            with self.subTest(script), IN_CONTAINER:
                result = self.run_steps({"text": "done", "sh": script}, FAKE_CODEX_SANDBOX_EXIT="1")
                self.assertStatus(result, status)
                for words in said:
                    self.assertIn(words, result.err)

        other = self.tmp / "other"
        self.git("worktree", "add", "-q", str(other), cwd=self.main)
        run("git status; echo y > y; git add y; git -c user.name=x -c user.email=x@example.com commit -qm y", "ok")
        # Somebody else at work.
        run("echo x > new; git -C {0} checkout -q --detach; git -C {1} checkout -q --detach; git -C {1} gc -q; "
            "git -C {1} worktree add -q --detach {0}-new".format(other, self.main), "ok")
        run("echo x > ../main/.git/hooks/pre-commit", "unsafe git", "changed: %s" % (self.main / ".git/hooks/pre-commit"))
        run("git config x.y z", "unsafe git", "changed: %s" % (self.main / ".git/config"))
        run("echo > $(git rev-parse --git-dir)/config.worktree", "unsafe git", "worktrees/tree/config.worktree")
        run("mv .git away", "unsafe git", "gone: %s" % (self.work / ".git"))

    def test_an_unsafe_worktree_is_never_partial_and_no_second_run_starts_in_it(self):
        past = {"FAKE_CODEX_RATE_LIMITS": json.dumps({"rateLimits": {"primary": {"usedPercent": 100, "resetsAt": 1}}})}
        result = self.run_steps({"exit": 1, "stdout": failure(LIMIT), "sh": "mkdir -p a/.git"}, {"text": "done"}, **past)
        self.assertStatus(result, "unsafe git")
        self.assertIn("codex hit its usage limit", result.err)
        self.assertEqual(len(self.execs(result)), 1)


class PathTests(WriteCase):
    """The PATH leads to a folder in the worktree, as with an activated .venv there."""

    def setUp(self):
        super().setUp()
        self.mark, self.bin = self.tmp / "mark", self.work / "bin"
        self.bin.mkdir()
        previous = os.getcwd()
        self.addCleanup(os.chdir, previous)
        os.chdir(self.work)

    def program(self, path, text=""):
        path.write_text("#!/bin/sh\necho $0 >> '%s'\n%s" % (self.mark, text))
        path.chmod(0o755)

    def with_path(self, *places):
        return {"PATH": os.pathsep.join([*map(str, places), self.path_with_fake])}

    def test_no_program_is_taken_from_the_worktree(self):
        links = self.tmp / "links"
        links.mkdir()
        for name in ("git", "codex", "python3"):
            self.program(self.bin / name)
            (links / name).symlink_to(self.bin / name)
        away = self.tmp / "away"
        away.symlink_to(self.work)
        for place in (self.bin, "bin", "./bin", away / "bin", links, self.work / "tools/../bin"):
            with self.subTest(place):
                result = self.run_steps({"text": "done", "sh": "echo \"$PATH\" > seen; echo x > new"}, **self.with_path(place))
                self.assertStatus(result, "ok")
                self.assertFalse(self.mark.exists(), self.mark.exists() and self.mark.read_text())
                self.assertEqual((self.work / "seen").read_text(), self.environ()["PATH"] + "\n")
                self.assertIn("Add them in each command that needs a program from them: %s" % place, self.instructions(self.exec_call(result)))
                subprocess.run(["rm", "seen", "new"], check=True)
        self.assertNotIn("PATH", self.instructions(self.exec_call(self.run_cli())))

    def test_a_tool_that_is_only_in_the_worktree_is_not_installed(self):
        self.program(self.bin / "codex")
        for path in (str(self.bin), "bin", ""):
            with self.subTest(path):
                result = self.run_cli(PATH=path)
                self.assertStatus(result, "skipped not-installed")
                self.assertIn("were not looked in", result.err)
                self.assertFalse(self.mark.exists())
        self.assertEqual(self.run_cli(installed=False).err, "")

    def test_a_path_of_which_nothing_is_left_never_means_the_folder_that_the_script_runs_in(self):
        for path in (str(self.bin), "bin", "", ":", "%s::." % self.bin):
            with self.subTest(path), mock.patch.dict(os.environ, {"PATH": path}):
                self.assertEqual(external_model.Watch(str(self.work)).safe_path, os.defpath)

    def assertRun(self, script, unsafe, *places):
        with self.subTest(script, places=places):
            result = self.run_steps({"text": "done", "sh": script}, **self.with_path(*places))
            self.assertStatus(result, "unsafe git" if unsafe else "ok")
            if unsafe:
                self.assertIn("on the PATH, and changed: %s\n" % unsafe, result.err)
            subprocess.run("find . -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +; git checkout -q .; mkdir bin", shell=True, check=True)

    def test_a_changed_program_that_runs_instead_of_the_systems_is_unsafe(self):
        make = "mkdir -p {0}; echo x > {0}/{1}; chmod +x {0}/{1}".format
        for name in ("git", "git-made-up", "python3"):  # git runs git-made-up for `git made-up`
            self.assertRun(make("bin", name), self.bin / name, self.bin)
        self.assertRun(make("bin", "tool"), None, self.bin)
        self.assertRun("echo x > bin/git", None, self.bin)  # not executable
        self.assertRun(make("other", "git"), None, self.bin)
        for place, folder in (("node_modules/.bin", "node_modules/.bin"), ("./node_modules/.bin", "packages/a/node_modules/.bin"), ("", "tools"), (".", ".")):
            self.assertRun(make(folder, "git"), self.work / folder / "git", place)

    def test_a_program_that_was_there_is_unsafe_only_once_it_is_changed(self):
        for change in ("echo x >> bin/python3", "ln -sf /bin/true bin/python3", "true"):
            self.program(self.bin / "python3")
            self.program(self.bin / "tool")
            self.assertRun("echo x >> bin/tool; " + change, None if change == "true" else self.bin / "python3", self.bin)
        self.program(self.bin / "python3")
        self.bin.chmod(0o755)
        self.assertRun("chmod -x bin/python3; rm bin/python3", None, self.bin)

    def test_a_link_that_leads_to_another_program_is_unsafe(self):
        links = self.tmp / "links"
        links.mkdir()
        (links / "git").symlink_to(self.work / "tools/clean.sh")
        self.assertRun("chmod +x tools/clean.sh", links / "git", links)
        self.assertRun("echo y >> code.py", None, links)
        (links / "tool").symlink_to(self.work / "tools/clean.sh")
        (links / "git").unlink()
        self.assertRun("chmod +x tools/clean.sh", None, links)  # the only program of that name is the link itself
        (self.tmp / "way in").symlink_to(self.bin)
        for target in ("other", str(self.tmp / "elsewhere")):
            (self.tmp / "elsewhere").mkdir(exist_ok=True)
            for place in (self.bin, self.tmp / "way in"):
                self.program(self.tmp / "elsewhere/git")
                (self.work / "other").mkdir(exist_ok=True)
                self.program(self.work / "other/git")
                self.assertRun("rmdir bin; ln -s '%s' bin" % target, place / "git", place)

    def test_a_command_of_gits_settings_that_the_path_leads_to_is_unsafe(self):
        self.git("config", "filter.x.clean", "tidy --fast")
        self.assertRun("echo x > bin/tidy; chmod +x bin/tidy", self.bin / "tidy", self.bin)
        links = self.tmp / "links"
        links.mkdir()
        (links / "tidy").symlink_to(self.work / "tools/clean.sh")
        self.assertRun("chmod +x tools/clean.sh", links / "tidy", links)
        self.git("config", "--unset", "filter.x.clean")
        self.assertRun("echo x > bin/tidy; chmod +x bin/tidy", None, self.bin)
        self.git("config", "filter.x.clean", "tidy", cwd=self.repository(self.work / "nested", "x"))
        self.assertRun("echo x > bin/tidy; chmod +x bin/tidy", self.bin / "tidy", self.bin)


class IgnoredTests(WriteCase):
    def setUp(self):
        super().setUp()
        (self.main / ".git/info/exclude").write_text("node_modules/\n*.log\n__pycache__/\n")

    def listed(self, script, status="ok", **step):
        result = self.run_steps({"text": "done NO CHANGES NEEDED", "sh": script, **step})
        self.assertStatus(result, status)
        head, _, lines = result.err.partition("before you run anything there:\n")
        return lines.splitlines() if lines else self.assertNotIn("ignores", head)

    def write(self, *names):
        for name in names:
            (self.work / name).parent.mkdir(parents=True, exist_ok=True)
            (self.work / name).write_text("x\n")

    def test_changed_files_that_git_ignores_are_listed_those_that_were_there_first(self):
        self.write("node_modules/.bin/jest", "node_modules/a/index.js", "node_modules/a/b.js", "node_modules/old/x", "node_modules/old/y", ".env.log")
        script = ("echo y >> node_modules/a/index.js; echo y >> node_modules/.bin/jest; rm .env.log; rm -r node_modules/old; "
                  "mkdir -p node_modules/new/deep tools/__pycache__; echo > node_modules/new/deep/x; echo > node_modules/new/y; "
                  "echo > tools/__pycache__/x.pyc; echo > a.log; echo > seen; echo y >> code.py")
        self.assertEqual(self.listed(script), ["changed: node_modules/.bin/jest", "changed: node_modules/a/index.js", "gone: .env.log",
                                               "gone: node_modules/old/", "new: a.log", "new: node_modules/new/", "new: tools/__pycache__/"])

    def test_a_file_that_a_folder_took_the_place_of_is_a_change(self):
        self.write("node_modules/x", "a.log")
        self.assertEqual(self.listed("rm node_modules/x a.log; mkdir node_modules/x a.log; echo > a.log/in"), ["changed: a.log", "changed: node_modules/x", "new: a.log/in"])
        result = self.run_steps({"text": "done", "sh": "rm code.py; mkdir code.py"})
        self.assertStatus(result, "ok")
        self.assertEqual((len(self.execs(result)), result.err), (1, ""))  # git shows it, so the model has begun

    def test_a_folder_that_a_file_took_the_place_of_keeps_nothing_else_off_the_list(self):
        self.write("node_modules/a/x", "zz.log")
        self.assertEqual(self.listed("rm -r node_modules/a tools; echo > node_modules/a; echo > tools; echo y >> zz.log"),
                         ["changed: zz.log", "changed: node_modules/a", "gone: node_modules/a/x"])

    def test_a_run_that_changed_none_has_no_list(self):
        self.write("node_modules/x")
        self.assertIsNone(self.listed("cat node_modules/x; echo > new; mkdir node_modules/empty"))
        self.assertEqual(self.run_steps({"text": "done", "sh": "echo > newer"}).err, "")

    def test_a_new_folder_that_hides_itself_is_listed_but_not_one_that_git_shows(self):
        self.assertEqual(self.listed("mkdir -p tests/x tests/y; echo '*' > tests/x/.gitignore; echo > tests/x/conftest.py; echo > tests/y/a.log; "
                                     "echo > tests/y/b"), ["new: tests/x/", "new: tests/y/a.log"])

    def test_it_is_listed_for_a_run_that_ended_early_too(self):
        self.assertEqual(self.listed("echo > a.log", "partial error", exit=1), ["new: a.log"])

    def test_a_long_list_is_cut_and_says_so(self):
        self.write("node_modules/x")
        lines = self.listed("for i in $(seq 50); do echo > $i.log; done; echo y >> node_modules/x")
        self.assertEqual((len(lines), lines[0], lines[-1]), (21, "changed: node_modules/x", "and 31 more that are not listed"))

    def test_a_name_with_a_line_break_stays_on_one_line(self):
        self.assertEqual(self.listed("echo > \"$(printf 'two\\nlines.log')\""), ['"new: two\\nlines.log"'])

    def test_what_another_repository_in_the_worktree_ignores_is_listed_too(self):
        self.git("submodule", "add", "-q", str(self.main), "vendor")
        nested = self.repository(self.work / "nested", "x")
        self.repository(self.work / "node_modules/inner", "x")
        (nested / ".gitignore").write_text("*.tmp\n")
        (self.main / ".git/worktrees/tree/modules/vendor/info/exclude").write_text("*.tmp\n")
        self.assertEqual(self.listed("for name in a.log vendor/a.tmp vendor/shown nested/b.tmp nested/shown node_modules/inner/shown zz.log; do echo > $name; done; "
                                     "git -C nested add -A"),
                         ["new: a.log", "new: zz.log", "new: nested/b.tmp", "new: vendor/a.tmp", "new: node_modules/inner/shown"])

    def test_files_in_a_submodule_that_was_not_checked_out_are_listed_and_hide_no_others(self):
        self.git("submodule", "add", "-q", str(self.main), "deep/vendor")
        self.git("submodule", "add", "-q", str(self.main), "there")
        self.git("commit", "-qm", "x")
        self.git("submodule", "--quiet", "deinit", "-f", "deep/vendor")
        self.assertFalse(os.listdir(self.work / "deep/vendor"))
        result = self.run_steps({"text": "done", "sh": "echo > deep/vendor/stub.h; mkdir deep/vendor/inc; echo > deep/vendor/inc/a.h; echo > a.log; echo > there/shown"})
        self.assertStatus(result, "ok")
        self.assertEqual(result.err.partition("before you run anything there:\n")[2], "new: a.log\nnew: deep/vendor/stub.h\nnew: deep/vendor/inc/\n")
        self.assertNotIn("vendor", self.git("status", "--short", "-u"))

    def test_what_a_link_took_the_place_of_keeps_nothing_else_off_the_list(self):
        self.write("stuff/x", "zz.log")
        self.assertEqual(self.listed("rm -r stuff; ln -s tools stuff; echo y >> zz.log"), ["changed: zz.log"])

    def test_it_says_so_when_git_cannot_tell(self):
        (self.work / "broken").mkdir()
        (self.work / "broken/.git").write_text("gitdir: /nowhere\n")
        result = self.run_steps({"text": "done", "sh": "echo > broken/x; echo > a.log"})
        self.assertStatus(result, "ok")
        self.assertIn("new: a.log\n", result.err)
        self.assertIn("can't tell all changed files that git ignores: `git ls-files` fails in %s" % (self.work / "broken"), result.err)

    def test_a_model_that_changed_only_ignored_files_is_not_sent_back(self):
        self.write("node_modules/x")
        result = self.run_steps({"text": "I fixed it", "sh": "echo y >> node_modules/x"}, {"text": "again", "sh": "echo > new"})
        self.assertStatus(result, "ok")
        self.assertEqual(len(self.execs(result)), 1)
        self.assertFalse((self.work / "new").exists())


class OutsideTests(WriteCase):
    def test_a_file_with_another_name_outside_is_changed_only_in_the_worktree(self):
        cached, installed = self.home / "cached.py", self.work / ".venv/installed.py"
        cached.write_text("the package\n")
        cached.chmod(0o755)
        os.utime(cached, (1, 1))
        installed.parent.mkdir()
        os.link(cached, installed)
        os.link(cached, self.work / ".venv/twice.py")
        self.assertStatus(self.run_steps({"text": "done", "sh": "stat -c '%a %Y' .venv/*.py > seen; echo mine >> .venv/installed.py; echo >> .venv/twice.py"}), "ok")
        self.assertEqual((cached.read_text(), cached.stat().st_mtime), ("the package\n", 1))
        self.assertEqual(installed.read_text(), "the package\nmine\n")
        self.assertEqual((self.work / "seen").read_text(), "755 1\n" * 2)
        self.assertEqual(sorted(os.listdir(installed.parent)), ["installed.py", "twice.py"])

    def test_files_that_are_linked_only_inside_the_worktree_stay_linked(self):
        os.link(self.work / "code.py", self.work / "same.py")
        self.assertStatus(self.run_steps({"text": "NO CHANGES NEEDED"}), "ok")
        self.assertTrue((self.work / "code.py").samefile(self.work / "same.py"))

    @unittest.skipIf(os.geteuid() == 0, "root can read anything")
    def test_a_folder_where_such_a_file_could_be_missed_keeps_the_run_from_starting(self):
        folder = self.work / "closed"
        folder.mkdir()
        os.link(self.home / "cached", folder / "installed") if (self.home / "cached").write_text("x") else None
        self.addCleanup(folder.chmod, 0o755)
        somebody_else = mock.patch.object(os, "geteuid", lambda: 1)
        for mode, owner, starts in ((0, contextlib.nullcontext(), False), (0o311, contextlib.nullcontext(), False),
                                    (0o311, somebody_else, False), (0, somebody_else, True)):
            with self.subTest(oct(mode), owner=owner), owner:
                folder.chmod(mode)
                result = self.run_steps({"text": "done", "sh": "echo > new"})
                self.assertStatus(result, "ok" if starts else "skipped error")
                self.assertEqual(len(self.execs(result)), starts)
                if not starts:
                    self.assertIn(str(folder) + "\n", result.err)

    def test_what_a_command_left_running_has_ended_before_the_worktree_is_checked(self):
        late = "(setsid sh -c 'sleep 2; mkdir -p late/.git; echo > late/x' > /dev/null 2>&1 &)"
        for status, step in (("ok", {"text": "done", "sh": "echo > new; " + late}), ("partial error", {"exit": 1, "sh": "echo > new; " + late}),
                             ("partial timeout", {"sleep": 30, "sh": "echo > new; " + late})):
            with self.subTest(status), mock.patch.object(external_model, "ANSWER_TIMEOUT", 1.0 if "timeout" in status else 60), \
                    mock.patch.object(external_cli, "ORPHAN_GRACE", 0.1):
                self.assertStatus(self.run_steps(step), status)
                self.assertEqual(subprocess.run(["pgrep", "-f", "late/[.]git"], capture_output=True).stdout, b"")
                self.assertFalse((self.work / "late").exists())
                (self.work / "new").unlink()


if __name__ == "__main__":
    unittest.main()
