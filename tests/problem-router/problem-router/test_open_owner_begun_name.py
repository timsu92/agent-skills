"""Which name open-owner.sh prints when the owner has another one in the list, or takes another, while it is still
beginning. See test_open_owner_begun.py, which holds what the two share."""
import shutil
import signal
import unittest

from .test_open_owner import CI
from .test_open_owner_begun import Beginning


class BegunName(Beginning):
    def waiting_for_the_answer_with_the_new_name(self):
        self.opened()
        self.first = self.out.split()[1]
        process = self.begin("late rename", "goes idle", "late answer")
        self.let_go(process, "rename", "quiet-river")
        self.assert_waits(process)
        return process

    def test_keeps_the_new_name_when_the_list_cannot_be_read_any_more(self):
        process = self.waiting_for_the_answer_with_the_new_name()
        (self.tmp / "fake/broken").touch()
        self.looks(process, 2)
        self.assert_waits(process)
        (self.tmp / "fake/answer").touch()
        self.assert_opened(process, "75-main-flow-quiet-river")

    def test_keeps_the_new_name_when_the_old_one_gets_free(self):
        process = self.waiting_for_the_answer_with_the_new_name()
        self.tmux("kill-pane", "-t", self.first)
        self.looks(process, 3)
        (self.tmp / "fake/answer").touch()
        self.assert_opened(process, "75-main-flow-quiet-river")

    def test_the_transcript_alone_can_tell_the_new_name(self):
        self.opened()
        process = self.begin("late rename", "told", "late answer", "some work")
        (self.tmp / "fake/broken").touch()
        self.looks(process, 2)
        (self.tmp / "fake/rename").touch()
        (self.tmp / "fake/answer").touch()
        self.assert_opened(process, "75-main-flow-quiet-river")

    def test_a_name_in_use_is_not_final_before_the_list_has_the_owner(self):
        self.opened()
        process = self.begin("late listing", "no rename", "some work")
        self.assert_waits(process)
        (self.tmp / "fake/listed").touch()
        self.assert_opened(process, "75-main-flow-quiet-river")

    def test_remembers_from_before_the_owner_began_that_the_name_is_in_use(self):
        self.opened()
        process = self.begin("first another name", "no rename", "some work")
        (self.tmp / "fake/idle").touch()
        (self.tmp / "fake/broken").touch()
        self.let_go(process, "named", "toolUseResult")
        self.assert_waits(process)
        self.assertIn("has begun, so its window", self.stopped(process)[1])

    def test_another_name_counts_from_the_look_after_the_first_that_sees_the_owner_busy(self):
        # The session that had the name has ended since, so nothing else tells that it was in use.
        process = self.begin("no transcript", "renamed", "goes idle", "breaks once busy", CLAUDE_CODE_SESSION_ID=None)
        self.looks(process, 2)
        self.assert_waits(process)
        (self.tmp / "fake/broken").unlink()
        self.assert_opened(process, "75-main-flow-quiet-river")

    def test_another_name_counts_when_the_turn_is_over_at_the_first_look_that_sees_the_owner_begin(self):
        process = self.begin("hook", "never busy", "late rename", "goes idle")
        self.pause(process)
        for name in "rename", "hook":
            (self.tmp / "fake" / name).touch()
        self.wait(lambda: any('"assistant"' in path.read_text()
                              for path in self.tmp.glob("home/.claude/projects/*/*.jsonl")))
        process.send_signal(signal.SIGCONT)
        self.assert_opened(process, "75-main-flow-quiet-river")

    def test_the_first_name_in_the_list_is_not_the_one_the_owner_takes(self):
        process = self.begin("first another name")
        self.let_go(process, "idle", '"repo-ce", "kind": "interactive", "configDir": null, "status": "idle"')
        (self.tmp / "fake/named").touch()
        self.assert_opened(process, "75-main-flow")

    def test_the_name_next_to_the_first_busy_is_not_the_one_either(self):
        process = self.begin("first another name", "busy too early")
        (self.tmp / "fake/idle").touch()
        self.assert_opened(process, "75-main-flow")

    def test_the_name_next_to_the_first_busy_is_not_the_one_without_transcripts_either(self):
        process = self.begin("first another name", "busy too early", "no transcript", CLAUDE_CODE_SESSION_ID=None)
        (self.tmp / "fake/idle").touch()
        self.assert_opened(process, "75-main-flow")


if CI or shutil.which("bash"):
    class BegunNameFromBash(BegunName, unittest.TestCase):
        shell, rc, plain = "bash", ".bash_profile", "--norc"
        ask = "read -rsn1 -p 'update? [y/n] '"


if __name__ == "__main__":
    unittest.main()
