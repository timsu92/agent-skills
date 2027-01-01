#!/usr/bin/env python3
"""Claude Code can take the first prompt before it takes another name, and open-owner.sh prints the name the owner ends
up with."""
import json
import shutil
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


if CI or shutil.which("bash"):
    class LateNameFromBash(LateName, unittest.TestCase):
        shell, rc, plain = "bash", ".bash_profile", "--norc"
        ask = "read -rsn1 -p 'update? [y/n] '"


if __name__ == "__main__":
    unittest.main()
