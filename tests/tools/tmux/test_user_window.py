"""The other use of tools:tmux: a window in the user's own tmux. These tests run the shell blocks of that section of
SKILL.md, as written there, in bash and in zsh, against a `-L` server that plays the user's. TMUX points at that
server, and TMUX_TMPDIR at a folder of the test's own, so a block that lost its TMUX still cannot reach the
developer's tmux."""
import os
import re
import shlex
import shutil
import subprocess
import time
import unittest
from pathlib import Path

from .test_tmux import TmuxCase

SKILL = Path(__file__).resolve().parents[3] / "plugins/tools/skills/tmux/SKILL.md"
SECTION = "\n## 使用者要看或要操作時"
CI = os.environ.get("CI") == "true"
SHELLS = [shell for shell in ("bash", "zsh") if CI or shutil.which(shell)]


def block(marker):
    """The one shell block of that section which contains `marker`."""
    section = SKILL.read_text().split(SECTION, 1)[1].split("\n## ", 1)[0]
    found = [b for b in re.findall(r"^```bash\n(.*?)^```$", section, re.M | re.S) if marker in b]
    if len(found) != 1:
        raise AssertionError(f"{len(found)} blocks contain {marker!r}")
    return found[0]


class UserTmux(TmuxCase):
    """The user's server: session `work` holds the agent's pane, session `other` is a second one."""
    config = ""

    def setUp(self):
        super().setUp()
        self.env["TMUX_TMPDIR"] = str(self.tmp)
        self.env.pop("TMUX_PANE", None)
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.env["HOME"] = str(self.home)
        self.env.pop("ZDOTDIR", None)
        # Ubuntu's global zshrc runs compinit, which can stop the startup with a question of its own
        (self.home / ".zshenv").write_text("skip_global_compinit=1\n")
        self.rc("PS1='ready> '")
        self.use_shell("bash")

    def rc(self, text):
        """What the user's shell runs while it starts."""
        for name in (".zshrc", ".bash_profile"):
            (self.home / name).write_text(text + "\n")

    def use_shell(self, user_shell):
        self.kill(self.socket)
        conf = self.tmp / "user.conf"
        conf.write_text(f"set -g default-shell {shutil.which(user_shell)}\n{self.config}")
        subprocess.run(["tmux", "-L", self.socket, "-f", str(conf), "new-session", "-d", "-s", "work", "-n", "agent",
                        "-x", "120", "-y", "30", "sleep 120"], env=self.env, check=True)
        self.tmux("new-session", "-d", "-s", "other", "-x", "120", "-y", "30", "sleep 120")
        path, pid = self.display("", "#{socket_path} #{pid}").split()
        self.sockets[self.socket] = Path(path)
        self.agent = self.display("work:", "#{pane_id}")
        self.agent_env = {**self.env, "TMUX": f"{path},{pid},0", "TMUX_PANE": self.agent}

    def display(self, target, template):
        args = ["-t", target] if target else []
        return self.tmux("display-message", "-p", *args, template).stdout.strip()

    def panes(self):
        return set(self.tmux("list-panes", "-a", "-F", "#{pane_id}").stdout.split())

    def screen(self, pane):
        return self.tmux("capture-pane", "-p", "-J", "-t", pane).stdout

    def wait(self, what, condition, timeout=10.0):
        deadline = time.monotonic() + timeout
        while not condition():
            self.assertLess(time.monotonic(), deadline, f"waited for {what}")
            time.sleep(0.05)

    def attach(self, session):
        """A client of the user's, looking at `session`."""
        term = f"{self.socket}-term"
        self.addCleanup(self.kill, term)
        self.tmux("new-session", "-d", "-x", "120", "-y", "30",
                  f"env -u TMUX tmux -L {self.socket} attach -t {session}", socket=term)
        self.wait("the client", lambda: session in self.tmux("list-clients", "-F", "#{session_name}").stdout.split())

    def agent_runs(self, script, shell="bash", env=None):
        """One command of the agent's: a fresh shell, so it carries nothing over."""
        return subprocess.run([shell, "-c", script], env=env or self.agent_env, capture_output=True, text=True,
                              timeout=30)

    def open_window(self, name="job", folder=None, shell="bash"):
        script = block("new-window").replace("<名字>", shlex.quote(name))
        script = script.replace("<工作目錄>", shlex.quote(str(folder or self.tmp)))
        result = self.agent_runs(f'{script}\nprintf "%s\\n%s\\n" "$mine" "$pane"', shell)
        self.assertEqual(result.returncode, 0, result.stderr)
        mine, pane = result.stdout.splitlines()
        self.assertRegex(mine, r"^%\d+ \d+$")
        self.assertEqual(mine.split()[0], pane)
        return mine, pane

    def with_window(self, mine, script, shell="bash"):
        pane = mine.split()[0]
        return self.agent_runs(f"mine={shlex.quote(mine)}\npane={shlex.quote(pane)}\n{script}", shell)

    def is_mine(self, mine, shell="bash"):
        return self.with_window(mine, block("grep -qxF \"$mine\"\n"), shell).returncode == 0

    def is_ready(self, mine, shell="bash"):
        return self.with_window(mine, block("ready()") + "ready", shell).returncode == 0

    def state(self, mine, shell="bash"):
        return self.with_window(mine, block("#{window_active_clients}"), shell).stdout.strip()

    def close(self, mine, shell="bash"):
        return self.with_window(mine, block("kill-pane"), shell)

    def type_line(self, pane, text):
        self.tmux("send-keys", "-t", pane, "-l", "--", text)
        self.tmux("send-keys", "-t", pane, "Enter")


class InsideTmux(UserTmux):
    def check(self, env, shell):
        return self.agent_runs(block("${TMUX:-}"), shell, env).returncode == 0

    def test_passes_only_from_a_live_pane(self):
        without = {k: v for k, v in self.agent_env.items() if k not in ("TMUX", "TMUX_PANE")}
        # without TMUX, tmux talks to the default server, which may well have a pane of that number
        self.addCleanup(self.kill, "default")
        self.tmux("new-session", "-d", "sleep 120", socket="default")
        theirs = self.tmux("list-panes", "-F", "#{pane_id}", socket="default").stdout.strip()
        cases = {
            "only a pane number": {**without, "TMUX_PANE": theirs},
            "outside tmux": without,
            "no pane": {**without, "TMUX": self.agent_env["TMUX"]},
            "the pane is closed": {**self.agent_env, "TMUX_PANE": "%999"},
            "the server is gone": {**self.agent_env, "TMUX": f"{self.tmp}/gone,1,0"},
        }
        for shell in SHELLS:
            with self.subTest(shell=shell):
                self.assertTrue(self.check(self.agent_env, shell))
                for name, env in cases.items():
                    with self.subTest(case=name):
                        self.assertFalse(self.check(env, shell))


class OpeningAWindow(UserTmux):
    def test_it_is_in_the_agents_session_and_nobody_is_moved_there(self):
        self.attach("other")  # the user is busy elsewhere, so tmux would pick `other` if the block let it
        for shell in SHELLS:
            with self.subTest(shell=shell):
                before = [self.display(s, "#{window_id}") for s in ("work:", "other:")]
                _, pane = self.open_window(name=f"login-{shell}", shell=shell)
                self.assertEqual(self.display(pane, "#{session_name} #{window_name}"), f"work login-{shell}")
                self.assertEqual([self.display(s, "#{window_id}") for s in ("work:", "other:")], before)

    def test_it_follows_the_agents_pane_to_another_session(self):
        self.tmux("split-window", "-d", "-t", self.agent, "sleep 120")
        self.tmux("break-pane", "-d", "-s", self.agent, "-t", "other:")
        _, pane = self.open_window()
        self.assertEqual(self.display(pane, "#{session_name}"), "other")

    def test_hash_and_trailing_semicolon_are_written_the_way_the_skill_says(self):
        folder = (self.tmp / "c#{pane_id}#D;").resolve()
        folder.mkdir()
        mine, pane = self.open_window(name="n##{pane_id}\\;", folder=str(folder).replace("#", "##")[:-1] + "\\;")
        self.assertEqual(self.display(pane, "#{window_name}"), "n#{pane_id};")
        self.wait("the prompt", lambda: self.is_ready(mine))
        self.type_line(pane, "pwd > out.txt")
        self.wait("pwd", lambda: (folder / "out.txt").exists() and (folder / "out.txt").read_text().endswith("\n"))
        self.assertEqual(Path((folder / "out.txt").read_text().strip()).resolve(), folder)


class WhichPane(UserTmux):
    def test_it_is_still_mine_after_the_user_renames_and_moves_it(self):
        mine, pane = self.open_window()
        self.tmux("rename-window", "-t", pane, "renamed")
        self.tmux("move-window", "-s", pane, "-t", "other:7")
        for shell in SHELLS:
            with self.subTest(shell=shell):
                self.assertTrue(self.is_mine(mine, shell))

    def test_a_closed_window_is_not_mine_although_display_message_still_succeeds(self):
        mine, pane = self.open_window()
        self.tmux("kill-pane", "-t", pane)
        for shell in SHELLS:
            with self.subTest(shell=shell):
                self.assertFalse(self.is_mine(mine, shell))
                self.assertEqual(self.state(mine, shell), "")
        gone = self.tmux("display-message", "-p", "-t", pane, "[#{pane_id}]", check=False)
        self.assertEqual((gone.returncode, gone.stdout.strip()), (0, "[]"))

    def test_after_a_restart_the_same_pane_id_is_somebody_elses(self):
        mine, pane = self.open_window()
        self.tmux("kill-server")
        self.wait("the server to end", lambda: self.tmux("list-sessions", check=False).returncode != 0)
        self.use_shell("bash")
        while pane not in self.panes():
            self.tmux("new-window", "-d", "-t", "work:", "sleep 120")
        before = self.panes()
        self.assertFalse(self.is_mine(mine))
        self.assertEqual(self.state(mine), "")
        self.assertNotEqual(self.close(mine).returncode, 0)
        self.assertEqual(self.panes(), before)


class ShellReady(UserTmux):
    ask = {"bash": "read -n 1 -p 'Update [y/n]? ' answer", "zsh": "read -q 'answer?Update [y/n]? '"}

    def test_not_while_a_startup_question_waits(self):
        for user_shell in SHELLS:
            with self.subTest(shell=user_shell):
                self.use_shell(user_shell)
                self.rc(f"{self.ask[user_shell]}; PS1='ready> '")
                mine, pane = self.open_window()
                self.wait("the question", lambda: "Update" in self.screen(pane))
                self.assertFalse(self.is_ready(mine))
                self.tmux("send-keys", "-t", pane, "-l", "n")
                self.wait("the prompt", lambda: self.is_ready(mine))
                self.assertIn("ready>", self.screen(pane))

    def test_not_while_startup_is_still_running_and_then_the_line_arrives_whole(self):
        for user_shell in SHELLS:
            for agent_shell in SHELLS:
                with self.subTest(user=user_shell, agent=agent_shell):
                    self.use_shell(user_shell)
                    started = self.tmp / f"started-{user_shell}-{agent_shell}"
                    self.rc(f"while [ ! -e {started} ]; do sleep 0.1; done; PS1='ready> '")
                    mine, pane = self.open_window()
                    time.sleep(0.5)
                    self.assertFalse(self.is_ready(mine, agent_shell))
                    started.touch()
                    self.wait("the prompt", lambda: self.is_ready(mine, agent_shell))
                    out = self.tmp / f"out-{user_shell}-{agent_shell}"
                    self.type_line(pane, f"echo whole > {out}")
                    self.wait("the line", lambda: out.exists() and out.read_text() == "whole\n")


class RunningInTheShell(UserTmux):
    def test_the_end_shows_in_the_file_and_not_in_pane_dead(self):
        mine, pane = self.open_window()
        self.wait("the prompt", lambda: self.is_ready(mine))
        out = self.tmp / "exit-code"
        self.type_line(pane, f"sh -c 'exit 3'; echo $? > {out}")
        self.wait("the exit code", lambda: out.exists() and out.read_text() == "3\n")
        self.assertEqual(self.display(pane, "#{pane_dead}"), "0")


class UsingTheWindow(UserTmux):
    def test_an_untouched_window_reads_0_1_0(self):
        self.attach("work")
        mine, _ = self.open_window()
        for shell in SHELLS:
            with self.subTest(shell=shell):
                self.assertEqual(self.state(mine, shell), "0 1 0")

    def test_the_user_looking_at_it_shows(self):
        self.attach("work")
        mine, pane = self.open_window()
        self.tmux("select-window", "-t", pane)
        self.assertEqual(self.state(mine), "1 1 0")

    def test_the_user_splitting_it_shows(self):
        mine, pane = self.open_window()
        self.tmux("split-window", "-d", "-t", pane, "sleep 120")
        self.assertEqual(self.state(mine), "0 2 0")

    def test_copy_mode_shows_and_would_swallow_what_is_sent(self):
        mine, pane = self.open_window()
        self.wait("the prompt", lambda: self.is_ready(mine))
        self.tmux("copy-mode", "-t", pane)
        self.assertEqual(self.state(mine), "0 1 1")
        out = self.tmp / "swallowed"
        # in copy mode the keys are copy-mode commands, so tmux may also report one of them as an error
        self.tmux("send-keys", "-t", pane, "-l", "--", f"echo x > {out}", check=False)
        self.tmux("send-keys", "-t", pane, "Enter", check=False)
        time.sleep(0.5)
        self.assertFalse(out.exists())


    def test_with_synchronized_panes_what_is_sent_reaches_the_users_pane_too(self):
        mine, pane = self.open_window()
        theirs = self.tmp / "theirs"
        self.tmux("split-window", "-d", "-t", pane, f"cat > {theirs}")
        self.tmux("set-option", "-w", "-t", pane, "synchronize-panes", "on")
        self.wait("the other pane", theirs.exists)
        self.type_line(pane, "for both")
        self.wait("the other pane to get it", lambda: theirs.read_text() == "for both\n")


class Closing(UserTmux):
    def test_only_my_pane_goes_when_the_user_joined_it_into_their_window(self):
        for shell in SHELLS:
            with self.subTest(shell=shell):
                mine, pane = self.open_window(shell=shell)
                self.tmux("join-pane", "-d", "-s", pane, "-t", self.agent)
                before = self.panes()
                self.assertEqual(self.close(mine, shell).returncode, 0)
                self.assertEqual(self.panes(), before - {pane})


class CustomisedTmux(UserTmux):
    """Settings a user may have that change what names, numbers and finished shells look like."""
    config = ("set -g base-index 1\nsetw -g pane-base-index 1\nset -g prefix C-a\nunbind C-b\n"
              "set -g remain-on-exit on\nset -g allow-rename on\nset -g renumber-windows on\nset -g mouse on\n")

    def test_open_type_report_and_close(self):
        for shell in SHELLS:
            with self.subTest(shell=shell):
                before = self.panes()
                mine, pane = self.open_window(name=f"build-{shell}", shell=shell)
                self.wait("the prompt", lambda: self.is_ready(mine, shell))
                self.assertEqual(self.state(mine, shell), "0 1 0")
                self.type_line(pane, "printf '\\033krenamed\\033\\\\'; exit")
                self.wait("the shell to end", lambda: self.display(pane, "#{pane_dead}") == "1")
                told = self.with_window(mine, block("#{session_attached}"), shell).stdout.strip()
                index = self.display(pane, "#{window_index}")
                self.assertEqual(told, f"session work，window {index}:renamed，attach 的 client: 0")
                self.assertTrue(self.is_mine(mine, shell))
                self.assertEqual(self.close(mine, shell).returncode, 0)
                self.assertEqual(self.panes(), before)


if __name__ == "__main__":
    unittest.main()
