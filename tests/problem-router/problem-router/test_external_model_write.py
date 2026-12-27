"""external-model.py --mode write, with the fake `codex` and real worktrees. The fake has no sandbox, so what these
tests show is what the script asks for, what it checks before and after a run, and the status it reports. That the real
sandbox holds is checked by real_codex.py and, for Gemini, by the RealSandbox classes of
test_external_model_gemini.py."""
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
from test_external_model import BWRAP, LIMIT, SCRIPT, ModelCase, command, external_cli, external_model, failure

IN_CONTAINER = mock.patch.object(external_cli, "CONTAINER_MARKERS", ("/",))
ON_HOST = mock.patch.multiple(external_cli, CONTAINER_MARKERS=(), SYSTEMD_CONTAINER="/nonexistent")
MINUTE = 60


class WriteCase(ModelCase):
    """self.main is a main checkout, and self.work a worktree of it."""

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
                self.assertEqual(settings["shell_environment_policy"], {"set": {"TMPDIR": "/dev/shm"}})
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
            with self.subTest("a container that shares the host's files"), mock.patch.object(external_model, "HOST_FILES", str(self.tmp)):
                result = self.run_cli(**no_sandbox)
                self.assertStatus(result, "blocked no-sandbox")
                self.assertEqual(self.execs(result), [])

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
        self.answer.write_text("an old answer")
        self.assertUsageError(self.run_cli(argv=self.argv(cd=cd)), "--cd", *said)
        self.assertEqual(self.answer.read_text(), "an old answer")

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
                    self.answer.write_text("an old answer")
                    self.assertUsageError(self.run_cli(argv=self.argv(cd=cd, tool=tool)), "--cd", said, "git worktree add")
                    self.assertEqual(self.answer.read_text(), "an old answer")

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
        result = self.run_cli(PATH=self.path_with_fake if not shutil.which("git", path=self.path_with_fake) else str(self.empty))
        self.assertIn(result.out, ("skipped error\n", "skipped not-installed\n"))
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
        self.assertEqual(told.count("deep-"), 99)
        self.assertNotIn("a/b", told)

    def test_a_second_run_that_is_cut_off_too_is_partial(self):
        result = self.run_limited({"exit": 1, "stdout": failure(LIMIT), "sh": "echo > new"}, {"exit": 1})
        self.assertStatus(result, "partial error")

    def test_stopping_the_script_stops_codex_however_it_is_stopped(self):
        for how in (signal.SIGTERM, signal.SIGKILL):
            with self.subTest(how):
                for leftover in (self.stdin, self.pidfile):
                    leftover.unlink(missing_ok=True)
                self.answer.write_text("an old answer")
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
                while time.monotonic() < deadline and any(os.path.exists("/proc/" + pid) and "Z" not in Path("/proc", pid, "stat").read_text()
                                                          for pid in self.pidfile.read_text().split()):
                    time.sleep(0.02)
                self.assertLess(time.monotonic(), deadline, "codex still runs")


class BeginTests(WriteCase):
    ASKS = {"text": "I would change code.py. Shall I begin?"}

    def test_a_model_that_only_asks_whether_to_begin_is_told_to_begin(self):
        result = self.run_steps(self.ASKS, {"text": "changed it", "sh": "echo y >> code.py"})
        self.assertStatus(result, "ok")
        self.assertEqual(self.answer.read_text(), "changed it")
        first, second = map(self.instructions, self.execs(result))
        self.assertIn("don't ask whether to begin", first)
        self.assertNotIn("this is it", first)
        self.assertIn("If you were waiting for a go-ahead, this is it", second)
        self.assertEqual(result.prompts, ["a question\n"] * 2)
        self.assertEqual([call[call.index("--sandbox") + 1] for call in self.execs(result)], ["workspace-write"] * 2)

    def test_what_reading_and_testing_leaves_behind_is_no_beginning(self):
        (self.main / ".git/info/exclude").write_text("__pycache__/\n")
        left = "mkdir -p tools/__pycache__; echo > tools/__pycache__/x.pyc"
        result = self.run_steps({**self.ASKS, "sh": left}, {"text": "done", "sh": "echo > new"})
        self.assertStatus(result, "ok")
        self.assertEqual(self.answer.read_text(), "done")
        # But it is a change, so a run that failed says so.
        self.assertStatus(self.run_steps({"exit": 1, "sh": "echo x > tools/__pycache__/y.pyc"}), "partial error")

    def test_it_is_told_so_only_once(self):
        result = self.run_steps(self.ASKS)
        self.assertStatus(result, "ok")
        self.assertEqual(len(self.execs(result)), 2)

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

    def test_what_goes_wrong_after_that_is_reported_as_it_is(self):
        self.assertStatus(self.run_steps(self.ASKS, {"exit": 1}), "skipped error")
        self.assertStatus(self.run_steps(self.ASKS, {"exit": 1, "sh": "echo > new"}), "partial error")

    def test_an_answer_that_changes_nothing_is_what_answer_mode_asks_for(self):
        result = self.run_cli(argv=self.argv(mode="answer"), FAKE_CODEX_EXEC_SEQUENCE=json.dumps([self.ASKS]))
        self.assertStatus(result, "ok")
        self.assertIn(("--sandbox", "read-only"), list(zip(self.exec_call(result), self.exec_call(result)[1:])))


class GitDataTests(WriteCase):
    """The worktree after a run is where the caller runs git next."""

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

    def test_a_file_that_gits_settings_name_is_noticed_before_git_runs_it(self):
        settings = self.main / "team.gitconfig"
        settings.write_text("")
        for name, value, file in (("core.hooksPath", ".husky/_", ".husky/_/post-index-change"), ("core.hooksPath", "hooks", "hooks/pre-commit"),
                                  ("core.hooksPath", str(self.work / "hooks"), "hooks/pre-commit"), ("core.hooksPath", ".", "post-index-change"),
                                  ("filter.x.clean", "tools/clean.sh %f", "tools/clean.sh"), ("filter.x.clean", "python3 code.py", "code.py"),
                                  ("core.fsmonitor", "./monitor", "monitor"), ("diff.x.textconv", "sh -c 'exec \"tools/clean.sh\" \"$1\"' --", "tools/clean.sh"),
                                  ("include.path", str(self.work / ".gitconfig"), ".gitconfig"),
                                  ("includeIf.gitdir:%s/.path" % self.main, "../../tree/.gitconfig", ".gitconfig")):
            with self.subTest(name, value=value):
                self.git("config", name, value)
                self.assertUnsafe("mkdir -p $(dirname %s); echo y >> %s" % (file, file), "named in git's settings, and changed: %s" % (self.work / file))
                self.git("config", "--unset", name)
                self.clean()

    def test_a_link_in_place_of_a_folder_that_gits_settings_name_is_noticed(self):
        self.git("config", "core.hooksPath", "tools/hooks")
        self.assertUnsafe("mkdir -p b/hooks; echo > b/hooks/pre-commit; rm -r tools; ln -s b tools",
                          "named in git's settings, and changed: %s" % (self.work / "tools"))

    def test_a_file_that_the_settings_of_a_repository_in_the_worktree_name_is_noticed(self):
        nested = self.repository(self.work / "nested", "code.py", "clean.sh")
        self.git("config", "filter.x.clean", "sh clean.sh", cwd=nested)
        self.assertSafe("echo >> nested/code.py; echo > clean.sh")
        self.assertUnsafe("echo >> nested/clean.sh", "named in git's settings, and changed: %s" % (nested / "clean.sh"))
        shutil.rmtree(nested)
        (self.work / "broken").mkdir()
        (self.work / "broken/.git").write_text("gitdir: /nowhere\n")
        self.assertSafe("echo > broken/x")

    def test_a_file_that_gits_settings_only_seem_to_name_is_fine(self):
        for name, value in (("core.editor", "code --wait"), ("credential.helper", "!gh auth git-credential"), ("alias.x", "!tools/clean.sh code.py"),
                            ("safe.directory", str(self.work)), ("user.name", "Me"), ("filter.x.clean", "clean.sh %f")):
            self.git("config", name, value)
        self.assertSafe("mkdir code auth; for file in code/x auth/x tools/clean.sh code.py clean.sh; do echo y >> $file; done")

    def test_a_folder_that_cannot_be_looked_into_any_more_is_not_safe(self):
        if os.geteuid() == 0:
            self.skipTest("root can read anything")
        before = self.work / "before"
        before.mkdir(0)
        self.addCleanup(lambda: subprocess.run(["chmod", "-R", "u+rwx", str(self.work)]))
        self.assertSafe("echo x > new")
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


class OutsideTests(WriteCase):
    def test_a_file_with_another_name_outside_is_changed_only_in_the_worktree(self):
        """As uv and pnpm install packages: hard links to files in a cache in the home folder."""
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
