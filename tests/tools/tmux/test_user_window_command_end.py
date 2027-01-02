"""How the wait for a command sent to the user's window ends, as tools:tmux says to wait for it. See
test_user_window.py, which holds what the two share."""
import os
import sys
import unittest
from itertools import product

from .test_user_window import SHELLS, CommandLine, prose


class EndOfACommand(CommandLine):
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


if __name__ == "__main__":
    unittest.main()
