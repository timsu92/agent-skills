import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, REPO / path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


md_outline = load("md_outline", "plugins/doc-formats/skills/writing-obsidian-markdown/md-outline.py")
check_links = load("check_links", "plugins/problem-router/skills/linting-a-manual/check-links.py")
MEASURED = REPO / "tests/problem-router/linting-a-manual"


class OutlineTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.page = Path(tmp.name) / "a.md"

    def outline(self, content):
        """The lines the command prints for a page."""
        self.page.write_bytes(content.encode("utf-8"))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(md_outline.main([str(self.page)]), 0)
        return out.getvalue().splitlines()

    def test_prints_line_number_level_and_the_heading_as_written(self):
        page = "# Title\n\ntext\n\n### Match 可以比對 **什麼**\n\nmore\n\nUnderlined\n---\n"
        self.assertEqual(self.outline(page), ["1: # Title", "5: ### Match 可以比對 **什麼**", "9: ## Underlined"])

    def test_a_hash_line_in_a_code_block_is_not_a_heading(self):
        page = "# A\n\n```bash\n# run it once\nmake\n```\n\n~~~\n## no\n```\n## still no\n~~~\n\n## B\n"
        self.assertEqual(self.outline(page), ["1: # A", "14: ## B"])

    def test_frontmatter_is_skipped_and_still_counts_in_the_line_numbers(self):
        self.assertEqual(self.outline("\ufeff---\ntitle: x\n# note\n---\n# A\n"), ["5: # A"])

    def test_the_closing_hashes_are_not_part_of_the_text(self):
        self.assertEqual(self.outline("## A ##\n\n## C#\n"), ["1: ## A", "3: ## C#"])

    def test_a_page_without_headings_prints_nothing(self):
        self.assertEqual(self.outline("just text\n"), [])

    def test_a_missing_file_is_an_error(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(md_outline.main([str(self.page)]), 2)
        self.assertIn("a.md", err.getvalue())

    def test_finds_the_headings_obsidian_finds_on_every_measured_page(self):
        """check-links.py is held to these pages as measured in a real Obsidian, so its headings are the reference."""
        pages = []
        for name in ("obsidian_anchors.json", "obsidian_inline_code.json"):
            for case in json.loads((MEASURED / name).read_text(encoding="utf-8"))["cases"]:
                pages.append((case["name"], case["content"]))
        self.assertGreater(len(pages), 200)
        for name, content in pages:
            with self.subTest(name):
                printed = [line.split(": ", 1)[1].split(" ", 1) for line in self.outline(content)]
                got = [(len(marks), check_links.heading_key(text)) for marks, text in printed]
                self.assertEqual(got, list(check_links.collect_targets(self.page).headings))


if __name__ == "__main__":
    unittest.main()
