import contextlib
import dataclasses
import importlib.util
import io
import os
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = (Path(__file__).resolve().parent.parent
          / "plugins/problem-router/skills/linting-a-manual/check-links.py")
spec = importlib.util.spec_from_file_location("check_links", SCRIPT)
assert spec and spec.loader
check_links = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_links)


def fake_pymupdf(pages=0, error=None):
    """A stand-in for PyMuPDF: every PDF has `pages` pages, or open() raises `error`."""
    module = types.ModuleType("pymupdf")

    @contextlib.contextmanager
    def open_(_path):
        if error:
            raise error
        yield [None] * pages

    setattr(module, "open", open_)
    return module


class Rerun(Exception):
    """Raised by the fake os.execv, which would otherwise replace the test process."""


@dataclasses.dataclass
class Result:
    code: object  # the exit code, or RERAN when main() replaced itself
    out: str
    err: str
    execv_calls: list
    probes: list
    rerun_env: object


RERAN = "reran"
UV = "/fake/bin/uv"
UV_RUN = [UV, "run", "-q", "--no-project", "--python", sys.executable, "--with", "pymupdf>=1.24.3"]  # older releases only have the fitz name


class PdfPageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "doc.pdf").write_bytes(b"%PDF-1.4\n")

    def tearDown(self):
        self.tmp.cleanup()

    def page(self, text):
        (self.root / "a.md").write_text(text)

    def run_main(self, *flags, pymupdf, fitz=None, uv=UV, probe=0, rerun=False):
        """Run main() with `pymupdf` as the importable module (None: not installed),
        `fitz` as the old name an old PyMuPDF installs (None: not installed),
        `uv` as what PATH finds (None: not installed), `probe` as the exit code of
        uv's trial import, and `rerun` saying whether this already is the rerun."""
        out, err = io.StringIO(), io.StringIO()
        probe_result = subprocess.CompletedProcess([], probe, "", "error: no network\n")
        with mock.patch.dict(sys.modules, {"pymupdf": pymupdf, "fitz": fitz}), \
                mock.patch.dict(os.environ), \
                mock.patch.object(check_links.shutil, "which", return_value=uv), \
                mock.patch.object(check_links.subprocess, "run", return_value=probe_result) as run, \
                mock.patch.object(check_links.os, "execv", side_effect=Rerun) as execv, \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            os.environ.pop(check_links.RERUN_ENV, None)
            if rerun:
                os.environ[check_links.RERUN_ENV] = "1"
            try:
                code = check_links.main([str(self.root), *flags])
            except Rerun:
                code = RERAN
            return Result(code, out.getvalue(), err.getvalue(), execv.call_args_list,
                          run.call_args_list, os.environ.get(check_links.RERUN_ENV))

    def test_missing_pymupdf_reruns_the_script_under_uv(self):
        self.page("[x](doc.pdf#page=3)\n")
        r = self.run_main(pymupdf=None)  # None makes the import raise ImportError
        self.assertEqual(r.code, RERAN)
        self.assertEqual(r.probes[0].args[0], UV_RUN + ["python", "-c", "import pymupdf"])
        self.assertEqual(r.execv_calls, [mock.call(UV, UV_RUN + ["python", str(SCRIPT), str(self.root)])])
        self.assertEqual(r.rerun_env, "1")

    def test_old_pymupdf_with_only_the_fitz_name_counts_as_missing(self):
        self.page("[x](doc.pdf#page=3)\n")
        r = self.run_main(pymupdf=None, fitz=fake_pymupdf(pages=5))
        self.assertEqual(r.code, RERAN)

    def test_missing_pymupdf_without_uv_stops_with_exit_3(self):
        self.page("[x](doc.pdf#page=3)\n")
        r = self.run_main(pymupdf=None, uv=None)
        self.assertEqual(r.code, 3)
        self.assertEqual(r.execv_calls, [])
        self.assertIn("a.md", r.err)
        self.assertIn("not on PATH", r.err)
        self.assertIn("Ask the user", r.err)
        self.assertIn(sys.executable, r.err)

    def test_uv_that_cannot_fetch_pymupdf_stops_with_exit_3(self):
        self.page("[x](doc.pdf#page=3)\n")
        r = self.run_main(pymupdf=None, probe=1)
        self.assertEqual(r.code, 3)
        self.assertEqual(r.execv_calls, [])
        self.assertIn("error: no network", r.err)

    def test_missing_pymupdf_after_the_rerun_stops_instead_of_looping(self):
        self.page("[x](doc.pdf#page=3)\n")
        r = self.run_main(pymupdf=None, rerun=True)
        self.assertEqual(r.code, 3)
        self.assertEqual(r.execv_calls, [])
        self.assertEqual(r.probes, [])

    def test_the_rerun_does_not_repeat_the_vault_warning(self):
        self.page("[x](doc.pdf#page=2)\n")
        first = self.run_main(pymupdf=None)
        rerun = self.run_main(pymupdf=fake_pymupdf(pages=2), rerun=True)
        self.assertIn("no .obsidian/", first.err)
        self.assertNotIn("no .obsidian/", rerun.err)

    def test_bad_arguments_do_not_look_like_missing_pymupdf(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as e:
            check_links.main([])
        self.assertNotEqual(e.exception.code, 3)

    def test_missing_pymupdf_does_not_matter_without_page_links(self):
        self.page("[x](doc.pdf)\n")
        r = self.run_main(pymupdf=None)
        self.assertEqual(r.code, 0)
        self.assertEqual(r.execv_calls, [])

    def test_unreadable_pdf_is_a_finding(self):
        self.page("[x](doc.pdf#page=3)\n")
        r = self.run_main(pymupdf=fake_pymupdf(error=RuntimeError("broken")))
        self.assertEqual(r.code, 1)
        self.assertIn("cannot be opened", r.out)
        self.assertIn("a.md", r.out)

    def test_page_outside_the_pdf_is_still_a_finding(self):
        self.page("[x](doc.pdf#page=3)\n")
        r = self.run_main(pymupdf=fake_pymupdf(pages=2))
        self.assertEqual(r.code, 1)
        self.assertIn("the PDF has 2 pages", r.out)

    def test_page_inside_the_pdf_passes(self):
        self.page("[x](doc.pdf#page=2)\n")
        r = self.run_main(pymupdf=fake_pymupdf(pages=2))
        self.assertEqual(r.code, 0)


if __name__ == "__main__":
    unittest.main()
