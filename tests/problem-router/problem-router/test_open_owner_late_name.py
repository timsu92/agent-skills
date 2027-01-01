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

    def looks(self, process, more):
        """Returns once the script has read the list that many more times, or has ended."""
        looked = self.tmp / "fake/looked"
        count = lambda: len(looked.read_text().splitlines()) if looked.exists() else 0
        start = count()
        self.wait(lambda: process.poll() is not None or count() >= start + more)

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

    def let_go(self, process, what, result):
        """Lets the fake go on, and returns once the script has looked at the result, or has ended."""
        (self.tmp / "fake" / what).touch()
        self.wait(lambda: any(result in path.read_text() for folder in ("fake/sessions", "home/.claude/projects/-repo")
                              for path in (self.tmp / folder).glob("*.json*")))
        self.looks(process, 3)

    def stopped(self, process):
        process.terminate()
        return process.communicate(timeout=50)

    def assert_closed(self, process, windows):
        out, err = self.stopped(process)
        self.assertEqual(out, "", err)
        self.assertIn("Not logged in", err)
        self.assertEqual(self.windows(), windows)

    def test_an_owner_seen_working_has_not_begun_when_its_only_answer_is_an_error(self):
        self.opened()
        self.behave("late rename", "goes idle", "late answer", "api error")
        process = self.popen(OPEN_OWNER_TIMEOUT="600")
        self.looks(process, 2)
        self.let_go(process, "rename", "quiet-river")
        self.assertIsNone(process.poll(), "it did not wait for the answer")
        self.let_go(process, "answer", "isApiErrorMessage")
        self.assert_closed(process, ["user:main", "user:75-main-flow"])

    def test_busy_alone_does_not_settle_it_while_the_transcript_lacks_the_prompt(self):
        self.behave("late prompt", "api error")
        process = self.popen(OPEN_OWNER_TIMEOUT="600")
        self.looks(process, 3)
        self.assertIsNone(process.poll(), "it did not wait for the prompt")
        self.let_go(process, "prompt", "isApiErrorMessage")
        self.assert_closed(process, ["user:main"])

    def test_an_error_after_some_work_leaves_the_owner_begun(self):
        self.opened()
        self.behave("late rename", "goes idle", "some work", "api error")
        process = self.popen(OPEN_OWNER_TIMEOUT="600")
        self.looks(process, 2)
        self.let_go(process, "rename", "isApiErrorMessage")
        out, err = self.stopped(process)
        self.assertIn("name: 75-main-flow-quiet-river\n", out, err)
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


if CI or shutil.which("bash"):
    class LateNameFromBash(LateName, unittest.TestCase):
        shell, rc, plain = "bash", ".bash_profile", "--norc"
        ask = "read -rsn1 -p 'update? [y/n] '"


if __name__ == "__main__":
    unittest.main()
