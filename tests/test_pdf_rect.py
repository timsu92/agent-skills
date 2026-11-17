import contextlib
import dataclasses
import importlib.util
import io
import os
import subprocess
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = (Path(__file__).resolve().parent.parent
          / "plugins/doc-formats/skills/writing-obsidian-markdown/pdf-rect.py")
spec = importlib.util.spec_from_file_location("pdf_rect", SCRIPT)
assert spec and spec.loader
pdf_rect = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pdf_rect)


class Rerun(Exception):
    """Raised by the fake os.execv, which would otherwise replace the test process."""


@dataclasses.dataclass
class Result:
    code: object  # the exit code, or RERAN when main() replaced itself
    err: str
    execv_calls: list
    probes: list
    rerun_env: object


RERAN = "reran"
UV = "/fake/bin/uv"
UV_RUN = [UV, "run", "-q", "--no-project", "--python", sys.executable, "--with", "pymupdf>=1.24.3"]  # older releases only have the fitz name
ARGS = ["doc.pdf", "brown fox", "--lines", "2"]


class MissingPyMuPDFTests(unittest.TestCase):
    def run_main(self, *args, pymupdf: object = None, fitz: object = None, uv: str | None = UV, probe=0, rerun=False):
        """Run main() with `pymupdf` and `fitz` as the importable modules
        (None: not installed), `uv` as what PATH finds (None: not installed),
        `probe` as the exit code of uv's trial import, and `rerun` saying
        whether this already is the rerun."""
        err = io.StringIO()
        probe_result = subprocess.CompletedProcess([], probe, "", "error: no network\n")
        with mock.patch.dict(sys.modules, {"pymupdf": pymupdf, "fitz": fitz}), \
                mock.patch.dict(os.environ), \
                mock.patch.object(pdf_rect.shutil, "which", return_value=uv), \
                mock.patch.object(pdf_rect.subprocess, "run", return_value=probe_result) as run, \
                mock.patch.object(pdf_rect.os, "execv", side_effect=Rerun) as execv, \
                contextlib.redirect_stderr(err):
            os.environ.pop(pdf_rect.RERUN_ENV, None)
            if rerun:
                os.environ[pdf_rect.RERUN_ENV] = "1"
            try:
                code = pdf_rect.main(list(args or ARGS))
            except Rerun:
                code = RERAN
            return Result(code, err.getvalue(), execv.call_args_list,
                          run.call_args_list, os.environ.get(pdf_rect.RERUN_ENV))

    def test_missing_pymupdf_reruns_the_script_under_uv(self):
        r = self.run_main()
        self.assertEqual(r.code, RERAN)
        self.assertEqual(r.probes[0].args[0], UV_RUN + ["python", "-c", "import pymupdf"])
        self.assertEqual(r.execv_calls, [mock.call(UV, UV_RUN + ["python", str(SCRIPT), *ARGS])])
        self.assertEqual(r.rerun_env, "1")

    def test_old_pymupdf_with_only_the_fitz_name_counts_as_missing(self):
        r = self.run_main(fitz=object())
        self.assertEqual(r.code, RERAN)

    def test_missing_pymupdf_without_uv_stops_with_exit_3(self):
        r = self.run_main(uv=None)
        self.assertEqual(r.code, 3)
        self.assertEqual(r.execv_calls, [])
        self.assertIn("not on PATH", r.err)
        self.assertIn("Ask the user", r.err)
        self.assertIn(sys.executable, r.err)

    def test_uv_that_cannot_fetch_pymupdf_stops_with_exit_3(self):
        r = self.run_main(probe=1)
        self.assertEqual(r.code, 3)
        self.assertEqual(r.execv_calls, [])
        self.assertIn("error: no network", r.err)

    def test_missing_pymupdf_after_the_rerun_stops_instead_of_looping(self):
        r = self.run_main(rerun=True)
        self.assertEqual(r.code, 3)
        self.assertEqual(r.execv_calls, [])
        self.assertEqual(r.probes, [])

    def test_bad_arguments_do_not_look_like_missing_pymupdf(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as e:
            self.run_main("doc.pdf")  # ANCHOR is missing
        self.assertNotEqual(e.exception.code, 3)

    def test_installed_pymupdf_is_used_without_rerunning(self):
        empty = types.SimpleNamespace(page_count=0)
        pymupdf = types.SimpleNamespace(open=lambda _path: empty)
        with self.assertRaises(SystemExit) as e:
            self.run_main(pymupdf=pymupdf)
        self.assertEqual(e.exception.code, "anchor not found: 'brown fox'")


if __name__ == "__main__":
    unittest.main()
