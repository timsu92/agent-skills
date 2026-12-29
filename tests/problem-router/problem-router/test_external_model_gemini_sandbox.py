"""What external-model.py --tool gemini asks the sandbox for, in both modes, and what it checks around a run. With the
fake `agy` and the fake `bwrap`."""
import json
import os
import shutil
import subprocess
import sys
import unittest
import uuid
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cli_case import HERE, MINUTE
from gemini_case import QUOTA, GeminiCase, ListCase, Mounts, external_cli, external_model, failure, usage

MANUAL = Path("docs/manual/problem-router/problem-router.md")
BWRAP = "bwrap: setting up uid map: Permission denied\n"


class SandboxTests(GeminiCase):
    def test_nothing_outside_can_be_written_and_what_is_private_is_hidden(self):
        elsewhere = self.tmp / "elsewhere"
        elsewhere.mkdir()
        gemini = self.home / ".gemini"
        for cd in (self.work, elsewhere, self.tmp / "bin", Path("/usr/share"), Path("/dev/shm")):
            with self.subTest(cd):
                call = self.run_call(self.run_cli(argv=self.argv(cd=cd)))
                mounts = Mounts(call["box"])
                self.assertEqual(mounts.writable(), {"/dev": None, "/proc": None, str(gemini / "antigravity-cli"): None,
                                                     str(gemini / "config/projects"): None})
                for path in (cd, cd / "x", self.login, str(self.login) + "-session", self.bin / "agy", "/etc/passwd"):
                    self.assertTrue(mounts.shows(path), path)
                for path in (self.home / ".ssh/id", gemini / "config/hooks.json", gemini / "antigravity-cli/settings.json", self.prompt,
                             "/tmp/tmux-1000/default", "/run/docker.sock", "/run/user/1000/systemd/private", "/home/other/.ssh/id",
                             "/opt/x", "/srv/x", "/mnt/x", "/media/x", "/var/x", "/root/x", "/x"):
                    self.assertFalse(mounts.shows(path), path)
                self.assertEqual(mounts.at(str(gemini / "config/agents/external-model.md"))[1], "data")

    def test_agy_starts_in_an_empty_folder_that_is_not_in_the_one_it_is_asked_about(self):
        call = self.run_call(self.run_cli())
        folder = call["box"][call["box"].index("--chdir") + 1]
        mounts = Mounts(call["box"])
        self.assertIn(folder, mounts.made)
        self.assertEqual(mounts.at(folder), ["/", None, False])

    def test_git_gets_a_sandbox_of_its_own_without_network_login_and_the_rest_of_the_home_folder(self):
        main, tree, ignores = self.home / "main", self.home / "tree", self.home / "my ignores"
        ignores.write_text("*.log\n")
        (self.home / ".gitconfig").write_text("[core]\n\texcludesFile = ~/my ignores\n")
        subprocess.run("git init -q main && cd main && git -c user.name=x -c user.email=x@example.com commit -q --allow-empty -m x "
                       "&& git worktree add -q ../tree", shell=True, cwd=self.home, check=True, capture_output=True)
        calls = [call for call in self.run_cli(argv=self.argv(cd=tree / "../tree"), env={"API_KEY": "secret"}).calls if "ls-files" in call["command"]]
        self.assertEqual(len(calls), 2)
        for call in calls:
            mounts = Mounts(call["box"])
            self.assertEqual(mounts.writable(), {"/dev": None, "/proc": None})
            for option in ("--unshare-net", "--unshare-pid", "--unshare-ipc", "--die-with-parent", "--new-session"):
                self.assertIn(option, call["box"])
            self.assertIn(("--cap-drop", "ALL"), list(zip(call["box"], call["box"][1:])))
            self.assertIn("safe.directory=*", call["command"])
            self.assertEqual(mounts.at("/run/git/ignore"), ["/run/git/ignore", str(ignores), False])
            for path in (tree / "x", main / ".git/HEAD", main / ".git/worktrees/tree/HEAD"):
                self.assertTrue(mounts.shows(path), path)
            for path in (main / "x", self.login, self.home / ".gitconfig", self.home / ".ssh/id", self.home / ".config/git/credentials", self.home / "x",
                         "/tmp/x", "/run/docker.sock", "/run/user/1000/bus", "/var/x"):
                self.assertFalse(mounts.shows(path), path)
            self.assertNotIn("API_KEY", call["environ"])
        # bwrap would show all of / for an empty name.
        (self.home / ".gitconfig").write_text("[core]\n\texcludesFile =\n")
        calls = [call for call in self.run_cli(argv=self.argv(cd=tree)).calls if "ls-files" in call["command"]]
        self.assertEqual([word for call in calls for word in call["box"] if word in ("", "/run/git/ignore")], [])

    def test_git_does_not_see_the_home_folder_when_that_is_the_repository(self):
        subprocess.run(["git", "init", "-q"], cwd=self.home, check=True)
        calls = [call for call in self.run_cli().calls if "ls-files" in call["command"]]
        self.assertEqual(len(calls), 2)
        for call in calls:
            mounts = Mounts(call["box"])
            for path in (self.work / "x", self.home / ".gitignore", self.home / ".git/HEAD"):
                self.assertTrue(mounts.shows(path), path)
            for path in (self.login, self.home / ".ssh/id"):
                self.assertFalse(mounts.shows(path), path)

    def test_a_home_folder_in_usr_is_hidden_and_one_that_is_the_root_hides_nothing_else(self):
        for home in ("/usr/local/corp/home/me", "/"):
            with self.subTest(home), mock.patch.dict(os.environ, {"HOME": home}):
                mounts = Mounts(external_model.sandbox("bwrap", *external_model.show(os.path.join(home, "work")))[1:-1])
                self.assertEqual(mounts.writable(), {"/dev": None, "/proc": None})
                self.assertFalse(mounts.shows(os.path.join(home, ".ssh/id")))
                for path in (os.path.join(home, "work/x"), "/usr/bin/env", "/etc/passwd"):
                    self.assertTrue(mounts.shows(path), path)

    def test_a_repository_cannot_have_the_sandbox_for_git_show_another_folder(self):
        (self.home / ".ssh").mkdir()
        data = self.work / "data"
        data.mkdir()
        (data / "HEAD").write_text("ref: refs/heads/main\n")
        for pointer, common in ((self.home / ".ssh", None), (data, "/"), (data, "../../.ssh")):
            with self.subTest(pointer, common=common):
                (self.work / ".git").write_text("gitdir: %s\n" % pointer)
                if common:
                    (data / "commondir").write_text(common + "\n")
                result = self.run_cli()
                self.assertStatus(result, "ok")
                self.assertEqual([call for call in result.calls if "ls-files" in call["command"]], [])

    def test_what_runs_inside_is_cut_off_from_other_processes_and_ends_with_the_script(self):
        box = self.run_call(self.run_cli())["box"]
        for option in ("--unshare-pid", "--unshare-ipc", "--die-with-parent", "--new-session"):
            self.assertIn(option, box)
        self.assertIn(("--cap-drop", "ALL"), list(zip(box, box[1:])))

    def test_agy_and_bwrap_see_none_of_the_callers_environment_but_the_proxy(self):
        env = {"API_KEY": "secret", "GEMINI_API_KEY": "secret", "GOOGLE_GEMINI_BASE_URL": "http://x", "USER": "me", "HTTPS_PROXY": "http://p:1",
               "no_proxy": "localhost", "LD_PRELOAD": "", "PYTHONPATH": "/x"}
        for call in self.run_cli(env=env).calls:
            seen = call["environ"]
            seen.pop("LC_CTYPE", None)  # the fake's Python may set it
            self.assertEqual(seen, {"HOME": str(self.home), "USER": "me", "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8",
                                    "HTTPS_PROXY": "http://p:1", "no_proxy": "localhost",
                                    "AGY_CLI_FORCE_FILE_TOKEN_STORAGE": "1", "AGY_CLI_DISABLE_AUTO_UPDATE": "1"})

    def test_everything_runs_in_the_sandbox_that_was_tried_first(self):
        result = self.run_cli(runs=[failure(QUOTA)], usage=usage())
        agy = str(self.bin / "agy")
        self.assertEqual([call["command"][:3] for call in result.calls],
                         [["sh", "-c", external_model.SANDBOX_CHECK], [agy, "login", "--status"], [agy, "--no-server", "--agent=external-model"], [agy, "usage", "--json"]])
        boxes = [[word for word in call["box"] if not word.isdigit()] for call in result.calls]
        self.assertEqual(boxes, [boxes[0]] * 4)

    def test_a_sandbox_that_cannot_start_blocks_the_run_in_a_container_too(self):
        subprocess.run(["git", "init", "-q"], cwd=self.work, check=True)
        for markers in ((), ("/",)):
            for name, step in (("says why", {"exit": 1, "stderr": BWRAP}), ("says nothing", {"exit": 1})):
                with self.subTest(name, markers=markers), mock.patch.object(external_cli, "CONTAINER_MARKERS", markers):
                    result = self.run_cli(bwrap=[step])
                    self.assertStatus(result, "blocked no-sandbox", step.get("stderr", "").strip(), "bwrap-userns-restrict", str(MANUAL))
                    self.assertOnlyChecked(result)
        (self.bin / "bwrap").unlink()
        self.assertStatus(self.run_cli(), "blocked no-sandbox", "bubblewrap")
        self.assertFalse(self.questions.exists())
        self.assertIn("sudo apparmor_parser -r /etc/apparmor.d/bwrap-userns-restrict\n", (HERE.parents[2] / MANUAL).read_text())

    def test_a_bwrap_that_only_runs_the_command_is_no_sandbox(self):
        # Its `test` says yes to all, so the check must not go by one.
        (self.bin / "bwrap").write_text('#!/bin/sh\nwhile [ "$1" != -- ]; do shift; done; shift; [ "$1" = test ] && exit 0; exec "$@"\n')
        scratch = uuid.uuid4()
        with mock.patch.object(external_model.uuid, "uuid4", return_value=scratch):
            self.assertStatus(self.run_cli(), "blocked no-sandbox")
        self.assertFalse(self.questions.exists())
        self.assertFalse(os.path.exists("/tmp/.external-model-check-" + scratch.hex))

    def test_the_check_of_the_sandbox_goes_by_what_it_can_write(self):
        def passes(scratch, folder=None):
            return subprocess.run(external_model.sandbox_check(str(scratch), folder and str(folder)), capture_output=True).returncode == 0

        # A path in a folder that isn't there stands for what a sandbox keeps from being written, also for root.
        nowhere, outside, closed, open_git = self.tmp / "none/new", self.tmp / "new", self.tmp / "tree", self.tmp / "open"
        (closed / ".git").mkdir(parents=True)  # a folder can't be opened for writing, so this .git is out of reach
        open_git.mkdir()
        (open_git / ".git").write_text("gitdir: x\n")
        for name, expected, arguments in (("answer", True, (nowhere,)), ("/tmp is open", False, (outside,)),
                                          ("write", True, (nowhere, closed)), ("/tmp is open to write", False, (outside, closed)),
                                          (".git is open", False, (nowhere, open_git)),
                                          ("the worktree is closed", False, (nowhere, self.tmp / "none"))):
            with self.subTest(name):
                self.assertEqual(passes(*arguments), expected)
        self.assertEqual((os.listdir(closed), os.listdir(open_git), outside.exists()), ([".git"], [".git"], False))
        self.assertEqual((open_git / ".git").read_text(), "gitdir: x\n")

    def test_a_sandbox_that_stops_starting_later_is_blocked(self):
        def stops_at(call):
            result = self.run_cli(bwrap=[None] * call + [{"exit": 1, "stderr": BWRAP}])
            self.assertStatus(result, "blocked no-sandbox", BWRAP.strip(), "bwrap-userns-restrict")
            self.assertEqual((len(result.calls), result.questions), (call + 1, []))

        stops_at(2)
        subprocess.run(["git", "init", "-q"], cwd=self.work, check=True)
        for call in (2, 3, 4):  # the two times that git runs, then agy
            with self.subTest(call):
                stops_at(call)

    def test_a_git_that_fails_in_its_sandbox_does_not_block_the_run(self):
        subprocess.run(["git", "init", "-q"], cwd=self.work, check=True)
        (self.work / ".gitignore").write_text("notes.txt\n")
        for step in ({"exit": 128, "stderr": "fatal: not a git repository\n"}, {"exit": 1},
                     {"exit": 1, "stderr": "bwrap: execvp git: No such file or directory\n"}):
            for call in (2, 3):
                with self.subTest(step, call=call):
                    result = self.run_cli(bwrap=[None] * call + [step])
                    self.assertStatus(result, "ok")
                    self.assertIn("\n\n.gitignore\nnotes.txt\n\n", self.run_call(result)["agent"])

    def test_an_answer_about_bwrap_is_still_ok(self):
        self.assertStatus(self.run_cli(runs=[{"messages": [BWRAP], "stderr": BWRAP}]), "ok")

    def test_name_servers_and_certificates_that_are_kept_outside_of_etc_are_shown(self):
        real = os.path.realpath
        for link, target in (("/etc/resolv.conf", "/run/systemd/resolve/stub-resolv.conf"), ("/etc/resolv.conf", "/mnt/wsl/resolv.conf"),
                             ("/etc/ssl/certs", "/var/lib/ca-certificates/pem"),
                             ("/etc/ssl/ca-bundle.pem", "/var/lib/ca-certificates/ca-bundle.pem")):
            with mock.patch.object(os.path, "realpath", lambda path, **options: target if path == link else real(path, **options)):
                mounts = Mounts(external_model.gemini_sandbox("bwrap", "/x/agy", "/x", 9)[1:-1])
            self.assertTrue(mounts.shows(target))
            self.assertFalse(mounts.shows(os.path.dirname(target)))

    def test_only_reading_is_allowed_and_not_from_the_login_or_proc(self):
        def permissions():
            command = self.run_call(self.run_cli())["command"]
            return json.loads(next(word for word in command if word.startswith("--settings=")).partition("=")[2])["permissions"]

        nothing_else = {"write_file(*)", "command(*)", "unsandboxed(*)", "mcp(*)", "read_url(*)", "execute_url(*)"}
        gemini = self.home / ".gemini"
        self.assertEqual(permissions()["allow"], ["read_file(*)"])
        self.assertEqual(set(permissions()["deny"]), nothing_else | {"read_file(/proc)", "read_file(%s)" % gemini} | {
            "read_file(%s%s)" % (self.login, end) for end in ("", "-session")})
        moved = self.tmp / "dotfiles"
        gemini.rename(moved)
        gemini.symlink_to(moved)
        self.assertTrue({"read_file(%s)" % gemini, "read_file(%s)" % moved} < set(permissions()["deny"]))


class WriteTests(ListCase):
    """What only Gemini does with --mode write. The rest is in test_external_model_write.py."""

    def setUp(self):
        super().setUp()
        self.work = self.home / "tree"
        self.main = self.repository("code.py", folder=self.home / "main")
        self.git("worktree", "add", "-q", str(self.work), "-b", "work", cwd=self.main)

    def argv(self, mode="write", **more):
        return super().argv(mode=mode, **more)

    def environ(self, **env):
        environ = super().environ(**env)  # the script reads git's settings
        return {**environ, "PATH": os.pathsep.join([environ["PATH"], os.path.dirname(shutil.which("git"))])}

    def run_steps(self, *runs, **fake):
        """Each of `runs` may have "sh", which runs in the worktree."""
        return self.run_cli(runs=[{**run, "sh": "cd '%s'; %s" % (self.work, run.get("sh", ""))} for run in runs], **fake)

    def test_the_model_may_change_files_only_in_the_folder_and_not_its_git_data(self):
        call = self.run_call(self.run_steps({"sh": "echo > new"}))
        mounts = Mounts(call["box"])
        gemini = self.home / ".gemini"
        self.assertEqual(mounts.writable(), {"/dev": None, "/proc": None, str(gemini / "antigravity-cli"): None,
                                             str(gemini / "config/projects"): None, str(self.work): str(self.work)})
        self.assertEqual(mounts.at(str(self.work / ".git")), [str(self.work / ".git"), str(self.work / ".git"), False])
        for path in (self.main / "code.py", self.main / ".git/HEAD", self.home / ".ssh/id", "/tmp/x", "/run/docker.sock"):
            self.assertFalse(mounts.shows(path), path)
        self.assertEqual(mounts.at(call["box"][call["box"].index("--chdir") + 1]), ["/", None, False])

    def test_the_model_gets_the_tools_for_single_files_and_no_others(self):
        call = self.run_call(self.run_steps({"sh": "echo > new"}))
        header = call["agent"].split("---\n")[1]
        self.assertEqual(header.partition("tools:\n")[2], "  - read_file\n  - write_file\n  - edit_file\n")
        self.assertIn("\nexcludeDefaultComponents: true\n", header)
        permissions = json.loads(next(word for word in call["command"] if word.startswith("--settings=")).partition("=")[2])["permissions"]
        self.assertEqual(permissions["allow"], ["read_file(*)", "write_file(*)"])
        private = [str(self.home / ".gemini"), str(self.login), str(self.login) + "-session", "/proc"]
        self.assertEqual(set(permissions["deny"]), {"command(*)", "unsandboxed(*)", "mcp(*)", "read_url(*)", "execute_url(*)"} | {
            "%s(%s)" % (action, path) for action in ("read_file", "write_file") for path in private})

    def test_the_model_is_told_to_begin_and_who_runs_the_tests(self):
        agent = self.run_call(self.run_steps({"sh": "echo > new"}))["agent"]
        for words in ("Change files only in %s, but not its .git." % self.work, "don't ask whether to begin", "Don't commit.",
                      "which tests the caller should run"):
            self.assertIn(words, agent)
        self.assertNotIn("You can't change files", agent)
        answers = self.run_call(self.run_cli(argv=self.argv(mode="answer")))["agent"]
        self.assertIn("You can't change files", answers)
        self.assertNotIn("begin", answers)

    def test_a_sandbox_that_cannot_start_or_keeps_the_folder_as_it_is_blocks_the_run_in_a_container_too(self):
        for markers in ((), ("/",)):
            with self.subTest(markers), mock.patch.object(external_cli, "CONTAINER_MARKERS", markers):
                result = self.run_cli(bwrap=[{"exit": 1, "stderr": BWRAP}])
                self.assertStatus(result, "blocked no-sandbox", BWRAP.strip())
                self.assertOnlyChecked(result, self.work)
                self.assertFalse(self.questions.exists())

    def test_a_second_run_gets_a_new_list_and_is_told_what_was_changed(self):
        past = {"stdout": usage((0, MINUTE))["stdout"].replace("2026", "2020")}
        with mock.patch.object(external_cli, "RETRY_MARGIN", 0):
            result = self.run_steps({**failure(QUOTA), "sh": "echo > new.py"}, {"messages": ["done"]}, usage=past)
        self.assertStatus(result, "ok")
        first, second = (call["agent"] for call in result.runs)
        self.assertEqual((self.files(first), self.files(second)), (["code.py"], ["code.py", "new.py"]))
        self.assertNotIn("cut off", first)
        self.assertIn("instead of starting over:\nnew.py\n", second)

    def test_a_model_that_only_asks_whether_to_begin_is_told_to_begin_once(self):
        result = self.run_steps({"messages": ["Shall I begin?"]})
        self.assertStatus(result, "ok")
        self.assertEqual(["this is it" in call["agent"] for call in result.runs], [False, True])
        self.assertEqual(result.questions, ["a question\n"] * 2)
        self.assertEqual(len(self.run_steps({"messages": ["It is right.\n\nNO CHANGES NEEDED"]}).runs), 1)

    def test_what_a_run_left_behind_is_in_the_status(self):
        for step, status in (({**failure("network error"), "sh": "echo > new"}, "partial error"), (failure("network error"), "skipped error"),
                             ({"sh": "mkdir -p a/.git"}, "unsafe git"), ({**failure("network error"), "sh": "mkdir -p a/.git"}, "unsafe git")):
            with self.subTest(status):
                self.assertStatus(self.run_steps(step), status)
                self.git("clean", "-qffdx")


class FolderTests(GeminiCase):
    def test_a_folder_that_would_show_what_is_hidden_is_a_usage_error_that_leaves_an_old_answer_alone(self):
        link = self.tmp / "link"
        link.symlink_to(self.home)
        self.answer.write_text("an old answer")
        to_login = self.tmp / "link to the login"
        to_login.symlink_to(self.login.parent)
        for cd in ("/", "/run", "/proc", "/proc/sys", self.home, self.home.parent, link, self.work / "..", self.home / ".gemini",
                   self.login.parent, to_login):
            with self.subTest(cd):
                self.assertUsageError(self.run_cli(argv=self.argv(cd=cd)), "--cd", "kept from Gemini")
        moved = self.tmp / "dotfiles"
        (self.home / ".gemini").rename(moved)
        (self.home / ".gemini").symlink_to(moved)
        self.assertUsageError(self.run_cli(argv=self.argv(cd=moved)), "--cd", "kept from Gemini")
        mounted, real = self.tmp / "home mounted again", os.path.samefile
        mounted.mkdir()
        with mock.patch.object(os.path, "samefile", lambda one, other: real(one, other) or {str(one), str(other)} == {str(mounted), str(self.home)}):
            self.assertUsageError(self.run_cli(argv=self.argv(cd=mounted)), "--cd", "kept from Gemini")
        self.assertEqual(self.answer.read_text(), "an old answer")

    def test_a_folder_whose_name_cannot_be_told_to_the_model_is_a_usage_error(self):
        folder = os.path.join(os.fsencode(self.tmp), b"caf\xe9")
        os.mkdir(folder)
        self.assertUsageError(self.run_cli(argv=self.argv(cd=os.fsdecode(folder))), "--cd", "UTF-8")

    @unittest.skipIf(os.geteuid() == 0, "root can read anything")
    def test_a_folder_that_cannot_be_read_is_a_usage_error(self):
        self.work.chmod(0)
        self.addCleanup(self.work.chmod, 0o755)
        self.assertUsageError(self.run_cli(), "--cd", "can't be read")

    def test_an_out_that_is_a_login_is_a_usage_error_and_the_login_survives(self):
        codex = self.home / ".codex/auth.json"
        codex.parent.mkdir()
        codex.write_text("another made-up login")
        (self.tmp / "link").symlink_to(self.login)
        for out in (self.login, str(self.login) + "-session", self.tmp / "link", codex):
            for tool in ("gemini", "codex"):
                with self.subTest(out, tool=tool):
                    argv = self.argv(out=out)
                    argv[1] = tool
                    self.assertUsageError(self.run_cli(argv=argv), "--out", "login")
        self.assertEqual((self.login.read_text(), codex.read_text()), ("a made-up login", "another made-up login"))


if __name__ == "__main__":
    unittest.main()
