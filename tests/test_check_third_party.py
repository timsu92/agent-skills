import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import check_third_party as ctp  # noqa: E402

OLD = "a" * 40
NEW = "b" * 40
NEWER = "c" * 40
URL = "https://github.com/o/ext.git"


class FakeGh:
    """Records every write; reads come from the dicts set up by each test."""

    def __init__(self, heads=None, prs=None, compare_error=None, official=None, versions=None, skills=None,
                 status="ahead", foreign=False):
        self.status = status
        self.foreign = foreign
        self.comments: list[tuple[int, str]] = []
        self.heads = heads or {}
        self.prs = prs or {}  # branch -> (number, target)
        self.compare_error = compare_error
        self.official = official or {}
        self.versions = versions or {}
        self.skills = skills or {}
        self.pushed: list[tuple[str, dict[str, str]]] = []
        self.created: list[tuple[str, str, str]] = []
        self.edited: list[tuple[int, str, str]] = []

    def upstream_head(self, tp):
        return self.heads[tp.name]

    def compare(self, owner_repo, old, new):
        if self.compare_error:
            raise self.compare_error
        if self.status != "ahead":
            return {"status": self.status, "commits": [], "files": []}
        return {
            "status": "ahead",
            "commits": [{"sha": NEW, "commit": {"message": "Add printing\n\nLong body"}},
                        {"sha": NEWER, "commit": {"message": "Fix bug"}}],
            "files": [{"filename": "SKILL.md"}, {"filename": "kit/print.mjs"}],
        }

    def open_pr(self, branch):
        return self.prs.get(branch)

    def official_entry(self, name):
        return self.official[name]

    def plugin_version(self, owner_repo, sha):
        return self.versions[(owner_repo, sha)]

    def skill_names(self, owner_repo, sha):
        return self.skills[(owner_repo, sha)]

    def push_branch(self, branch, files, message):
        self.pushed.append((branch, files))

    def branch_has_foreign_commits(self, branch):
        return self.foreign

    def comment_pr(self, number, body):
        self.comments.append((number, body))

    def create_pr(self, branch, title, body):
        self.created.append((branch, title, body))

    def edit_pr(self, number, title, body):
        self.edited.append((number, title, body))


def make_repo(root: Path, tested: dict | None = None) -> Path:
    claude = {
        "name": "timsu92",
        "plugins": [
            {"name": "local", "source": "./plugins/local", "description": "x"},
            {"name": "ext", "description": "third party", "source": {"source": "url", "url": URL, "sha": OLD}},
        ],
    }
    (root / ".claude-plugin").mkdir(parents=True)
    (root / ".claude-plugin/marketplace.json").write_text(json.dumps(claude, indent=2) + "\n")
    (root / ".agents/plugins").mkdir(parents=True)
    (root / ".agents/plugins/marketplace.json").write_text(json.dumps({"name": "m", "plugins": []}) + "\n")
    (root / "tested-dependencies.json").write_text(json.dumps(tested or {}, indent=2) + "\n")
    skill = root / "plugins/local/skills/s/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("---\nname: s\ndescription: d\n---\nUse `superpowers:writing-plans` then `superpowers:gone`.\n")
    return root


class PureFunctionTests(unittest.TestCase):
    def test_find_third_party_skips_local(self):
        marketplace = {"plugins": [
            {"name": "local", "source": "./plugins/local"},
            {"name": "u1", "source": {"source": "url", "url": "https://github.com/o/r1.git", "sha": OLD}},
            {"name": "u2", "source": {"source": "url", "url": "https://github.com/o/r2", "sha": OLD}},
            {"name": "g", "source": {"source": "github", "repo": "o/r3", "sha": OLD}},
            {"name": "nosha", "source": {"source": "url", "url": "https://github.com/o/r4.git"}},
        ]}
        found = ctp.find_third_party(marketplace)
        self.assertEqual([(t.name, t.owner_repo, t.sha) for t in found],
                         [("u1", "o/r1", OLD), ("u2", "o/r2", OLD), ("g", "o/r3", OLD)])
        self.assertEqual(found[2].clone_url, "https://github.com/o/r3.git")

    def test_replace_sha_exactly_once(self):
        self.assertEqual(ctp.replace_sha(f'"sha": "{OLD}"', OLD, NEW), f'"sha": "{NEW}"')
        with self.assertRaises(ValueError):
            ctp.replace_sha("nothing here", OLD, NEW)
        with self.assertRaises(ValueError):
            ctp.replace_sha(f"{OLD} {OLD}", OLD, NEW)

    def test_branch_name(self):
        self.assertEqual(ctp.branch_name("anatomy"), "third-party/anatomy")

    def test_pr_body_has_compare_link_and_commits(self):
        tp = ctp.ThirdParty("ext", "o/ext", URL, OLD)
        body = ctp.render_pr_body(tp, NEW, FakeGh().compare("o/ext", OLD, NEW))
        self.assertIn(f"https://github.com/o/ext/compare/{OLD}...{NEW}", body)
        self.assertIn("bbbbbbb Add printing", body)
        self.assertNotIn("Long body", body)
        self.assertIn("ccccccc Fix bug", body)
        self.assertIn("kit/print.mjs", body)

    def test_major(self):
        self.assertEqual(ctp.major("7.0.2"), 7)
        self.assertEqual(ctp.major("v10.1"), 10)

    def test_dependency_needs_review(self):
        def dep(current):
            return ctp.Dependency("superpowers@claude-plugins-official", "7.0.2", current, "obra/superpowers", NEW)
        self.assertFalse(ctp.dependency_needs_review(dep("7.3.0")))
        self.assertTrue(ctp.dependency_needs_review(dep("8.0.0")))

    def test_missing_skill_refs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            self.assertEqual(ctp.missing_skill_refs(root / "plugins", "superpowers", {"writing-plans"}),
                             ["superpowers:gone"])


class RunTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = make_repo(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def run_main(self, gh, *extra):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return ctp.main(["--root", str(self.root), *extra], gh)


class ThirdPartyRunTests(RunTestCase):
    def test_up_to_date_does_nothing(self):
        gh = FakeGh(heads={"ext": OLD})
        self.assertEqual(self.run_main(gh), 0)
        self.assertEqual((gh.pushed, gh.created, gh.edited), ([], [], []))

    def test_new_commit_opens_pr(self):
        gh = FakeGh(heads={"ext": NEW})
        self.assertEqual(self.run_main(gh), 0)
        self.assertEqual(len(gh.created), 1)
        branch, files = gh.pushed[0]
        self.assertEqual(branch, "third-party/ext")
        self.assertEqual(list(files), [".claude-plugin/marketplace.json"])
        self.assertIn(NEW, files[".claude-plugin/marketplace.json"])
        self.assertNotIn(OLD, files[".claude-plugin/marketplace.json"])
        self.assertIn("bump ext to bbbbbbb", gh.created[0][1])

    def test_sha_replaced_in_every_marketplace_listing_it(self):
        codex = self.root / ".agents/plugins/marketplace.json"
        codex.write_text(json.dumps({"plugins": [{"name": "ext", "source": {"url": URL, "sha": OLD}}]}))
        gh = FakeGh(heads={"ext": NEW})
        self.run_main(gh)
        self.assertEqual(sorted(gh.pushed[0][1]), [".agents/plugins/marketplace.json", ".claude-plugin/marketplace.json"])

    def test_manual_page_pin_bumped_with_marketplace(self):
        page = self.root / "docs/manual/ext/index.md"
        page.parent.mkdir(parents=True)
        page.write_text(f"釘在 `{OLD}`。\n")
        gh = FakeGh(heads={"ext": NEW})
        self.run_main(gh)
        self.assertEqual(gh.pushed[0][1]["docs/manual/ext/index.md"], f"釘在 `{NEW}`。\n")

    def test_existing_pr_updated_not_duplicated(self):
        gh = FakeGh(heads={"ext": NEWER}, prs={"third-party/ext": (7, NEW)})
        self.assertEqual(self.run_main(gh), 0)
        self.assertEqual(len(gh.pushed), 1)
        self.assertIn(NEWER, gh.pushed[0][1][".claude-plugin/marketplace.json"])
        self.assertEqual(len(gh.edited), 1)
        self.assertEqual(gh.edited[0][0], 7)
        self.assertIn(f"compare/{OLD}...{NEWER}", gh.edited[0][2])
        self.assertEqual(gh.created, [])

    def test_existing_pr_already_current_is_noop(self):
        gh = FakeGh(heads={"ext": NEW}, prs={"third-party/ext": (7, NEW)})
        self.assertEqual(self.run_main(gh), 0)
        self.assertEqual((gh.pushed, gh.created, gh.edited), ([], [], []))

    def test_compare_failure_fails_run(self):
        gh = FakeGh(heads={"ext": NEW}, compare_error=RuntimeError("No common ancestor"))
        self.assertEqual(self.run_main(gh), 1)
        self.assertEqual((gh.pushed, gh.created, gh.edited), ([], [], []))

    def test_upstream_behind_pin_fails_run(self):
        gh = FakeGh(heads={"ext": NEW}, status="behind")
        self.assertEqual(self.run_main(gh), 1)
        self.assertEqual((gh.pushed, gh.created, gh.edited), ([], [], []))

    def test_upstream_diverged_fails_run(self):
        gh = FakeGh(heads={"ext": NEW}, status="diverged")
        self.assertEqual(self.run_main(gh), 1)
        self.assertEqual((gh.pushed, gh.created, gh.edited), ([], [], []))

    def test_manual_commits_on_pr_branch_are_not_overwritten(self):
        gh = FakeGh(heads={"ext": NEWER}, prs={"third-party/ext": (7, NEW)}, foreign=True)
        self.assertEqual(self.run_main(gh), 0)
        self.assertEqual((gh.pushed, gh.created, gh.edited), ([], [], []))
        self.assertEqual(len(gh.comments), 1)
        self.assertEqual(gh.comments[0][0], 7)
        self.assertIn(NEWER, gh.comments[0][1])

    def test_dry_run_writes_nothing(self):
        gh = FakeGh(heads={"ext": NEW})
        self.assertEqual(self.run_main(gh, "--dry-run"), 0)
        self.assertEqual((gh.pushed, gh.created, gh.edited), ([], [], []))

    def test_pr_body_carries_target_marker(self):
        gh = FakeGh(heads={"ext": NEW})
        self.run_main(gh)
        self.assertEqual(ctp.read_target(gh.created[0][2]), NEW)


class DependencyRunTests(RunTestCase):
    DEP = "superpowers@claude-plugins-official"

    def setUp(self):
        super().setUp()
        (self.root / "tested-dependencies.json").write_text(json.dumps({self.DEP: "7.0.2"}) + "\n")

    def gh(self, current, prs=None):
        return FakeGh(
            heads={"ext": OLD}, prs=prs,
            official={"superpowers": {"source": {"source": "url", "url": "https://github.com/obra/superpowers.git", "sha": NEW}}},
            versions={("obra/superpowers", NEW): current},
            skills={("obra/superpowers", NEW): {"writing-plans"}},
        )

    def test_dependency_minor_bump_ignored(self):
        gh = self.gh("7.3.0")
        self.assertEqual(self.run_main(gh), 0)
        self.assertEqual((gh.pushed, gh.created), ([], []))

    def test_dependency_major_bump_opens_pr(self):
        gh = self.gh("8.0.0")
        self.assertEqual(self.run_main(gh), 0)
        branch, files = gh.pushed[0]
        self.assertEqual(branch, "dependency/superpowers")
        self.assertEqual(json.loads(files["tested-dependencies.json"]), {self.DEP: "8.0.0"})
        title, body = gh.created[0][1], gh.created[0][2]
        self.assertIn("7.0.2 → 8.0.0", title)
        self.assertIn("https://github.com/obra/superpowers/compare/v7.0.2...v8.0.0", body)
        self.assertIn("superpowers:gone", body)

    def test_dependency_existing_pr_updated(self):
        gh = self.gh("9.0.0", prs={"dependency/superpowers": (3, "8.0.0")})
        self.run_main(gh)
        self.assertEqual(len(gh.edited), 1)
        self.assertEqual(gh.created, [])

    def test_dependency_existing_pr_current_is_noop(self):
        gh = self.gh("8.0.0", prs={"dependency/superpowers": (3, "8.0.0")})
        self.run_main(gh)
        self.assertEqual((gh.pushed, gh.created, gh.edited), ([], [], []))


if __name__ == "__main__":
    unittest.main()
