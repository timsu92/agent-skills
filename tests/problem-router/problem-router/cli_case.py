"""What the tests of external-model.py share, whichever tool they ask it for."""
import ast
import contextlib
import dataclasses
import io
import json
import os
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
FAKES = HERE / "fakes"
SCRIPT = HERE.parents[2] / "plugins/problem-router/skills/problem-router/external-model.py"
# What a shell, an argument list or a text-mode file would change.
AWKWARD = "- 開頭是減號 \"雙引號\" '單引號' `反引號` $HOME $(whoami) \\n %s {x}\n第二行\r\n\n最後一行"
MINUTE = 60


@dataclasses.dataclass
class Result:
    code: object
    out: str
    err: str
    calls: list


def run_main(script, argv, environ):
    """(the exit code, stdout, stderr) of the module `script`'s main(argv) with `environ` as the whole environment."""
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.dict(os.environ, environ, clear=True), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = script.main(argv)
        except SystemExit as exit_:
            code = exit_.code
    return code, out.getvalue(), err.getvalue()


class CliCase(unittest.TestCase):
    """A subclass sets `answer`, the --out file, and `pidfile`, where the fakes write their pids."""

    made = None  # the --out that the last run may have made, which the next one must not find

    @contextlib.contextmanager
    def new_out(self):
        """Around a run, so that each one gets an `answer` that is not there, unless the test has put something there."""
        if self.made:
            self.made.unlink(missing_ok=True)
        there = os.path.lexists(self.answer)
        try:
            yield
        finally:
            self.made = None if there else self.answer

    def read_lines(self, path):
        """The JSON lines that fakes/bwrap and fakes/agy write."""
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def read_records(self, path):
        """The lines that fakes/codex writes."""
        return [ast.literal_eval(line) for line in path.read_text().splitlines()] if path.exists() else []

    def assertStatus(self, result, status, *said):
        self.assertEqual((result.code, result.out), (0, status + "\n"), result.err)
        self.assertEqual(self.answer.exists(), status == "ok")
        for words in said:
            self.assertIn(words, result.err)

    def assertUsageError(self, result, *said):
        self.assertEqual((result.code, result.out, result.calls), (2, "", []), result.err)
        for words in said:
            self.assertIn(words, result.err)

    def assertGone(self):
        for pid in map(int, self.pidfile.read_text().split()):
            with self.assertRaises(ProcessLookupError, msg="pid %d is still alive" % pid):
                os.kill(pid, 0)
