import contextlib
import dataclasses
import importlib.util
import io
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

HERE = Path(__file__).resolve().parent
FAKES = HERE / "fakes"
SCRIPT = (Path(__file__).resolve().parents[3]
          / "plugins/problem-router/skills/problem-router/codex-review.py")
spec = importlib.util.spec_from_file_location("codex_review", SCRIPT)
assert spec and spec.loader
codex_review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(codex_review)

FALLBACK = 'project_doc_fallback_filenames=["CLAUDE.md"]'
BYPASS = "--dangerously-bypass-approvals-and-sandbox"


@dataclasses.dataclass
class Result:
    code: object  # main()'s return value, or the SystemExit code
    out: str
    err: str
    calls: list  # argv of each fake `codex` call, program name left out


class CliCase(unittest.TestCase):
    """Runs main() with the fake `codex` first on PATH and a clean environment."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.log = Path(self.tmp.name) / "calls.jsonl"
        self.empty_dir = Path(self.tmp.name) / "empty"
        self.empty_dir.mkdir()
        python_dir = os.path.dirname(shutil.which("python3") or sys.executable)
        self.path_with_fake = os.pathsep.join([str(FAKES), python_dir])
        # The fake must be what PATH finds, never a real codex.
        self.assertEqual(shutil.which("codex", path=self.path_with_fake), str(FAKES / "codex"))

    def run_cli(self, *argv, installed=True, container=False, env=None):
        """Run main(argv). `installed` False leaves no codex on PATH; `container` is
        what in_container() answers; `env` adds variables (the fake's knobs, CODEX_*)."""
        environ = {
            "PATH": str(self.path_with_fake if installed else self.empty_dir),
            "FAKE_CODEX_LOG": str(self.log),
        }
        environ.update(env or {})
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, environ, clear=True), \
                mock.patch.object(codex_review, "in_container", return_value=container), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = codex_review.main(list(argv))
            except SystemExit as exit_:
                code = exit_.code
        calls = []
        if self.log.exists():
            calls = [json.loads(line) for line in self.log.read_text().splitlines()]
        return Result(code, out.getvalue(), err.getvalue(), calls)

    def assertStatus(self, result, status):
        """The first line is `status` and the exit code is 0, as for every status."""
        self.assertEqual(result.code, 0)
        self.assertEqual(result.out.splitlines()[:1], [status])


class CheckTests(CliCase):
    def test_codex_missing_from_path_is_unavailable_not_installed(self):
        result = self.run_cli("check", installed=False)
        self.assertEqual(result.out, "unavailable not-installed\n")
        self.assertStatus(result, "unavailable not-installed")

    def test_login_status_exit_1_is_unavailable_not_logged_in(self):
        result = self.run_cli("check", env={"FAKE_CODEX_LOGIN_EXIT": "1"})
        self.assertEqual(result.out, "unavailable not-logged-in\n")
        self.assertStatus(result, "unavailable not-logged-in")
        self.assertEqual(result.calls, [["login", "status"]])

    def test_installed_and_logged_in_is_ok(self):
        result = self.run_cli("check")
        self.assertEqual(result.out, "ok\n")
        self.assertStatus(result, "ok")
        self.assertEqual(result.calls, [["login", "status"]])

    def test_login_status_that_cannot_run_is_not_installed_rather_than_not_logged_in(self):
        for code in ("126", "127"):  # the shell's "not executable" and "not found", from a broken shim
            with self.subTest(code):
                result = self.run_cli("check", env={"FAKE_CODEX_LOGIN_EXIT": code})
                self.assertEqual(result.out, "unavailable not-installed\n")

    def test_a_codex_the_system_cannot_execute_is_not_installed(self):
        broken = Path(self.tmp.name) / "broken"
        broken.mkdir()
        (broken / "codex").write_text("#!/nonexistent/interpreter\n")
        (broken / "codex").chmod(0o755)
        result = self.run_cli("check", env={"PATH": str(broken)})
        self.assertEqual(result.out, "unavailable not-installed\n")
        self.assertStatus(result, "unavailable not-installed")

    def test_inside_codex_is_skipped_and_never_calls_codex(self):
        for variable in ("CODEX_THREAD_ID", "CODEX_SESSION_ID"):
            with self.subTest(variable):
                self.log.unlink(missing_ok=True)
                result = self.run_cli("check", env={variable: "019e-abc"})
                self.assertEqual(result.out, "skipped inside-codex\n")
                self.assertStatus(result, "skipped inside-codex")
                self.assertEqual(result.calls, [])

    def test_inside_codex_wins_over_a_missing_codex(self):
        result = self.run_cli("check", installed=False, env={"CODEX_THREAD_ID": "019e-abc"})
        self.assertStatus(result, "skipped inside-codex")

    def test_empty_codex_variables_do_not_count_as_inside_codex(self):
        result = self.run_cli("check", env={"CODEX_THREAD_ID": "", "CODEX_SESSION_ID": ""})
        self.assertStatus(result, "ok")


SPEC = "docs/specs/23-codex-review.md#codex-wrapper"
PLANS = ["docs/superpowers/plans/2026-11-18-first.md", "docs/superpowers/plans/2026-11-18-second.md"]
BASE_REVIEW = ["review", "--base", "main", "--spec", SPEC]


class ReviewCase(CliCase):
    def review_call(self, result):
        """argv of the one `codex exec review` call."""
        calls = [call for call in result.calls if call[:2] == ["exec", "review"]]
        self.assertEqual(len(calls), 1, result.calls)
        return calls[0]

    def config(self, call, key):
        """The value of `-c key=...` in `call`, parsed as Codex parses it (TOML)."""
        values = [call[i + 1] for i, arg in enumerate(call) if arg == "-c" and call[i + 1].startswith(key + "=")]
        self.assertEqual(len(values), 1, "%s in %s" % (key, call))
        return tomllib.loads(values[0])[key]

    def instructions(self, result):
        return self.config(self.review_call(result), "developer_instructions")


class ReviewStatusTests(ReviewCase):
    def test_codex_text_follows_the_status_line_unchanged(self):
        text = "\n  The new denominator breaks the mean.\n\n- [P1] ok\n  不要改我\n\n"
        result = self.run_cli(*BASE_REVIEW, env={"FAKE_CODEX_REVIEW_TEXT": text})
        self.assertStatus(result, "ok")
        self.assertEqual(result.out, "ok\n" + text)

    def test_codex_own_stdout_and_stderr_never_reach_the_output(self):
        result = self.run_cli(*BASE_REVIEW, env={
            "FAKE_CODEX_REVIEW_TEXT": "the review", "FAKE_CODEX_STDOUT": "progress: thinking\n",
            "FAKE_CODEX_STDERR": "progress: reading\n"})
        self.assertEqual(result.out, "ok\nthe review")
        self.assertNotIn("progress", result.err)

    def test_failed_codex_is_skipped_error_not_unavailable_or_ok(self):
        result = self.run_cli(*BASE_REVIEW, env={
            "FAKE_CODEX_REVIEW_EXIT": "1", "FAKE_CODEX_REVIEW_TEXT": "half a review",
            "FAKE_CODEX_STDERR": "workspace routing discovery failed\n"})
        self.assertEqual(result.out, "skipped error\n")
        self.assertStatus(result, "skipped error")

    def test_empty_output_is_skipped_error(self):
        for name, env in (("empty file", {"FAKE_CODEX_REVIEW_TEXT": ""}),
                          ("blank file", {"FAKE_CODEX_REVIEW_TEXT": " \n\n"}),
                          ("no file", {"FAKE_CODEX_NO_OUTPUT": "1"})):
            with self.subTest(name):
                result = self.run_cli(*BASE_REVIEW, env=env)
                self.assertEqual(result.out, "skipped error\n")
                self.assertStatus(result, "skipped error")

    def test_review_stops_at_the_same_check_without_running_a_review(self):
        cases = (("not installed", dict(installed=False), "unavailable not-installed"),
                 ("not logged in", dict(env={"FAKE_CODEX_LOGIN_EXIT": "1"}), "unavailable not-logged-in"),
                 ("inside codex", dict(env={"CODEX_THREAD_ID": "019e-abc"}), "skipped inside-codex"))
        for name, kwargs, status in cases:
            with self.subTest(name):
                self.log.unlink(missing_ok=True)
                result = self.run_cli(*BASE_REVIEW, **kwargs)
                self.assertEqual(result.out, status + "\n")
                self.assertStatus(result, status)
                self.assertFalse([call for call in result.calls if call[:1] == ["exec"]])

    def test_a_sandbox_that_could_not_start_is_skipped_error_even_though_codex_exits_0(self):
        # What Codex 0.169.0 wrote to stderr in a container, where bwrap can't make a
        # namespace: it still exits 0 and its text only says the diff was blocked.
        stderr = (" exited 1 in 0ms:\n"
                  "bwrap: No permissions to create a new namespace, likely because the kernel "
                  "does not allow non-privileged user namespaces. On e.g. debian this can be "
                  "enabled with 'sysctl kernel.unprivileged_userns_clone=1'.\n\ncodex\n")
        result = self.run_cli(*BASE_REVIEW, container=False, env={
            "FAKE_CODEX_STDERR": stderr,
            "FAKE_CODEX_REVIEW_TEXT": "the sandbox blocked the requested git diff"})
        self.assertEqual(result.out, "skipped error\n")
        self.assertStatus(result, "skipped error")

    def test_a_review_that_only_mentions_bwrap_is_still_ok(self):
        result = self.run_cli(*BASE_REVIEW, env={
            "FAKE_CODEX_STDERR": "- [P2] the bwrap: wrapper drops flags\n",
            "FAKE_CODEX_REVIEW_TEXT": "the review"})
        self.assertEqual(result.out, "ok\nthe review")

    def test_run_review_returns_its_diagnostic_and_prints_nothing_itself(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            status, text, diagnostic = codex_review.run_review(["/nonexistent/codex", "exec", "review"])
        self.assertEqual((status, text), ("skipped error", ""))
        self.assertIn("/nonexistent/codex", diagnostic)
        self.assertEqual(err.getvalue(), "")

    def test_the_status_is_the_first_line_when_stderr_is_merged_into_stdout(self):
        """As the Bash tool sees it: one stream, stdout to a file is block-buffered."""
        env = {"PATH": self.path_with_fake, "FAKE_CODEX_LOG": str(self.log),
               "FAKE_CODEX_REVIEW_EXIT": "1", "FAKE_CODEX_STDERR": "network error\n"}
        merged = Path(self.tmp.name) / "merged.txt"
        with open(merged, "w") as sink:
            done = subprocess.run([str(SCRIPT), *BASE_REVIEW], env=env, stdout=sink,
                                  stderr=subprocess.STDOUT)
        lines = merged.read_text().splitlines()
        self.assertEqual(done.returncode, 0)
        self.assertEqual(lines[:1], ["skipped error"])
        self.assertIn("network error", "\n".join(lines))

    def test_codex_never_waits_on_stdin_and_its_stdout_is_not_collected(self):
        streams = Path(self.tmp.name) / "streams.txt"
        self.run_cli(*BASE_REVIEW, env={"FAKE_CODEX_STREAMS": str(streams),
                                        "FAKE_CODEX_REVIEW_TEXT": "the review"})
        self.assertEqual(streams.read_text().splitlines(), [
            "login status stdin_null=True stdout_null=False",
            "exec review stdin_null=True stdout_null=True"])

    def test_the_review_leaves_no_output_file_behind(self):
        result = self.run_cli(*BASE_REVIEW, env={"FAKE_CODEX_REVIEW_TEXT": "x"})
        call = self.review_call(result)
        self.assertFalse(os.path.exists(call[call.index("-o") + 1]))

    def test_a_scope_and_a_spec_are_required_and_the_scopes_exclude_each_other(self):
        for argv in (["review", "--spec", SPEC],
                     ["review", "--base", "main"],
                     ["review", "--base", "main", "--commit", "abc123", "--spec", SPEC]):
            with self.subTest(argv):
                result = self.run_cli(*argv)
                self.assertEqual(result.code, 2)
                self.assertEqual(result.calls, [])


    def test_an_empty_argument_is_a_usage_error(self):
        for argv in (["review", "--base", "", "--spec", SPEC],
                     ["review", "--commit", "", "--spec", SPEC],
                     ["review", "--base", "main", "--spec", ""],
                     ["review", "--base", "main", "--spec", SPEC, "--plan", ""]):
            with self.subTest(argv):
                result = self.run_cli(*argv)
                self.assertEqual(result.code, 2)
                self.assertEqual(result.calls, [])


class ReviewArgumentTests(ReviewCase):
    def test_base_and_commit_become_the_codex_scope(self):
        for flag, value in (("--base", "main"), ("--commit", "9fceb02")):
            with self.subTest(flag):
                self.log.unlink(missing_ok=True)
                call = self.review_call(self.run_cli("review", flag, value, "--spec", SPEC))
                self.assertEqual(call[:4], ["exec", "review", flag, value])

    def test_claude_md_is_a_fallback_instruction_file_in_every_container_setting(self):
        for container in (False, True):
            with self.subTest(container=container):
                self.log.unlink(missing_ok=True)
                call = self.review_call(self.run_cli(*BASE_REVIEW, container=container))
                self.assertIn(["-c", FALLBACK], [call[i:i + 2] for i in range(len(call) - 1)])

    def test_host_review_is_read_only_and_never_bypasses_the_sandbox(self):
        call = self.review_call(self.run_cli(*BASE_REVIEW, container=False))
        self.assertNotIn(BYPASS, call)
        self.assertEqual(self.config(call, "sandbox_mode"), "read-only")

    def test_host_never_bypasses_the_sandbox_even_when_codex_fails(self):
        for env in ({"FAKE_CODEX_REVIEW_EXIT": "1"}, {"FAKE_CODEX_NO_OUTPUT": "1"}):
            with self.subTest(env):
                self.log.unlink(missing_ok=True)
                call = self.review_call(self.run_cli(*BASE_REVIEW, container=False, env=env))
                self.assertNotIn(BYPASS, call)

    def test_container_review_bypasses_codex_own_sandbox(self):
        call = self.review_call(self.run_cli(*BASE_REVIEW, container=True))
        self.assertIn(BYPASS, call)

    def test_instructions_name_the_spec_with_its_anchor_and_every_plan(self):
        text = self.instructions(self.run_cli(
            *BASE_REVIEW, "--plan", PLANS[0], "--plan", PLANS[1]))
        for path in [SPEC] + PLANS:
            self.assertIn(path, text)

    def test_every_spec_a_plan_names_reaches_codex(self):
        # A plan's **Spec:** line often has several anchors.
        specs = ["docs/specs/23-x.md#codex-wrapper", "docs/specs/23-x.md#testing-decisions"]
        text = self.instructions(self.run_cli(
            "review", "--base", "main", "--spec", specs[0], "--spec", specs[1]))
        for path in specs:
            self.assertIn(path, text)

    def test_instructions_carry_the_paths_and_not_the_spec_text(self):
        spec_file = Path(self.tmp.name) / "spec.md"
        spec_file.write_text("SPEC-BODY-MARKER: the spec's own words\n")
        plan_file = Path(self.tmp.name) / "plan.md"
        plan_file.write_text("PLAN-BODY-MARKER: the plan's own words\n")
        call = self.review_call(self.run_cli(
            "review", "--base", "main", "--spec", str(spec_file) + "#anchor", "--plan", str(plan_file)))
        self.assertIn(str(spec_file) + "#anchor", self.config(call, "developer_instructions"))
        self.assertFalse(any("BODY-MARKER" in arg for arg in call))

    def test_instructions_ask_for_the_reviewer_fields_and_map_codex_levels(self):
        text = self.instructions(self.run_cli(*BASE_REVIEW))
        for field in ("**觸發條件**", "**可能性**", "**修正成本**"):
            self.assertIn(field, text)
        for level in ("P0", "P1", "P2", "Critical", "Important"):
            self.assertIn(level, text)

    def test_a_findings_file_without_the_fields_block_fails_loudly(self):
        findings = Path(self.tmp.name) / "findings.md"
        findings.write_text("# findings\n\n## 派 reviewer 時附上的回報欄位\n\n(the block was deleted)\n")
        with mock.patch.object(codex_review, "FINDINGS", findings):
            result = self.run_cli(*BASE_REVIEW)
        self.assertNotIn(result.code, (0, 2, None))
        self.assertIn("findings.md", result.err)
        self.assertEqual(result.out, "")
        self.assertFalse([call for call in result.calls if call[:1] == ["exec"]])


class ReReviewTests(ReviewCase):
    LEAD = "這是修正之後的 re-review，"

    def setUp(self):
        super().setUp()
        self.findings = Path(self.tmp.name) / "fix-2-1.md"
        self.findings.write_text("FINDINGS-BODY-MARKER: the list the fixer got\n")
        self.brief = Path(self.tmp.name) / "task-2-brief.md"
        self.brief.write_text("BRIEF-BODY-MARKER: the task's own words\n")

    def test_findings_and_brief_are_listed_by_path_under_the_background_documents(self):
        text = self.instructions(self.run_cli(
            *BASE_REVIEW, "--findings", str(self.findings), "--brief", str(self.brief)))
        lines = text.splitlines()
        self.assertIn("- **findings**：" + str(self.findings), lines)
        self.assertIn("- **brief**：" + str(self.brief), lines)
        # Under the same list as the spec, not after the paragraph or the fields.
        self.assertLess(lines.index("- **spec**：" + SPEC), lines.index("- **findings**：" + str(self.findings)))
        self.assertLess(lines.index("- **brief**：" + str(self.brief)), lines.index(""))

    def test_findings_alone_lists_no_brief(self):
        text = self.instructions(self.run_cli(*BASE_REVIEW, "--findings", str(self.findings)))
        self.assertIn("- **findings**：" + str(self.findings), text.splitlines())
        self.assertNotIn("- **brief**：", text)

    def test_a_re_review_paragraph_asks_for_every_finding_and_then_new_breakage(self):
        text = self.instructions(self.run_cli(*BASE_REVIEW, "--findings", str(self.findings)))
        paragraphs = [p for p in text.split("\n\n") if p.startswith(self.LEAD)]
        self.assertEqual(len(paragraphs), 1, text)
        paragraph = paragraphs[0]
        self.assertIn("findings", paragraph)
        self.assertIn("每一條", paragraph)
        self.assertIn("修正", paragraph)
        self.assertIn("新", paragraph)

    def test_the_paragraph_asks_what_a_not_fixed_item_still_lacks(self):
        text = self.instructions(self.run_cli(*BASE_REVIEW, "--findings", str(self.findings)))
        paragraph = next(p for p in text.split("\n\n") if p.startswith(self.LEAD))
        self.assertIn("沒修好的寫出還差什麼", paragraph)
        self.assertIn("已經分類過", paragraph)

    def test_the_brief_sentence_appears_only_with_a_brief(self):
        sentence = "brief 是這個 task 原本的任務說明，修正之後的程式碼仍要做到它要求的事。"
        with_brief = self.instructions(self.run_cli(
            *BASE_REVIEW, "--findings", str(self.findings), "--brief", str(self.brief)))
        self.log.unlink(missing_ok=True)
        without = self.instructions(self.run_cli(*BASE_REVIEW, "--findings", str(self.findings)))
        paragraph = next(p for p in with_brief.split("\n\n") if p.startswith(self.LEAD))
        self.assertIn(sentence, paragraph)
        self.assertNotIn("brief 是", without)

    def test_without_findings_there_is_no_re_review_paragraph_or_label(self):
        text = self.instructions(self.run_cli(*BASE_REVIEW))
        for absent in ("re-review", "- **findings**：", "- **brief**："):
            self.assertNotIn(absent, text)

    def test_the_paths_are_given_and_never_the_files_contents(self):
        call = self.review_call(self.run_cli(
            *BASE_REVIEW, "--findings", str(self.findings), "--brief", str(self.brief)))
        self.assertFalse(any("BODY-MARKER" in arg for arg in call))

    def test_the_spec_plan_and_reviewer_fields_stay_with_the_new_arguments(self):
        text = self.instructions(self.run_cli(
            *BASE_REVIEW, "--plan", PLANS[0], "--findings", str(self.findings), "--brief", str(self.brief)))
        for kept in (SPEC, PLANS[0], "- **spec**：", "- **plan**：",
                     "**觸發條件**", "**可能性**", "**修正成本**", "P0", "Critical"):
            self.assertIn(kept, text)

    def test_a_brief_without_findings_is_a_usage_error(self):
        result = self.run_cli(*BASE_REVIEW, "--brief", str(self.brief))
        self.assertEqual(result.code, 2)
        self.assertIn("--findings", result.err)
        self.assertEqual(result.calls, [])
        self.assertEqual(result.out, "")

    def test_a_missing_file_or_a_directory_or_an_empty_value_is_a_usage_error(self):
        for flag in ("--findings", "--brief"):
            for value in (str(Path(self.tmp.name) / "nope.md"), self.tmp.name, "", "  "):
                with self.subTest(flag=flag, value=value):
                    self.log.unlink(missing_ok=True)
                    other = ["--brief", str(self.brief)] if flag == "--findings" else ["--findings", str(self.findings)]
                    result = self.run_cli(*BASE_REVIEW, flag, value, *other)
                    self.assertEqual(result.code, 2)
                    self.assertNotEqual(result.err, "")
                    self.assertEqual(result.calls, [])
                    self.assertEqual(result.out, "")

    def test_each_of_the_two_may_be_given_at_most_once(self):
        other = Path(self.tmp.name) / "other.md"
        other.write_text("x\n")
        for argv in (["--findings", str(self.findings), "--findings", str(other)],
                     ["--findings", str(self.findings), "--brief", str(self.brief), "--brief", str(other)]):
            with self.subTest(argv):
                self.log.unlink(missing_ok=True)
                result = self.run_cli(*BASE_REVIEW, *argv)
                self.assertEqual(result.code, 2)
                self.assertEqual(result.calls, [])

    def test_a_usage_error_never_reaches_the_login_check(self):
        result = self.run_cli(*BASE_REVIEW, "--brief", str(self.brief), installed=False)
        self.assertEqual(result.code, 2)
        self.assertEqual(result.out, "")


NOW = 1795000000.0
MINUTE = 60
LIMIT_MESSAGE = "ERROR: You've hit your usage limit. Upgrade to Pro, or try again at 3:14 PM.\n"
ACCOUNT_ID = "acct-FAKE-0000"  # what the real response holds, made up here
CREDIT_ID = "credit-FAKE-0000"
OK_AFTER_LIMIT = [{"exit": 1, "stderr": LIMIT_MESSAGE}, {"exit": 0, "text": "the review"}]


def window(reset_in, used=100):
    """One rate-limit window as `account/rateLimits/read` gives it. `reset_in` is seconds from NOW."""
    return {"usedPercent": used, "windowDurationMins": 300, "resetsAt": NOW + reset_in}


def limits(primary=None, secondary=None):
    """The response's `result`, in the nesting Codex 0.169.0 answered with, ids made up."""
    return json.dumps({
        "ordinaryUsageAllowed": False,
        "rateLimits": {"limitId": "codex", "primary": primary, "secondary": secondary,
                       "rateLimitReachedType": None},
        "rateLimitResetCredits": {"availableCount": 1, "credits": [{"id": CREDIT_ID}]},
        "accountId": ACCOUNT_ID})


class LimitCase(ReviewCase):
    """A review whose first run hits the usage limit. The clock and the sleep are replaced, so
    nothing here ever waits: `sleeps` is what the script asked to sleep."""

    def setUp(self):
        super().setUp()
        self.sleeps = []
        self.server_log = Path(self.tmp.name) / "server.jsonl"
        self.pidfile = Path(self.tmp.name) / "pids"

    def run_limited(self, sequence=OK_AFTER_LIMIT, rate_limits=None, env=None, now=NOW, args=BASE_REVIEW):
        environ = {"FAKE_CODEX_REVIEW_SEQUENCE": json.dumps(sequence),
                   "FAKE_CODEX_RATE_LIMITS": rate_limits or limits(window(10 * MINUTE)),
                   "FAKE_CODEX_APP_SERVER_LOG": str(self.server_log),
                   "FAKE_CODEX_PIDFILE": str(self.pidfile)}
        environ.update(env or {})
        # The fake picks "the Nth review" from the call log, so each run starts from an empty one.
        for leftover in (self.log, self.server_log, self.pidfile):
            leftover.unlink(missing_ok=True)
        # Only the script's own reference to `time` is replaced. Patching the real module would
        # also catch the sleeps subprocess makes while it waits for a child, under CPU load.
        clock = types.SimpleNamespace(time=lambda: now, sleep=self.sleeps.append, monotonic=time.monotonic)
        with mock.patch.object(codex_review, "time", clock):
            return self.run_cli(*args, env=environ)

    def reviews(self, result):
        return [call for call in result.calls if call[:2] == ["exec", "review"]]

    def server_runs(self, result):
        return [call for call in result.calls if call[:1] == ["app-server"]]

    def assertGone(self, pids):
        for pid in pids:
            with self.assertRaises(ProcessLookupError, msg="pid %d is still alive" % pid):
                os.kill(pid, 0)


class UsageLimitTests(LimitCase):
    def test_a_reset_within_50_minutes_is_waited_for_and_the_review_retried(self):
        result = self.run_limited(rate_limits=limits(window(49 * MINUTE)))
        self.assertEqual(result.out, "ok\nthe review")
        self.assertStatus(result, "ok")
        self.assertEqual(self.sleeps, [49 * MINUTE + 30])
        self.assertEqual(len(self.reviews(result)), 2)
        first, second = (call[:call.index("-o")] for call in self.reviews(result))
        self.assertEqual(first, second)

    def test_a_reset_after_50_minutes_is_skipped_without_waiting(self):
        result = self.run_limited(rate_limits=limits(window(51 * MINUTE)))
        self.assertEqual(result.out, "skipped rate-limited\n")
        self.assertStatus(result, "skipped rate-limited")
        self.assertEqual(self.sleeps, [])
        self.assertEqual(len(self.reviews(result)), 1)

    def test_exactly_50_minutes_waits_and_one_second_more_does_not(self):
        for seconds, status, sleeps in ((3000, "ok", [3030]), (3001, "skipped rate-limited", [])):
            with self.subTest(seconds):
                self.log.unlink(missing_ok=True)
                self.sleeps.clear()
                result = self.run_limited(rate_limits=limits(window(seconds)))
                self.assertStatus(result, status)
                self.assertEqual(self.sleeps, sleeps)

    def test_a_retry_that_hits_the_limit_again_is_skipped_after_one_retry_and_one_query(self):
        sequence = [{"exit": 1, "stderr": LIMIT_MESSAGE}, {"exit": 1, "stderr": LIMIT_MESSAGE},
                    {"exit": 0, "text": "never reached"}]
        result = self.run_limited(sequence=sequence)
        self.assertEqual(result.out, "skipped rate-limited\n")
        self.assertStatus(result, "skipped rate-limited")
        self.assertEqual(len(self.reviews(result)), 2)
        self.assertEqual(len(self.server_runs(result)), 1)
        self.assertEqual(len(self.sleeps), 1)

    def test_a_retry_that_fails_another_way_is_skipped_error_not_rate_limited(self):
        result = self.run_limited(sequence=[{"exit": 1, "stderr": LIMIT_MESSAGE},
                                            {"exit": 1, "stderr": "network error\n"}])
        self.assertEqual(result.out, "skipped error\n")

    def test_when_the_reset_time_cannot_be_read_it_is_skipped_without_waiting(self):
        cases = (("app-server exits", {"FAKE_CODEX_APP_SERVER_EXIT": "1"}, None),
                 ("app-server answers with an error", {}, "error"),
                 ("no windows at all", {}, limits()),
                 ("no resetsAt", {}, limits({"usedPercent": 100, "windowDurationMins": 300})),
                 ("resetsAt is not a number", {}, limits({"usedPercent": 100, "resetsAt": "soon"})),
                 ("an empty result", {}, "{}"),
                 ("the result is not an object", {}, "[1]"))
        for name, env, rate_limits in cases:
            with self.subTest(name):
                self.log.unlink(missing_ok=True)
                result = self.run_limited(rate_limits=rate_limits, env=env)
                self.assertEqual(result.out, "skipped rate-limited\n")
                self.assertStatus(result, "skipped rate-limited")
                self.assertEqual(self.sleeps, [])
                self.assertEqual(len(self.reviews(result)), 1)

    def test_an_app_server_that_never_answers_is_skipped_within_its_limit(self):
        with mock.patch.object(codex_review, "APP_SERVER_TIMEOUT", 0.5):
            result = self.run_limited(env={"FAKE_CODEX_APP_SERVER_HANG": "1"})
        self.assertEqual(result.out, "skipped rate-limited\n")
        self.assertEqual(self.sleeps, [])

    def test_the_app_server_is_killed_whether_it_answers_fails_or_hangs(self):
        for name, env in (("answers", {}), ("hangs", {"FAKE_CODEX_APP_SERVER_HANG": "1"}),
                          ("fails", {"FAKE_CODEX_APP_SERVER_EXIT": "3"})):
            with self.subTest(name), mock.patch.object(codex_review, "APP_SERVER_TIMEOUT", 0.5):
                result = self.run_limited(env=env)
                self.assertEqual(len(self.server_runs(result)), 1)
                self.assertGone([int(pid) for pid in self.pidfile.read_text().split()])

    def test_no_limits_are_queried_before_the_first_review_or_when_it_does_not_hit_the_limit(self):
        for name, sequence in (("ok", [{"text": "the review"}]),
                               ("other failure", [{"exit": 1, "stderr": "network error\n"}]),
                               ("empty text", [{"text": ""}])):
            with self.subTest(name):
                self.log.unlink(missing_ok=True)
                result = self.run_limited(sequence=sequence)
                self.assertEqual(self.server_runs(result), [])
                self.assertEqual(len(self.reviews(result)), 1)
                self.assertEqual(self.sleeps, [])

    def test_exit_0_with_usage_limit_in_the_text_is_not_the_limit_path(self):
        result = self.run_limited(sequence=[{"exit": 0, "stderr": LIMIT_MESSAGE,
                                             "text": "- [P2] the usage limit is not handled"}])
        self.assertEqual(result.out, "ok\n- [P2] the usage limit is not handled")
        self.assertEqual(self.server_runs(result), [])

    def test_the_limit_is_recognised_in_either_place_and_in_any_case(self):
        for name, step in (("stderr", {"exit": 1, "stderr": "ERROR: You've hit your USAGE LIMIT\n"}),
                           ("text", {"exit": 1, "text": "You've hit your Usage Limit"})):
            with self.subTest(name):
                self.log.unlink(missing_ok=True)
                result = self.run_limited(sequence=[step, {"text": "the review"}])
                self.assertEqual(result.out, "ok\nthe review")
                self.assertEqual(len(self.server_runs(result)), 1)

    def test_a_reset_in_the_past_or_right_now_retries_at_once_without_a_negative_sleep(self):
        for name, reset_in in (("past", -5 * MINUTE), ("now", 0)):
            with self.subTest(name):
                self.log.unlink(missing_ok=True)
                self.sleeps.clear()
                result = self.run_limited(rate_limits=limits(window(reset_in)))
                self.assertEqual(result.out, "ok\nthe review")
                self.assertEqual([seconds for seconds in self.sleeps if seconds > 0], [])
                self.assertIn("waited 0 s", result.err)
                self.assertEqual(len(self.reviews(result)), 2)

    def test_the_full_window_is_the_one_waited_for_else_the_earliest(self):
        cases = (("only the full one counts", limits(window(10 * MINUTE, used=40), window(40 * MINUTE)), 40 * MINUTE),
                 ("a full one past the cap skips though another resets sooner",
                  limits(window(10 * MINUTE, used=40), window(80 * MINUTE)), None),
                 ("two full ones, both must reset", limits(window(10 * MINUTE), window(30 * MINUTE)), 30 * MINUTE),
                 ("none full, the earliest", limits(window(30 * MINUTE, used=10), window(10 * MINUTE, used=90)), 10 * MINUTE),
                 ("none full, only the secondary", limits(None, window(20 * MINUTE, used=10)), 20 * MINUTE),
                 ("no usedPercent, the earliest", limits({"resetsAt": NOW + 5 * MINUTE}, {"resetsAt": NOW + 9 * MINUTE}), 5 * MINUTE))
        for name, rate_limits, wait in cases:
            with self.subTest(name):
                self.log.unlink(missing_ok=True)
                self.sleeps.clear()
                result = self.run_limited(rate_limits=rate_limits)
                self.assertEqual(self.sleeps, [] if wait is None else [wait + 30])
                self.assertStatus(result, "skipped rate-limited" if wait is None else "ok")

    def test_a_full_window_without_a_reset_time_is_skipped_even_when_another_window_resets_soon(self):
        full_but_unreadable = {"usedPercent": 100, "windowDurationMins": 300}
        result = self.run_limited(rate_limits=limits(full_but_unreadable, window(5 * MINUTE, used=10)))
        self.assertEqual(result.out, "skipped rate-limited\n")
        self.assertStatus(result, "skipped rate-limited")
        self.assertEqual(self.sleeps, [])
        self.assertEqual(len(self.reviews(result)), 1)

    def test_the_limits_query_is_initialize_then_initialized_then_the_limits_request(self):
        self.run_limited()
        messages = [json.loads(line) for line in self.server_log.read_text().splitlines()]
        self.assertEqual([message.get("method") for message in messages],
                         ["initialize", "initialized", "account/rateLimits/read"])
        self.assertEqual([message.get("id") for message in messages], [1, None, 2])
        client = messages[0]["params"]["clientInfo"]
        self.assertTrue(client["name"])
        self.assertIn("version", client)

    def test_an_app_server_that_cannot_be_started_is_skipped_without_waiting(self):
        # The review runs once, then codex is gone, as a codex uninstalled meanwhile would be.
        shim_dir = Path(self.tmp.name) / "shim"
        shim_dir.mkdir()
        shim = shim_dir / "codex"
        shim.write_text('#!/bin/sh\ncase "$1" in\n  login) exit 0 ;;\n'
                        '  exec) /bin/rm -- "$0"; echo "usage limit" >&2; exit 1 ;;\nesac\nexit 64\n')
        shim.chmod(0o755)
        result = self.run_limited(env={"PATH": str(shim_dir)})
        self.assertEqual(result.out, "skipped rate-limited\n")
        self.assertStatus(result, "skipped rate-limited")
        self.assertEqual(self.sleeps, [])
        self.assertFalse(shim.exists(), "the review never ran")

    def test_the_account_id_and_the_rest_of_the_response_never_reach_the_output(self):
        cases = (("waited", limits(window(5 * MINUTE)), OK_AFTER_LIMIT),
                 ("too far", limits(window(80 * MINUTE)), OK_AFTER_LIMIT),
                 ("still limited", limits(window(5 * MINUTE)), [OK_AFTER_LIMIT[0]]))
        for name, rate_limits, sequence in cases:
            with self.subTest(name):
                result = self.run_limited(rate_limits=rate_limits, sequence=sequence)
                self.assertEqual(len(self.server_runs(result)), 1)
                for secret in (ACCOUNT_ID, CREDIT_ID, "accountId"):
                    self.assertNotIn(secret, result.out)
                    self.assertNotIn(secret, result.err)

    def test_the_diagnostic_names_the_wait(self):
        waited = self.run_limited(rate_limits=limits(window(5 * MINUTE)))
        self.assertIn("waited 330 s", waited.err)  # 300 s to the reset and the 30 s margin
        skipped = self.run_limited(rate_limits=limits(window(80 * MINUTE)))
        self.assertIn("4800 s", skipped.err)

    def test_the_status_line_comes_before_any_diagnostic_in_one_merged_stream(self):
        # Nothing here waits: the reset is long past on any clock.
        env = {"PATH": self.path_with_fake, "FAKE_CODEX_LOG": str(self.log),
               "FAKE_CODEX_REVIEW_SEQUENCE": json.dumps(OK_AFTER_LIMIT),
               "FAKE_CODEX_RATE_LIMITS": limits(window(-NOW)),
               "FAKE_CODEX_APP_SERVER_LOG": str(self.server_log)}
        merged = Path(self.tmp.name) / "merged.txt"
        with open(merged, "w") as sink:
            subprocess.run([str(SCRIPT), *BASE_REVIEW], env=env, stdout=sink, stderr=subprocess.STDOUT)
        self.assertEqual(merged.read_text().splitlines()[:1], ["ok"])


class TimeoutTests(LimitCase):
    def test_a_review_over_its_limit_is_skipped_timeout_and_killed(self):
        with mock.patch.object(codex_review, "REVIEW_TIMEOUT", 0.5):
            result = self.run_limited(sequence=[{"exit": 0, "text": "late", "sleep": 30}])
        self.assertEqual(result.out, "skipped timeout\n")
        self.assertStatus(result, "skipped timeout")
        self.assertEqual(self.server_runs(result), [])
        self.assertGone([int(pid) for pid in self.pidfile.read_text().split()])

    def test_a_retry_that_times_out_after_a_wait_is_skipped_timeout_not_rate_limited(self):
        with mock.patch.object(codex_review, "REVIEW_TIMEOUT", 0.5):
            result = self.run_limited(sequence=[{"exit": 1, "stderr": LIMIT_MESSAGE},
                                                {"exit": 1, "stderr": LIMIT_MESSAGE, "sleep": 30}])
        self.assertEqual(result.out, "skipped timeout\n")
        self.assertEqual(len(self.sleeps), 1)

    def test_the_retry_gets_a_limit_of_its_own(self):
        # Together the two runs outlast the limit, and neither does alone.
        with mock.patch.object(codex_review, "REVIEW_TIMEOUT", 1.5):
            result = self.run_limited(sequence=[{"exit": 1, "stderr": LIMIT_MESSAGE, "sleep": 1},
                                                {"exit": 0, "text": "the review", "sleep": 1}])
        self.assertEqual(result.out, "ok\nthe review")

    def test_a_login_status_over_its_limit_is_skipped_timeout_for_check_and_review(self):
        for argv in (["check"], BASE_REVIEW):
            with self.subTest(argv[0]), mock.patch.object(codex_review, "LOGIN_TIMEOUT", 0.5):
                self.log.unlink(missing_ok=True)
                result = self.run_cli(*argv, env={"FAKE_CODEX_LOGIN_SLEEP": "30"})
                self.assertEqual(result.out, "skipped timeout\n")
                self.assertStatus(result, "skipped timeout")
                self.assertFalse([call for call in result.calls if call[:1] == ["exec"]])

    def test_the_limits_are_30_minutes_for_a_review_and_60_seconds_for_the_rest(self):
        self.assertEqual(codex_review.REVIEW_TIMEOUT, 30 * 60)
        self.assertEqual(codex_review.LOGIN_TIMEOUT, 60)
        self.assertEqual(codex_review.APP_SERVER_TIMEOUT, 60)
        self.assertEqual(codex_review.MAX_WAIT, 50 * 60)


class TerminationTests(LimitCase):
    """The wrapper is stopped from outside while Codex runs. Codex lives in a session of its
    own, so nothing but the wrapper's own cleanup can stop it."""

    def pids(self):
        return [int(pid) for pid in self.pidfile.read_text().split()] if self.pidfile.exists() else []

    def wait_until(self, condition, seconds=30):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if condition():
                return True
            time.sleep(0.05)
        return condition()

    def alive(self, pid):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        return True

    def stop_leftovers(self, wrapper):
        if wrapper.poll() is None:
            wrapper.kill()
            wrapper.wait()
        for pid in self.pids():
            with contextlib.suppress(ProcessLookupError):
                os.kill(pid, signal.SIGKILL)

    def test_stopping_the_wrapper_stops_codex(self):
        # Each stage is one fake codex process the wrapper is waiting for, and how many pids
        # have been recorded by the time it is the one running.
        stages = (("login status", {"FAKE_CODEX_LOGIN_SLEEP": "60"}, 1),
                  ("review", {"FAKE_CODEX_REVIEW_SLEEP": "60"}, 2),
                  ("limits query", {"FAKE_CODEX_REVIEW_SEQUENCE": json.dumps(OK_AFTER_LIMIT),
                                    "FAKE_CODEX_APP_SERVER_HANG": "1"}, 3))
        for stage, stage_env, recorded in stages:
            for signum in (signal.SIGTERM, signal.SIGHUP):
                with self.subTest(stage=stage, signal=signum.name):
                    self.log.unlink(missing_ok=True)
                    self.pidfile.unlink(missing_ok=True)
                    env = {"PATH": self.path_with_fake, "FAKE_CODEX_LOG": str(self.log),
                           "FAKE_CODEX_APP_SERVER_LOG": str(self.server_log),
                           "FAKE_CODEX_PIDFILE": str(self.pidfile), **stage_env}
                    if stage != "login status":
                        env["FAKE_CODEX_LOGIN_SLEEP"] = "0"
                    wrapper = subprocess.Popen([str(SCRIPT), *BASE_REVIEW], env=env,
                                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    self.addCleanup(self.stop_leftovers, wrapper)
                    self.assertTrue(self.wait_until(lambda: len(self.pids()) >= recorded),
                                    "codex never reached " + stage)
                    wrapper.send_signal(signum)
                    code = wrapper.wait(timeout=30)
                    self.assertTrue(self.wait_until(lambda: not any(map(self.alive, self.pids()))),
                                    "codex is still running after the wrapper exited")
                    self.assertEqual(code, 128 + signum)


class InContainerTests(unittest.TestCase):
    def only_existing(self, *paths):
        return lambda path: str(path) in paths

    def test_either_marker_file_means_container(self):
        for marker in ("/.dockerenv", "/run/.containerenv"):
            with self.subTest(marker), \
                    mock.patch.object(codex_review.os.path, "exists", self.only_existing(marker)):
                self.assertTrue(codex_review.in_container())

    def test_no_marker_file_means_not_a_container(self):
        with mock.patch.object(codex_review.os.path, "exists", self.only_existing()):
            self.assertFalse(codex_review.in_container())

    def test_an_error_while_looking_means_not_a_container(self):
        with mock.patch.object(codex_review.os.path, "exists", side_effect=PermissionError):
            self.assertFalse(codex_review.in_container())


if __name__ == "__main__":
    unittest.main()
