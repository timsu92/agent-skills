import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
FAKES = HERE / "fakes"
SCRIPT = HERE.parents[2] / "plugins/doc-formats/skills/writing-for-humans/review-draft.py"
PAGE = """# Report

intro

## One

first section

## Two

second section, 解譯器

### Two point one

deeper

```bash
# not a heading
```

## Three

third section

## Four

fourth section
"""


class ReviewCase(unittest.TestCase):
    """Runs the script as the writing agent does, with fake `codex` and `agy` first on PATH."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.draft = self.dir / "page.md"
        self.draft.write_text(PAGE)
        self.log = self.dir / "calls.jsonl"
        self.config = self.dir / "claude"
        self.config.mkdir()
        self.temp = self.dir / "temp"
        self.temp.mkdir()

    def path_with(self, *names):
        """A PATH where only these fakes and python3 are found."""
        bin_dir = Path(tempfile.mkdtemp(dir=self.dir))
        for name in names:
            (bin_dir / name).symlink_to(FAKES / "codex")
        (bin_dir / "python3").symlink_to(shutil.which("python3") or sys.executable)
        return str(bin_dir)

    def run_script(self, *argv, installed=("codex", "agy"), env=None, **fakes):
        environ = {"PATH": self.path_with(*installed), "FAKE_LOG": str(self.log), "HOME": str(self.dir),
                   "CLAUDE_CONFIG_DIR": str(self.config), "TMPDIR": str(self.temp), "PYTHONUTF8": "1", **(env or {})}
        for name, todo in fakes.items():
            environ["FAKE_" + name.upper()] = json.dumps(todo)
        return subprocess.run([sys.executable, str(SCRIPT), *argv], env=environ, capture_output=True, text=True, timeout=60)

    def review(self, *options, kind="document", draft=None, **more):
        return self.run_script("review", str(draft or self.draft), "--kind", kind, "--reader", "修過計組的助教",
                               "--authors", "1", *options, **more)

    def calls(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []

    def assertStatus(self, done, status):
        self.assertEqual((done.returncode, done.stdout.splitlines()[:1]), (0, [status]), done.stderr)


class ReviewTests(ReviewCase):
    def test_the_draft_gets_the_edits_and_the_report_and_the_diff_are_printed(self):
        done = self.review(codex={"replace": [["解譯器", "直譯器"]], "report": "已直接改：\n- 譯名\n\n交回作者：\n1. [讀不懂]「x」\n"})
        self.assertStatus(done, "ok codex")
        self.assertEqual(self.draft.read_text(), PAGE.replace("解譯器", "直譯器"))
        for expected in ("1. [讀不懂]「x」", "-second section, 解譯器", "+second section, 直譯器"):
            self.assertIn(expected, done.stdout)

    def test_the_reviewer_sees_only_the_draft_in_an_empty_folder(self):
        self.review()
        call, = self.calls()
        self.assertEqual((call["files"], call["draft"]), (["draft.md"], PAGE))
        self.assertNotIn(str(self.dir / "page.md"), call["prompt"])
        self.assertEqual(os.listdir(self.temp), [])

    def test_the_prompt_says_what_the_draft_is_and_who_reads_it(self):
        self.review("--authors", "3")
        prompt = self.calls()[0]["prompt"]
        self.assertIn("修過計組的助教", prompt)
        self.assertIn("3 個人", prompt)
        self.assertNotRegex(prompt, r"\{\w+\}")

    def test_teaching_rules_are_only_for_a_teaching_draft(self):
        teaching = (SCRIPT.parent / "teaching.md").read_text().strip()
        for kind in ("teaching", "teaching-narration", "document", "slides", "narration"):
            self.review(kind=kind)
        with_it = [teaching in call["prompt"] for call in self.calls()]
        self.assertEqual(with_it, [True, True, False, False, False])
        rules = (SCRIPT.parent / "rules.md").read_text().strip()
        self.assertTrue(all(rules in call["prompt"] for call in self.calls()))

    def test_links_between_sections_are_only_for_text_that_is_read_as_a_page(self):
        kinds = {"teaching": True, "document": True, "teaching-narration": False, "narration": False, "slides": False}
        for kind in kinds:
            self.review(kind=kind)
        self.assertEqual(["連到標題的連結" in call["prompt"] for call in self.calls()], list(kinds.values()))

    def test_the_users_own_writing_sections_are_read_at_run_time(self):
        self.review()
        (self.config / "CLAUDE.md").write_text(
            "## 寫作\n\n- my rule\n\n## 寫文件：讀者\n\n- my doc rule\n\n```\n## 寫作 in code\n```\n\n## 等待\n\n- unrelated\n")
        self.review()
        without, prompt = (call["prompt"] for call in self.calls())
        self.assertNotIn("my rule", without)
        self.assertIn("- my rule", prompt)
        self.assertIn("- my doc rule", prompt)
        self.assertNotIn("unrelated", prompt)


class ScopeTests(ReviewCase):
    def test_a_section_comes_with_its_neighbours_and_the_whole_outline(self):
        self.review("--section", "9")
        prompt = self.calls()[0]["prompt"]
        self.assertIn("第 9 到 20 行", prompt)       # Two with its subsection
        self.assertIn("第 5 到 24 行", prompt)       # from One to the end of Three
        self.assertIn("5: ## One\n9: ## Two\n13: ### Two point one\n21: ## Three\n25: ## Four", prompt)

    def test_the_first_and_last_sections_have_one_neighbour(self):
        self.review("--section", "1")
        self.review("--section", "25")
        first, last = (call["prompt"] for call in self.calls())
        self.assertIn("第 1 到 27 行", first)
        self.assertIn("第 21 到 27 行", last)

    def test_characters_that_only_look_like_line_ends_do_not_shift_the_numbers(self):
        self.draft.write_text(PAGE.replace("intro", "in\u2028tro\f"))
        (self.config / "CLAUDE.md").write_text("a\u2028b\n\n## 寫作\n\n- my rule\n\n## 其他\n\n- unrelated\n")
        self.review("--section", "25")
        prompt = self.calls()[0]["prompt"]
        self.assertIn("第 25 到 27 行", prompt)
        self.assertIn("- my rule", prompt)
        self.assertNotIn("unrelated", prompt)

    def test_a_line_without_a_heading_is_a_usage_error(self):
        for option in ("--section", "--frozen"):
            done = self.review(option, "10")
            self.assertEqual(done.returncode, 2)
            self.assertIn("10", done.stderr)
        self.assertEqual(self.calls(), [])

    def test_a_draft_that_is_not_markdown_has_no_outline(self):
        script = self.dir / "voice.txt"
        script.write_text("# 旁白\n")
        self.review(kind="narration", draft=script)
        call, = self.calls()
        self.assertEqual(call["files"], ["draft.txt"])
        self.assertNotIn("1: # 旁白", call["prompt"])


class KeepingTheDraftSafeTests(ReviewCase):
    def test_nothing_is_written_when_a_frozen_section_was_edited(self):
        done = self.review("--frozen", "9", codex={"replace": [["解譯器", "直譯器"]]})
        self.assertStatus(done, "ok codex")
        self.assertEqual(self.draft.read_text(), PAGE)
        self.assertIn("沒有寫回", done.stdout)
        self.assertIn("第 9 到 20 行", self.calls()[0]["prompt"])

    def test_edits_at_the_edges_of_a_frozen_section_count_too(self):
        edits = {"end of its last line": ["third section", "third section, more"],
                 "a paragraph after it": ["third section\n", "third section\n\nadded\n"],
                 "spaces at the end of its last line": ["third section", "third section  "],
                 "spaces before its heading": ["## Three", " ## Three"],
                 "its heading level": ["## Three", "### Three"],
                 "its heading text": ["## Three", "## Three more"]}
        for name, edit in edits.items():
            with self.subTest(name):
                done = self.review("--frozen", "21", codex={"replace": [edit]})
                self.assertStatus(done, "ok codex")
                self.assertEqual(self.draft.read_text(), PAGE)

    def test_an_identical_section_elsewhere_does_not_stand_in_for_the_frozen_one(self):
        page = "# A\n\n## Note\n\nsame\n\n## B\n\n## Note\n\nsame\n"
        self.draft.write_text(page)
        done = self.review("--frozen", "3", codex={"replace": [["same\n\n## B", "changed\n\n## B"]]})
        self.assertStatus(done, "ok codex")
        self.assertEqual(self.draft.read_text(), page)

    def test_naming_a_frozen_section_twice_changes_nothing(self):
        self.review("--frozen", "9", "--frozen", "9", codex={"replace": [["intro", "opening"]]})
        self.assertEqual(self.draft.read_text(), PAGE.replace("intro", "opening"))

    def test_edits_outside_the_frozen_section_are_written(self):
        self.review("--frozen", "9", codex={"replace": [["intro", "intro\n\nmore"]]})
        self.assertEqual(self.draft.read_text(), PAGE.replace("intro", "intro\n\nmore"))

    def test_report_only_never_writes(self):
        done = self.review("--report-only", codex={"replace": [["解譯器", "直譯器"]]})
        self.assertStatus(done, "ok codex")
        self.assertEqual(self.draft.read_text(), PAGE)

    def test_a_draft_that_changed_meanwhile_is_not_overwritten(self):
        done = self.review(codex={"replace": [["解譯器", "直譯器"]], "touch": [str(self.draft), "newer"]})
        self.assertEqual(self.draft.read_text(), "newer")
        self.assertIn("沒有寫回", done.stdout)
        kept = re.search(r"^改過的稿子：(.+)$", done.stdout, re.M)
        self.assertIn("直譯器", Path(kept[1]).read_text())


class FallbackTests(ReviewCase):
    def names(self):
        return [call["name"] for call in self.calls()]

    def test_the_rounds_take_turns(self):
        for n in "123":
            self.review("--round", n)
        self.assertEqual(self.names(), ["codex", "agy", "codex"])

    def test_the_other_one_steps_in(self):
        self.assertStatus(self.review(installed=("agy",)), "ok agy")
        self.assertStatus(self.review("--round", "2", installed=("codex",)), "ok codex")

    def test_a_reviewer_that_fails_leaves_nothing_behind_for_the_next(self):
        broken = {"exit": 1}, {"report": ""}, {"report": "I could not read it"}, {"delete": True}, {"stderr": "bwrap: No permissions\n"}
        for todo in broken:
            with self.subTest(todo):
                self.log.unlink(missing_ok=True)
                done = self.review(codex={"replace": [["解譯器", "壞掉"]], **todo})
                self.assertStatus(done, "ok agy")
                self.assertEqual([c["draft"] for c in self.calls()], [PAGE, PAGE])
                self.assertEqual(self.draft.read_text(), PAGE)
                self.assertIn("codex", done.stderr)

    def test_a_reviewer_that_hangs_is_stopped(self):
        done = self.review(env={"REVIEW_DRAFT_TIMEOUT": "1"}, codex={"sleep": 30})
        self.assertStatus(done, "ok agy")

    def test_the_status_stays_the_first_line_when_both_streams_go_to_one_file(self):
        for installed, status in ((("agy",), "ok agy"), ((), "unavailable")):
            environ = {"PATH": self.path_with(*installed), "FAKE_LOG": str(self.log), "HOME": str(self.dir),
                       "CLAUDE_CONFIG_DIR": str(self.config), "TMPDIR": str(self.temp)}
            done = subprocess.run([sys.executable, str(SCRIPT), "review", str(self.draft), "--kind", "document",
                                   "--reader", "x", "--authors", "1"], env=environ, text=True, timeout=60,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            self.assertEqual(done.stdout.splitlines()[0], status)
            self.assertIn("codex: not installed", done.stdout)

    def test_an_empty_or_missing_copy_from_a_subagent_never_replaces_the_draft(self):
        for spoil in (lambda copy: copy.write_text(""), Path.unlink):
            done = self.review(installed=())
            workspace = Path(re.search(r"^workspace：(.+)$", done.stdout, re.M)[1])
            (workspace / "report.md").write_text("交回作者：\n無\n")
            spoil(workspace / "room" / "draft.md")
            done = self.run_script("collect", str(workspace))
            self.assertEqual(done.returncode, 2, done.stderr)
            self.assertNotIn("Traceback", done.stderr)
            self.assertEqual(self.draft.read_text(), PAGE)

    def test_codex_is_not_started_inside_codex(self):
        self.assertStatus(self.review(env={"CODEX_THREAD_ID": "x"}), "ok agy")
        self.assertEqual(self.names(), ["agy"])

    def test_without_either_a_subagent_gets_the_same_prompt_and_collect_finishes(self):
        self.review("--section", "9")
        done = self.review("--section", "9", installed=())
        self.assertStatus(done, "unavailable")
        workspace = Path(re.search(r"^workspace：(.+)$", done.stdout, re.M)[1])
        self.assertEqual((workspace / "prompt.md").read_text(), self.calls()[0]["prompt"])
        self.assertEqual(self.draft.read_text(), PAGE)

        room = workspace / "room"
        self.assertEqual(os.listdir(room), ["draft.md"])
        (room / "draft.md").write_text(PAGE.replace("解譯器", "直譯器"))
        early = self.run_script("collect", str(workspace))
        self.assertEqual(early.returncode, 2)          # no report yet
        self.assertEqual(self.draft.read_text(), PAGE)

        (workspace / "report.md").write_text("已直接改：\n- 譯名\n\n交回作者：\n無\n")
        done = self.run_script("collect", str(workspace))
        self.assertStatus(done, "ok subagent")
        self.assertIn("+second section, 直譯器", done.stdout)
        self.assertEqual(self.draft.read_text(), PAGE.replace("解譯器", "直譯器"))
        self.assertFalse(workspace.exists())


if __name__ == "__main__":
    unittest.main()
