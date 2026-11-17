import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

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
    write_json(root / ".agents/plugins/marketplace.json", {
        "name": "agent-skills",
        "interface": {"displayName": "Agent Skills"},
        "plugins": [{
            "name": "p",
            "source": {"source": "local", "path": "./plugins/p"},
            "policy": {"installation": "AVAILABLE", "authentication": "ON_USE"},
            "category": "Productivity",
        }],
    })
    manifest = {"name": "p", "version": "0.1.0", "description": "D"}
    write_json(root / "plugins/p/plugin.json",
               {"$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json", **manifest})
    write_json(root / "plugins/p/.claude-plugin/plugin.json", manifest)
    write(root / "plugins/p/skills/a/SKILL.md", skill_md("a", "See [rules](../b/readability.md#sec).\n"))
    write(root / "plugins/p/skills/b/SKILL.md", skill_md("b"))
    write(root / "plugins/p/skills/b/readability.md", "# Rules\n")
    write(root / "docs/manual/ext/index.md", f"Pinned at `{'a' * 40}`.\n")
    write_json(root / "third-party.json", {"ext": "branch"})
    return root


class RepoTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = make_repo(Path(self._tmp.name))
        self.claude_mkt = self.root / ".claude-plugin/marketplace.json"
        self.codex_mkt = self.root / ".agents/plugins/marketplace.json"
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

    def test_codex_entry_missing_policy(self):
        self.edit_json(self.codex_mkt, lambda d: d["plugins"][0]["policy"].pop("authentication"))
        self.assertError("policy.authentication")

    def test_codex_entry_missing_category(self):
        self.edit_json(self.codex_mkt, lambda d: d["plugins"][0].pop("category"))
        self.assertError("category")

    def test_codex_source_path_must_start_with_dot_slash(self):
        self.edit_json(self.codex_mkt, lambda d: d["plugins"][0]["source"].update(path="plugins/p"))
        self.assertError("./")

    def test_codex_source_path_escapes_root(self):
        self.edit_json(self.codex_mkt, lambda d: d["plugins"][0]["source"].update(path="./../p"))
        self.assertTrue(self.errors())

    def test_marketplace_lists_missing_plugin(self):
        self.edit_json(self.claude_mkt, lambda d: d["plugins"].append(
            {"name": "ghost", "source": "./plugins/ghost", "description": "x"}))
        self.assertError("ghost")

    def test_local_plugins_differ_between_marketplaces(self):
        self.edit_json(self.codex_mkt, lambda d: d.update(plugins=[]))
        self.assertError("p")

    def test_marketplace_entry_has_version(self):
        self.edit_json(self.claude_mkt, lambda d: d["plugins"][0].update(version="0.1.0"))
        self.assertError("version")

    def test_marketplace_description_must_match_manifest(self):
        self.edit_json(self.claude_mkt, lambda d: d["plugins"][0].update(description="other"))
        self.assertError("description")

    def test_main_returns_1_on_error(self):
        self.edit_json(self.codex_mkt, lambda d: d["plugins"][0].pop("category"))
        self.assertEqual(quiet_main(["--root", str(self.root)]), 1)


class ManualPinTests(RepoTestCase):
    def test_third_party_without_manual_page(self):
        (self.root / "docs/manual/ext/index.md").unlink()
        self.assertError("docs/manual/ext/index.md: missing")

    def test_manual_page_states_other_commit(self):
        write(self.root / "docs/manual/ext/index.md", f"Pinned at `{'b' * 40}`.\n")
        self.assertError(f"docs/manual/ext/index.md: does not state the pinned commit {'a' * 40}")

    def test_manual_page_states_commit_twice(self):
        write(self.root / "docs/manual/ext/index.md", f"`{'a' * 40}` and again `{'a' * 40}`.\n")
        self.assertError("docs/manual/ext/index.md: states the pinned commit 2 times")

    def test_codex_third_party_pin_must_match_claude(self):
        self.edit_json(self.codex_mkt, lambda d: d["plugins"].append({
            "name": "ext", "category": "Productivity",
            "source": {"source": "url", "url": "https://github.com/o/ext.git", "sha": "b" * 40},
            "policy": {"installation": "AVAILABLE", "authentication": "ON_USE"}}))
        self.assertError(f".agents/plugins/marketplace.json: plugin 'ext' is pinned to {'b' * 40}")

    def test_codex_third_party_pin_matching_claude_passes(self):
        self.edit_json(self.codex_mkt, lambda d: d["plugins"].append({
            "name": "ext", "category": "Productivity",
            "source": {"source": "url", "url": "https://github.com/o/ext.git", "sha": "a" * 40},
            "policy": {"installation": "AVAILABLE", "authentication": "ON_USE"}}))
        self.assertNoErrors()

class TrackingTests(RepoTestCase):
    def test_third_party_without_tracking_mode(self):
        write_json(self.root / "third-party.json", {})
        self.assertError("third-party.json: no tracking mode for 'ext'; run python3 scripts/check_third_party.py --track ext")

    def test_missing_tracking_file(self):
        (self.root / "third-party.json").unlink()
        self.assertError("third-party.json: no tracking mode for 'ext'")

    def test_invalid_tracking_mode(self):
        write_json(self.root / "third-party.json", {"ext": "tag"})
        self.assertError("third-party.json: 'ext' must track 'release' or 'branch'")

    def test_tracking_entry_without_third_party(self):
        write_json(self.root / "third-party.json", {"ext": "branch", "gone": "release"})
        self.assertError("third-party.json: 'gone' is not a third-party entry")


class ManifestTests(RepoTestCase):
    def test_manifest_version_mismatch(self):
        self.edit_json(self.plugin / "plugin.json", lambda d: d.update(version="0.2.0"))
        self.assertError("version")

    def test_manifest_description_mismatch(self):
        self.edit_json(self.plugin / ".claude-plugin/plugin.json", lambda d: d.update(description="E"))
        self.assertError("description")

    def test_manifest_name_mismatch(self):
        self.edit_json(self.plugin / "plugin.json", lambda d: d.update(name="q"))
        self.assertError("name")

    def test_codex_manifest_included_when_present(self):
        write_json(self.plugin / ".codex-plugin/plugin.json",
                   {"name": "p", "version": "9.9.9", "description": "D"})
        self.assertError("version")

    def test_manifest_name_must_match_dir(self):
        for rel in ("plugin.json", ".claude-plugin/plugin.json"):
            self.edit_json(self.plugin / rel, lambda d: d.update(name="q"))
        self.assertError("q")

    def test_manifest_requires_version(self):
        for rel in ("plugin.json", ".claude-plugin/plugin.json"):
            self.edit_json(self.plugin / rel, lambda d: d.pop("version"))
        self.assertError("version")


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
        for rel in ("plugin.json", ".claude-plugin/plugin.json"):
            self.edit_json(self.plugin / rel, lambda d: d.update(version=version))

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


if __name__ == "__main__":
    unittest.main()
