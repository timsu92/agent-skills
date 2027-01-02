#!/usr/bin/env python3
"""When open-owner.sh takes the owner for one that has begun. Claude Code says `busy` in its list before the hooks of
the first prompt run, and writes the transcript only after them. Here the fake goes through that one step at a time. The
timeout is longer than the tests wait, so a run ends only when the script is sure, or when the test stops it."""
import json
import shutil
import signal
import unittest

from .test_open_owner import CI, Tmux


class Begun(Tmux):
    def begin(self, *how, **env):
        """Opens an owner from a session with a transcript, which shows that Claude Code writes them."""
        folder = self.tmp / "home/.claude/projects/-repo"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "abc.jsonl").write_text(json.dumps({"type": "permission-mode", "permissionMode": "default"}) + "\n")
        self.behave(*how)
        process = self.popen(**{"CLAUDE_CODE_SESSION_ID": "abc", "OPEN_OWNER_TIMEOUT": "600"} | env)
        self.looks(process, 2)
        return process

    def assert_waits(self, process):
        self.assertIsNone(process.poll(), "it did not wait")

    def assert_closed(self, process, windows, screen="Not logged in"):
        out, err = self.stopped(process)
        self.assertEqual(out, "", err)
        self.assertIn("The window is closed again.", err)
        self.assertIn(screen, err)
        self.assertEqual(self.windows(), windows)

    def assert_opened(self, process, name):
        self.wait(lambda: process.poll() is not None)
        out, err = process.communicate()
        self.assertIn(f"name: {name}\n", out, err)

    def test_an_error_as_the_only_answer_takes_back_that_it_was_seen_working(self):
        self.opened()
        process = self.begin("late rename", "goes idle", "late answer", "api error")
        self.let_go(process, "rename", "quiet-river")
        self.assert_waits(process)
        self.let_go(process, "answer", "isApiErrorMessage")
        self.assert_closed(process, ["user:main", "user:75-main-flow"])

    def test_an_error_after_some_work_does_not(self):
        self.opened()
        process = self.begin("late rename", "goes idle", "some work", "api error")
        (self.tmp / "fake/rename").touch()
        self.assert_opened(process, "75-main-flow-quiet-river")

    def test_busy_is_not_enough_while_the_transcript_lacks_the_prompt(self):
        process = self.begin("late prompt", "api error")
        self.assert_waits(process)
        self.let_go(process, "prompt", "isApiErrorMessage")
        self.assert_closed(process, ["user:main"])

    def test_busy_is_not_enough_when_the_prompt_arrives_after_the_list_was_read(self):
        process = self.begin("late prompt", "prompt while looking", "late answer", "api error")
        self.looks(process, 2)
        self.assert_waits(process)
        self.let_go(process, "answer", "isApiErrorMessage")
        self.assert_closed(process, ["user:main"])

    def test_a_list_that_cannot_be_read_is_not_busy(self):
        process = self.begin("late prompt", "late answer", "api error")
        self.let_go(process, "prompt", '"idle"')
        self.assert_waits(process)
        (self.tmp / "fake/broken").touch()
        self.looks(process, 2)
        self.assert_waits(process)
        self.let_go(process, "answer", "isApiErrorMessage")
        self.assert_closed(process, ["user:main"])

    def test_waits_for_a_hook_before_there_is_a_transcript(self):
        process = self.begin("hook")
        self.assert_waits(process)
        (self.tmp / "fake/hook").touch()
        self.assert_opened(process, "75-main-flow")

    def test_sees_the_error_after_a_hook(self):
        process = self.begin("hook", "late prompt", "api error")
        self.assert_waits(process)
        (self.tmp / "fake/hook").touch()
        self.let_go(process, "prompt", "isApiErrorMessage")
        self.assert_closed(process, ["user:main"])

    def test_a_prompt_that_a_hook_turns_down_has_not_begun(self):
        process = self.begin("hook", "blocks")
        self.let_go(process, "hook", "agent-name")
        self.assert_waits(process)
        self.assert_closed(process, ["user:main"], "claude")

    def test_another_prompt_after_that_has_begun(self):
        process = self.begin("hook", "blocks")
        self.let_go(process, "hook", "agent-name")
        (self.tmp / "fake/again").touch()
        self.assert_opened(process, "75-main-flow")

    def test_without_transcripts_busy_is_enough(self):
        for number, session in enumerate((None, "no-such-session")):
            with self.subTest(session):
                process = self.begin("no transcript", CLAUDE_CODE_SESSION_ID=session)
                self.assert_opened(process, "75-main-flow" + "-quiet-river" * number)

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
    class BegunFromBash(Begun, unittest.TestCase):
        shell, rc, plain = "bash", ".bash_profile", "--norc"
        ask = "read -rsn1 -p 'update? [y/n] '"


if __name__ == "__main__":
    unittest.main()
