import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import validate  # noqa: E402


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def write_json(path: Path, data: dict) -> None:
    write(path, json.dumps(data, indent=2) + "\n")


def read_json(path: Path) -> dict:
    return json.loads(path.read_text())


def skill_md(name: str, body: str = "Body.\n") -> str:
    return f"---\nname: {name}\ndescription: Does {name} things.\n---\n\n{body}"


def quiet_main(argv: list[str]) -> int:
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return validate.main(argv)


def make_repo(root: Path) -> Path:
    """A minimal valid marketplace: plugin `p` with skills `a` and `b`."""
    write_json(root / ".claude-plugin/marketplace.json", {
        "name": "agent-skills",
        "owner": {"name": "timsu92"},
        "plugins": [
            {"name": "p", "source": "./plugins/p", "description": "D"},
            {"name": "ext", "description": "third party",
             "source": {"source": "url", "url": "https://github.com/o/ext.git", "sha": "a" * 40}},
        ],
    })
    write_json(root / "plugins/p/.claude-plugin/plugin.json", {"name": "p", "version": "0.1.0", "description": "D"})
    write(root / "plugins/p/skills/a/SKILL.md", skill_md("a", "See [rules](../b/readability.md#sec).\n"))
    write(root / "plugins/p/skills/b/SKILL.md", skill_md("b"))
    write(root / "plugins/p/skills/b/readability.md", "# Rules\n")
    return root


class RepoTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = make_repo(Path(self._tmp.name))
        self.claude_mkt = self.root / ".claude-plugin/marketplace.json"
        self.plugin = self.root / "plugins/p"

    def tearDown(self):
        self._tmp.cleanup()

    def errors(self) -> list[str]:
        return validate.validate(self.root)

    def assertError(self, needle: str):
        errs = self.errors()
        self.assertTrue(any(needle in e for e in errs), f"{needle!r} not in {errs}")

    def assertNoErrors(self):
        self.assertEqual(self.errors(), [])

    def edit_json(self, path: Path, fn) -> None:
        data = read_json(path)
        fn(data)
        write_json(path, data)


class MarketplaceTests(RepoTestCase):
    def test_valid_repo_passes(self):
        self.assertEqual(quiet_main(["--root", str(self.root)]), 0)

    def test_marketplace_lists_missing_plugin(self):
        self.edit_json(self.claude_mkt, lambda d: d["plugins"].append(
            {"name": "ghost", "source": "./plugins/ghost", "description": "x"}))
        self.assertError("ghost")

    def test_local_source_must_start_with_dot_slash(self):
        self.edit_json(self.claude_mkt, lambda d: d["plugins"][0].update(source="plugins/p"))
        self.assertError("./")

    def test_marketplace_entry_has_version(self):
        self.edit_json(self.claude_mkt, lambda d: d["plugins"][0].update(version="0.1.0"))
        self.assertError("version")

    def test_marketplace_description_must_match_manifest(self):
        self.edit_json(self.claude_mkt, lambda d: d["plugins"][0].update(description="other"))
        self.assertError("description")

    def test_main_returns_1_on_error(self):
        self.edit_json(self.claude_mkt, lambda d: d["plugins"][0].update(source="plugins/p"))
        self.assertEqual(quiet_main(["--root", str(self.root)]), 1)

    def test_codex_marketplace_must_not_come_back(self):
        write_json(self.root / ".agents/plugins/marketplace.json", {"name": "x", "plugins": []})
        self.assertError(".agents/plugins/marketplace.json: remove it")


class ThirdPartySourceTests(RepoTestCase):
    def ext(self, **source):
        def edit(d):
            d["plugins"][1]["source"] = {"source": "url", "url": "https://github.com/o/ext.git", **source}
        self.edit_json(self.claude_mkt, edit)

    def test_ref_only_passes(self):
        self.ext(ref="v1.1.0")
        self.assertNoErrors()

    def test_ref_and_sha_together(self):
        self.ext(ref="v1.1.0", sha="a" * 40)
        self.assertError("plugin 'ext': set either ref (follow releases) or sha (follow the branch), not both")

    def test_neither_ref_nor_sha(self):
        self.ext()
        self.assertError("plugin 'ext': set either ref (follow releases) or sha (follow the branch)")

    def test_short_sha(self):
        self.ext(sha="abc1234")
        self.assertError("plugin 'ext': sha must be a full 40-character commit")


class SubdirSourceTests(RepoTestCase):
    def ext(self, **source):
        def edit(d):
            fields = {"source": "git-subdir", "url": "https://github.com/o/mono.git", "path": "tools/ext", **source}
            d["plugins"][1]["source"] = {k: v for k, v in fields.items() if v is not None}
        self.edit_json(self.claude_mkt, edit)

    def test_pinned_folder_passes(self):
        for pin in ({"sha": "a" * 40}, {"ref": "v1.1.0"}):
            with self.subTest(pin=pin):
                self.ext(**pin)
                self.assertNoErrors()

    def test_exactly_one_of_ref_and_sha(self):
        self.ext(ref="v1.1.0", sha="a" * 40)
        self.assertError("plugin 'ext': set either ref (follow releases) or sha (follow the branch), not both")
        self.ext()
        self.assertError("plugin 'ext': set either ref (follow releases) or sha (follow the branch)")

    def test_path_must_name_a_folder_inside_the_repo(self):
        for path in (None, "", ".", "/tools/ext", "../ext", "tools/../ext", "./tools/ext", "tools/ext/"):
            with self.subTest(path=path):
                self.ext(sha="a" * 40, path=path)
                self.assertError("plugin 'ext': path must be a folder inside the repo")

    def test_url_the_weekly_check_cannot_follow(self):
        for url in (None, "o/mono", "git@github.com:o/mono.git", "https://gitlab.com/o/mono.git"):
            with self.subTest(url=url):
                self.ext(sha="a" * 40, url=url)
                self.assertError("plugin 'ext': url must be https://github.com/<owner>/<repo>.git")

    def test_path_on_a_whole_repo_source(self):
        self.ext(source="url", sha="a" * 40)
        self.assertError("plugin 'ext': path needs source git-subdir")


class ManifestTests(RepoTestCase):
    def test_manifest_name_must_match_dir(self):
        self.edit_json(self.plugin / ".claude-plugin/plugin.json", lambda d: d.update(name="q"))
        self.assertError("q")

    def test_manifest_requires_version(self):
        self.edit_json(self.plugin / ".claude-plugin/plugin.json", lambda d: d.pop("version"))
        self.assertError("version")

    def test_manifest_requires_description(self):
        self.edit_json(self.plugin / ".claude-plugin/plugin.json", lambda d: d.pop("description"))
        self.assertError("description")

    def test_second_manifest_must_not_come_back(self):
        for rel in ("plugin.json", ".codex-plugin/plugin.json"):
            write_json(self.plugin / rel, {"name": "p", "version": "0.1.0", "description": "D"})
        self.assertError("plugins/p/plugin.json: remove it")
        self.assertError("plugins/p/.codex-plugin/plugin.json: remove it")


class SkillTests(RepoTestCase):
    def test_skill_missing_description(self):
        write(self.plugin / "skills/b/SKILL.md", "---\nname: b\n---\nBody\n")
        self.assertError("description")

    def test_skill_missing_skill_md(self):
        (self.plugin / "skills/b/SKILL.md").unlink()
        self.assertError("SKILL.md")

    def test_skill_name_must_match_dir(self):
        write(self.plugin / "skills/b/SKILL.md", skill_md("c"))
        self.assertError("name")

    def test_folded_description_counts(self):
        write(self.plugin / "skills/b/SKILL.md",
              "---\nname: b\ndescription: >\n  Folded text\n  over two lines.\n---\nBody\n")
        self.assertNoErrors()


class LinkTests(RepoTestCase):
    def test_relative_link_to_sibling_skill_passes(self):
        self.assertNoErrors()

    def test_broken_relative_link(self):
        write(self.plugin / "skills/b/SKILL.md", skill_md("b", "See [x](nope.md).\n"))
        self.assertError("nope.md")

    def test_links_in_code_are_ignored(self):
        body = ("```\n[a](missing.md) and [[missing]]\n```\n\n"
                "````markdown\n```\n[c](gone.md)\n```\n````\n\n"
                "Inline `[b](missing.md)` and `[[nodiscard]]`.\n")
        write(self.plugin / "skills/b/SKILL.md", skill_md("b", body))
        self.assertNoErrors()

    def test_external_and_anchor_links_ignored(self):
        body = "[w](https://example.com/x.md) [m](mailto:a@b) [h](#top)\n"
        write(self.plugin / "skills/b/SKILL.md", skill_md("b", body))
        self.assertNoErrors()

    def test_broken_wikilink(self):
        write(self.plugin / "skills/b/SKILL.md", skill_md("b", "See [[missing]].\n"))
        self.assertError("missing")

    def test_wikilink_with_heading_and_alias(self):
        write(self.plugin / "skills/b/note.md", "# h\n")
        write(self.plugin / "skills/b/SKILL.md", skill_md("b", "See [[note#h|alias]].\n"))
        self.assertNoErrors()


class SiblingRefTests(RepoTestCase):
    def test_bare_sibling_reference(self):
        write(self.plugin / "skills/a/SKILL.md", skill_md("a", "Then run `b`.\n"))
        self.assertError("p:b")

    def test_prefixed_sibling_reference_passes(self):
        write(self.plugin / "skills/a/SKILL.md", skill_md("a", "Then run `p:b`, or `/p:b`.\n"))
        self.assertNoErrors()

    def test_bare_sibling_slash_command(self):
        write(self.plugin / "skills/a/SKILL.md", skill_md("a", "Ask the user to run /b now.\n"))
        self.assertError("p:b")

    def test_slash_inside_path_is_not_a_command(self):
        write(self.plugin / "skills/a/SKILL.md", skill_md("a", "Read docs/b and /b-other and ../b/x.\n"))
        self.assertNoErrors()

    def test_frontmatter_name_is_not_a_reference(self):
        self.assertNoErrors()


class InstallPathTests(RepoTestCase):
    def test_home_path_forbidden(self):
        write(self.plugin / "skills/b/SKILL.md", skill_md("b", "Run /home/tim/x.py\n"))
        self.assertError("/home/")

    def test_claude_skills_path_forbidden(self):
        write(self.plugin / "skills/b/SKILL.md", skill_md("b", "Run `~/.claude/skills/b/x.py`\n"))
        self.assertError("~/.claude/skills")


class VersionBumpTests(RepoTestCase):
    def git(self, *args: str) -> None:
        subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)

    def setUp(self):
        super().setUp()
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init")

    def bump(self, version: str) -> None:
        self.edit_json(self.plugin / ".claude-plugin/plugin.json", lambda d: d.update(version=version))

    def test_version_not_bumped(self):
        write(self.plugin / "skills/b/SKILL.md", skill_md("b", "Changed.\n"))
        errs = validate.check_version_bumped(self.root, "HEAD")
        self.assertTrue(any(e.startswith("plugins/p:") and "version is still 0.1.0" in e for e in errs), errs)

    def test_untracked_new_file_needs_bump(self):
        write(self.plugin / "skills/b/extra.md", "new\n")
        self.assertTrue(validate.check_version_bumped(self.root, "HEAD"))

    def test_unknown_base_ref_is_an_error(self):
        write(self.plugin / "skills/b/SKILL.md", skill_md("b", "Changed.\n"))
        errs = validate.check_version_bumped(self.root, "orgin/mian")
        self.assertTrue(any("orgin/mian" in e for e in errs), errs)

    def test_version_bumped_passes(self):
        write(self.plugin / "skills/b/SKILL.md", skill_md("b", "Changed.\n"))
        self.bump("0.2.0")
        self.assertEqual(validate.check_version_bumped(self.root, "HEAD"), [])

    def test_unrelated_change_needs_no_bump(self):
        write(self.root / "README.md", "changed\n")
        self.assertEqual(validate.check_version_bumped(self.root, "HEAD"), [])

    def test_new_plugin_needs_no_bump(self):
        write_json(self.root / "plugins/q/.claude-plugin/plugin.json",
                   {"name": "q", "version": "0.1.0", "description": "Q"})
        self.assertEqual(validate.check_version_bumped(self.root, "HEAD"), [])

    def test_main_accepts_base(self):
        write(self.plugin / "skills/b/SKILL.md", skill_md("b", "Changed.\n"))
        self.assertEqual(quiet_main(["--root", str(self.root), "--base", "HEAD"]), 1)


class NamedSkillTests(RepoTestCase):
    def name(self, where: str, text: str) -> list[str]:
        write(self.root / where, text)
        return validate.check_named_skills(self.root)

    def test_a_skill_that_is_named_but_gone_fails_with_its_line(self):
        errors = self.name("plugins/p/skills/a/SKILL.md", skill_md("a", "Read `p:b`.\n\nRun `/p:gone` first.\n"))
        self.assertEqual(errors, ["plugins/p/skills/a/SKILL.md:8: names p:gone, which plugins/p does not have"])

    def test_skills_agents_and_nested_skills_of_the_manifest_list_are_there(self):
        write(self.root / "plugins/p/agents/helper.md", skill_md("helper"))
        write(self.root / "plugins/p/skills/group/deep/SKILL.md", skill_md("deep"))
        manifest = self.plugin / ".claude-plugin/plugin.json"
        write_json(manifest, read_json(manifest) | {"skills": ["./skills/group/deep"]})
        self.assertEqual(self.name("plugins/p/skills/b/readability.md", "p:a p:helper p:deep\n"), [])

    def test_the_other_plugins_of_this_repo_are_checked_too(self):
        write_json(self.root / "plugins/q/.claude-plugin/plugin.json", {"name": "q", "version": "0.1.0", "description": "D"})
        self.assertEqual(self.name("plugins/p/skills/b/readability.md", "q:gone\n"),
                         ["plugins/p/skills/b/readability.md:1: names q:gone, which plugins/q does not have"])

    def test_names_of_other_plugins_and_words_that_only_end_like_ours_are_left_alone(self):
        self.assertEqual(self.name("plugins/p/skills/b/readability.md", "ext:gone, help:gone, p: a, `p:<skill>`\n"), [])

    def test_only_the_upgrade_notes_may_use_a_former_name(self):
        with mock.patch.dict(validate.FORMER_NAMES, {"p:old": "plugins/p/skills/b/"}):
            self.assertEqual(self.name("plugins/p/skills/b/readability.md", "p:old is now p:a\n"), [])
            errors = self.name("plugins/p/skills/a/SKILL.md", skill_md("a", "p:old\n"))
        self.assertEqual(errors, ["plugins/p/skills/a/SKILL.md:6: names p:old, which plugins/p does not have"])

    def test_the_command_reports_it(self):
        write(self.root / "plugins/p/skills/b/readability.md", "p:gone\n")
        self.assertEqual(quiet_main(["--root", str(self.root)]), 1)


class DependencyMatrixTests(RepoTestCase):
    """docs/manual/dependencies.md carries, between two markers, a table per
    dependency of which of our skills name which of its skills, the same
    reading the weekly PR uses."""

    PAGE = "docs/manual/dependencies.md"
    BEGIN = "<!-- BEGIN usage tables: generated by scripts/validate.py -->"
    END = "<!-- END usage tables -->"
    TABLES = (
        "### dep\n"
        "\n"
        "| `dep` 的 skill | 我們用到它的 skill |\n"
        "|---|---|\n"
        "| `dep:build` | [`p:a`](p/a.md#維護注意) |\n"
        "| `dep:test` | [`p:a`](p/a.md#維護注意)、`p:b` |\n"
    )

    def setUp(self):
        super().setUp()
        self.set_dependencies(["dep@market"])
        write(self.plugin / "skills/a/SKILL.md",
              skill_md("a", "Use `dep:test`, then dep:build.\n"))
        write(self.plugin / "skills/b/SKILL.md", skill_md("b", "Run dep:test.\n"))
        write(self.root / "docs/manual/p/a.md", "# a\n\n## 維護注意\n")  # b has no page yet

    def set_dependencies(self, deps) -> None:
        self.edit_json(self.plugin / ".claude-plugin/plugin.json", lambda m: m.update(dependencies=deps))

    def write_page(self, tables: str) -> None:
        write(self.root / self.PAGE,
              f"# 依賴\n\n## 升級矩陣\n\n{self.BEGIN}\n\n{tables}\n{self.END}\n\nMore text.\n")

    def page_errors(self) -> list[str]:
        return [e for e in self.errors() if e.startswith(self.PAGE)]

    def test_matching_tables_pass(self):
        self.write_page(self.TABLES)
        self.assertNoErrors()

    def test_missing_page_is_reported(self):
        self.assertError(self.PAGE)

    def test_stale_table_is_reported_with_the_tables_to_paste(self):
        self.write_page(self.TABLES.replace("、`p:b`", ""))
        errs = self.page_errors()
        self.assertEqual(len(errs), 1, errs)
        self.assertIn(self.TABLES, errs[0])

    def test_an_extra_row_is_reported(self):
        self.write_page(self.TABLES + "| `dep:gone` | `p:a` |\n")
        self.assertEqual(len(self.page_errors()), 1)

    def test_a_table_for_a_dependency_no_longer_declared_is_reported(self):
        self.write_page(self.TABLES + "\n### old\n\n| `old` 的 skill | 我們用到它的 skill |\n|---|---|\n")
        self.assertEqual(len(self.page_errors()), 1)

    def test_missing_markers_are_reported(self):
        write(self.root / self.PAGE, f"# 依賴\n\n{self.TABLES}")
        errs = self.page_errors()
        self.assertEqual(len(errs), 1, errs)
        self.assertIn(self.BEGIN, errs[0])

    def test_a_dependency_no_skill_names_says_so_like_the_pr(self):
        self.set_dependencies(["dep@market", "idle@market"])
        self.write_page(self.TABLES + "\n### idle\n\n我們的 skill 都沒有直接引用它。\n")
        self.assertNoErrors()

    def test_a_dependency_from_this_marketplace_gets_a_table_too(self):
        self.set_dependencies(["ext"])
        write(self.plugin / "skills/a/SKILL.md", skill_md("a", "Read ext:how, then follow ext:why.\n"))
        write(self.plugin / "skills/b/SKILL.md", skill_md("b", "Follow ext:why.\n"))
        tables = (
            "### ext\n"
            "\n"
            "| `ext` 的 skill | 我們用到它的 skill |\n"
            "|---|---|\n"
            "| `ext:how` | [`p:a`](p/a.md#維護注意) |\n"
            "| `ext:why` | [`p:a`](p/a.md#維護注意)、`p:b` |\n")
        self.write_page(tables)
        self.assertNoErrors()
        self.write_page(tables.replace("、`p:b`", ""))
        self.assertEqual(len(self.page_errors()), 1)

    def test_a_plugin_level_file_links_the_plugin_page(self):
        write(self.plugin / "README.md", "Needs dep:build.\n")
        write(self.root / "docs/manual/p/index.md", "# p\n\n## 維護注意\n")
        self.write_page(self.TABLES.replace("| [`p:a`](p/a.md#維護注意) |\n",
                                            "| [`p`](p/index.md#維護注意)、[`p:a`](p/a.md#維護注意) |\n"))
        self.assertNoErrors()

    def test_malformed_dependencies_are_reported(self):
        for deps in ("dep@market", [{"name": "dep"}]):
            with self.subTest(deps=deps):
                self.set_dependencies(deps)
                self.assertError("plugins/p/.claude-plugin/plugin.json: dependencies must be a list of")

    def test_plugins_without_dependencies_need_no_page(self):
        self.edit_json(self.plugin / ".claude-plugin/plugin.json", lambda m: m.pop("dependencies"))
        self.assertNoErrors()

if __name__ == "__main__":
    unittest.main()
