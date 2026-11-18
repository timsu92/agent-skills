import contextlib
import dataclasses
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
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
