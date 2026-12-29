"""The tmux behaviour that tools:tmux tells agents to rely on, checked against
the real tmux. Every test runs its own server with `-L` and `-f /dev/null`, so
it never touches the developer's tmux. In CI (CI=true) a missing tmux fails
instead of skipping, so the checks cannot silently stop running."""
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from pathlib import Path

RECORDER = Path(__file__).with_name("record_keys.py")

if shutil.which("tmux") is None and os.environ.get("CI") != "true":
    raise unittest.SkipTest("tmux is not installed")


class TmuxCase(unittest.TestCase):
    def setUp(self):
        self.socket = f"tools-tmux-test-{uuid.uuid4().hex[:8]}"
        self.tmp = Path(tempfile.mkdtemp())
        self.env = {k: v for k, v in os.environ.items() if k != "TMUX"}
        self.sockets = {}  # socket name -> socket file, read while the server is up
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.addCleanup(self.kill, self.socket)

    def tmux(self, *args, socket=None, check=True):
        return subprocess.run(["tmux", "-L", socket or self.socket, "-f", "/dev/null", *args],
                              env=self.env, capture_output=True, text=True, check=check)

    def kill(self, socket):
        self.tmux("kill-server", socket=socket, check=False)
        if socket in self.sockets:
            self.sockets[socket].unlink(missing_ok=True)

    def start(self, command, session="s", width=80, height=24, socket=None):
        self.tmux("new-session", "-d", "-s", session, "-x", str(width), "-y", str(height),
                  command, socket=socket)
        name = socket or self.socket
        self.sockets[name] = Path(self.tmux("display-message", "-p", "#{socket_path}", socket=name).stdout.strip())

    def recorder(self, name):
        return f"{sys.executable} {RECORDER} {self.tmp / name}"

    def received(self, name, expect_len, timeout=5.0):
        """Bytes the recorder wrote, once it has at least expect_len of them."""
        path = self.tmp / name
        deadline = time.monotonic() + timeout
        data = b""
        while time.monotonic() < deadline:
            if path.exists():
                data = bytes.fromhex(path.read_text())
                if len(data) >= expect_len:
                    return data
            time.sleep(0.05)
        return data

    def wait_ready(self, name, timeout=5.0):
        path = self.tmp / name
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline and not path.exists():
            time.sleep(0.05)
        self.assertTrue(path.exists(), f"recorder {name} did not start")


class ServerIsolation(TmuxCase):
    def test_killing_one_named_server_leaves_another_running(self):
        other = f"{self.socket}-other"
        self.addCleanup(self.kill, other)
        self.start("sleep 30")
        self.start("sleep 30", socket=other)
        self.tmux("kill-server")
        self.assertNotEqual(self.tmux("has-session", "-t", "s", check=False).returncode, 0)
        self.assertEqual(self.tmux("has-session", "-t", "s", socket=other, check=False).returncode, 0)


    def test_kill_server_leaves_the_socket_file_behind(self):
        self.start("sleep 30")
        path = Path(self.tmux("display-message", "-p", "#{socket_path}").stdout.strip())
        self.assertEqual(path.name, self.socket)
        self.assertTrue(path.exists())
        self.tmux("kill-server")
        time.sleep(0.3)
        self.assertTrue(path.exists(), "kill-server removed the socket file; tools:tmux can drop its rm step")
        path.unlink()


class Startup(TmuxCase):
    def test_new_session_c_starts_the_pane_in_that_directory(self):
        folder = (self.tmp / "work").resolve()
        folder.mkdir()
        out = self.tmp / "pwd"
        # The program reports its own directory: tmux's #{pane_current_path} can be
        # read before the pane's child has changed into -c, which is a race on slow CI.
        self.tmux("new-session", "-d", "-s", "s", "-c", str(folder), f"pwd > {out}.part && mv {out}.part {out}; sleep 30")
        self.sockets[self.socket] = Path(self.tmux("display-message", "-p", "#{socket_path}").stdout.strip())
        deadline = time.monotonic() + 5
        while not out.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertTrue(out.exists(), "the program never wrote its directory")
        self.assertEqual(Path(out.read_text().strip()).resolve(), folder)

    def test_a_hash_in_the_directory_has_to_be_written_twice(self):
        folder = (self.tmp / "c#D").resolve()
        folder.mkdir()
        for written, arrives in ((str(folder).replace("#", "##"), True), (str(folder), False)):
            with self.subTest(written=written):
                self.kill(self.socket)
                out = self.tmp / f"pwd-{arrives}"
                self.tmux("new-session", "-d", "-s", "s", "-c", written, f"pwd > {out}.part && mv {out}.part {out}; sleep 30")
                self.sockets[self.socket] = Path(self.tmux("display-message", "-p", "#{socket_path}").stdout.strip())
                deadline = time.monotonic() + 5
                while not out.exists() and time.monotonic() < deadline:
                    time.sleep(0.05)
                self.assertTrue(out.exists(), "the program never wrote its directory")
                self.assertEqual(Path(out.read_text().strip()).resolve() == folder, arrives)

    def test_a_program_that_exits_at_once_takes_the_session_and_server_with_it(self):
        # the server exits with the session, so the socket file cannot be read from it afterwards
        leftover = Path(os.environ.get("TMUX_TMPDIR", "/tmp")) / f"tmux-{os.getuid()}" / self.socket
        self.addCleanup(leftover.unlink, missing_ok=True)
        self.tmux("new-session", "-d", "-s", "s", "exit 3")
        time.sleep(0.5)
        result = self.tmux("has-session", "-t", "s", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no server running", result.stderr)

    def start_keeping_the_screen(self, command):
        """The form tools:tmux step 1 uses, so that a quick exit leaves the screen readable."""
        self.tmux("start-server", ";", "set-option", "-g", "remain-on-exit", "on", ";",
                  "new-session", "-d", "-s", "s", "-x", "80", "-y", "24", command)
        self.sockets[self.socket] = Path(self.tmux("display-message", "-p", "#{socket_path}").stdout.strip())

    def wait_dead(self, timeout=5.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.tmux("display-message", "-p", "-t", "s:0.0", "#{pane_dead}").stdout.strip() == "1":
                return
            time.sleep(0.05)
        self.fail("pane never became dead")

    def dead_status(self, timeout=1.0):
        """pane_dead_status, or "" when tmux never reports it. In tmux 3.4 about one run in seven leaves the
        exited shell unreaped, so the pane is dead (pane_dead is 1) but no exit code is ever available."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            status = self.tmux("display-message", "-p", "-t", "s:0.0", "#{pane_dead_status}").stdout.strip()
            if status:
                return status
            time.sleep(0.05)
        return ""

    def test_remain_on_exit_set_before_new_session_keeps_server_and_screen(self):
        self.start_keeping_the_screen("echo goodbye; exit 3")
        self.wait_dead()
        self.assertEqual(self.tmux("has-session", "-t", "s", check=False).returncode, 0)
        # tmux usually draws a "Pane is dead" line that scrolls the output into the history, so read the history
        self.assertIn("goodbye", self.tmux("capture-pane", "-p", "-J", "-S", "-100", "-t", "s:0.0").stdout)
        path = Path(self.tmux("display-message", "-p", "#{socket_path}").stdout.strip())
        self.assertEqual(path, self.sockets[self.socket])
        self.assertTrue(path.exists())

    def test_pane_dead_is_0_while_running_and_1_after_exit(self):
        self.start_keeping_the_screen("sleep 1; true")
        self.assertEqual(self.tmux("display-message", "-p", "-t", "s:0.0", "#{pane_dead}").stdout.strip(), "0")
        self.wait_dead()

    def test_pane_dead_status_is_the_exit_code_when_tmux_reports_it(self):
        # see dead_status(): a run that never reports a status is retried on a fresh server
        for command, code in (("true", "0"), ("exit 7", "7")):
            with self.subTest(command=command):
                for _ in range(10):
                    self.kill(self.socket)
                    self.start_keeping_the_screen(f"sleep 0.3; {command}")
                    self.wait_dead()
                    status = self.dead_status()
                    if status:
                        break
                self.assertEqual(status, code)


class Targeting(TmuxCase):
    def test_keys_sent_to_session_window_pane_reach_only_that_pane(self):
        self.start(self.recorder("pane0"))
        self.tmux("split-window", "-t", "s:0", self.recorder("pane1"))
        self.wait_ready("pane0")
        self.wait_ready("pane1")
        self.tmux("send-keys", "-t", "s:0.1", "-l", "hello")
        self.assertEqual(self.received("pane1", 5), b"hello")
        time.sleep(0.3)
        self.assertEqual(self.received("pane0", 1, timeout=0.2), b"")


class Keys(TmuxCase):
    def setUp(self):
        super().setUp()
        self.start(self.recorder("keys"))
        self.wait_ready("keys")

    def send(self, *args):
        self.tmux("send-keys", "-t", "s:0.0", *args)

    def test_literal_flag_sends_text_unchanged(self):
        text = "a;b $HOME C-c Enter 中文"
        self.send("-l", text)
        expected = text.encode()
        self.assertEqual(self.received("keys", len(expected)), expected)

    def test_a_trailing_semicolon_needs_escaping_even_with_literal_flag(self):
        # tmux reads a trailing ";" on an argument as its command separator
        self.send("-l", "ab;")
        self.assertEqual(self.received("keys", 2), b"ab")
        time.sleep(0.3)
        self.assertEqual(self.received("keys", 3, timeout=0.2), b"ab")
        self.send("-l", "cd\\;")
        self.assertEqual(self.received("keys", 5), b"abcd;")

    def test_text_that_starts_with_a_dash_needs_a_double_dash(self):
        self.assertNotEqual(self.tmux("send-keys", "-t", "s:0.0", "-l", "-y", check=False).returncode, 0)
        self.send("-l", "--", "-y")
        self.assertEqual(self.received("keys", 2), b"-y")

    def test_named_keys_send_their_terminal_bytes(self):
        cases = {"Enter": b"\r", "Escape": b"\x1b", "C-c": b"\x03", "BSpace": b"\x7f",
                 "Up": b"\x1b[A", "Down": b"\x1b[B", "Left": b"\x1b[D", "Right": b"\x1b[C",
                 "Tab": b"\t"}
        for key, expected in cases.items():
            with self.subTest(key=key):
                before = len(self.received("keys", 0, timeout=0.1))
                self.send(key)
                data = self.received("keys", before + len(expected))
                self.assertEqual(data[before:], expected)

    def test_without_literal_flag_a_key_name_is_a_key_not_text(self):
        self.send("C-c")
        self.assertEqual(self.received("keys", 1), b"\x03")


class Capture(TmuxCase):
    def test_capture_joins_wrapped_lines_and_reads_history(self):
        long = "x" * 70
        script = self.tmp / "print.sh"
        script.write_text(f"echo {long}\nfor i in $(seq 1 30); do echo line$i; done\nsleep 30\n")
        self.start(f"sh {script}", width=40, height=10)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and "line30" not in self.tmux("capture-pane", "-p", "-t", "s:0.0").stdout:
            time.sleep(0.05)
        visible = self.tmux("capture-pane", "-p", "-t", "s:0.0").stdout
        self.assertIn("line30", visible)
        self.assertNotIn("line1\n", visible)
        history = self.tmux("capture-pane", "-p", "-J", "-S", "-100", "-t", "s:0.0").stdout
        self.assertIn("line1\n", history)
        self.assertIn(long, history.splitlines())
        unjoined = self.tmux("capture-pane", "-p", "-S", "-100", "-t", "s:0.0").stdout
        self.assertNotIn(long, unjoined.splitlines())


if __name__ == "__main__":
    unittest.main()
