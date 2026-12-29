"""external-model.py --tool gemini, with the fake `agy` and the fake `bwrap`: the answer, the status, the time and the
settings. The sandbox it asks for is in test_external_model_gemini_sandbox.py, the list of files in
test_external_model_gemini_list.py, and the real `bwrap` in test_external_model_gemini_real_sandbox.py."""
import json
import os
import signal
import subprocess
import sys
import time
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cli_case import AWKWARD, MINUTE, SCRIPT
from gemini_case import QUOTA, GeminiCase, external_cli, external_model, failure, usage

SIGNED_OUT = {"exit": 1, "stderr": "Error: not signed in; run 'agy login' to sign in\n"}
OFFLINE = {"exit": 1, "stderr": 'Error: could not verify saved credentials: Post "https://x": dial tcp: lookup x: no such host\n'}
NOTHING_SAID = [{"step_type": "agent_response"}, {"step_type": "error_message"}]  # as agy 1.6.4 shows an empty message


class ContentTests(GeminiCase):
    def test_the_last_message_lands_in_the_out_file_byte_for_byte_and_nowhere_else(self):
        for messages in ([AWKWARD], [AWKWARD + "\n\n"], ["\n  indented\n"], ["ok"], ["I'll read the notes first.", "", "the answer"]):
            with self.subTest(messages):
                result = self.run_cli(runs=[{"messages": messages, "stderr": "a warning\n"}])
                self.assertStatus(result, "ok")
                self.assertEqual(self.answer.read_bytes(), messages[-1].encode())
                self.assertEqual(result.err, "")

    def test_messages_of_another_conversation_are_not_the_answer(self):
        other = {"event": "step_update", "step_update": {"conversation_id": "c-2", "step_index": 99, "step_type": "agent_response",
                                                         "text_delta": "something else\n"}}
        self.run_cli()
        stream = subprocess.run([str(self.bin / "agy"), "--no-server", "--output-format=stream-json"], input=b"x", capture_output=True, check=True).stdout.decode()
        lines = stream.splitlines()
        result = self.run_cli(runs=[{"stdout": "\n".join([*lines[:-1], json.dumps(other), "not json", "[1]", "{}", lines[-1]])}])
        self.assertStatus(result, "ok")
        self.assertEqual(self.answer.read_text(), "the answer")

    def test_the_question_reaches_agy_byte_for_byte_on_stdin_and_never_on_the_command_line(self):
        for text in (AWKWARD, AWKWARD + "\n\n", "--help\n", "/usage\n", "長" * (180_000 // 3)):
            with self.subTest(text[:20]):
                self.prompt.write_bytes(text.encode())
                result = self.run_cli()
                self.assertStatus(result, "ok")
                self.assertEqual(result.questions, [text])
                call = self.run_call(result)
                self.assertFalse([word for word in call["box"] + call["command"] if text.strip() in word])
                self.assertIn("--disable-slash-commands", call["command"])

    def test_a_question_that_agy_would_cut_off_is_a_usage_error_that_leaves_an_old_answer_alone(self):
        self.prompt.write_bytes("長".encode() * 60_000 + b"x")
        self.answer.write_text("an old answer")
        self.assertUsageError(self.run_cli(), "--prompt", "180001 bytes", "180000")
        self.assertEqual(self.answer.read_text(), "an old answer")


class StatusTests(GeminiCase):
    def test_an_agy_that_cannot_be_used_is_skipped_with_the_reason_and_not_asked(self):
        for status, login in (("skipped not-logged-in", SIGNED_OUT),
                              ("skipped not-logged-in", {"exit": 1, "stderr": "Error: not signed in (saved credentials are expired or "
                                                                              "revoked); run 'agy login' to sign in\n"}),
                              ("skipped not-logged-in", {"exit": 1, "stderr": "Error: failed to load saved credentials: x\n"}),
                              ("skipped error", OFFLINE),
                              ("skipped not-installed", {"exit": 1, "stderr": "bwrap: execvp agy: Exec format error\n"}),
                              ("skipped not-installed", {"exit": 127, "stderr": "env: node: No such file or directory\n"})):
            with self.subTest(status, login=login):
                result = self.run_cli(login=login)
                self.assertStatus(result, status, login["stderr"].strip())
                self.assertEqual(result.runs, [])
        (self.bin / "agy").unlink()
        self.assertStatus(self.run_cli(), "skipped not-installed")

    def test_the_accounts_address_is_never_printed(self):
        told = "Signed in as someone@example.com (Google OAuth).\n"
        for login in ({"stdout": told}, {**OFFLINE, "stdout": told}):
            result = self.run_cli(login=login, runs=[failure("network error")])
            self.assertStatus(result, "skipped error")
            self.assertNotIn("example.com", result.err)

    def test_a_run_without_a_whole_answer_is_skipped_error_whatever_the_exit_code(self):
        denied = {"messages": [""], "result": {"denied_actions": [{"action": "read_file", "display_name": "ReadFile"}]},
                  "stderr": "agy: no output produced\n"}
        for name, step, said in (("fails", failure("network error"), "network error"),
                                 ("fails with exit 0", failure("network error", 0), "network error"),
                                 ("only the exit code", {"exit": 5, "stderr": "a reason\n"}, "a reason"),
                                 ("cut short", {"result": {"finished_reason": "print_timeout"}}, "print_timeout"),
                                 ("another status", {"result": {"status": "WAITING"}}, "WAITING"),
                                 ("a tool that was refused", denied, "read_file"),
                                 ("refused after it said something", {**denied, "messages": ["I think"]}, "read_file"),
                                 ("empty", {"messages": [""]}, "empty"), ("blank", {"messages": [" \n\n"]}, "empty"),
                                 ("the last message is empty", {"messages": ["I'll look.", ""]}, "empty"),
                                 ("a piece is missing", {"result": {"response": "the whole answer\n"}, "messages": ["the answer"]},
                                  "incomplete"),
                                 ("prints nothing", {"stdout": ""}, "no answer"), ("prints no event", {"stdout": "Hi!\n[]\n"}, "no answer")):
            with self.subTest(name):
                self.answer.write_text("an old answer")
                result = self.run_cli(runs=[step])
                self.assertStatus(result, "skipped error", "external-model.py: agy gave no answer", said)
                self.assertNotIn("AGY_ERROR", result.err)
                self.assertEqual(len(result.runs), 1)

    def test_a_model_or_effort_that_does_not_fit_says_what_to_write_instead(self):
        message = ('invalid model selection (--model "gemini-4-hydrogen-low" --effort "high"): --model gemini-4-hydrogen-low conflicts '
                   'with --effort=high')
        result = self.run_cli("--model", "gemini-4-hydrogen-low", runs=[failure(message, 1)])
        self.assertStatus(result, "skipped error", message, "name the model without one, such as gemini-4-hydrogen.")
        self.assertEqual(result.err.count(message), 1)


class TimeAndLimitTests(GeminiCase):
    def run_limited(self, *runs, **fake):
        self.sleeps = []

        def sleep(seconds):
            self.sleeps.append(seconds)

        clock = types.SimpleNamespace(time=lambda: 1795000000.0, sleep=sleep,
                                      monotonic=lambda: time.monotonic() + sum(self.sleeps))
        with mock.patch.object(external_cli, "time", clock):
            return self.run_cli(runs=list(runs), **fake)

    def test_a_used_up_quota_is_waited_out_and_the_same_question_asked_again(self):
        self.prompt.write_bytes(AWKWARD.encode())
        exhausted = failure("You have exhausted your quota on this model.")
        for name, first, buckets in (("one window", failure(QUOTA), [(0, 5 * MINUTE)]),
                                     ("agy's own words", exhausted, [(0.0, 5 * MINUTE)]),
                                     ("only the code says so", {**failure("Error 429"), "stderr": 'AGY_ERROR: {"status":"RESOURCE_EXHAUSTED"}\n'},
                                      [(0, 5 * MINUTE)]),
                                     ("the later one of two", failure(QUOTA), [(0, MINUTE), (0, 5 * MINUTE)]),
                                     ("not one that has some left", failure(QUOTA), [(0, 5 * MINUTE), (0.4, 70 * MINUTE)]),
                                     ("one that agy can't put a number on", failure(QUOTA), [(None, 5 * MINUTE)])):
            with self.subTest(name):
                result = self.run_limited(first, {"messages": ["the answer"]}, usage=usage(*buckets))
                self.assertStatus(result, "ok", "gemini hit its usage limit", "waited 330 s and ran it again")
                self.assertEqual(self.answer.read_text(), "the answer")
                self.assertEqual(self.sleeps, [5 * MINUTE + 30])
                self.assertEqual(result.questions, [AWKWARD, AWKWARD])

    def test_a_reset_that_is_too_late_or_unknown_is_skipped_without_waiting(self):
        for name, answered, said in (("days away", usage((0, 60 * 60 * 60)), "resets in 216000 s"),
                                     ("too late for another run", usage((0, 41 * MINUTE)), "resets in 2460 s"),
                                     ("nothing is used up", usage((0.4, MINUTE)), "is unknown"),
                                     ("nothing at all", usage(), "is unknown"), ("no JSON", {"stdout": "x"}, "is unknown"),
                                     ("another shape", {"stdout": '{"command": []}'}, "is unknown"),
                                     ("fails", SIGNED_OUT, "is unknown")):
            with self.subTest(name):
                result = self.run_limited(failure(QUOTA), usage=answered)
                self.assertStatus(result, "skipped rate-limited", QUOTA, said)
                self.assertEqual(self.sleeps, [])
                self.assertEqual(len(result.runs), 1)

    def test_only_a_failed_run_that_speaks_of_a_quota_is_one(self):
        self.prompt.write_text(QUOTA)
        self.assertStatus(self.run_cli(runs=[{"messages": [QUOTA], "stderr": QUOTA}]), "ok")
        result = self.run_cli(runs=[{**failure("network error"), "messages": [QUOTA]}])
        self.assertStatus(result, "skipped error")
        self.assertFalse([call for call in result.calls if "usage" in call["command"]])

    def test_a_run_over_its_time_is_skipped_timeout_and_killed(self):
        for name in ("ANSWER_TIMEOUT", "TOTAL_LIMIT"):
            with self.subTest(name), mock.patch.object(external_model, name, 1.0):
                self.assertStatus(self.run_cli(runs=[{"sleep": 30}]), "skipped timeout", "agy ran over")
                self.assertGone()

    def test_the_time_to_list_the_files_counts_against_the_run(self):
        subprocess.run(["git", "init", "-q"], cwd=self.work, check=True)
        with mock.patch.object(external_model, "ANSWER_TIMEOUT", 6):
            started = time.monotonic()
            # The third call of the fake bwrap, after the probe and the login check, is the first that lists files.
            result = self.run_cli(bwrap=[None, None, {"sleep": 4}], runs=[{"sleep": 30}])
        self.assertStatus(result, "skipped timeout", "agy ran over")
        self.assertIn("ls-files", result.calls[2]["command"])
        self.assertLess(time.monotonic() - started, 8.5)
        self.assertGone()

    def test_a_model_that_only_sends_empty_messages_is_stopped_soon(self):
        for name, messages in (("from the start", NOTHING_SAID * 5), ("after a file", ["I'll look.", *NOTHING_SAID * 5]),
                               ("many", NOTHING_SAID * 40), ("the last one later", [*NOTHING_SAID * 4, 1, *NOTHING_SAID])):
            with self.subTest(name), mock.patch.object(external_cli, "CHECK_INTERVAL", 0.2):
                started = time.monotonic()
                result = self.run_cli(runs=[{"messages": [*messages, 30, "the answer"]}])
                self.assertStatus(result, "skipped error", "5 empty messages in a row")
                self.assertLess(time.monotonic() - started, 15)
                self.assertEqual(len(result.runs), 1)
                self.assertGone()

    def test_a_model_that_goes_on_after_empty_messages_is_not_stopped(self):
        cut_off = [{"step_type": "agent_response", "state": "ERROR"}, {"step_type": "error_message"}]
        tool = {"step_type": "tool", "tool_name": "read_file"}
        for name, messages in (("an answer after four", NOTHING_SAID * 4), ("a file in between", [*NOTHING_SAID * 4, tool, *NOTHING_SAID * 4]),
                               ("text in between", [*NOTHING_SAID * 4, {"step_type": "agent_response", "text_delta": "Hm.\n"}, *NOTHING_SAID * 4]),
                               ("files and no text", [{"step_type": "agent_response"}, tool] * 9),
                               ("the server fails", [{"step_type": "error_message"}] * 10), ("cut off", cut_off * 9)):
            with self.subTest(name), mock.patch.object(external_cli, "CHECK_INTERVAL", 0.1):
                result = self.run_cli(runs=[{"messages": [*messages, 0.5, "the answer"]}])
                self.assertStatus(result, "ok")
                self.assertEqual(self.answer.read_text(), "the answer")

    def test_a_login_check_or_a_sandbox_probe_over_its_time_is_skipped_timeout(self):
        for name, fake, said in (("SANDBOX_PROBE_TIMEOUT", {"bwrap": [{"sleep": 30}]}, "the check of the sandbox ran over"),
                                 ("LOGIN_TIMEOUT", {"login": {"sleep": 30}}, "login --status` ran over")):
            with self.subTest(name), mock.patch.object(external_model, name, 0.5):
                result = self.run_cli(**fake)
                self.assertStatus(result, "skipped timeout", said)
                self.assertEqual(result.runs, [])
                self.assertGone()

    def test_the_script_leaves_nothing_behind_whether_it_ends_or_is_stopped(self):
        temporary = self.tmp / "tmpdir"
        temporary.mkdir()
        before = self.snapshot(self.home)
        for name, fake in (("ok", {}), ("a failure", {"runs": [failure("x")]}), ("blocked", {"bwrap": [{"exit": 1}]}),
                           ("stopped", {"runs": [{"sleep": 60}]}), ("killed", {"runs": [{"sleep": 60}]})):
            with self.subTest(name):
                self.set_fakes(**fake)
                self.answer.write_text("an old answer")
                script = subprocess.Popen([sys.executable, str(SCRIPT), *self.argv()], env=self.environ(TMPDIR=str(temporary)),
                                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                self.addCleanup(script.stdout.close)
                self.addCleanup(script.kill)
                if name in ("stopped", "killed"):
                    deadline = time.monotonic() + 30
                    while not self.questions.exists() and time.monotonic() < deadline:
                        time.sleep(0.05)
                    self.assertEqual(os.listdir(temporary), [], "while agy runs")
                    script.send_signal(signal.SIGTERM if name == "stopped" else signal.SIGKILL)
                output = script.communicate(timeout=30)[0]
                self.assertEqual(self.answer.exists(), name == "ok")
                self.assertEqual(os.listdir(temporary), [])
                self.assertEqual(self.snapshot(self.home), before)
                if name == "stopped":
                    self.assertEqual((script.returncode, output), (128 + signal.SIGTERM, b""))
                if name == "killed":  # the real bwrap ends itself then, see RealSandboxTests
                    os.kill(int(self.pidfile.read_text().split()[-1]), signal.SIGKILL)
                else:
                    self.assertGone()


class SettingsTests(GeminiCase):
    def chosen(self, *extra):
        command = self.run_call(self.run_cli(*extra))["command"]
        return tuple(word.partition("=")[2] for name in ("--model=", "--effort=") for word in command if word.startswith(name))

    def test_the_command_line_wins_over_the_file_and_the_file_over_the_defaults(self):
        self.assertEqual(self.chosen(), ("gemini-4-hydrogen", "high"))
        file = self.home / ".config/problem-router/external-models.json"
        file.parent.mkdir(parents=True)
        for settings, expected in (({"codex": {"model": "c", "effort": "low"}}, ("gemini-4-hydrogen", "high")),
                                   ({"gemini": {"model": "g"}}, ("g", "high")), ({"gemini": {"effort": "low"}}, ("gemini-4-hydrogen", "low")),
                                   ({"gemini": {"model": "g", "effort": "low"}}, ("g", "low"))):
            with self.subTest(settings):
                file.write_text(json.dumps(settings))
                self.assertEqual(self.chosen(), expected)
        self.assertEqual(self.chosen("--model", "x"), ("x", "low"))
        self.assertEqual(self.chosen("--effort", "xhigh"), ("g", "xhigh"))


if __name__ == "__main__":
    unittest.main()
