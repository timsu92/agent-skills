#!/usr/bin/env python3
"""Claude Code can take the first prompt before it takes another name, and open-owner.sh prints the name the owner ends
up with."""
import json
import os
import shutil
import signal
import unittest

from .test_open_owner import CI, Tmux


class LateName(Tmux):
    # With a timeout longer than the test waits, only a name that counts as final can end these runs in time.
    def test_a_name_taken_after_the_first_prompt_is_the_one_printed(self):
        self.opened()
        self.behave("late rename")
        process = self.popen(OPEN_OWNER_TIMEOUT="600")
        looked = self.tmp / "fake/looked"
        self.wait(lambda: process.poll() is not None or looked.exists() and len(looked.read_text().splitlines()) > 1)
        (self.tmp / "fake/rename").touch()
        out, err = process.communicate(timeout=50)
        self.assertIn("name: 75-main-flow-quiet-river\n", out, err)
        self.assertEqual(self.windows(), ["user:main", "user:75-main-flow", "user:75-main-flow-quiet-river"])

    def test_an_owner_seen_working_has_begun_when_its_turn_is_over_before_the_new_name(self):
        self.opened()
        self.behave("late rename, goes idle, no transcript")
        process = self.popen()
        self.looks(process, 2)
        (self.tmp / "fake/rename").touch()
        out, err = process.communicate(timeout=50)
        self.assertIn("name: 75-main-flow-quiet-river\n", out, err)

    def test_an_owner_seen_working_keeps_its_window_also_when_nothing_can_tell_any_more(self):
        self.opened()
        self.behave("no rename, goes idle, no transcript")
        process = self.popen(OPEN_OWNER_TIMEOUT="600")
        self.looks(process, 2)
        (self.tmp / "fake/rename").touch()
        (self.tmp / "fake/broken").touch()
        self.looks(process, 3)
        process.terminate()
        _, err = process.communicate(timeout=50)
        self.assertIn("has begun, so its window", err)
        self.assertEqual(len(self.windows()), 3, err)

    def test_a_list_that_cannot_be_read_does_not_settle_a_taken_name(self):
        self.opened()
        self.behave("late rename")
        process = self.popen(OPEN_OWNER_TIMEOUT="600")
        self.looks(process, 2)
        (self.tmp / "fake/broken").touch()
        self.looks(process, 3)
        (self.tmp / "fake/rename").touch()
        (self.tmp / "fake/broken").unlink()
        out, err = process.communicate(timeout=50)
        self.assertIn("name: 75-main-flow-quiet-river\n", out, err)

    def test_a_name_that_only_a_session_without_a_process_has_is_final(self):
        dead = {"sessionId": "x", "name": "75-main-flow", "kind": "background", "state": "working"}
        (self.tmp / "fake/sessions/dead.json").write_text(json.dumps(dead))
        self.behave("no rename")
        self.opened(OPEN_OWNER_TIMEOUT="600")
        self.assertIn("name: 75-main-flow\n", self.out)

    def test_a_name_that_stays_taken_is_printed_in_the_end(self):
        self.opened()
        self.behave("no rename")
        self.opened()
        self.assertIn("name: 75-main-flow\n", self.out)

    def test_another_name_is_printed_also_when_only_the_last_look_sees_the_owner_begin(self):
        fake = self.tmp / "fake"
        self.behave("no transcript", "renamed", "first another name", "prompt while looking")
        (fake / "prompted").touch()
        # Worked out twice by the script: 50 seconds for the shell, and 0 for the owner, so its loop looks only once.
        process = self.popen(WAITS="0", OPEN_OWNER_TIMEOUT="(WAITS++ ? 0 : 50)")
        self.wait((fake / "prompt").exists)  # that look has its list, and does not end before `asked` is there
        os.kill(process.pid, signal.SIGSTOP)
        for name in "asked", "idle", "named":
            (fake / name).touch()
        self.wait(lambda: any('"busy"' in path.read_text() for path in (fake / "sessions").glob("*.json")))
        process.send_signal(signal.SIGCONT)
        out, err = process.communicate(timeout=50)
        self.assertIn("name: 75-main-flow-quiet-river\n", out, err)


if CI or shutil.which("bash"):
    class LateNameFromBash(LateName, unittest.TestCase):
        shell, rc, plain = "bash", ".bash_profile", "--norc"
        ask = "read -rsn1 -p 'update? [y/n] '"


if __name__ == "__main__":
    unittest.main()
