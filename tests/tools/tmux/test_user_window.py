"""The other use of tools:tmux: a window in the user's own tmux. These tests run the shell blocks of that section of
SKILL.md, and the commands and numbers its sentences give, as written there, in bash and in zsh, against a `-L`
server that plays the user's. TMUX points at that server, and TMUX_TMPDIR at a folder of the test's own, so a block
that lost its TMUX still cannot reach the developer's tmux."""
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from itertools import product
from pathlib import Path

from .test_tmux import TmuxCase

SKILL = Path(__file__).resolve().parents[3] / "plugins/tools/skills/tmux/SKILL.md"
SECTION = "\n## 使用者要看或要操作時"
CI = os.environ.get("CI") == "true"
SHELLS = [shell for shell in ("bash", "zsh") if CI or shutil.which(shell)]


def section(heading):
    return SKILL.read_text().split(heading, 1)[1].split("\n## ", 1)[0]


def blocks(text):
    return re.findall(r"^```bash\n(.*?)^```$", text, re.M | re.S)


def only(found, what):
    if len(found) != 1:
        raise AssertionError(f"{len(found)} matches for {what!r}")
    return found[0]


def block(pattern):
    return only([b for b in blocks(section(SECTION)) if re.search(pattern, b)], pattern)


def prose(pattern):
    return only(re.findall(pattern, section(SECTION)), pattern)


IDENTITY = r'\Atmux list-panes .*"\$mine"\n\Z'
READY = r"\Aready\(\)"
REPORT = "attach 的 client"
SOMEBODY_LOOKS = r"\A\[ .*window_active_clients"
SCROLLED_BACK = r"\A! tmux .*pane_in_mode"
QUESTION_GONE = r"\A\{ ready && "


def send_block():
    target = prose(r"`main:0\.0` 換成 `([^`]+)`")
    sending = only(blocks(section("\n## 3. ")), "section 3")
    return sending.replace("t send-keys", "tmux send-keys").replace("main:0.0", target)


class UserTmux(TmuxCase):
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

    def attach(self, session, command=None):
        term = f"{self.socket}-term"
        self.addCleanup(self.kill, term)
        command = command or f"tmux -L {self.socket} attach -t {session}"
        self.tmux("new-session", "-d", "-x", "120", "-y", "30", f"env -u TMUX {command}", socket=term)
        self.wait("the client", lambda: session in self.tmux("list-clients", "-F", "#{session_name}").stdout.split())

    def agent_runs(self, script, shell="bash", env=None):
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
        return self.with_window(mine, block(IDENTITY), shell).returncode == 0

    def is_ready(self, mine, shell="bash"):
        return self.with_window(mine, block(READY) + "ready", shell).returncode == 0

    def ready_or_gone(self, mine, shell="bash"):
        return self.with_window(mine, block(READY) + block(r"\Aready \|\|"), shell)

    def over(self, mine, exit_file, shell="bash", question=None):
        condition = block(r"\A\[ -s ").replace("<檔案>", shlex.quote(str(exit_file)))
        if question is not None:
            last = prose(r"把條件最後的 `([^`]+)` 換成")
            self.assertTrue(condition.endswith(last + "\n"), condition)
            condition = condition.removesuffix(last + "\n") + block(QUESTION_GONE).replace("<問題的字>", question)
        return self.with_window(mine, block(READY) + condition, shell).returncode == 0

    def send(self, mine, text, shell="bash"):
        return self.with_window(mine, send_block().replace("'要打的字'", shlex.quote(text)), shell)

    def state(self, mine, shell="bash"):
        return self.with_window(mine, block("#{window_active_clients} #{window_panes}"), shell).stdout.strip()

    def close(self, mine, shell="bash"):
        return self.with_window(mine, block("kill-pane"), shell)

    def type_line(self, pane, text):
        self.tmux("send-keys", "-t", pane, "-l", "--", text)
        self.tmux("send-keys", "-t", pane, "Enter")


class InsideTmux(UserTmux):
    def check(self, env, shell):
        return self.agent_runs(block(r"\$\{TMUX:-\}"), shell, env).returncode == 0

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
        script = self.tmp / "ask.sh"
        script.write_text("read -e -n 1 -p 'Update [y/n]? ' answer\n")
        asks = [(shell, self.ask[shell]) for shell in SHELLS]
        if "zsh" in SHELLS:  # bash starts such a script in its own process group, so there only the screen shows it
            asks.append(("zsh", f"bash {script}"))
        for user_shell, ask in asks:
            with self.subTest(shell=user_shell, ask=ask):
                self.use_shell(user_shell)
                self.rc(f"{ask}; PS1='ready> '")
                mine, pane = self.open_window()
                self.wait("the question", lambda: "Update" in self.screen(pane))
                self.assertFalse(self.is_ready(mine))
                self.assertNotEqual(self.ready_or_gone(mine).returncode, 0)
                self.tmux("send-keys", "-t", pane, "-l", "n")
                self.wait("the prompt", lambda: self.ready_or_gone(mine).returncode == 0)
                self.assertTrue(self.is_ready(mine))
                self.assertIn("ready>", self.screen(pane))

    def test_a_window_closed_during_startup_ends_the_wait_quietly(self):
        for user_shell in SHELLS:
            for agent_shell in SHELLS:
                with self.subTest(user=user_shell, agent=agent_shell):
                    self.use_shell(user_shell)
                    self.rc(f"{self.ask[user_shell]}; PS1='ready> '")
                    mine, pane = self.open_window()
                    self.wait("the question", lambda: "Update" in self.screen(pane))
                    self.assertNotEqual(self.ready_or_gone(mine, agent_shell).returncode, 0)
                    self.tmux("kill-pane", "-t", pane)
                    result = self.ready_or_gone(mine, agent_shell)
                    self.assertEqual((result.returncode, result.stderr), (0, ""))
                    self.assertFalse(self.is_mine(mine, agent_shell))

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
    def last_line(self, pane):
        return [line for line in self.screen(pane).splitlines() if line.strip()][-1].strip()

    def start_line(self, user_shell, command, setting=""):
        self.use_shell(user_shell)
        self.rc(f"{setting}\nPS1='ready> '")
        mine, pane = self.open_window()
        self.wait("the prompt", lambda: self.is_ready(mine))
        return mine, pane, self.run_line(mine, command)

    def run_line(self, mine, command, exit_file=None):
        name = exit_file
        if name is None:
            handle, name = tempfile.mkstemp(dir=self.tmp)  # empty and already there, as mktemp leaves it
            os.close(handle)
        suffix = prose(r"送出的指令後面接 `([^`]+)`").replace("<檔案>", shlex.quote(str(name)))
        self.assertEqual(self.send(mine, command + suffix).returncode, 0)
        time.sleep(int(prose(r"送出後先 `sleep (\d+)`")))
        return Path(name)

    def test_the_end_shows_in_the_file_and_not_in_pane_dead(self):
        for user_shell, agent_shell in product(SHELLS, SHELLS):
            with self.subTest(user=user_shell, agent=agent_shell):
                mine, pane, out = self.start_line(user_shell, "sh -c 'exit 3'")
                self.wait("the end", lambda: self.over(mine, out, agent_shell))
                self.assertEqual(out.read_text(), "3\n")
                self.assertEqual(self.display(pane, "#{pane_dead}"), "0")

    def test_the_code_is_written_although_the_users_shell_has_noclobber(self):
        for user_shell, agent_shell in product(SHELLS, SHELLS):
            with self.subTest(user=user_shell, agent=agent_shell):
                mine, _, out = self.start_line(user_shell, "sh -c 'exit 3'", "set -o noclobber")
                self.wait("the end", lambda: self.over(mine, out, agent_shell))
                self.assertEqual(out.read_text(), "3\n")

    def test_ctrl_c_ends_the_wait_with_the_file_still_empty(self):
        for user_shell, agent_shell in product(SHELLS, SHELLS):
            with self.subTest(user=user_shell, agent=agent_shell):
                mine, pane, out = self.start_line(user_shell, "sleep 30")
                self.assertFalse(self.over(mine, out, agent_shell))
                self.tmux("send-keys", "-t", pane, "C-c")
                self.wait("the end", lambda: self.over(mine, out, agent_shell))
                self.assertEqual(out.read_text(), "")

    def test_a_code_that_cannot_be_written_ends_the_wait_and_shows_on_the_screen(self):
        full, gone = prose(r"寫不進那個檔案的錯誤 \(例如 `([^`]+)`、`([^`]+)`\)")
        for user_shell, agent_shell in product(SHELLS, SHELLS):
            with self.subTest(user=user_shell, agent=agent_shell):
                mine, pane, out = self.start_line(user_shell, "sleep 30")
                self.tmux("send-keys", "-t", pane, "C-c")
                self.wait("the end", lambda: self.over(mine, out, agent_shell))
                self.assertNotRegex(self.screen(pane).lower(), f"{full}|{gone}")
                folder = self.tmp / f"gone-{user_shell}-{agent_shell}"
                folder.mkdir()
                out = self.run_line(mine, f"rm -r {folder}", folder / "code")
                self.wait("the end", lambda: self.over(mine, out, agent_shell))
                self.assertIn(gone, self.screen(pane).lower())
                if os.path.exists("/dev/full"):
                    out = self.run_line(mine, "true", "/dev/full")
                    self.wait("the end", lambda: self.over(mine, out, agent_shell))
                    self.assertIn(full, self.screen(pane).lower())

    def test_an_open_quote_never_starts_the_command_and_ctrl_c_makes_room_for_the_right_one(self):
        waiting = dict(zip(("bash", "zsh"), prose(r"停在 `([^`]+)` 或 `([^`]+)`\*\*")))
        for user_shell, agent_shell in product(SHELLS, SHELLS):
            with self.subTest(user=user_shell, agent=agent_shell):
                mine, pane, out = self.start_line(user_shell, "echo 'it")
                self.wait("the end", lambda: self.over(mine, out, agent_shell))
                self.assertEqual(out.read_text(), "")
                self.assertEqual(self.last_line(pane), waiting[user_shell])
                self.tmux("send-keys", "-t", pane, prose(r"送 `(C-\w)` 取消"))
                self.wait("the prompt", lambda: self.last_line(pane) == "ready>")
                out = self.run_line(mine, "sh -c 'exit 3'")
                self.wait("the end", lambda: self.over(mine, out, agent_shell))
                self.assertEqual(out.read_text(), "3\n")

    def test_a_script_that_puts_the_terminal_in_raw_mode_is_waited_for(self):
        for user_shell, agent_shell in product(SHELLS, SHELLS):
            with self.subTest(user=user_shell, agent=agent_shell):
                raw, done = (self.tmp / f"{name}-{user_shell}-{agent_shell}" for name in ("raw", "done"))
                script = self.tmp / "build.sh"
                script.write_text(f"stty -icrnl -icanon\ntouch {raw}\nuntil [ -e {done} ]; do sleep 0.1; done\n"
                                  "stty icrnl icanon\nexit 3\n")
                mine, _, out = self.start_line(user_shell, f"bash {script}")
                self.wait("raw mode", raw.exists)
                self.assertFalse(self.over(mine, out, agent_shell))
                done.touch()
                self.wait("the end", lambda: self.over(mine, out, agent_shell))
                self.assertEqual(out.read_text(), "3\n")

    def test_a_shell_the_command_opened_is_waited_for(self):
        inner = {"bash": "PS1='inner> ' bash --norc -i", "zsh": "PS1='inner> ' zsh -f -i"}
        for user_shell, inner_shell, agent_shell in product(SHELLS, SHELLS, SHELLS):
            with self.subTest(user=user_shell, inner=inner_shell, agent=agent_shell):
                mine, pane, out = self.start_line(user_shell, inner[inner_shell])
                self.wait("its prompt", lambda: re.search("^inner> ", self.screen(pane), re.M))
                time.sleep(0.2)
                self.assertFalse(self.over(mine, out, agent_shell))
                self.type_line(pane, "exit 3")
                self.wait("the end", lambda: self.over(mine, out, agent_shell))
                self.assertEqual(out.read_text(), "3\n")

    def test_a_question_the_shell_itself_asks_is_over_when_answered_or_cancelled(self):
        ask = {"bash": "read -e -p 'Name? ' name", "zsh": "vared -p 'Name? ' -c name"}
        for user_shell, agent_shell in product(SHELLS, SHELLS):
            with self.subTest(user=user_shell, agent=agent_shell):
                done = self.tmp / f"done-{user_shell}-{agent_shell}"
                rest = f"sh -c 'echo working; until [ -e {done} ]; do sleep 0.1; done'"
                mine, pane, out = self.start_line(user_shell, f"{ask[user_shell]}; {rest}")
                self.wait("the question", lambda: self.last_line(pane) == "Name?")
                self.wait("the line editor", lambda: self.over(mine, out, agent_shell))
                self.assertEqual(out.read_text(), "")
                self.assertFalse(self.over(mine, out, agent_shell, "Name?"))
                self.tmux("send-keys", "-t", pane, "-l", "half an ans")
                self.wait("the typing", lambda: self.last_line(pane) == "Name? half an ans")
                self.assertFalse(self.over(mine, out, agent_shell, "Name?"))
                self.type_line(pane, "wer")
                self.wait("the rest", lambda: self.last_line(pane) == "working")
                self.assertFalse(self.over(mine, out, agent_shell, "Name?"))
                done.touch()
                self.wait("the end", lambda: self.over(mine, out, agent_shell, "Name?"))
                self.assertEqual(out.read_text(), "0\n")
                out = self.run_line(mine, ask[user_shell])
                self.wait("the question", lambda: self.last_line(pane).startswith("Name?"))
                self.assertFalse(self.over(mine, out, agent_shell, "Name?"))
                self.tmux("send-keys", "-t", pane, "C-c")
                self.wait("the end", lambda: self.over(mine, out, agent_shell, "Name?"))
                self.assertEqual(out.read_text(), "")
                self.assertEqual(self.last_line(pane), "ready>")

    def test_ctrl_z_and_a_program_ending_with_that_code_differ_on_the_screen(self):
        linux, mac = prose(r"寫的是 (\d+) \(macOS 是 (\d+)\)")
        code = mac if sys.platform == "darwin" else linux
        paused = dict(zip(("bash", "zsh"), prose(r"bash 的 `(\w+)`、zsh 的 `(\w+)`")))
        for user_shell, agent_shell in product(SHELLS, SHELLS):
            with self.subTest(user=user_shell, agent=agent_shell):
                mine, pane, out = self.start_line(user_shell, "sleep 30")
                self.tmux("send-keys", "-t", pane, "C-z")
                self.wait("the end", lambda: self.over(mine, out, agent_shell))
                self.assertEqual(out.read_text(), f"{code}\n")
                self.wait("the shell's message", lambda: paused[user_shell] in self.screen(pane))
                ends = f"sh -c 'exit {code}'"
                out = self.run_line(mine, ends)
                self.wait("the end", lambda: self.over(mine, out, agent_shell))
                self.assertEqual(out.read_text(), f"{code}\n")
                before, after = self.screen(pane).split(ends)
                self.assertIn(paused[user_shell], before)
                self.assertNotIn(paused[user_shell], after)

    def test_the_wait_ends_when_the_user_closes_the_window(self):
        for user_shell, agent_shell in product(SHELLS, SHELLS):
            with self.subTest(user=user_shell, agent=agent_shell):
                mine, pane, out = self.start_line(user_shell, "sleep 30")
                self.assertFalse(self.over(mine, out, agent_shell))
                self.tmux("kill-pane", "-t", pane)
                self.assertTrue(self.over(mine, out, agent_shell))
                self.assertEqual(out.read_text(), "")


class WaitingForWordsOnTheScreen(UserTmux):
    def test_a_question_written_as_it_appears_is_found(self):
        question = "確定建立? [y/N]"
        ask = self.tmp / "ask.sh"
        ask.write_text(f"read -r -p '{question} ' answer\n")
        mine, pane = self.open_window()
        self.wait("the prompt", lambda: self.is_ready(mine))
        self.type_line(pane, f"bash {ask}")
        self.wait("the question", lambda: question in self.screen(pane))
        written = only(re.findall(r"\*\*畫面\*\*：`([^`]+)`", SKILL.read_text()), "the screen condition")
        target = prose(r"`main:0\.0` 換成 `([^`]+)`")
        condition = written.replace("t capture-pane", "tmux capture-pane").replace("main:0.0", target)
        condition = condition.replace("'<出現就代表跑完的字>'", shlex.quote(question))
        for shell in SHELLS:
            with self.subTest(shell=shell):
                result = self.with_window(mine, condition, shell)
                self.assertEqual(result.returncode, 0, result.stderr)


class WithoutThePaneNumber(UserTmux):
    def test_a_block_run_with_only_mine_set_reaches_nobody(self):
        mine, _ = self.open_window()
        before = self.panes()
        scripts = {
            "ready": block(READY) + "ready\n",
            "before sending": block("#{window_active_clients} #{window_panes}"),
            "somebody looks": block(SOMEBODY_LOOKS),
            "scrolled back": block(SCROLLED_BACK),
            "question gone": "ready() { :; }\n" + block(QUESTION_GONE),
            "send": send_block().replace("要打的字", "typed-by-mistake"),
            "report": block(REPORT),
            "close": block("kill-pane"),
        }
        for shell in SHELLS:
            for name, script in scripts.items():
                with self.subTest(shell=shell, block=name):
                    result = self.agent_runs(f"mine={shlex.quote(mine)}\n{script}", shell)
                    self.assertRegex(result.stderr, r"\bpane: parameter")
                    self.assertEqual(result.stdout, "")
                    self.assertEqual(self.panes(), before)
                    time.sleep(0.2)
                    self.assertNotIn("typed-by-mistake", self.screen(self.agent))


class TellingWhereItIs(UserTmux):
    def test_the_attach_command_reaches_a_server_that_is_not_the_default(self):
        mine, _ = self.open_window()

        def told():
            return self.with_window(mine, block(REPORT)).stdout.strip()

        before = told()
        self.assertIn("attach 的 client: 0，", before)
        command = prose(r"附上 `(tmux [^`]*attach[^`]*)`")
        command = command.replace("<socket 路徑>", shlex.quote(before.rsplit("socket: ", 1)[1]))
        self.attach("work", command.replace("<session>", "work"))
        self.assertIn("attach 的 client: 1，", told())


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

    def test_the_wait_for_the_user_to_scroll_back(self):
        for shell in SHELLS:
            with self.subTest(shell=shell):
                mine, pane = self.open_window()

                def back():
                    return self.with_window(mine, block(SCROLLED_BACK), shell).returncode == 0

                self.assertTrue(back())
                self.tmux("copy-mode", "-t", pane)
                self.assertFalse(back())
                self.tmux("send-keys", "-t", pane, "-X", "cancel")
                self.assertTrue(back())
                self.tmux("copy-mode", "-t", pane)
                self.tmux("kill-pane", "-t", pane)
                self.assertTrue(back())

    def test_the_wait_for_somebody_to_look(self):
        self.attach("work")
        for shell in SHELLS:
            with self.subTest(shell=shell):
                self.tmux("select-window", "-t", self.agent)
                mine, pane = self.open_window()

                def looked_at():
                    return self.with_window(mine, block(SOMEBODY_LOOKS), shell).returncode == 0

                self.assertFalse(looked_at())
                self.tmux("select-window", "-t", pane)
                self.assertTrue(looked_at())
                self.tmux("select-window", "-t", self.agent)
                self.assertFalse(looked_at())
                self.tmux("kill-pane", "-t", pane)
                self.assertTrue(looked_at())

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

    def test_a_script_the_user_runs_shows_in_what_the_skill_reads_before_closing(self):
        check = prose(r"`(\w+)` 不成立 \(有程式還在跑\)")
        for user_shell, agent_shell in product(SHELLS, SHELLS):
            with self.subTest(user=user_shell, agent=agent_shell):
                self.use_shell(user_shell)
                mine, pane = self.open_window()

                def idle():
                    return self.with_window(mine, block(READY) + check, agent_shell).returncode == 0

                self.wait("the prompt", idle)
                started, done = (self.tmp / f"{name}-{user_shell}-{agent_shell}" for name in ("started", "done"))
                script = self.tmp / "theirs.sh"
                script.write_text(f"touch {started}\nuntil [ -e {done} ]; do sleep 0.1; done\n")
                self.type_line(pane, f"bash {script}")
                self.wait("the script", started.exists)
                self.assertEqual(self.display(pane, "#{pane_current_command}"), "bash")
                self.assertFalse(idle())
                done.touch()
                self.wait("the prompt", idle)


class OpeningASessionOfItsOwn(UserTmux):
    def test_the_command_given_attaches_to_it_and_no_window_is_added(self):
        for shell, unattached in product(SHELLS, ("off", "on")):
            with self.subTest(shell=shell, destroy_unattached=unattached):
                self.use_shell(shell)
                if unattached == "on":  # a user's setting that removes a session nobody is attached to
                    for session in "work:", "other:":
                        self.tmux("set-option", "-t", session, "destroy-unattached", "off")
                    self.tmux("set-option", "-g", "destroy-unattached", "on")
                windows = self.tmux("list-windows", "-t", "work:", "-F", "#{window_id}").stdout
                script = block("new-session").replace("<名字>", "bug-42").replace("<工作目錄>", shlex.quote(str(self.tmp)))
                result = self.agent_runs(f'{script}\nprintf "%s\\n%s\\n" "$mine" "$pane"', shell)
                self.assertEqual(result.returncode, 0, result.stderr)
                mine, pane = result.stdout.splitlines()
                self.assertEqual(self.display(pane, "#{session_name}"), "bug-42")
                self.assertEqual(self.tmux("list-windows", "-t", "work:", "-F", "#{window_id}").stdout, windows)
                self.wait("the prompt", lambda: self.is_ready(mine, shell))
                command = prose(r"寫成 `(tmux -S '<socket 路徑>' a -t '=<名字>')`")
                self.attach("bug-42", command.replace("<socket 路徑>", str(self.sockets[self.socket]))
                            .replace("<名字>", "bug-42"))


class CustomisedTmux(UserTmux):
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
                told = self.with_window(mine, block(REPORT), shell).stdout.strip()
                index = self.display(pane, "#{window_index}")
                self.assertEqual(told, f"session work，window {index}:renamed，attach 的 client: 0，"
                                       f"socket: {self.sockets[self.socket]}")
                self.assertTrue(self.is_mine(mine, shell))
                self.assertEqual(self.close(mine, shell).returncode, 0)
                self.assertEqual(self.panes(), before)


if __name__ == "__main__":
    unittest.main()
