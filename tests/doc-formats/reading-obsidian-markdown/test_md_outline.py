import contextlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "plugins/doc-formats/skills/reading-obsidian-markdown/md-outline.py"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


md_outline = load("md_outline", SCRIPT)
check_links = load("check_links", REPO / "plugins/problem-router/skills/linting-a-manual/check-links.py")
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

    def test_a_section_runs_to_the_next_heading_of_the_same_or_a_higher_level(self):
        page = """\
# Report

intro

## Results

numbers

### Per layer

more

## Method

steps
"""
        self.assertEqual(self.outline(page), [
            "1-15: # Report",
            "5-12: ## Results",
            "9-12: ### Per layer",
            "13-15: ## Method",
        ])

    def test_a_skipped_level_ends_with_the_section_around_it(self):
        page = "# A\n\n#### Deep\n\ntext\n\n### Less deep\n\n## B\n\n# C\n"
        self.assertEqual(self.outline(page), [
            "1-10: # A",
            "3-6: #### Deep",
            "7-8: ### Less deep",
            "9-10: ## B",
            "11-11: # C",
        ])

    def test_a_note_may_start_below_the_top_level(self):
        self.assertEqual(self.outline("text\n\n## A\n\n# B\n\n## C\n"), ["3-4: ## A", "5-7: # B", "7-7: ## C"])

    def test_headings_on_adjacent_lines_have_one_line_each(self):
        self.assertEqual(self.outline("## A\n## B\n"), ["1-1: ## A", "2-2: ## B"])

    def test_an_underlined_heading_starts_on_the_line_of_its_text(self):
        page = "Title\n=====\n\ntext\n\nPart\n---\n\ntext\n\nPart two\n---\n"
        self.assertEqual(self.outline(page), ["1-12: # Title", "6-10: ## Part", "11-12: ## Part two"])

    def test_the_line_break_that_ends_the_file_is_not_a_line(self):
        self.assertEqual(self.outline("# A\n\ntext"), ["1-3: # A"])
        self.assertEqual(self.outline("# A\n\ntext\n"), ["1-3: # A"])
        self.assertEqual(self.outline("# A\n\ntext\n\n\n"), ["1-5: # A"])

    def test_windows_line_breaks_count_the_same(self):
        page = "---\r\ntitle: x\r\n---\r\n# A\r\n\r\nB\r\n---\r\n\r\ntext\r\n"
        self.assertEqual(self.outline(page), ["4-9: # A", "6-9: ## B"])

    def test_only_a_line_feed_counts_as_a_line(self):
        """As in Claude Code's Read tool, whose line numbers the range is used with."""
        self.assertEqual(self.outline("# A\n\na\rb\u2028c\u0085d\x0be\x0cf\n\n## B\n"), ["1-5: # A", "5-5: ## B"])

    def test_frontmatter_is_skipped_and_still_counts_in_the_line_numbers(self):
        self.assertEqual(self.outline("\ufeff---\ntitle: x\n# note\n---\n# A\n"), ["5-5: # A"])

    def test_prints_the_heading_as_written(self):
        page = "### Match 可以比對 **什麼** ###\n\n## C#\n"
        self.assertEqual(self.outline(page), ["1-2: ### Match 可以比對 **什麼**", "3-3: ## C#"])

    def test_a_page_without_headings_prints_nothing(self):
        for page in ("", "just text\n", "---\ntitle: x\n---\n\ntext\n", "```bash\n# run it once\nmake\n```\n"):
            with self.subTest(page):
                self.assertEqual(self.outline(page), [])

    def test_a_missing_file_is_an_error(self):
        run = subprocess.run([sys.executable, str(SCRIPT), str(self.page)], capture_output=True, text=True)
        self.assertEqual((run.returncode, run.stdout), (2, ""))
        self.assertIn("a.md", run.stderr)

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
