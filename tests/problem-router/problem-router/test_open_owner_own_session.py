"""What --own-session opens. See test_open_owner.py, which holds what the two share. The test of the default server only
runs in CI and in a container, because elsewhere that is where the developer's server lives, and not when a server is
there already."""
import contextlib
import fcntl
import json
import os
import pathlib
import shutil
import signal
import subprocess
import termios
import threading
import unittest

from .test_open_owner import CI, Tmux


class Outside(Tmux):
    """With terminals outside tmux, where the user pastes what the script prints."""

    @contextlib.contextmanager
    def terminal(self, command, shell):
        """Types the command into an interactive shell of a terminal outside tmux. Gives that terminal's tty and what
        it has shown so far."""
        master, slave = os.openpty()
        args = [shutil.which(shell), *(["-f"] if shell == "zsh" else ["--norc", "--noprofile"]), "-i"]
        env = {"PATH": os.environ["PATH"], "HOME": str(self.tmp / "home"), "TERM": "xterm-256color", "LANG": "C.UTF-8"}
        process = subprocess.Popen(args, stdin=slave, stdout=slave, stderr=slave, env=env, start_new_session=True,
                                   preexec_fn=lambda: fcntl.ioctl(0, termios.TIOCSCTTY, 0))
        tty = os.ttyname(slave)
        os.close(slave)
        shown = bytearray()

        def read():
            with contextlib.suppress(OSError):
                while chunk := os.read(master, 65536):
                    shown.extend(chunk)
            # Closed here and not below, or the next pipe could get the number while this still reads from it.
            os.close(master)
        threading.Thread(target=read, daemon=True).start()
        try:
            self.wait(lambda: shown)  # the prompt
            os.write(master, command.encode() + b"\n")
            yield tty, lambda: shown.decode(errors="replace")
        finally:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            self.wait(lambda: tty not in self.clients())

    def clients(self):
        """The session of each terminal. None once the server is gone."""
        found = subprocess.run(["tmux", "-S", self.socket_path, "list-clients", "-F", "#{client_tty}\t#{session_name}"],
                               env=self.env, capture_output=True, text=True)
        return dict(line.split("\t", 1) for line in found.stdout.splitlines())

    def assert_attaches(self, command, session):
        shells = [shell for shell in ("bash", "zsh") if CI or shutil.which(shell)]
        for shell in shells:
            with self.subTest(command, shell=shell), self.terminal(command, shell) as (tty, shown):
                self.wait(lambda: tty in self.clients() or "find session" in shown())
                self.assertEqual(self.clients().get(tty), session, shown())


class OwnSession(Outside):
    def opened_apart(self, *args, **kwargs):
        """The command that the script prints for the session it opened."""
        self.opened(*args, own=True, **kwargs)
        pane, name, attach = self.out.splitlines()
        self.assertRegex(pane + "\n" + name, r"^pane: %\d+\nname: .")
        self.assertTrue(attach.startswith("attach: tmux "), attach)
        return attach.removeprefix("attach: ")

    def test_a_session_of_its_own_and_the_command_that_attaches_to_exactly_it(self):
        self.tmux("new-session", "-d", "-s", "75-main-flow-long", "-n", "main", "sleep 300")
        command = self.opened_apart()
        self.assertEqual(command, f"tmux -S '{self.socket_path}' a -t '=75-main-flow'")
        self.assertEqual(self.windows(), ["75-main-flow:75-main-flow", "75-main-flow-long:main", "user:main"])
        pid = self.tmux("display-message", "-p", "-t", "=75-main-flow:", "#{pane_pid}")
        self.assertIn(self.shell, pathlib.Path(f"/proc/{pid}/comm").read_text())
        self.assert_attaches(command, "75-main-flow")
        self.tmux("kill-session", "-t", "=75-main-flow")
        self.assert_attaches(command, None)

    def test_a_session_of_its_own_takes_the_next_free_name(self):
        # A tmux that holds the first rename of each script until both are about to make it, so both want one name.
        gate = self.tmp / "gate"
        gate.mkdir()
        (gate / "tmux").write_text(f"""#!/bin/sh
gate='{gate}'
if [ "$1" = rename-session ]; then
  : >"$gate/renaming-$PPID"
  while [ "$(ls "$gate" | grep -c '^renaming-')" -lt 2 ]; do sleep 0.02; done
fi
exec '{shutil.which("tmux")}' "$@"
""")
        (gate / "tmux").chmod(0o755)
        path = f"{gate}:{self.env['PATH']}"
        both = [self.popen(own=True, PATH=path), self.popen(own=True, PATH=path)]
        for process in both:
            out, err = process.communicate(timeout=50)
            self.assertEqual(process.returncode, 0, err)
        self.assertEqual(self.sessions(), ["75-main-flow", "75-main-flow-2", "user"])
        before = self.windows()
        command = self.opened_apart()
        self.assertIn("name: 75-main-flow-quiet-river-2\n", self.out)
        self.assertCountEqual(self.windows(), [*before, "75-main-flow-3:75-main-flow-quiet-river-2"])
        self.assert_attaches(command, "75-main-flow-3")

    def test_a_session_of_its_own_can_be_attached_to_whatever_its_name(self):
        # Without a session of that ID, tmux would not attach to anything. With one it attaches to the wrong one.
        self.assertEqual(self.tmux("display-message", "-p", "-t", "=user:", "#{session_id}"), "$0")
        for name, session in (("v1.2: a b", "v1-2- a b"), ("$0", "-0"), ("=a$HOME", "=a-HOME"), ("-t", "-t"),
                              ("@0", "@0"), ("q'\"#S 中文;", "q'\"#S 中文;"), ("#{x} `y`", "#{x} `y`")):
            with self.subTest(name):
                command = self.opened_apart(name)
                self.assertIn(session, self.sessions())
                self.assert_attaches(command, session)

    def test_the_command_to_attach_takes_any_socket_path(self):
        folder = self.tmp / "s '\"#$x 中"
        folder.mkdir()
        self.start_server("-S", str(folder / "sock"))
        self.assert_attaches(self.opened_apart(), "75-main-flow")

    @unittest.skipUnless(CI or os.path.exists("/.dockerenv"), "the developer's tmux lives on the default server")
    def test_the_command_to_attach_to_the_default_server_is_short(self):
        # The other shell's tests run side by side and use the same socket. Cleanups run last first, so the lock is let
        # go after the server that start_server starts is gone.
        lock = open(f"/tmp/open-owner-default-server-{os.getuid()}.lock", "w")
        self.addCleanup(lock.close)
        fcntl.flock(lock, fcntl.LOCK_EX)
        default = f"/tmp/tmux-{os.getuid()}/default"
        if subprocess.run(["tmux", "-S", default, "list-sessions"], capture_output=True).returncode == 0:
            self.skipTest("somebody's tmux server is on the default socket, and this test would change and kill it")
        self.start_server("-S", default)
        command = self.opened_apart()
        self.assertEqual(command, "tmux a -t '=75-main-flow'")
        self.assert_attaches(command, "75-main-flow")
        self.assertIn(" -S ", self.opened_apart("other", TMUX_TMPDIR="/tmp"))

    def test_a_session_of_its_own_stays_under_destroy_unattached(self):
        with self.terminal(f"tmux -S '{self.socket_path}' a -t '=user'", "bash") as (tty, _):
            self.wait(lambda: tty in self.clients())
            self.tmux("set-option", "-g", "destroy-unattached", "on")
            command = self.opened_apart()
            self.assertEqual(self.sessions(), ["75-main-flow", "user"])
            self.assertEqual(self.tmux("show-options", "-g", "destroy-unattached"), "destroy-unattached on")
            self.assertEqual(self.tmux("show-options", "-t", "=user:", "destroy-unattached"), "")
            self.assert_attaches(command, "75-main-flow")
            self.assertEqual(self.sessions(), ["75-main-flow", "user"])

    def test_only_the_session_it_opened_is_closed(self):
        self.tmux("new-session", "-d", "-s", "75-main-flow", "-n", "main", "sleep 300")
        before = ["75-main-flow:main", "user:main"]
        self.behave("trust")
        code, out, err = self.open(own=True, OPEN_OWNER_TIMEOUT="3")
        self.assertEqual((code, out), (1, ""), err)
        for text in "Claude Code did not start working", "The tmux session is closed again", "Trust this folder?":
            self.assertIn(text, err)
        self.assertNotIn("window", err)
        self.assertEqual(self.windows(), before)
        shutil.rmtree(self.tmp / "fake/calls")
        (self.tmp / "fake/calls").mkdir()
        process = self.popen(own=True)
        self.wait(lambda: any((self.tmp / "fake/calls").iterdir()))
        process.send_signal(signal.SIGTERM)
        process.communicate(timeout=20)
        self.assertEqual(self.windows(), before)
        self.write_rc("exit")
        code, out, err = self.open(own=True)
        self.assertIn("the shell ended, and the tmux session with it", err)
        self.assertEqual(self.windows(), before)

    def test_a_session_of_its_own_stays_when_it_is_stopped_after_claude_code_began(self):
        self.behave("no transcript", "never busy")
        process = self.popen(own=True)
        self.wait((self.tmp / "fake/started").exists)
        session, = (self.tmp / "fake/sessions").glob("*.json")
        os.kill(process.pid, signal.SIGSTOP)
        session.write_text(json.dumps({**json.loads(session.read_text()), "status": "busy"}))
        process.send_signal(signal.SIGTERM)
        process.send_signal(signal.SIGCONT)
        out, err = process.communicate(timeout=20)
        self.assertIn(f"its tmux session stays open. Do not open it again. attach: tmux -S '{self.socket_path}' a -t "
                      "'=75-main-flow'", err)
        self.assertEqual(self.sessions(), ["75-main-flow", "user"])


if CI or shutil.which("bash"):
    class OwnSessionFromBash(OwnSession, unittest.TestCase):
        shell, rc = "bash", ".bash_profile"

if __name__ == "__main__":
    unittest.main()
