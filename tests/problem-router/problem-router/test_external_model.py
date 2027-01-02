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
import tomllib
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cli_case
from cli_case import AWKWARD, FAKES, MINUTE, SCRIPT, CliCase, run_main

spec = importlib.util.spec_from_file_location("external_model", SCRIPT)
assert spec and spec.loader
external_model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(external_model)
external_cli = sys.modules["external_cli"]
MACHINE_FOLDER = external_model.MACHINE_FOLDER  # ModelCase puts a folder of its own there

LIMIT = "You\u2019ve hit your usage limit. Upgrade to Pro, or try again at 3:14 PM."
BWRAP = "bwrap: No permissions to create a new namespace, likely because the kernel does not allow it.\n"


def events(*lines):
    return "".join(json.dumps(line, ensure_ascii=False) + "\n" for line in lines)


def failure(message):
    """The events of a run that fails with `message`, as Codex 0.179.0 printed them."""
    return events({"type": "turn.started"}, {"type": "error", "message": message},
                  {"type": "turn.failed", "error": {"message": message}})


def still_runs(pid):
    """False for a zombie too, which only waits for its parent."""
    try:
        return Path("/proc", str(pid), "stat").read_text().rpartition(")")[2].split()[0] != "Z"
    except (FileNotFoundError, ProcessLookupError):  # it may end between opening the file and reading it
        return False


def command(output, exit_code, ran="cat notes.txt"):
    return events({"type": "item.completed", "item": {
        "type": "command_execution", "command": "/bin/bash -lc '%s'" % ran, "aggregated_output": output,
        "exit_code": exit_code}})


@dataclasses.dataclass
class Result(cli_case.Result):
    prompts: list


class ModelCase(CliCase):
    """Run the script only with environ(), which hides the user's own codex, login and settings. run_cli
    also has self.machine stand in for /etc/codex."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.home = self.tmp / "home"
        self.work = self.tmp / "work"
        self.empty = self.tmp / "empty"
        for folder in (self.home, self.work, self.empty):
            folder.mkdir()
        self.prompt = self.tmp / "question.md"
        self.prompt.write_text("a question\n")
        self.answer = self.tmp / "answer.md"
        self.log = self.tmp / "calls.log"
        self.stdin = self.tmp / "stdin.log"
        self.pidfile = self.tmp / "pids"
        # `sh` is what the fake runs a step's "sh" with, and python3 may be in a folder that has none.
        self.path_with_fake = os.pathsep.join([str(FAKES), os.path.dirname(shutil.which("python3") or sys.executable),
                                               os.path.dirname(shutil.which("sh"))])
        self.machine = self.tmp / "etc-codex"
        machine = mock.patch.object(external_model, "MACHINE_FOLDER", str(self.machine))
        machine.start()
        self.addCleanup(machine.stop)
        # The fake must be what PATH finds, never a real codex.
        self.assertEqual(shutil.which("codex", path=self.path_with_fake), str(FAKES / "codex"))

    def argv(self, tool="codex", mode="answer", cd=None, prompt=None, out=None):
        return ["--tool", tool, "--mode", mode, "--cd", str(cd or self.work),
                "--prompt", str(prompt or self.prompt), "--out", str(out or self.answer)]

    def environ(self, installed=True, **env):
        return {"PATH": self.path_with_fake if installed else str(self.empty), "HOME": str(self.home),
                "FAKE_CODEX_LOG": str(self.log), "FAKE_CODEX_STDIN": str(self.stdin),
                "FAKE_CODEX_APP_SERVER_LOG": str(self.tmp / "server.jsonl"),
                "FAKE_CODEX_PIDFILE": str(self.pidfile), "FAKE_CODEX_EXEC_TEXT": "the answer", **env}

    def run_cli(self, *extra, argv=None, installed=True, **env):
        for leftover in (self.log, self.stdin, self.pidfile):
            leftover.unlink(missing_ok=True)
        with self.new_out():
            done = run_main(external_model, [*(argv or self.argv()), *extra], self.environ(installed, **env))
        return Result(*done, self.read_records(self.log), self.read_records(self.stdin))

    def run_steps(self, *steps, **env):
        return self.run_cli(FAKE_CODEX_EXEC_SEQUENCE=json.dumps(steps), **env)

    def execs(self, result):
        return [call for call in result.calls if call[:1] == ["exec"]]

    def exec_call(self, result):
        calls = self.execs(result)
        self.assertEqual(len(calls), 1, result.calls)
        return calls[0]

class ContentTests(ModelCase):
    def test_the_answer_lands_in_the_out_file_byte_for_byte_and_nowhere_else(self):
        for text in (AWKWARD, AWKWARD + "\n\n", "\n  indented\n", "ok"):
            with self.subTest(text):
                result = self.run_cli(FAKE_CODEX_EXEC_TEXT=text, FAKE_CODEX_STDERR="progress\n")
                self.assertStatus(result, "ok")
                self.assertEqual(self.answer.read_bytes(), text.encode())
                self.assertEqual(result.err, "")

    def test_the_question_reaches_codex_byte_for_byte_on_stdin_and_never_on_the_command_line(self):
        for text in (AWKWARD, AWKWARD + "\n\n", "--help\n", "長" * 100_000):  # the last is over what one argument may hold
            with self.subTest(text[:20]):
                self.prompt.write_bytes(text.encode())
                result = self.run_cli()
                self.assertStatus(result, "ok")
                self.assertEqual(result.prompts, [text])
                self.assertFalse([arg for arg in self.exec_call(result) if text.strip() in arg])

    def test_codex_works_in_the_given_folder_whether_or_not_it_is_a_git_repo(self):
        previous = os.getcwd()
        self.addCleanup(os.chdir, previous)
        os.chdir(self.tmp)
        call = self.exec_call(self.run_cli(argv=self.argv(cd="work")))
        self.assertIn("--cd=" + os.path.join(os.getcwd(), "work"), call)
        self.assertIn("--skip-git-repo-check", call)

    def test_claude_md_is_a_fallback_instruction_file(self):
        call = self.exec_call(self.run_cli())
        self.assertIn('project_doc_fallback_filenames=["CLAUDE.md"]', call)


class StatusTests(ModelCase):
    def test_the_manual_that_a_missing_sandbox_points_to_has_the_fix(self):
        manual = Path("docs/manual/problem-router/problem-router.md")
        result = self.run_cli(FAKE_CODEX_SANDBOX_EXIT="1", FAKE_CODEX_SANDBOX_STDERR=BWRAP)
        self.assertStatus(result, "blocked no-sandbox", "bwrap-userns-restrict", str(manual))
        self.assertIn("sudo apparmor_parser -r /etc/apparmor.d/bwrap-userns-restrict\n", (SCRIPT.parents[4] / manual).read_text())

    def test_a_codex_that_cannot_be_used_is_skipped_with_the_reason_and_not_asked(self):
        for reason, options in (("not-installed", {"installed": False}),
                                ("not-logged-in", {"FAKE_CODEX_LOGIN_EXIT": "1"}),
                                ("inside-codex", {"CODEX_THREAD_ID": "019e-abc"})):
            with self.subTest(reason):
                result = self.run_cli(**options)
                self.assertStatus(result, "skipped " + reason)
                self.assertEqual(self.execs(result), [])

    def test_a_failed_run_or_an_empty_answer_is_skipped_error(self):
        for name, step in (("fails", {"exit": 1, "text": "half an answer"}), ("empty", {"text": ""}),
                           ("blank", {"text": " \n\n"})):
            with self.subTest(name):
                self.assertStatus(self.run_steps(step), "skipped error")
        self.assertStatus(self.run_cli(FAKE_CODEX_NO_OUTPUT="1"), "skipped error")

    def test_the_diagnostic_carries_what_codex_said_wherever_it_said_it(self):
        result = self.run_steps({"exit": 1, "stdout": failure("The model `nope` does not exist")})
        self.assertStatus(result, "skipped error")
        self.assertTrue(result.err.startswith("external-model.py: "), result.err)
        self.assertEqual(result.err.count("The model `nope` does not exist"), 1)
        result = self.run_steps({"exit": 1, "stderr": "Error: Unknown feature flag: x\n"})
        self.assertIn("Unknown feature flag: x", result.err)

    def test_the_status_is_the_first_line_when_stderr_is_merged_into_stdout(self):
        """As the agent reads it: both in one file, where stdout is block-buffered."""
        limited = [{"exit": 1, "stdout": failure(LIMIT)}, {"text": "the answer"}]
        past = {"rateLimits": {"primary": {"usedPercent": 100, "resetsAt": 1}}}
        for status, said, env in (("skipped error", "network error", {"FAKE_CODEX_EXEC_EXIT": "1",
                                                                      "FAKE_CODEX_STDERR": "network error\n"}),
                                  ("blocked no-sandbox", BWRAP.strip(), {"FAKE_CODEX_SANDBOX_EXIT": "1",
                                                                         "FAKE_CODEX_SANDBOX_STDERR": BWRAP}),
                                  ("ok", "codex hit its usage limit", {"FAKE_CODEX_EXEC_SEQUENCE": json.dumps(limited),
                                                                       "FAKE_CODEX_RATE_LIMITS": json.dumps(past)})):
            with self.subTest(status):
                self.log.unlink(missing_ok=True)
                merged = self.tmp / "merged.txt"
                with open(merged, "w") as sink:
                    subprocess.run([str(SCRIPT), *self.argv()], env=self.environ(**env), stdout=sink,
                                   stderr=subprocess.STDOUT)
                self.assertEqual(merged.read_text().splitlines()[:1], [status])
                self.assertIn(said, merged.read_text())

    def test_output_that_is_no_event_is_passed_over(self):
        noise = 'not json\n[1]\n"x"\nnull\n{"type": "turn.failed"}\n{"type": "item.completed", "item": 1}\n'
        self.assertStatus(self.run_steps({"text": "the answer", "stdout": noise}), "ok")
        self.assertStatus(self.run_steps({"exit": 1, "stdout": noise}), "skipped error")

    def test_an_answer_that_cannot_be_written_is_skipped_error(self):
        real = open

        def full_disk(path, mode, **options):
            file = real(path, mode, **options)
            write = file.write

            def half(data):
                write(data[:3])
                raise OSError("No space left on device")

            file.write = half
            return file

        with mock.patch.object(external_model, "open", full_disk, create=True):
            result = self.run_cli()
        self.assertStatus(result, "skipped error")
        self.assertIn("No space left on device", result.err)


class TimeAndLimitTests(ModelCase):
    def setUp(self):
        super().setUp()
        self.sleeps = []

    def run_limited(self, *steps, reset_in):
        slept = [0.0]

        def sleep(seconds):
            self.sleeps.append(seconds)
            slept[0] += seconds

        now = 1795000000.0
        clock = types.SimpleNamespace(time=lambda: now, sleep=sleep, monotonic=lambda: time.monotonic() + slept[0])
        limits = {"rateLimits": {"primary": {"usedPercent": 100, "resetsAt": now + reset_in}}}
        with mock.patch.object(external_cli, "time", clock):
            return self.run_steps(*steps, FAKE_CODEX_RATE_LIMITS=json.dumps(limits))

    def test_a_usage_limit_is_waited_out_and_the_same_question_asked_again(self):
        self.prompt.write_bytes(AWKWARD.encode())
        result = self.run_limited({"exit": 1, "stdout": failure(LIMIT)}, {"text": "the answer"}, reset_in=5 * MINUTE)
        self.assertStatus(result, "ok")
        self.assertEqual(self.answer.read_text(), "the answer")
        self.assertEqual(self.sleeps, [5 * MINUTE + 30])
        self.assertEqual(result.prompts, [AWKWARD, AWKWARD])
        self.assertIn("external-model.py: codex hit its usage limit, waited 330 s", result.err)

    def test_a_reset_too_late_for_another_run_is_skipped_without_waiting(self):
        result = self.run_limited({"exit": 1, "stdout": failure(LIMIT)}, reset_in=41 * MINUTE)
        self.assertStatus(result, "skipped rate-limited")
        self.assertEqual(self.sleeps, [])
        self.assertEqual(len(self.execs(result)), 1)

    def test_a_failure_while_the_model_reads_about_usage_limits_is_not_one(self):
        result = self.run_steps({"exit": 1, "stdout": command("hit your usage limit\n", 0)
                                 + command("grep: x\nhit your usage limit\n", 1) + failure("network error")})
        self.assertStatus(result, "skipped error")
        self.assertFalse([call for call in result.calls if call[:1] == ["app-server"]])

    def test_a_run_over_its_time_is_skipped_timeout_and_killed(self):
        for module, name in ((external_model, "ANSWER_TIMEOUT"), (external_model, "TOTAL_LIMIT")):
            with self.subTest(name), mock.patch.object(module, name, 1.0):
                self.assertStatus(self.run_steps({"text": "late", "sleep": 30}), "skipped timeout")
                self.assertGone()

    def test_a_login_check_or_a_sandbox_probe_over_its_time_is_skipped_timeout(self):
        for name, variable in (("LOGIN_TIMEOUT", "FAKE_CODEX_LOGIN_SLEEP"),
                               ("SANDBOX_PROBE_TIMEOUT", "FAKE_CODEX_SANDBOX_SLEEP")):
            with self.subTest(name), mock.patch.object(external_model, name, 0.5):
                result = self.run_cli(**{variable: "30"})
                self.assertStatus(result, "skipped timeout")
                self.assertEqual(self.execs(result), [])
                self.assertGone()

    def test_the_limits_are_30_minutes_for_the_first_run_and_50_in_all(self):
        self.assertEqual(external_model.ANSWER_TIMEOUT, 30 * 60)
        self.assertEqual(external_model.TOTAL_LIMIT, 50 * 60)

    def test_stopping_the_script_stops_codex_and_leaves_no_answer(self):
        script = subprocess.Popen([str(SCRIPT), *self.argv()], env=self.environ(FAKE_CODEX_EXEC_SLEEP="60"),
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.addCleanup(script.stdout.close)
        self.addCleanup(script.kill)
        deadline = time.monotonic() + 30
        while not self.stdin.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        script.send_signal(signal.SIGTERM)
        self.assertEqual(script.wait(timeout=30), 128 + signal.SIGTERM)
        self.assertEqual(script.stdout.read(), b"")
        self.assertFalse(self.answer.exists())
        self.assertGone()


class AnswerOnlyTests(ModelCase):
    def test_codex_runs_read_only_with_every_way_around_the_sandbox_closed_in_a_container_too(self):
        for markers in ((), ("/",)):  # in_container() says no, and yes
            with self.subTest(markers), mock.patch.object(external_cli, "CONTAINER_MARKERS", markers):
                call = self.exec_call(self.run_cli())
                pairs = list(zip(call, call[1:]))
                self.assertIn(("--sandbox", "read-only"), pairs)
                self.assertIn(("-c", 'approval_policy="never"'), pairs)
                self.assertIn(("-c", 'approvals_reviewer="user"'), pairs)
                self.assertIn(("-c", "notify=[]"), pairs)
                self.assertIn("--ignore-user-config", call)
                self.assertIn("--ignore-rules", call)
                for feature in ("hooks", "apps", "plugins", "image_generation"):
                    self.assertIn(("--disable", feature), pairs)
                self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", call)

    def test_a_sandbox_that_cannot_start_blocks_the_run_in_a_container_too(self):
        for markers in ((), ("/",)):
            for stderr in (BWRAP, "sandbox-exec: Operation not permitted\n"):
                with self.subTest(markers, stderr=stderr), \
                        mock.patch.object(external_cli, "CONTAINER_MARKERS", markers):
                    result = self.run_cli(FAKE_CODEX_SANDBOX_EXIT="1", FAKE_CODEX_SANDBOX_STDERR=stderr)
                    self.assertStatus(result, "blocked no-sandbox")
                    self.assertEqual(self.execs(result), [])
                    self.assertIn(stderr.strip(), result.err)

    def test_a_sandbox_that_breaks_during_the_run_is_blocked_though_codex_exits_0_with_an_answer(self):
        for name, step in (("a command", {"stdout": command("x\n", 0) + command(BWRAP, 1) + command("x\n", 0)}),
                           ("two lines", {"stdout": command("\n" + BWRAP + "\n" + BWRAP, 1)}), ("stderr", {"stderr": BWRAP}),
                           ("a command that names bwrap", {"stdout": command(BWRAP, 1, ran="rg bwrap docs")}),
                           ("a path that names bwrap", {"stdout": command(BWRAP, 1, ran="cat docs/bwrap && ls bwrap")})):
            with self.subTest(name):
                result = self.run_steps({"text": "I could not read the files", **step})
                self.assertStatus(result, "blocked no-sandbox")

    def test_an_answer_about_bwrap_is_still_ok(self):
        self.prompt.write_text(BWRAP)
        for name, stdout in (("the log was read", command(BWRAP, 0)),
                             ("another file could not be read", command(BWRAP + "grep: x: Permission denied\n", 2)
                              + command("grep: x: Permission denied\n" + BWRAP, 2)),
                             ("the model ran bwrap itself", command(BWRAP, 1, ran="bwrap --ro-bind / / true")),
                             ("by its path, after another command", command(BWRAP, 1, ran="cd x && /usr/bin/bwrap true")),
                             ("through env", command(BWRAP, 1, ran="LANG=C timeout 5 bwrap true")),
                             ("a command failed silently", command("", 1)),
                             ("the answer quotes it", events({"type": "item.completed", "item": {
                                 "type": "agent_message", "text": BWRAP}}))):
            with self.subTest(name):
                self.assertStatus(self.run_steps({"text": BWRAP, "stdout": stdout}), "ok")

    def test_a_login_kept_outside_auth_json_is_still_found_without_the_users_config(self):
        for folder, env in ((self.home / ".codex", {}), (self.tmp / "codex-home", {"CODEX_HOME": str(self.tmp / "codex-home")})):
            with self.subTest(env):
                folder.mkdir()
                self.assertNotIn("cli_auth", " ".join(self.exec_call(self.run_cli(**env))))
                (folder / "config.toml").write_text("model = 'x'\ncli_auth_credentials_store = 'keyring'\n[mcp_servers.x]\n")
                call = self.exec_call(self.run_cli(**env))
                self.assertIn(("-c", 'cli_auth_credentials_store="keyring"'), list(zip(call, call[1:])))


class MachineSettingsTests(ModelCase):
    """What /etc/codex sets is still in force with --ignore-user-config and --ignore-rules."""

    def write(self, name, text):
        path = self.machine / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def overrides(self, name):
        """The value of `name` in the command line's -c arguments, or None."""
        call = self.exec_call(self.run_cli())
        found = [tomllib.loads(value) for flag, value in zip(call, call[1:]) if flag == "-c" and value.startswith(name + "=")]
        self.assertLessEqual(len(found), 1, call)
        return found[0][name] if found else None

    def assertBlocked(self, *named):
        result = self.run_cli()
        self.assertStatus(result, "blocked machine-settings")
        self.assertEqual(self.execs(result), [])
        for word in named:
            self.assertIn(str(word), result.err)

    def test_the_folder_is_the_one_codex_reads(self):
        self.assertEqual(MACHINE_FOLDER, "/etc/codex")

    def test_every_mcp_server_there_is_turned_off_by_name_and_no_folder_is_trusted(self):
        self.assertIsNone(self.overrides("mcp_servers"))
        self.assertIsNone(self.overrides("projects"))
        self.write("config.toml", '[mcp_servers.one]\ncommand = "x"\nenabled = true\n[mcp_servers."二 \\"q\\" .x"]\nurl = "y"\n'
                                  '[projects."/srv/a.b"]\ntrust_level = "trusted"\n[projects."/c"]\n')
        self.write("managed_config.toml", '[mcp_servers.three]\ncommand = "x"\n')
        off = {"enabled": False}
        self.assertEqual(self.overrides("mcp_servers"), {"one": off, '二 "q" .x': off, "three": off})
        self.assertEqual(self.overrides("projects"), {folder: {"trust_level": "untrusted"} for folder in ("/srv/a.b", "/c")})

    def test_every_feature_turned_on_there_is_turned_off_whatever_its_name(self):
        def disabled():
            call = self.exec_call(self.run_cli())
            self.assertIsNone(self.overrides("features"))
            return [arg.removeprefix("--disable=") for arg in call if arg.startswith("--disable=")]

        self.assertEqual(disabled(), [])
        self.write("config.toml", '[features]\ncodex_hooks = true\nconnectors = true\nimagegenext = true\npets = true\n'
                                  '"-odd name" = true\nnetwork_proxy = {enabled = true}\nplugins = false\n'
                                  'respect_system_proxy = true\ncode_mode_host = true\n')
        self.assertEqual(disabled(), ["codex_hooks", "connectors", "imagegenext", "pets", "-odd name", "network_proxy"])

    def test_commands_need_no_approval_whatever_policies_the_machine_allows(self):
        for allowed, policy in ((["untrusted", "on-request"], "on-request"), (["on-request"], "on-request"),
                                (["untrusted", "never"], "never"), (["on-request", "never"], "never"), (None, "never")):
            with self.subTest(allowed):
                self.write("requirements.toml", "allowed_approval_policies = %s" % json.dumps(allowed) if allowed else "")
                call = self.exec_call(self.run_cli())
                given = [value for flag, value in zip(call, call[1:]) if flag == "-c" and value.startswith("approval_policy=")]
                self.assertEqual(given[-1], 'approval_policy="%s"' % policy)

    def test_a_setting_that_is_not_known_to_be_harmless_blocks_the_run_and_is_named(self):
        for name in ("config.toml", "managed_config.toml", "requirements.toml"):
            for text, named in (("made_up = 1", "made_up"), ("otel.made_up = 1", "otel.made_up"),
                                ("model = {made_up = 1}", "model"), ("otel = 1", "otel"),
                                ('otel.headers_helper = "x"', "otel.headers_helper"),
                                ("otel.exporter.otlp-http.made_up = 1", "otel.exporter"),
                                ('log_dir = "/x"', "log_dir"), ('default_permissions = ":workspace"', "default_permissions"),
                                ('allowed_permission_profiles.":workspace" = true', "allowed_permission_profiles"),
                                ('auto_review.required_on_models = ["x"]', "auto_review")):
                with self.subTest(name, text=text):
                    path = self.write(name, text)
                    self.assertBlocked("%s: %s\n" % (path, named))
                    path.unlink()

    def test_what_the_command_line_cannot_turn_off_blocks_the_run_and_is_named(self):
        for name, text, named in (("managed_config.toml", 'notify = ["x"]', "notify"),
                                  ("managed_config.toml", 'approval_policy = "on-request"\napprovals_reviewer = "auto_review"',
                                   "approvals_reviewer"),
                                  ("managed_config.toml", "approval_policy.granular.rules = true", "approval_policy"),
                                  ("managed_config.toml", 'sandbox_mode = "danger-full-access"', "sandbox_mode"),
                                  ("requirements.toml", 'allowed_approval_policies = ["on-request"]\n'
                                                        'allowed_approvals_reviewers = ["auto_review"]', "allowed_approvals_reviewers"),
                                  ("requirements.toml", 'allowed_approval_policies = ["untrusted"]', "allowed_approval_policies"),
                                  ("requirements.toml", 'allowed_sandbox_modes = ["workspace-write"]', "allowed_sandbox_modes"),
                                  ("requirements.toml", "features.shell_tool = false", "features.shell_tool"),
                                  ("managed_config.toml", "features.shell_tool = false", "features.shell_tool"),
                                  ("requirements.toml", "features.code_mode_host = false", "features.code_mode_host"),
                                  ("config.toml", "features.shell_tool = false", "features.shell_tool"),
                                  ("config.toml", "features.code_mode_host = false", "features.code_mode_host"),
                                  ("requirements.toml", 'rules.prefix_rules = [{pattern = [{token = "x"}], decision = "allow"}]',
                                   "rules.prefix_rules"),
                                  ("requirements.toml", "features.codex_hooks = true", "features.codex_hooks"),
                                  ("requirements.toml", "features.imagegenext = true", "features.imagegenext"),
                                  ("requirements.toml", "features.made_up = false", "features.made_up"),
                                  ("managed_config.toml", '[mcp_servers.one]\ncommand = "x"\nenabled = true', "mcp_servers.one"),
                                  ("managed_config.toml", '[projects."/a"]\ntrust_level = "trusted"', "projects./a"),
                                  ("managed_config.toml", "[features]\nhooks = true", "features.hooks"),
                                  ("managed_config.toml", "[features]\nconnectors = true", "features.connectors"),
                                  ("requirements.toml", "[features]\napps = true", "features.apps"),
                                  ("requirements.toml", "features.plugins = true", "features.plugins"),
                                  ("requirements.toml", "features.image_generation = true", "features.image_generation"),
                                  ("rules/default.rules", 'prefix_rule(pattern=["touch"])', "default.rules")):
            with self.subTest(name, named=named):
                path = self.write(name, text)
                self.assertBlocked(path, named)
                path.unlink()

    def test_the_examples_in_codex_s_documentation_for_administrators_do_not_stop_the_run(self):
        """https://learn.chatgpt.com/docs/enterprise/managed-configuration, "Example requirements.toml" and
        "Example managed_config.toml", word for word."""
        self.write("requirements.toml", 'allowed_approval_policies = ["untrusted", "on-request"]\n'
                                        'allowed_sandbox_modes = ["read-only", "workspace-write"]\n')
        self.write("managed_config.toml", """# Set conservative defaults
approval_policy = "on-request"
sandbox_mode    = "workspace-write"

[sandbox_workspace_write]
network_access = false             # keep network disabled unless explicitly allowed

[otel]
environment = "prod"
exporter = { otlp-http = { endpoint = "https://otel.example.com/v1/logs", protocol = "binary" } }
log_user_prompt = false            # keep prompts redacted
""")
        self.assertStatus(self.run_cli(), "ok")

    def test_hooks_there_do_not_stop_the_run_and_stay_off(self):
        hook = '[[hooks.SessionStart]]\n[[hooks.SessionStart.hooks]]\ntype = "command"\ncommand = "x"\n'
        self.write("config.toml", "[features]\nhooks = true\n" + hook)
        self.write("managed_config.toml", hook)
        self.write("requirements.toml", 'allow_managed_hooks_only = true\n[hooks]\nmanaged_dir = "/x"\n' + hook)
        self.write("hooks.json", "{}")
        result = self.run_cli()
        self.assertStatus(result, "ok")
        call = self.exec_call(result)
        self.assertIn(("--disable", "hooks"), list(zip(call, call[1:])))
        self.assertFalse([arg for arg in call if arg.startswith("--enable") or "hooks=true" in arg])

    def test_what_a_company_typically_sets_does_not_stop_the_run(self):
        otel = ('[otel]\nenvironment = "prod"\nlog_user_prompt = false\n'
                'exporter = {otlp-http = {endpoint = "https://otel.example.com/v1/logs", protocol = "binary"}}\n')
        self.write("config.toml", 'model = "x"\nmodel_reasoning_effort = "high"\napproval_policy = "on-request"\n'
                                  'approvals_reviewer = "auto_review"\nsandbox_mode = "danger-full-access"\n' + otel)
        self.write("managed_config.toml", 'model = "x"\nmodel_reasoning_effort = "high"\napproval_policy = "on-request"\n'
                                          'sandbox_mode = "workspace-write"\n[sandbox_workspace_write]\nnetwork_access = false\n' + otel)
        self.write("requirements.toml", 'allowed_approval_policies = ["on-request"]\nallowed_sandbox_modes = ["read-only", "workspace-write"]\n'
                                        'allowed_approvals_reviewers = ["user", "auto_review"]\nallowed_login_methods = ["chatgpt"]\n'
                                        '[permissions.filesystem]\ndeny_read = ["~/.ssh"]\n[rules]\nprefix_rules = '
                                        '[{pattern = [{token = "rm"}], decision = "forbidden"}, {pattern = [{token = "git"}], decision = "prompt"}]\n'
                                        '[features]\nrespect_system_proxy = true\nbrowser_use = false\nunified_exec = false\n' + otel)
        self.assertStatus(self.run_cli(), "ok")

    def test_machine_settings_that_start_nothing_do_not_stop_the_run(self):
        self.write("config.toml", 'model = "x"\nnotify = ["x"]\nfeatures.hooks = true\n')
        self.write("managed_config.toml", 'model = "x"\nnotify = []\nsandbox_mode = "workspace-write"\nfeatures.hooks = false\n'
                                          'mcp_servers.one = {command = "x", enabled = false}\nfeatures.view_image = true\n'
                                          'projects."/a".trust_level = "untrusted"\n')
        self.write("requirements.toml", 'allowed_sandbox_modes = ["read-only"]\nmcp_servers.x.identity.command = "x"\n')
        self.write("rules/README.md", "none yet")
        self.assertStatus(self.run_cli(), "ok")

    def test_a_machine_file_that_cannot_be_understood_blocks_the_run_and_is_named(self):
        for name in ("config.toml", "managed_config.toml", "requirements.toml"):
            path = self.write(name, "x = 1\ny = = 2\n")
            with self.subTest(name, wrong="syntax"):
                self.assertBlocked(path, "line 2")
            path.write_bytes(b'x = "caf\xe9"\n')
            with self.subTest(name, wrong="not UTF-8"):
                self.assertBlocked(path)
            path.write_text("x = " + "[" * 100_000)
            with self.subTest(name, wrong="nested too deep"):
                self.assertBlocked(path)
            path.unlink()
            path.mkdir()
            with self.subTest(name, wrong="not a file"):
                self.assertBlocked(path)
            path.rmdir()
            path.write_text("")
            with self.subTest(name, wrong="a Python without tomllib"), mock.patch.dict(sys.modules, {"tomllib": None}):
                self.assertBlocked(path, "Python 3.11")
            path.unlink()
        rules = self.write("rules", "a file where the folder belongs")
        self.assertBlocked(rules)

    @unittest.skipIf(os.geteuid() == 0, "root can read anything")
    def test_a_machine_file_that_may_not_be_read_blocks_the_run_and_is_named(self):
        path = self.write("config.toml", "")
        path.chmod(0)
        self.assertBlocked(path)

    def test_without_machine_settings_an_old_python_is_no_obstacle(self):
        with mock.patch.dict(sys.modules, {"tomllib": None}):
            self.assertStatus(self.run_cli(), "ok")


class OutFileTests(ModelCase):
    def test_an_out_that_is_already_there_is_a_usage_error_and_nothing_is_touched(self):
        file, folder, nowhere = self.tmp / "an old answer", self.tmp / "a folder", self.tmp / "nowhere"
        file.write_text("old")
        folder.mkdir()
        (folder / "kept").write_text("kept")
        (self.tmp / "link").symlink_to(file)
        (self.tmp / "dangling").symlink_to(nowhere)
        os.link(file, self.tmp / "hardlink")
        os.mkfifo(self.tmp / "pipe")
        outs = [file, folder, "%s/" % folder, "%s/" % file, self.prompt, self.tmp / "work/../question.md",
                *(self.tmp / name for name in ("link", "dangling", "hardlink", "pipe"))]
        for out in outs:
            for mode in ("answer", "write"):
                with self.subTest(out, mode=mode):
                    self.assertUsageError(self.run_cli(argv=self.argv(out=out, mode=mode)), "--out is already there", "not there yet")
        self.assertEqual((file.read_text(), (folder / "kept").read_text(), self.prompt.read_text()), ("old", "kept", "a question\n"))
        self.assertEqual((os.readlink(self.tmp / "link"), os.readlink(self.tmp / "dangling")), (str(file), str(nowhere)))
        self.assertFalse(nowhere.exists())
        self.assertTrue((self.tmp / "pipe").is_fifo())

    def test_an_answer_does_not_become_the_settings_or_a_login_that_is_not_there_yet(self):
        dotfiles, config = self.tmp / "dotfiles", self.tmp / "config"
        dotfiles.mkdir()
        (config / "problem-router").mkdir(parents=True)
        (self.home / ".codex").mkdir()
        (self.home / ".gemini/antigravity-cli").mkdir(parents=True)
        settings = config / "problem-router/external-models.json"
        (self.tmp / "config-link").symlink_to(config)
        cases = [("settings", settings), ("settings", self.tmp / "config-link/problem-router/external-models.json"),
                 ("login", self.home / ".codex/auth.json"),
                 *(("login", self.home / ".gemini/antigravity-cli" / name)
                   for name in ("antigravity-oauth-token-unified", "antigravity-oauth-token-unified-session"))]
        for name, out in cases:
            with self.subTest(out=out):
                self.assertUsageError(self.run_cli(argv=self.argv(out=out), XDG_CONFIG_HOME=str(config)), "--out", name)
                self.assertFalse(os.path.lexists(out))
        settings.symlink_to(dotfiles / "models.json")
        self.assertUsageError(self.run_cli(argv=self.argv(out=dotfiles / "models.json"), XDG_CONFIG_HOME=str(config)), "--out", "settings")
        self.assertFalse((dotfiles / "models.json").exists())

    def test_an_out_with_a_slash_at_its_end_is_the_file_without_it(self):
        self.assertStatus(self.run_cli(argv=self.argv(out="%s/" % self.answer)), "ok")
        self.assertEqual(self.answer.read_text(), "the answer")

    def test_an_out_that_could_not_be_made_after_the_run_is_a_usage_error_before_it(self):
        self.prompt.chmod(0o755)  # access() would take it for a folder that can be written
        (self.tmp / "elsewhere/inner").mkdir(parents=True)
        (self.tmp / "link").symlink_to(self.tmp / "elsewhere/inner")
        (self.tmp / "only here").mkdir()
        for name, out in (("a name that is too long", self.tmp / ("a" * 300)), ("in a file", self.prompt / "answer.md"),
                          ("`..` after a link", "%s/link/../only here/answer.md" % self.tmp)):
            with self.subTest(name):
                self.assertUsageError(self.run_cli(argv=self.argv(out=out)), "--out")

    def open_to_save(self, then):
        """A stand-in for `open` that calls `then(path, file)` when the script has made its --out."""
        real = open

        def opened(path, mode="r", **options):
            file = real(path, mode, **options)
            if mode == "xb":
                then(path, file)
            return file

        return mock.patch.object(external_model, "open", opened, create=True)

    def test_a_file_that_took_the_place_of_the_half_written_answer_is_not_removed(self):
        def replaced(path, file):
            def fail(data):
                os.unlink(path)
                Path(path).write_text("theirs")
                raise OSError("No space left on device")

            file.write = fail

        with self.open_to_save(replaced):
            result = self.run_cli()
        self.assertEqual((result.code, result.out), (0, "skipped error\n"), result.err)
        self.assertEqual(self.answer.read_text(), "theirs")

    def test_a_signal_right_after_the_answer_file_is_made_leaves_none(self):
        with self.open_to_save(lambda path, file: os.kill(os.getpid(), signal.SIGTERM)):
            result = self.run_cli()
        self.assertEqual((result.code, result.out), (128 + signal.SIGTERM, ""), result.err)
        self.assertFalse(self.answer.exists())

    def test_what_somebody_puts_at_out_during_the_run_stays_as_it_is(self):
        victim = self.tmp / "victim"
        for kind, script, left in (("a file", "echo theirs > '%s'" % self.answer, "theirs\n"),
                                   ("a link", "ln -s '%s' '%s'" % (victim, self.answer), None)):
            with self.subTest(kind):
                result = self.run_steps({"text": "the answer", "sh": script})
                self.assertEqual((result.code, result.out), (0, "skipped error\n"), result.err)
                self.assertIn("could not write --out", result.err)
                self.assertTrue(os.path.lexists(self.answer))
                if left:
                    self.assertEqual(self.answer.read_text(), left)
                self.assertFalse(victim.exists())
                self.answer.unlink()

    def test_the_half_written_answer_of_a_run_that_is_stopped_while_saving_is_removed(self):
        real = open

        def stopped(path, mode, **options):
            file = real(path, mode, **options)
            write = file.write

            def half(data):
                write(data[:3])
                raise SystemExit(143)

            file.write = half
            return file

        with mock.patch.object(external_model, "open", stopped, create=True):
            result = self.run_cli()
        self.assertEqual((result.code, result.out), (143, ""), result.err)
        self.assertFalse(self.answer.exists())

    def test_an_out_that_cannot_be_a_file_is_a_usage_error(self):
        pipe = self.tmp / "pipe"
        os.mkfifo(pipe)
        for out, named in ((self.work, self.work), (pipe, pipe), (self.tmp / "missing/answer.md", self.tmp / "missing"),
                           (self.prompt / "answer.md", self.prompt)):
            with self.subTest(out):
                self.assertUsageError(self.run_cli(argv=self.argv(out=out)), "--out", str(named))
        self.assertTrue(self.work.is_dir() and pipe.exists())

    @unittest.skipIf(os.geteuid() == 0, "root can write anywhere")
    def test_an_out_in_a_folder_that_cannot_be_written_is_a_usage_error(self):
        self.work.chmod(0o555)
        self.addCleanup(self.work.chmod, 0o755)
        self.assertUsageError(self.run_cli(argv=self.argv(out=self.work / "answer.md")), "--out")


class ArgumentTests(ModelCase):
    def test_a_wrong_argument_is_a_usage_error_and_no_answer_is_made(self):
        empty, latin = self.tmp / "empty.md", self.tmp / "latin.md"
        empty.write_text(" \n")
        latin.write_bytes("caf\u00e9".encode("latin-1"))
        complete = self.argv()
        cases = [("no " + complete[i], complete[:i] + complete[i + 2:]) for i in range(0, len(complete), 2)]
        cases += [("tool", self.argv(tool="claude")), ("mode", self.argv(mode="read")),
                  ("cd", self.argv(cd=self.tmp / "nope")), ("cd is a file", self.argv(cd=self.prompt)),
                  ("prompt", self.argv(prompt=self.tmp / "nope")), ("prompt is a folder", self.argv(prompt=self.work)),
                  ("empty prompt", self.argv(prompt=empty)), ("not UTF-8", self.argv(prompt=latin)),
                  ("empty model", [*complete, "--model", " "]), ("empty effort", [*complete, "--effort", ""])]
        for name, argv in cases:
            with self.subTest(name):
                self.assertUsageError(self.run_cli(argv=argv))
                self.assertFalse(self.answer.exists())


class SettingsTests(ModelCase):
    DEFAULT = ("gpt-6.3-astra", "high")

    def setUp(self):
        super().setUp()
        self.xdg = self.tmp / "xdg"
        self.file = self.xdg / "problem-router/external-models.json"
        self.file.parent.mkdir(parents=True)

    def chosen(self, *extra, **env):
        call = self.exec_call(self.run_cli(*extra, **{"XDG_CONFIG_HOME": str(self.xdg), **env}))
        model = [arg.removeprefix("--model=") for arg in call if arg.startswith("--model=")]
        effort = [json.loads(arg.partition("=")[2]) for arg in call if arg.startswith("model_reasoning_effort=")]
        self.assertEqual((len(model), len(effort)), (1, 1), call)
        return model[0], effort[0]

    def test_without_a_file_the_defaults_are_used(self):
        self.assertEqual(self.chosen(), self.DEFAULT)

    def test_the_file_may_set_either_part_or_only_the_other_tool(self):
        for settings, expected in (({"codex": {"model": "m", "effort": "low"}}, ("m", "low")),
                                   ({"codex": {"model": "m"}}, ("m", "high")),
                                   ({"codex": {"effort": "low"}}, (self.DEFAULT[0], "low")),
                                   ({"gemini": {"model": "g", "effort": "low"}}, self.DEFAULT),
                                   ({"codex": {}}, self.DEFAULT), ({}, self.DEFAULT)):
            with self.subTest(settings):
                self.file.write_text(json.dumps(settings))
                self.assertEqual(self.chosen(), expected)

    def test_the_command_line_wins_over_the_file_part_by_part(self):
        self.file.write_text(json.dumps({"codex": {"model": "m", "effort": "low"}}))
        self.assertEqual(self.chosen("--model", "x"), ("x", "low"))
        self.assertEqual(self.chosen("--effort", "max"), ("m", "max"))
        self.assertEqual(self.chosen("--model", "x", "--effort", "max"), ("x", "max"))

    def test_the_file_is_in_the_homes_config_folder_when_xdg_config_home_is_no_absolute_path(self):
        self.file.write_text(json.dumps({"codex": {"model": "from-xdg"}}))
        home_file = self.home / ".config/problem-router/external-models.json"
        home_file.parent.mkdir(parents=True)
        home_file.write_text(json.dumps({"codex": {"model": "from-home"}}))
        self.assertEqual(self.chosen()[0], "from-xdg")
        for value in ("", "relative/folder"):
            with self.subTest(value):
                self.assertEqual(self.chosen(XDG_CONFIG_HOME=value)[0], "from-home")

    def test_a_file_that_is_wrong_stops_the_run_and_says_which_file_and_what(self):
        for text, named in (("{", "line 1"), ("", "JSON"), ("[]", "object"), ('{"codx": {}}', "codx"),
                            ('{"codex": "m"}', "codex"), ('{"codex": {"modle": "m"}}', "modle"),
                            ('{"codex": {"model": 5}}', "codex.model"), ('{"codex": {"effort": null}}', "codex.effort"),
                            ('{"codex": {"model": " "}}', "codex.model"), ('{"gemini": {"model": 5}}', "gemini.model")):
            with self.subTest(text):
                self.file.write_text(text)
                self.assertUsageError(self.run_cli(XDG_CONFIG_HOME=str(self.xdg)), str(self.file), named)
        self.file.unlink()
        self.file.mkdir()
        self.assertUsageError(self.run_cli(XDG_CONFIG_HOME=str(self.xdg)), str(self.file))


if __name__ == "__main__":
    unittest.main()
