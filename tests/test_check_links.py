import contextlib
import importlib.util
import io
import os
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


class PdfPageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "doc.pdf").write_bytes(b"%PDF-1.4\n")

    def tearDown(self):
        self.tmp.cleanup()

    def page(self, text):
        (self.root / "a.md").write_text(text)

    def run_main(self, *flags, pymupdf, uv="/fake/bin/uv", rerun=False):
        """Run main() with `pymupdf` as the importable module (None: not installed),
        `uv` as what PATH finds (None: not installed), and `rerun` saying whether
        this process is already the rerun under uv."""
        out, err = io.StringIO(), io.StringIO()
        env = {check_links.RERUN_ENV: "1"} if rerun else {}
        with mock.patch.dict(sys.modules, {"pymupdf": pymupdf, "fitz": pymupdf}), \
                mock.patch.dict(os.environ, env), \
                mock.patch.object(check_links.shutil, "which", return_value=uv), \
                mock.patch.object(check_links.os, "execv", side_effect=Rerun) as execv, \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            if not rerun:
                os.environ.pop(check_links.RERUN_ENV, None)
            try:
                code = check_links.main([str(self.root), *flags])
            except Rerun:
                code = "rerun"
            self.execv_calls = execv.call_args_list
            self.rerun_env = os.environ.get(check_links.RERUN_ENV)
        return code, out.getvalue(), err.getvalue()

    def test_missing_pymupdf_reruns_the_script_under_uv(self):
        self.page("[x](doc.pdf#page=3)\n")
        code, _, _ = self.run_main(pymupdf=None)  # None makes the import raise ImportError
        self.assertEqual(code, "rerun")
        uv = "/fake/bin/uv"
        self.assertEqual(self.execv_calls, [mock.call(uv, [
            uv, "run", "-q", "--no-project", "--with", "pymupdf",
            "python", str(SCRIPT), str(self.root)])])
        self.assertEqual(self.rerun_env, "1")

    def test_missing_pymupdf_without_uv_stops_with_exit_3(self):
        self.page("[x](doc.pdf#page=3)\n")
        code, _, err = self.run_main(pymupdf=None, uv=None)
        self.assertEqual(code, 3)
        self.assertEqual(self.execv_calls, [])
        self.assertIn("PyMuPDF", err)
        self.assertIn("uv", err)
        self.assertIn("a.md", err)

    def test_missing_pymupdf_after_the_rerun_stops_instead_of_looping(self):
        self.page("[x](doc.pdf#page=3)\n")
        code, _, err = self.run_main(pymupdf=None, rerun=True)
        self.assertEqual(code, 3)
        self.assertEqual(self.execv_calls, [])
        self.assertIn("PyMuPDF", err)

    def test_no_pdf_pages_flag_is_gone(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as e:
            check_links.main([str(self.root), "--no-pdf-pages"])
        self.assertEqual(e.exception.code, 2)

    def test_bad_arguments_do_not_look_like_missing_pymupdf(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as e:
            check_links.main([])
        self.assertNotEqual(e.exception.code, 3)

    def test_missing_pymupdf_does_not_matter_without_page_links(self):
        self.page("[x](doc.pdf)\n")
        code, _, _ = self.run_main(pymupdf=None)
        self.assertEqual(code, 0)
        self.assertEqual(self.execv_calls, [])

    def test_unreadable_pdf_is_a_finding(self):
        self.page("[x](doc.pdf#page=3)\n")
        code, out, _ = self.run_main(pymupdf=fake_pymupdf(error=RuntimeError("broken")))
        self.assertEqual(code, 1)
        self.assertIn("cannot be opened", out)
        self.assertIn("a.md", out)

    def test_page_outside_the_pdf_is_still_a_finding(self):
        self.page("[x](doc.pdf#page=3)\n")
        code, out, _ = self.run_main(pymupdf=fake_pymupdf(pages=2))
        self.assertEqual(code, 1)
        self.assertIn("the PDF has 2 pages", out)

    def test_page_inside_the_pdf_passes(self):
        self.page("[x](doc.pdf#page=2)\n")
        code, _, _ = self.run_main(pymupdf=fake_pymupdf(pages=2))
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
