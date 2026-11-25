import contextlib
import dataclasses
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

SCRIPT = (Path(__file__).resolve().parents[3]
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


# What a real Obsidian does with each link, measured (see the file's own "how").
OBSIDIAN = json.loads(Path(__file__).with_name("obsidian_anchors.json").read_text(encoding="utf-8"))
MISSING_BLOCK = "block id ^… not found"
MISSING_HEADING = "heading anchor not found"


class AnchorTests(unittest.TestCase):
    """Which headings and block ids a link can point at.

    The expected answers are what Obsidian 1.15.1 itself resolves (measured by
    clicking each link in a real app, see issues #56 to #59), not what the page
    text suggests. Everything goes through main()'s output and exit code.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / ".obsidian").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def lint(self, target, anchor):
        """Lint a vault where b.md links to `anchor` in a.md, as a markdown link
        and, where the anchor can be written in one, a wikilink (set as
        self.forms). Returns (exit code, stdout)."""
        (self.root / "a.md").write_bytes(target.encode("utf-8"))
        md = urllib.parse.quote(anchor, safe="^")
        links = f"[x](a.md#{md})"
        self.forms = 1
        if not set(anchor) & set("[]|`"):  # those end a wikilink early, or make it code
            links += f" [[a#{anchor}]]"
            self.forms = 2
        (self.root / "b.md").write_text(links + "\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = check_links.main([str(self.root)])
        return code, out.getvalue()

    @staticmethod
    def from_b(out):
        """The findings about b.md, the page the links are in. The target page
        may have findings of its own (a heading that holds a broken link)."""
        return [line for line in out.splitlines() if line.startswith("  b.md  ->")]

    def assertResolves(self, target, anchor):
        code, out = self.lint(target, anchor)
        self.assertEqual(self.from_b(out), [], out)

    def assertBroken(self, target, anchor, label):
        code, out = self.lint(target, anchor)
        self.assertEqual(code, 1, out)
        # one finding per link form, both under the expected label
        self.assertEqual(len(self.from_b(out)), self.forms, out)
        self.assertIn(label, out)

    def test_every_measured_link_behaves_as_it_does_in_obsidian(self):
        for case in OBSIDIAN["cases"]:
            for live, anchors in ((True, case["live"]), (False, case["dead"])):
                for anchor in anchors:
                    with self.subTest(case=case["name"], anchor=anchor,
                                      obsidian="live" if live else "dead"):
                        _, out = self.lint(case["content"], anchor)
                        self.assertEqual(len(self.from_b(out)), 0 if live else self.forms, out)

    def test_a_block_id_on_its_own_line_belongs_to_the_code_block_before_it(self):
        self.assertResolves("# A\n\n```\ncode\n```\n\n^codeblk\n", "^codeblk")

    def test_a_block_id_on_its_own_line_belongs_to_a_list_a_quote_or_a_table(self):
        for name, block in (("list", "- one\n- two"),
                            ("quote", "> quoted"),
                            ("table", "| h |\n| - |\n| c |")):
            with self.subTest(name):
                self.assertResolves(f"# A\n\n{block}\n\n^blk\n", "^blk")

    def test_a_block_id_that_opens_the_file_marks_nothing(self):
        # Obsidian drops it: there is no block before it to attach to.
        self.assertBroken("^first\n\ntext\n", "^first", MISSING_BLOCK)

    def test_a_block_id_ending_a_table_cell_counts_wherever_the_table_is(self):
        # An id that is not also the name of a heading, so the fallback to
        # headings cannot be what finds it.
        for name, table in (("leading pipe", "| h |\n| - |\n| c ^cell |"),
                            ("no outer pipes", "h1 | h2\n--- | ---\nc ^cell | d"),
                            ("in a list item", "- item\n\n  | h |\n  | - |\n  | c ^cell |"),
                            ("in a quote", "> | h |\n> | - |\n> | c ^cell |")):
            with self.subTest(name):
                self.assertResolves(f"# A\n\n{table}\n", "^cell")

    def test_a_code_block_that_opens_the_file_can_carry_a_block_id(self):
        self.assertResolves("```\ncode\n```\n\n^codeblk\n", "^codeblk")

    def test_a_block_id_at_the_end_of_a_paragraph_still_works(self):
        self.assertResolves("# A\n\nparagraph ^para\n", "^para")

    def test_a_block_id_nobody_wrote_is_still_missing(self):
        self.assertBroken("# A\n\n```\ncode\n```\n\n^codeblk\n", "^nope", MISSING_BLOCK)

    def test_a_heading_inside_a_fence_is_not_an_anchor(self):
        for name, fence in (("backticks", "```"), ("tildes", "~~~"), ("indented", "  ```")):
            with self.subTest(name):
                self.assertBroken(f"# A\n\n{fence}bash\n# shell comment\n{fence.strip()}\n",
                                  "shell comment", MISSING_HEADING)

    def test_a_block_id_inside_a_fence_is_not_an_anchor(self):
        for name, body in (("end of line", "echo hi ^fake"), ("own line", "^fake")):
            with self.subTest(name):
                self.assertBroken(f"# A\n\ntext\n\n```\n{body}\n```\n", "^fake", MISSING_BLOCK)

    def test_an_unclosed_fence_runs_to_the_end_of_the_file(self):
        self.assertBroken("# A\n\n```\n## inside\n", "inside", MISSING_HEADING)

    def test_block_ids_match_without_regard_to_case(self):
        for name, page, anchor in (
                ("link lower, target mixed", "# A\n\nparagraph ^Real1\n", "^real1"),
                ("link upper, target lower", "# A\n\nparagraph ^real1\n", "^REAL1"),
                ("own line", "# A\n\n```\ncode\n```\n\n^CodeBlk\n", "^codeblk")):
            with self.subTest(name):
                self.assertResolves(page, anchor)

    def test_a_different_block_id_is_still_missing_whatever_its_case(self):
        self.assertBroken("# A\n\nparagraph ^real1\n", "^Real2", MISSING_BLOCK)

    def test_headings_match_without_regard_to_case(self):
        self.assertResolves("# A\n\n## Hello World\n", "hello world")
        self.assertResolves("# A\n\n## hello world\n", "HELLO WORLD")

    def test_headings_match_without_regard_to_punctuation(self):
        # Obsidian blanks !"#$%&()*+,.:;<=>?@^`{|}~/[]\ and collapses spaces.
        self.assertResolves("# A\n\n## Q: What?\n", "Q What")
        self.assertResolves("# A\n\n## Q What\n", "Q: What?")
        self.assertResolves("# A\n\n## C++ (a/b)\n", "C a b")

    def test_a_heading_nobody_wrote_is_still_missing(self):
        self.assertBroken("# A\n\n## Hello World\n", "Goodbye World", MISSING_HEADING)

    def test_a_heading_is_compared_as_written_not_as_rendered(self):
        # `**` and backticks are punctuation like any other, so they only blank.
        code = "# A\n\n## Node Kind：`prim::Constant`\n"
        self.assertResolves(code, "Node Kind： prim constant")
        self.assertBroken(code, "Node Kind：prim::Constant", MISSING_HEADING)
        self.assertResolves("# A\n\n## The **bold** idea\n", "The bold idea")
        self.assertBroken("# A\n\n## The **bold**x idea\n", "The boldx idea", MISSING_HEADING)

    def test_a_heading_link_does_not_find_a_block_id(self):
        self.assertBroken("# A\n\nparagraph ^word\n", "word", MISSING_HEADING)

    def test_a_caret_link_with_no_such_block_id_falls_back_to_a_heading_of_that_name(self):
        self.assertResolves("# A\n\n## word\n", "^word")
        self.assertBroken("# A\n\n## other\n", "^word", MISSING_BLOCK)

    def test_headings_and_block_ids_around_a_fence_still_count(self):
        page = ("# Before\n\n```\ncode\n```\n\n## After\n\nparagraph ^after-id\n\n"
                "```\nmore\n```\n\n^tail\n")
        for anchor in ("Before", "After", "^after-id", "^tail"):
            with self.subTest(anchor):
                self.assertResolves(page, anchor)


# Which links a real Obsidian still reads as links around backticks, measured (see the file's own "how").
INLINE_CODE = json.loads(Path(__file__).with_name("obsidian_inline_code.json").read_text(encoding="utf-8"))
MD_LINK = "[m](x1.md)"
WIKILINK = "[[w1]]"


class InlineCodeTests(unittest.TestCase):
    """Which links the script still reads once inline code is blanked out.

    The expected answers are what Obsidian 1.15.1 itself does (measured by opening
    each page in a real app, see issue #61), not what CommonMark says. Neither
    x1.md nor w1.md exists, so a link the script reads is a finding on a.md, and
    a link it skips is not. Everything goes through main()'s output.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / ".obsidian").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def lint(self, page):
        """Lint a vault of the one page a.md. Returns (exit code, stdout)."""
        (self.root / "a.md").write_text(page, encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = check_links.main([str(self.root)])
        return code, out.getvalue()

    def test_a_stray_backtick_does_not_hide_the_links_in_other_paragraphs(self):
        # the report in issue #61: both backticks are strays, one in each paragraph
        page = "a stray ` backtick\n\n[hidden](broken2.md)\n\nanother ` stray\n"
        code, out = self.lint(page)
        self.assertEqual(code, 1, out)
        self.assertIn("  a.md  ->  broken2.md", out)
        self.assertIn("links checked 1", out)

    def links_read(self, page):
        """The links of the page the script reads, as the strings the measurement uses for them."""
        _, out = self.lint(page)
        findings = {MD_LINK: "  a.md  ->  x1.md", WIKILINK: "  a.md  ->  w1"}
        return [link for link, finding in findings.items() if finding in out.splitlines()]

    def test_every_measured_page_reads_the_links_obsidian_reads(self):
        for case in INLINE_CODE["cases"]:
            for link in (MD_LINK, WIKILINK):
                live = link in case["live"]
                with self.subTest(case=case["name"], link=link, obsidian="live" if live else "dead"):
                    self.assertEqual(link in self.links_read(case["content"]), live)

    def test_the_known_gaps_are_still_gaps(self):
        # Pages the script does not read as Obsidian does, and is not meant to yet. When this
        # goes red the gap is closed: move the case from "gaps" to "cases" in measure_inline_code.mjs.
        for case in INLINE_CODE["gaps"]:
            with self.subTest(case=case["name"]):
                self.assertNotEqual(self.links_read(case["content"]), case["live"], case["why"])


if __name__ == "__main__":
    unittest.main()
