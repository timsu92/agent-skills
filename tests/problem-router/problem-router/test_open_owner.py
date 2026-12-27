"""open-owner.sh with a real tmux and a real shell, and a fake `claude`. Every test runs its own tmux server with
`-L` and `-f /dev/null`, so it never touches the developer's tmux. The tests run once for each shell the script
supports. In CI (CI=true) a missing tmux or zsh fails instead of being left out, so the checks cannot silently stop.
What the real Claude Code does with the command is checked by open-owner-real/run.sh."""
import json
import os
import pathlib
import shutil
import signal
import subprocess
import tempfile
import time
import unittest
import uuid

ROOT = pathlib.Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "plugins/problem-router/skills/problem-router/open-owner.sh"
FAKES = pathlib.Path(__file__).with_name("fakes")
CI = os.environ.get("CI") == "true"

if shutil.which("tmux") is None and not CI:
    raise unittest.SkipTest("tmux is not installed")


class OpenOwner:
    shell = rc = ask = None

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        for name in "home", "repo", "fake/sessions", "fake/calls":
            (self.tmp / name).mkdir(parents=True)
        self.env = {
            "PATH": f"{FAKES}:{os.environ['PATH']}", "HOME": str(self.tmp / "home"), "LANG": "C.UTF-8",
            "TERM": "xterm-256color", "FAKE_CLAUDE_DIR": str(self.tmp / "fake"), "OPEN_OWNER_TIMEOUT": "15",
        }
        self.write_rc("")
        self.socket = f"open-owner-test-{uuid.uuid4().hex[:8]}"
        self.tmux("start-server", ";", "set-option", "-g", "default-shell", shutil.which(self.shell), ";",
                  "new-session", "-d", "-s", "user", "-n", "main", "-x", "150", "-y", "40", "sleep 300")
        path, pid, self.pane = self.tmux("display-message", "-p", "#{socket_path} #{pid} #{pane_id}").split()
        self.addCleanup(pathlib.Path(path).unlink, missing_ok=True)
        self.addCleanup(self.tmux, "kill-server")
        self.env |= {"TMUX": f"{path},{pid},0", "TMUX_PANE": self.pane}
        self.file = self.tmp / "first.md"
        self.file.write_text("你是這一組的 owner。\n")

    def write_rc(self, first):
        # /etc/profile sets PATH again in a login shell.
        (self.tmp / "home" / self.rc).write_text(f"{first}\nPATH='{self.env['PATH']}'\nPS1='ready> '\n")

    def tmux(self, *args):
        env = {k: v for k, v in self.env.items() if not k.startswith("TMUX")}
        return subprocess.run(["tmux", "-L", self.socket, "-f", "/dev/null", *args], env=env, check=True,
                              capture_output=True, text=True).stdout.strip()

    def windows(self):
        return self.tmux("list-windows", "-a", "-F", "#{session_name}:#{window_name}").splitlines()

    def popen(self, name="75-main-flow", folder=None, file=None, **env):
        command = ["bash", str(SCRIPT), name, str(folder or self.tmp / "repo"), str(file or self.file)]
        return subprocess.Popen(command, env={k: v for k, v in (self.env | env).items() if v is not None},
                                cwd=self.tmp, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def open(self, *args, **kwargs):
        process = self.popen(*args, **kwargs)
        out, err = process.communicate(timeout=50)
        return process.returncode, out, err

    def opened(self, *args, **kwargs):
        """The `claude` command the owner was started with."""
        code, self.out, self.err = self.open(*args, **kwargs)
        self.assertEqual(code, 0, self.err)
        newest = max((self.tmp / "fake/calls").iterdir(), key=lambda path: path.stat().st_mtime_ns)
        return json.loads(newest.read_text())

    def refused(self, text, *args, **kwargs):
        """Nothing was opened, or it was closed again, and stderr says why."""
        code, out, err = self.open(*args, **kwargs)
        self.assertEqual((code, out), (1, ""), err)
        self.assertIn(text, err)
        self.assertEqual(self.windows(), ["user:main"])
        return err

    def wait(self, condition):
        deadline = time.monotonic() + 15
        while not condition():
            self.assertLess(time.monotonic(), deadline, "waited 15 seconds")
            time.sleep(0.05)

    def screen(self):
        return self.tmux("capture-pane", "-p", "-t", "user:75-main-flow")

    def test_the_owner_gets_the_file_as_its_first_prompt(self):
        text = "a\tb `date` $HOME $(date) \"q\" 's' \\ !! 中文；結尾;\n\n第二段\n;"
        self.file.write_text(text + "\n")
        call = self.opened()
        self.assertEqual(call["argv"], ["--name=75-main-flow", "--", text])
        self.assertEqual(call["cwd"], str(self.tmp / "repo"))
        self.assertEqual(call["env"]["CLAUDE_CODE_NO_FLICKER"], "1")

    def test_prints_the_pane_and_the_name_once_the_owner_is_working(self):
        self.opened()
        self.assertGreater(time.time(), float((self.tmp / "fake/busy-since").read_text()))
        pane = self.tmux("list-panes", "-t", "user:75-main-flow", "-F", "#{pane_id}")
        self.assertEqual(self.out, f"pane: {pane}\nname: 75-main-flow\n")

    def test_opens_in_the_callers_tmux_session_without_taking_the_screen(self):
        self.tmux("new-session", "-d", "-s", "newer", "-n", "main", "sleep 300")
        self.opened()
        self.assertEqual(self.windows(), ["newer:main", "user:main", "user:75-main-flow"])
        self.assertEqual(self.tmux("display-message", "-p", "-t", "user:", "#{window_name}"), "main")

    def test_the_owner_runs_under_the_shell(self):
        self.opened()
        pid = self.tmux("display-message", "-p", "-t", "user:75-main-flow", "#{pane_pid}")
        self.assertIn(self.shell, pathlib.Path(f"/proc/{pid}/comm").read_text())

    def test_waits_for_a_question_the_shell_asks_at_startup(self):
        self.write_rc(self.ask)
        process = self.popen()
        self.wait(lambda: "user:75-main-flow" in self.windows() and "update?" in self.screen())
        time.sleep(1)
        self.assertNotIn("claude", self.screen())
        self.tmux("send-keys", "-t", "user:75-main-flow", "n")
        out, err = process.communicate(timeout=40)
        self.assertEqual((process.returncode, out.splitlines()[-1]), (0, "name: 75-main-flow"), err)

    def test_says_so_when_nobody_answers_the_question(self):
        self.write_rc(self.ask)
        self.assertIn("update?", self.refused("not ready for a command", OPEN_OWNER_TIMEOUT="2"))

    def test_shows_the_screen_when_the_owner_does_not_start(self):
        (self.tmp / "fake/behaviour").write_text("trust")
        self.assertIn("Trust this folder?", self.refused("did not start working", OPEN_OWNER_TIMEOUT="3"))

    def test_closes_the_window_when_it_is_stopped_halfway(self):
        (self.tmp / "fake/behaviour").write_text("trust")
        process = self.popen()
        self.wait(lambda: any((self.tmp / "fake/calls").iterdir()))
        process.send_signal(signal.SIGTERM)
        process.communicate(timeout=20)
        self.assertEqual(self.windows(), ["user:main"])

    def test_a_name_in_use_gives_the_name_the_owner_really_has(self):
        self.opened()
        self.opened()
        self.assertIn("name: 75-main-flow-quiet-river\n", self.out)
        self.assertEqual(self.windows(), ["user:main", "user:75-main-flow", "user:75-main-flow-quiet-river"])

    def test_the_owner_gets_the_callers_permission_mode(self):
        folder = self.tmp / "config/projects/-repo"
        folder.mkdir(parents=True)
        rows = [{"type": "permission-mode", "permissionMode": "default"},
                {"type": "user", "permissionMode": "bypassPermissions", "message": {}},
                {"type": "user", "toolUseResult": {"permissionMode": "plan"}},
                {"type": "assistant", "message": {"content": '"permissionMode":"plan"'}}]
        (folder / "abc.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows)
                                          + '{"type": "user", "permissionMode": "pl')  # still being written
        config = str(self.tmp / "config")
        call = self.opened(CLAUDE_CONFIG_DIR=config, CLAUDE_CODE_SESSION_ID="abc")
        self.assertEqual(call["argv"][1:4], ["--permission-mode", "bypassPermissions", "--"])
        self.assertEqual(call["env"]["CLAUDE_CONFIG_DIR"], config)
        self.assertEqual(self.err, "")

    def test_says_so_when_the_callers_permission_mode_is_unknown(self):
        self.assertNotIn("--permission-mode", self.opened()["argv"])
        self.assertIn("permission mode", self.err)

    def test_takes_relative_paths_and_odd_characters(self):
        folder = self.tmp / "c #H 'x' !! 專案"
        folder.mkdir()
        self.file.rename(folder / "first $x.md")
        call = self.opened("第 1 組", folder.name, f"{folder.name}/first $x.md")
        self.assertEqual(call["argv"], ["--name=第 1 組", "--", "你是這一組的 owner。"])
        self.assertEqual(call["cwd"], str(folder))

    def test_an_instruction_may_start_with_a_dash(self):
        self.file.write_text("-p 開頭\n")
        self.assertEqual(self.opened()["argv"][-2:], ["--", "-p 開頭"])

    def test_refuses_what_would_not_arrive_as_an_instruction(self):
        self.refused("cannot read", file="nothing.md")
        self.refused("cannot read", file=self.tmp / "repo")
        self.refused("no such folder", folder="nothing")
        self.refused("needs a name", name="")
        self.refused("not inside tmux", TMUX=None)
        for text, reason in ("\n \n", "empty"), ("/problem-router 開工\n", "starts with /"), ("字" * 43691, "128 KiB"):
            self.file.write_text(text)
            self.refused(reason)

    def test_the_longest_instruction_arrives(self):
        text = "字" * 43690
        self.file.write_text(text + "\n")
        self.assertEqual(self.opened()["argv"][-1], text)

    def test_wrong_usage_exits_2(self):
        result = subprocess.run(["bash", str(SCRIPT), "x"], env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("usage", result.stderr)


if CI or shutil.which("bash"):
    class OpenOwnerFromBash(OpenOwner, unittest.TestCase):
        shell, rc = "bash", ".bash_profile"
        ask = "read -rsn1 -p 'update? [y/n] '"

if CI or shutil.which("zsh"):
    class OpenOwnerFromZsh(OpenOwner, unittest.TestCase):
        shell, rc = "zsh", ".zshrc"
        ask = "read -q '?update? [y/n] '"


if __name__ == "__main__":
    unittest.main()
