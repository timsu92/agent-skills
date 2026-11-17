import contextlib
import importlib.util
import io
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


class PdfPageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "doc.pdf").write_bytes(b"%PDF-1.4\n")

    def tearDown(self):
        self.tmp.cleanup()

    def page(self, text):
        (self.root / "a.md").write_text(text)

    def run_main(self, *flags, pymupdf):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(sys.modules, {"pymupdf": pymupdf, "fitz": pymupdf}), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = check_links.main([str(self.root), *flags])
        return code, out.getvalue(), err.getvalue()

    def test_missing_pymupdf_stops_with_exit_3_and_says_what_to_do(self):
        self.page("[x](doc.pdf#page=3)\n")
        code, _, err = self.run_main(pymupdf=None)  # None makes the import raise ImportError
        self.assertEqual(code, 3)
        self.assertIn(str(SCRIPT), err)
        self.assertIn("PyMuPDF", err)
        self.assertIn("a.md", err)
        self.assertIn("ask the user", err.lower())
        self.assertIn("--no-pdf-pages", err)

    def test_bad_arguments_do_not_look_like_missing_pymupdf(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as e:
            check_links.main([])
        self.assertNotEqual(e.exception.code, 3)

    def test_missing_pymupdf_does_not_matter_without_page_links(self):
        self.page("[x](doc.pdf)\n")
        code, _, _ = self.run_main(pymupdf=None)
        self.assertEqual(code, 0)

    def test_no_pdf_pages_skips_the_check_without_pymupdf(self):
        self.page("[x](doc.pdf#page=3)\n")
        code, _, _ = self.run_main("--no-pdf-pages", pymupdf=None)
        self.assertEqual(code, 0)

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
