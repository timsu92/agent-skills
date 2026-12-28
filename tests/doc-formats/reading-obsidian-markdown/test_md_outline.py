import contextlib
import importlib.util
import io
import json
import os
import re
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
MEASURED = json.loads(Path(__file__).with_name("obsidian_headings.json").read_text(encoding="utf-8"))
SHARED = [case for name in ("obsidian_anchors.json", "obsidian_inline_code.json")
          for case in json.loads((REPO / "tests" / name).read_text(encoding="utf-8"))["cases"]]


class OutlineCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.page = Path(tmp.name) / "a.md"

    def outline(self, content):
        self.page.write_bytes(content.encode("utf-8"))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(md_outline.main([str(self.page)]), 0)
        return out.getvalue().split("\n")[:-1]

    def run_script(self, *args, **env):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, env={**os.environ, **env})


class SectionTests(OutlineCase):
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

    def test_a_hash_line_in_code_html_or_a_container_does_not_end_the_section_around_it(self):
        page = """\
---
# note: x
---
# A

```bash
# run it once
```

- ```bash
  # in a list item
  ```

<pre>
# in HTML

## and after a blank line in it
</pre>

%%
# in a comment
%%

> # in a quote

## B
"""
        self.assertEqual(self.outline(page), ["4-26: # A", "26-26: ## B"])

    def test_a_page_without_headings_prints_nothing(self):
        for page in ("", "just text\n", "---\ntitle: x\n---\n\ntext\n", "```bash\n# run it once\nmake\n```\n"):
            with self.subTest(page):
                self.assertEqual(self.outline(page), [])

    def test_a_file_that_is_not_utf8_keeps_its_line_numbers(self):
        self.page.write_bytes("# A\n\n標題\n\n## B\n".encode("big5"))
        run = self.run_script(self.page)
        self.assertEqual((run.returncode, run.stdout), (0, b"1-5: # A\n5-5: ## B\n"))

    def test_prints_utf8_whatever_the_encoding_of_the_output_is(self):
        self.page.write_text("# A\n\n## 標題 é\n\n## B\n", encoding="utf-8")
        for encoding in ("ascii", "cp1252", "cp950"):
            with self.subTest(encoding):
                run = self.run_script(self.page, PYTHONIOENCODING=encoding)
                self.assertEqual((run.returncode, run.stdout.decode("utf-8")),
                                 (0, "1-5: # A\n3-4: ## 標題 é\n5-5: ## B\n"), run.stderr)

    def test_a_missing_file_is_an_error(self):
        run = self.run_script(self.page)
        self.assertEqual((run.returncode, run.stdout), (2, b""))
        self.assertIn(b"a.md", run.stderr)

    def test_without_one_file_it_prints_the_usage_and_fails(self):
        for args in ((), (self.page, self.page)):
            with self.subTest(args):
                run = self.run_script(*args)
                self.assertEqual((run.returncode, run.stdout), (2, b""))
                self.assertIn(b"md-outline.py FILE", run.stderr)


class MeasuredPageTests(OutlineCase):
    """Pages opened in a real Obsidian. The measure_*.mjs scripts next to the JSON files measure them again."""

    def starts(self, content):
        return [re.sub(r"^(\d+)-\d+:", r"\1:", line) for line in self.outline(content)]

    def headings(self, content):
        printed = [line.partition(": ")[2].partition(" ") for line in self.outline(content)]
        return [(len(marks), check_links.heading_key(text)) for marks, _, text in printed]

    def headings_of_check_links(self, content):
        self.page.write_bytes(content.encode("utf-8"))
        return list(check_links.collect_targets(self.page).headings)

    def test_prints_the_headings_obsidian_reads_and_their_lines(self):
        for case in MEASURED["cases"]:
            with self.subTest(case["name"]):
                self.assertEqual(self.starts(case["content"]), case["headings"])

    def test_the_known_gaps_are_still_gaps(self):
        """Pages the script reads differently and is left so, `why` says why."""
        for case in MEASURED["gaps"]:
            with self.subTest(case["name"]):
                self.assertNotEqual(self.starts(case["content"]), case["headings"])
                self.assertIn("## Next", [line.partition(": ")[2] for line in self.outline(case["content"])])

    def test_reads_the_same_headings_as_check_links(self):
        """The rules are written twice, in md-outline.py and check-links.py. Red when only one of them changes."""
        pages = SHARED + [case for case in MEASURED["cases"] if not case.get("check_links_differs")]
        self.assertGreater(len(pages), 400)
        for case in pages:
            with self.subTest(case["name"]):
                self.assertEqual(self.headings(case["content"]), self.headings_of_check_links(case["content"]))

    def test_check_links_still_differs_on_the_pages_marked_so(self):
        """When check-links.py learns one of these, remove the page's `check_links_differs`."""
        for case in MEASURED["cases"]:
            if case.get("check_links_differs"):
                with self.subTest(case["name"]):
                    self.assertNotEqual(self.headings(case["content"]), self.headings_of_check_links(case["content"]))

    def test_the_start_line_holds_the_heading_on_the_shared_pages(self):
        """Those files store no headings, so there is no line number to compare with, only the page."""
        for case in SHARED:
            lines = case["content"].split("\n")
            for printed in self.outline(case["content"]):
                with self.subTest(case["name"], printed=printed):
                    start, marks, text = re.fullmatch(r"(\d+)-\d+: (#+) ?(.*)", printed).groups()
                    here, below = lines[int(start) - 1].lstrip("\ufeff"), (lines[int(start):] + [""])[0]
                    if here.lstrip().startswith("#"):
                        self.assertEqual(here.split()[0], marks)
                    else:
                        self.assertEqual(set(below), {"#": {"="}, "##": {"-"}}[marks])
                    self.assertIn(text, here)


if __name__ == "__main__":
    unittest.main()
