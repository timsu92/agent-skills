"""How a run of open-owner.sh ends: the name it prints, what it says when it cannot open an owner, and whether the window
stays. See test_open_owner.py, which holds what the open-owner tests share."""
import json
import shutil
import signal
import subprocess
import time
import unittest

from .test_open_owner import CI, SCRIPT, Tmux


class Outcome(Tmux):
    def test_prints_the_pane_and_the_name_once_the_owner_is_working(self):
        self.opened()
        self.assertGreater(time.time(), float((self.tmp / "fake/started").read_text()))
        pane = self.tmux("list-panes", "-t", "user:75-main-flow", "-F", "#{pane_id}")
        self.assertEqual(self.out, f"pane: {pane}\nname: 75-main-flow\n")

    def test_says_so_when_nobody_answers_the_question(self):
        self.write_rc(self.ask)
        self.assertIn("update?", self.refused("not ready for a command", OPEN_OWNER_TIMEOUT="2"))

    def test_shows_the_screen_when_the_owner_does_not_start(self):
        self.behave("trust")
        self.assertIn("Trust this folder?", self.refused("did not start working", OPEN_OWNER_TIMEOUT="3"))

    def test_an_owner_that_has_begun_is_never_closed(self):
        dead = {"sessionId": "x", "name": "old", "kind": "background", "state": "working"}
        (self.tmp / "fake/sessions/dead.json").write_text(json.dumps(dead))
        for how in [], ["never busy"], ["no transcript"], ["list fails", "some work"], ["list hangs", "some work"]:
            with self.subTest(how):
                self.behave(*how)
                name = "-".join(["owner", *how]).replace(" ", "-")
                self.opened(name)
                self.assertIn(f"name: {name}\n", self.out)
                self.assertIn(f"user:{name}", self.windows())

    def test_an_owner_whose_first_answer_is_an_error_has_not_begun(self):
        self.behave("never busy", "api error")
        self.assertIn("Not logged in", self.refused("did not start working", OPEN_OWNER_TIMEOUT="4"))

    def test_says_what_went_wrong_with_looking_even_when_later_looks_work(self):
        for how in ["list fails"], ["list fails", "only once"]:
            with self.subTest(how):
                self.behave("trust", *how)
                self.assertIn("the list is broken", self.refused("did not start working", OPEN_OWNER_TIMEOUT="3"))

    def test_leaves_the_window_when_it_is_stopped_after_the_owner_began(self):
        self.behave("no transcript", "never busy")
        process = self.popen()
        self.wait((self.tmp / "fake/started").exists)
        session, = (self.tmp / "fake/sessions").glob("*.json")
        self.pause(process)
        taken = {"name": "75-main-flow-quiet-river", "status": "busy"}
        session.write_text(json.dumps({**json.loads(session.read_text()), **taken}))
        process.send_signal(signal.SIGTERM)
        process.send_signal(signal.SIGCONT)
        out, err = process.communicate(timeout=20)
        self.assertIn('the owner "75-main-flow-quiet-river" has begun', err)
        self.assertEqual(self.windows(), ["user:main", "user:75-main-flow"])

    def test_leaves_the_window_when_nobody_reads_the_result(self):
        process = self.popen()
        process.stdout.close()
        self.wait(lambda: process.poll() is not None)
        process.stderr.close()
        self.assertEqual(self.windows(), ["user:main", "user:75-main-flow"])

    def test_closes_the_window_when_it_is_stopped_halfway(self):
        self.behave("trust")
        process = self.popen()
        self.wait(lambda: any((self.tmp / "fake/calls").iterdir()))
        process.send_signal(signal.SIGTERM)
        process.communicate(timeout=20)
        self.assertEqual(self.windows(), ["user:main"])

    def test_a_name_in_use_gives_the_name_the_owner_really_has(self):
        self.opened()
        self.opened()
        self.assertIn("name: 75-main-flow-quiet-river\n", self.out)
        self.assertEqual(self.windows(), ["user:main", "user:75-main-flow", "user:75-main-flow-quiet-river"])

    def test_the_real_name_is_known_from_the_list_or_the_transcript_alone(self):
        self.opened()
        for how, name in (("list fails, some work", "75-main-flow-quiet-river"),
                          ("no transcript", "75-main-flow-quiet-river-2")):
            with self.subTest(how):
                self.behave(how)
                self.opened()
                self.assertIn(f"name: {name}\n", self.out)

    def test_what_python_writes_to_stderr_does_not_end_up_in_the_name(self):
        # Python says at its start that it does not know the category, and with PYTHONVERBOSE it also writes at its end.
        settings = ({"PYTHONWARNINGS": "default"}, {"PYTHONDEVMODE": "1"},
                    {"PYTHONWARNINGS": "ignore::no.such.Warning"}, {"PYTHONVERBOSE": "1"})
        for number, setting in enumerate(settings):
            with self.subTest(setting):
                self.opened(f"owner-{number}", **setting)
                self.assertIn(f"name: owner-{number}\n", self.out)
                self.assertNotIn("Warning", self.err)

    def test_what_python_writes_to_stderr_is_not_the_reason_of_a_failure(self):
        self.behave("trust")
        err = self.refused("did not start working", OPEN_OWNER_TIMEOUT="3", PYTHONWARNINGS="ignore::no.such.Warning")
        self.assertNotIn("went wrong", err)

    def test_says_so_at_once_when_the_shell_ends(self):
        self.write_rc("exit")
        for keep in "off", "on":
            self.tmux("set-option", "-g", "remain-on-exit", keep)
            start = time.monotonic()
            self.assertNotIn("No such file", self.refused("the shell ended"))
            self.assertLess(time.monotonic() - start, 5)

    def test_refuses_what_would_not_arrive_as_an_instruction(self):
        self.refused("cannot read", file="nothing.md")
        self.refused("cannot read", file=self.tmp / "repo")
        self.refused("no such folder", folder="nothing")
        self.refused("needs a name", name="")
        self.refused("not inside tmux", TMUX=None)
        for text, reason in (("\n \n", "empty"), ("/problem-router 開工\n", "starts with /"),
                             ("\n \t/cost\n", "starts with /"), ("\u3000\u00a0/cost\n", "starts with /"),
                             ("字" * 43691, "128 KiB")):
            self.file.write_text(text)
            self.refused(reason)

    def test_wrong_usage_exits_2(self):
        for arguments in ["x"], ["--own-session", "x", "y"]:
            result = subprocess.run(["bash", str(SCRIPT), *arguments], env=self.env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 2, arguments)
            self.assertIn("usage", result.stderr)


if CI or shutil.which("bash"):
    class OutcomeFromBash(Outcome, unittest.TestCase):
        shell, rc = "bash", ".bash_profile"
        ask = "read -rsn1 -p 'update? [y/n] '"

if __name__ == "__main__":
    unittest.main()
