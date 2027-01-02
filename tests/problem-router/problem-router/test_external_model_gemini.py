"""external-model.py --tool gemini, with the fake `agy`: what it is started with and told, the answer, the status, the
time, the settings, and what only Gemini does with --mode write. The rest of --mode write is in
test_external_model_write*.py."""
import dataclasses
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cli_case
from cli_case import AWKWARD, FAKES, MINUTE, SCRIPT, CliCase, run_main


spec = importlib.util.spec_from_file_location("external_model_gemini", SCRIPT)
assert spec and spec.loader
external_model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(external_model)
external_cli = sys.modules["external_cli"]

LOGIN = ".gemini/antigravity-cli/antigravity-oauth-token-unified"
QUOTA = "Individual quota reached. Please upgrade your subscription to increase your limits. Resets in 35h30m23s."
SIGNED_OUT = {"exit": 1, "stderr": "Error: not signed in; run 'agy login' to sign in\n"}
OFFLINE = {"exit": 1, "stderr": 'Error: could not verify saved credentials: Post "https://x": dial tcp: lookup x: no such host\n'}
NOTHING_SAID = [{"step_type": "agent_response"}, {"step_type": "error_message"}]  # as agy 1.6.4 shows an empty message
FOLLOWS = "\n\n===== The request follows =====\n\n"
NO_EDITS = {"permissions": {"deny": ["write_file(*)"]}}


def failure(message, exit_code=3, **more):
    """A run that fails with `message`, as agy 1.6.4 printed it."""
    return {"exit": exit_code, "messages": [], "stderr": "error: %s\nAGY_ERROR: %s\n" % (message, json.dumps({"short_error": message})),
            "result": {"status": "ERROR", "error": message, "finished_reason": "error", **more}}


def usage(*buckets):
    """What `agy usage --json` prints. Each bucket is (the part that remains, seconds until its reset)."""
    now = 1795000000
    return {"stdout": json.dumps({"status": "SUCCESS", "command": {"name": "usage", "data": {"groups": [
        {"name": "Gemini Models", "buckets": [
            {"id": "gemini-weekly", **({} if left is None else {"remaining_fraction": left}),
             "reset_time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now + reset))}]} for left, reset in buckets]}}})}


def still_runs(pid):
    """False for a zombie too, which only waits for its parent."""
    try:
        return Path("/proc", str(pid), "stat").read_text().rpartition(")")[2].split()[0] != "Z"
    except (FileNotFoundError, ProcessLookupError):
        return False


@dataclasses.dataclass
class Result(cli_case.Result):
    questions: list

    @property
    def runs(self):
        return [call for call in self.calls if "--no-server" in call["command"]]


class GeminiCase(CliCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(os.path.realpath(tmp.name))
        self.home, self.bin = self.tmp / "home", self.tmp / "bin"
        self.work = self.home / "work"
        self.login = self.home / LOGIN
        for folder in (self.work, self.bin, self.login.parent):
            folder.mkdir(parents=True)
        self.login.write_text("a made-up login")
        # The fake's first line names this Python, because the PATH of the tests has nothing but the fake.
        self.agy = self.bin / "agy"
        self.agy.write_text("#!%s -S\n%s" % (sys.executable, (FAKES / "agy").read_text().partition("\n")[2]))
        self.agy.chmod(0o755)
        self.prompt, self.answer = self.tmp / "question.md", self.tmp / "answer.md"
        self.prompt.write_text("a question\n")
        self.log, self.questions, self.pidfile = (self.tmp / name for name in ("calls.jsonl", "questions.jsonl", "pids"))

    def argv(self, cd=None, prompt=None, out=None, mode="answer"):
        return ["--tool", "gemini", "--mode", mode, "--cd", str(cd or self.work), "--prompt", str(prompt or self.prompt),
                "--out", str(out or self.answer)]

    def environ(self, **env):
        return {"PATH": str(self.bin), "HOME": str(self.home), **env}

    def set_fake(self, **fake):
        for leftover in (self.log, self.questions, self.pidfile):
            leftover.unlink(missing_ok=True)
        (self.bin / "fake.json").write_text(json.dumps({"log": str(self.log), "questions": str(self.questions),
                                                        "pids": str(self.pidfile), **fake}))

    def run_cli(self, *extra, argv=None, env=(), **fake):
        self.set_fake(**fake)
        with self.new_out():
            done = run_main(external_model, [*(argv or self.argv()), *extra], self.environ(**dict(env)))
        return Result(*done, self.read_lines(self.log), self.read_lines(self.questions))

    def run_call(self, result):
        self.assertEqual(len(result.runs), 1, result)
        return result.runs[0]

    def told(self, result):
        """What each run read before the request, which must end with the question as it is."""
        for text in result.questions:
            self.assertTrue(text.endswith(FOLLOWS + self.prompt.read_bytes().decode()), text)
        return [text.partition(FOLLOWS)[0] for text in result.questions]

    def room(self, **options):
        """The bytes that a question may have, as the usage error for a longer one says."""
        self.prompt.write_text("x" * 180_001)
        result = self.run_cli(**options)
        self.assertUsageError(result, "--prompt", "180001 bytes")
        return int(result.err.partition("Gemini takes ")[2].partition(" ")[0])

    def snapshot(self, *folders):
        found = {}
        for folder in folders:
            for path in [folder, *sorted(folder.rglob("*"))]:
                state = path.lstat()
                found[str(path)] = (state.st_mode, state.st_ino, state.st_mtime_ns, os.readlink(path) if path.is_symlink()
                                    else path.read_bytes() if path.is_file() else sorted(os.listdir(path)) if path.is_dir() else None)
        return found


class InvocationTests(GeminiCase):
    def test_agy_starts_in_the_folder_with_the_users_own_environment_and_no_updates(self):
        env = {"GEMINI_API_KEY": "x", "HTTPS_PROXY": "http://p:1", "SSH_AUTH_SOCK": "/x", "MY_SETTING": "1"}
        result = self.run_cli(env=env, runs=[failure(QUOTA)], usage=usage())
        self.assertEqual([call["command"][1] for call in result.calls], ["login", "--no-server", "usage"])
        for call in result.calls:
            self.assertEqual(call["cwd"], str(self.work))
            seen = call["environ"]
            seen.pop("LC_CTYPE", None)  # the fake's Python may set it
            self.assertEqual(seen, {**self.environ(**env), "AGY_CLI_DISABLE_AUTO_UPDATE": "1"})

    def test_neither_mode_asks_for_permission_and_answer_mode_denies_the_editing_tools(self):
        command = self.run_call(self.run_cli())["command"]
        self.assertIn("--dangerously-skip-permissions", command)
        settings = [word.partition("=")[2] for word in command if word.startswith("--settings")]
        self.assertEqual(list(map(json.loads, settings)), [NO_EDITS])
        self.assertIn("--disable-slash-commands", command)
        self.assertFalse([word for word in command if word.startswith(("--agent", "--sandbox", "--mode="))])

    def passed_settings(self, result):
        word, = [word for word in self.run_call(result)["command"] if word.startswith("--settings=")]
        return json.loads(word.partition("=")[2])

    def user_settings(self):
        return self.home / ".gemini/antigravity-cli/settings.json"

    def test_answer_mode_keeps_the_users_own_permission_rules(self):
        """agy would use the passed `permissions` in the place of the user's."""
        own = {"allow": ["command(git)"], "deny": ["read_file(*)", "command(*)"], "ask": ["read_url(*)"]}
        both = {"permissions": {**own, "deny": [*own["deny"], "write_file(*)"]}}
        for name, text in (("plain", json.dumps({"permissions": own, "other": 1})),
                           ("with a BOM", "\ufeff" + json.dumps({"permissions": own}))):
            with self.subTest(name):
                self.user_settings().write_text(text, encoding="utf-8")
                self.assertEqual(self.passed_settings(self.run_cli()), both)
        for text in ("", " \n", "null", "{}", '{"permissions": null}', '{"permissions": {"deny": null}}'):
            with self.subTest(text=text):
                self.user_settings().write_text(text)
                self.assertEqual(self.passed_settings(self.run_cli()), NO_EDITS)
        nulls = {"allow": None, "ask": None}  # agy takes these in --settings too
        self.user_settings().write_text(json.dumps({"permissions": nulls}))
        self.assertEqual(self.passed_settings(self.run_cli()), {"permissions": {**nulls, **NO_EDITS["permissions"]}})

    def test_answer_mode_does_not_run_when_the_users_rules_cannot_be_told(self):
        not_lists = {name: ['{"permissions": {"%s": %s}}' % (name, value) for value in ('"command(*)"', '["x", 5]', "{}")]
                     for name in ("allow", "ask", "deny")}
        for name, texts in {None: ['{// a comment\n}', '{"permissions": {"deny": ["x",]}}', "[1]", '{"permissions": "x"}'],
                            **not_lists}.items():
            for text in texts:
                with self.subTest(text):
                    self.user_settings().write_text(text)
                    result = self.run_cli()
                    self.assertStatus(result, "skipped error")
                    self.assertIn(str(self.user_settings()), result.err)
                    if name:
                        self.assertIn("permissions.%s is not a list of strings" % name, result.err)
                    self.assertEqual(result.runs, [])
        self.user_settings().unlink()
        self.user_settings().mkdir()
        self.assertStatus(self.run_cli(), "skipped error")

    def test_the_model_is_told_to_stop_what_it_started_before_it_answers(self):
        self.assertIn(external_model.STOP_WHAT_RUNS, self.told(self.run_cli())[0])

    def test_answer_mode_says_before_the_question_that_nothing_is_to_be_changed(self):
        told, = self.told(self.run_cli())
        for words in ("Only answer.", "Don't change, create or delete any file, also not with a command",
                      "Don't commit or push", "don't write to a service outside this machine", "Only your last message"):
            self.assertIn(words, told)
        self.assertNotIn("begin", told)
        self.assertNotIn(".md first", told)

    def test_claude_md_is_the_instructions_that_the_model_is_told_to_read(self):
        """agy loads the other two by itself."""
        for name in ("AGENTS.md", "GEMINI.md"):
            (self.work / name).write_text("x")
        self.assertNotIn(".md first", self.told(self.run_cli())[0])
        (self.work / "CLAUDE.md").write_text("x")
        self.assertIn("Read %s first" % (self.work / "CLAUDE.md"), self.told(self.run_cli())[0])
        for name in ("AGENTS.md", "GEMINI.md"):  # the same file under the two names is loaded
            with self.subTest(name):
                (self.work / "CLAUDE.md").unlink()
                (self.work / "CLAUDE.md").symlink_to(name)
                self.assertNotIn(".md first", self.told(self.run_cli())[0])

    def test_nothing_but_agy_has_to_be_installed_wherever_the_folder_is(self):
        self.assertIsNone(shutil.which("bwrap", path=self.environ()["PATH"]))
        for cd in (self.work, self.home, self.login.parent):
            with self.subTest(cd):
                self.assertStatus(self.run_cli(argv=self.argv(cd=cd)), "ok")

    def test_an_agy_on_a_relative_path_is_the_one_that_was_found(self):
        previous = os.getcwd()
        self.addCleanup(os.chdir, previous)
        os.chdir(self.tmp)
        result = self.run_cli(env={"PATH": "bin"})
        self.assertStatus(result, "ok")
        self.assertEqual(self.run_call(result)["command"][0], str(self.agy))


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
        for text in (AWKWARD, AWKWARD + "\n\n", "--help\n", "/usage\n", "長" * 50_000):
            with self.subTest(text[:20]):
                self.prompt.write_bytes(text.encode())
                result = self.run_cli()
                self.assertStatus(result, "ok")
                self.told(result)
                self.assertFalse([word for word in self.run_call(result)["command"] if text.strip() in word])

    def test_what_agy_reads_is_never_longer_than_it_passes_on(self):
        room = self.room()
        self.assertTrue(179_000 < room < 180_000, room)
        self.assertFalse(self.answer.exists())
        for length, sent in ((room, True), (room + 1, False)):
            with self.subTest(length):
                # In bytes, not in characters.
                self.prompt.write_text("長" * (length // 3) + "x" * (length % 3))
                result = self.run_cli()
                if sent:
                    self.assertStatus(result, "ok")
                    self.assertEqual(len(result.questions[0].encode()), 180_000)
                else:
                    self.assertUsageError(result, "--prompt", "%d bytes" % length, "takes %d" % room)


class StatusTests(GeminiCase):
    @unittest.skipIf(os.geteuid() == 0, "root may enter any folder")
    def test_a_folder_that_cannot_be_entered_is_not_a_missing_agy(self):
        self.work.chmod(0o600)
        self.addCleanup(self.work.chmod, 0o700)
        result = self.run_cli()
        self.assertStatus(result, "skipped error")
        self.assertEqual(result.calls, [])

    def test_an_agy_that_cannot_be_used_is_skipped_with_the_reason_and_not_asked(self):
        for status, login in (("skipped not-logged-in", SIGNED_OUT),
                              ("skipped not-logged-in", {"exit": 1, "stderr": "Error: not signed in (saved credentials are expired or "
                                                                              "revoked); run 'agy login' to sign in\n"}),
                              ("skipped not-logged-in", {"exit": 1, "stderr": "Error: failed to load saved credentials: x\n"}),
                              ("skipped error", OFFLINE),
                              ("skipped not-installed", {"exit": 127, "stderr": "env: node: No such file or directory\n"})):
            with self.subTest(status, login=login):
                result = self.run_cli(login=login)
                self.assertStatus(result, status, login["stderr"].strip())
                self.assertEqual(result.runs, [])
        self.agy.write_bytes(b"no program")
        self.assertStatus(self.run_cli(), "skipped not-installed", "Exec format error")
        self.agy.unlink()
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
        self.prompt.write_text(AWKWARD)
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
                self.assertEqual(len(self.told(result)), 2)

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

    def test_a_login_check_over_its_time_is_skipped_timeout(self):
        with mock.patch.object(external_model, "LOGIN_TIMEOUT", 0.5):
            result = self.run_cli(login={"sleep": 30})
        self.assertStatus(result, "skipped timeout", "login --status` ran over")
        self.assertEqual(result.runs, [])
        self.assertGone()

    def test_what_the_model_left_running_ends_with_the_run(self):
        """Also a program in a session of its own, which killing agy's process group doesn't reach."""
        for name, step in (("ok", {}), ("a failure", failure("x")), ("over its time", {"sleep": 30})):
            with self.subTest(name), mock.patch.object(external_model, "ANSWER_TIMEOUT", 2 if step.get("sleep") else 60):
                self.run_cli(runs=[{**step, "child": True}])
                self.assertEqual(len(self.pidfile.read_text().split()), 3)  # the login check, the run and the child
                self.assertGone()

    def test_the_script_leaves_nothing_behind_whether_it_ends_or_is_stopped(self):
        temporary = self.tmp / "tmpdir"
        temporary.mkdir()
        before = self.snapshot(self.home)
        for name, run in (("ok", {}), ("stopped", {"sleep": 60}), ("killed", {"sleep": 60})):
            with self.subTest(name):
                self.set_fake(runs=[{**run, "child": True}])
                self.answer.unlink(missing_ok=True)
                script = subprocess.Popen([sys.executable, str(SCRIPT), *self.argv()], env=self.environ(TMPDIR=str(temporary)),
                                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                self.addCleanup(script.stdout.close)
                self.addCleanup(script.kill)
                if name != "ok":
                    deadline = time.monotonic() + 30
                    while not (self.pidfile.exists() and len(self.pidfile.read_text().split()) == 3) and time.monotonic() < deadline:
                        time.sleep(0.05)
                    script.send_signal(signal.SIGTERM if name == "stopped" else signal.SIGKILL)
                output = script.communicate(timeout=30)[0]
                self.assertEqual(self.answer.exists(), name == "ok")
                self.assertEqual(os.listdir(temporary), [])
                self.assertEqual(self.snapshot(self.home), before)
                if name == "stopped":
                    self.assertEqual((script.returncode, output), (128 + signal.SIGTERM, b""))
                if name == "killed":
                    # Nobody is left to stop what agy started, but agy itself ends with the script.
                    _, agy, child = map(int, self.pidfile.read_text().split())
                    deadline = time.monotonic() + 5
                    while still_runs(agy) and time.monotonic() < deadline:
                        time.sleep(0.02)
                    self.assertFalse(still_runs(agy))
                    os.kill(child, signal.SIGKILL)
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


class OutFileTests(GeminiCase):
    def test_an_out_that_is_a_login_is_a_usage_error_and_the_login_survives(self):
        codex = self.home / ".codex/auth.json"
        codex.parent.mkdir()
        codex.write_text("another made-up login")
        (self.tmp / "link").symlink_to(self.login)
        for out in (self.login, self.tmp / "link", codex):
            for tool in ("gemini", "codex"):
                with self.subTest(out, tool=tool):
                    argv = self.argv(out=out)
                    argv[1] = tool
                    self.assertUsageError(self.run_cli(argv=argv), "--out is already there")
        self.assertEqual((self.login.read_text(), codex.read_text()), ("a made-up login", "another made-up login"))


class WriteTests(GeminiCase):
    """What only Gemini does with --mode write. The rest is in test_external_model_write*.py."""

    def setUp(self):
        super().setUp()
        self.main, self.work = self.home / "main", self.home / "tree"
        self.main.mkdir()
        (self.main / "code.py").write_text("x\n")
        self.git("init", "-q", "-b", "main", cwd=self.main)
        self.git("add", "-A", cwd=self.main)
        self.git("commit", "-qm", "x", cwd=self.main)
        self.git("worktree", "add", "-q", str(self.work), "-b", "work", cwd=self.main)

    def git(self, *argv, cwd=None):
        return subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@example.com", *argv], cwd=cwd or self.work,
                              check=True, capture_output=True, text=True, env={**os.environ, "HOME": str(self.home)}).stdout

    def argv(self, mode="write", **more):
        return super().argv(mode=mode, **more)

    def environ(self, **env):
        environ = super().environ(**env)  # the script reads git's settings
        return {**environ, "PATH": os.pathsep.join([environ["PATH"], os.path.dirname(shutil.which("git"))])}

    def run_steps(self, *runs, **fake):
        """Each of `runs` may have "sh", which runs in the worktree."""
        commit = "git() { command git -c user.name=x -c user.email=x@example.com \"$@\"; }"
        return self.run_cli(runs=[{**run, "sh": "%s; %s" % (commit, run.get("sh", ":"))} for run in runs], **fake)

    def test_the_model_gets_its_editing_tools_and_is_told_to_begin_and_to_test(self):
        result = self.run_steps({"sh": "echo > new"})
        command = self.run_call(result)["command"]
        self.assertIn("--dangerously-skip-permissions", command)
        self.assertFalse([word for word in command if word.startswith("--settings")])
        self.assertEqual(self.run_call(result)["cwd"], str(self.work))
        told, = self.told(result)
        for words in (*external_model.WRITE_RULES, external_model.WITHOUT_SANDBOX, external_model.RUN_TESTS,
                      external_model.STOP_WHAT_RUNS, "Only your last message"):
            self.assertIn(words, told)
        self.assertNotIn("Only answer", told)

    def test_the_users_settings_are_left_to_agy_in_write_mode(self):
        path = self.home / ".gemini/antigravity-cli/settings.json"
        path.write_text("{// not JSON")
        self.assertStatus(self.run_steps({"sh": "echo > new"}), "ok")

    def test_the_model_is_told_which_folders_of_the_path_it_lacks(self):
        (self.work / "tools").mkdir()
        result = self.run_cli(env={"PATH": "%s:%s/tools" % (self.bin, self.work)}, runs=[{"sh": ":"}])
        self.assertIn(external_model.LEFT_OUT_OF_PATH % (self.work / "tools"), self.told(result)[0])

    def test_what_other_sessions_do_with_the_repositorys_git_data_is_not_unsafe(self):
        other = ("cd '%s' && git config core.hooksPath hooks && echo x > .git/hooks/pre-commit && git worktree add -q ../third "
                 "&& echo y > .git/packed-refs.new" % self.main)
        self.assertStatus(self.run_steps({"sh": other + "; cd '%s' && echo > new" % self.work}), "ok")

    def test_a_model_that_commits_has_begun(self):
        for name, before, script in (("its own change", "", "echo y >> code.py; git commit -qam y"),
                                     ("what was there", "echo y >> code.py", "git commit -qam y"),
                                     ("nothing", "", "git commit -qm y --allow-empty")):
            with self.subTest(name):
                subprocess.run(before or ":", shell=True, cwd=self.work, check=True)
                result = self.run_steps({"sh": script})
                self.assertStatus(result, "ok")
                self.assertEqual(len(result.runs), 1)
        result = self.run_steps({**failure("network error"), "sh": "git commit -qm y --allow-empty"})
        self.assertStatus(result, "partial error")

    def test_a_commit_whose_answer_cannot_be_saved_is_partial(self):
        self.answer = self.tmp / "answers/answer.md"
        self.answer.parent.mkdir()
        result = self.run_steps({"sh": "git commit -qm y --allow-empty; rmdir '%s'" % self.answer.parent})
        self.assertStatus(result, "partial error")
        self.assertIn("could not write --out", result.err)

    def test_a_head_that_git_cannot_read_after_the_run_counts_as_a_commit(self):
        result = self.run_steps({**failure("network error"), "sh": 'echo garbage > "$(git rev-parse --git-dir)/HEAD"'})
        self.assertStatus(result, "partial error")

    def test_a_model_that_only_asks_whether_to_begin_is_told_to_begin_once(self):
        result = self.run_steps({"messages": ["Shall I begin?"]})
        self.assertStatus(result, "ok")
        self.assertEqual(["this is it" in told for told in self.told(result)], [False, True])
        self.assertEqual(len(self.run_steps({"messages": ["It is right.\n\nNO CHANGES NEEDED"]}).runs), 1)

    def test_a_second_run_is_told_what_was_changed(self):
        past = {"stdout": usage((0, MINUTE))["stdout"].replace("2026", "2020")}
        with mock.patch.object(external_cli, "RETRY_MARGIN", 0):
            result = self.run_steps({**failure(QUOTA), "sh": "echo > new.py"}, {"messages": ["done"]}, usage=past)
        self.assertStatus(result, "ok")
        first, second = self.told(result)
        self.assertNotIn("cut off", first)
        self.assertTrue(second.endswith("instead of starting over:\nnew.py"), second)

    def test_a_long_list_of_changes_is_cut_to_what_agy_passes_on(self):
        self.prompt.write_text("x" * self.room())
        past = {"stdout": usage((0, MINUTE))["stdout"].replace("2026", "2020")}
        many = "for i in $(seq 100); do echo > %s-$i; done" % ("n" * 200)
        with mock.patch.object(external_cli, "RETRY_MARGIN", 0):
            result = self.run_steps({**failure(QUOTA), "sh": many}, {"messages": ["done"]}, usage=past)
        self.assertStatus(result, "ok")
        first, second = self.told(result)
        self.assertLessEqual(len(result.questions[1].encode()), 180_000)
        listed = second.partition("instead of starting over:\n")[2].split("\n")
        self.assertEqual(listed[-1], "and more that are not listed")
        self.assertTrue(listed[:-1])
        for name in listed[:-1]:
            self.assertTrue((self.work / name).is_file(), name)

    def test_what_a_run_left_behind_is_in_the_status(self):
        for step, status in (({**failure("network error"), "sh": "echo > new"}, "partial error"), (failure("network error"), "skipped error"),
                             ({"sh": "mkdir -p a/.git"}, "unsafe git"), ({**failure("network error"), "sh": "mkdir -p a/.git"}, "unsafe git")):
            with self.subTest(status):
                self.assertStatus(self.run_steps(step), status)
                self.git("clean", "-qffdx")


if __name__ == "__main__":
    unittest.main()
