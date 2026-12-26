import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import check_third_party as ctp  # noqa: E402

OLD = "a" * 40
NEW = "b" * 40
NEWER = "c" * 40
URL = "https://github.com/o/ext.git"


class FakeGh:
    """Records every write; reads come from the dicts set up by each test."""

    def __init__(self, heads=None, prs=None, compare_error=None, official=None, versions=None, skills=None,
                 status="ahead", foreign=False, files=None, releases=None, failing=None):
        self.status = status
        self.foreign = foreign
        self.comments: list[tuple[int, str]] = []
        self.heads = heads or {}
        self.prs = prs or {}  # branch -> (number, target)
        self.compare_error = compare_error
        self.failing = failing  # owner_repo whose compare raises; None means every repo
        self.files = files or ["SKILL.md", "kit/print.mjs"]
        self.releases_by_repo = releases or {}
        self.official = official or {}
        self.versions = versions or {}
        self.skills = skills or {}
        self.pushed: list[tuple[str, dict[str, str]]] = []
        self.created: list[tuple[str, str, str]] = []
        self.edited: list[tuple[int, str, str]] = []

    def upstream_head(self, tp):
        return self.heads[tp.name]

    def compare(self, owner_repo, old, new):
        if self.compare_error and self.failing in (None, owner_repo):
            raise self.compare_error
        if self.status != "ahead":
            return {"status": self.status, "commits": [], "files": []}
        return {
            "status": "ahead",
            "commits": [{"sha": NEW, "commit": {"message": "Add printing\n\nLong body"}},
                        {"sha": NEWER, "commit": {"message": "Fix bug"}}],
            "files": [{"filename": f} for f in self.files],
        }

    def open_pr(self, branch):
        return self.prs.get(branch)

    def official_entry(self, name):
        return self.official[name]

    def plugin_version(self, owner_repo, sha):
        return self.versions[(owner_repo, sha)]

    def skill_paths(self, owner_repo, sha):
        return self.skills[(owner_repo, sha)]

    def releases(self, owner_repo):
        return self.releases_by_repo.get(owner_repo, [])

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
            {"name": "rel", "source": {"source": "url", "url": "https://github.com/o/r5.git", "ref": "v1"}},
        ]}
        found = ctp.find_third_party(marketplace)
        self.assertEqual([(t.name, t.owner_repo, t.sha, t.ref) for t in found],
                         [("u1", "o/r1", OLD, None), ("u2", "o/r2", OLD, None), ("g", "o/r3", OLD, None),
                          ("rel", "o/r5", None, "v1")])
        self.assertEqual(found[2].clone_url, "https://github.com/o/r3.git")

    def test_replace_once(self):
        self.assertEqual(ctp.replace_once(f'"sha": "{OLD}"', OLD, NEW), f'"sha": "{NEW}"')
        with self.assertRaises(ValueError):
            ctp.replace_once("nothing here", OLD, NEW)
        with self.assertRaises(ValueError):
            ctp.replace_once(f"{OLD} {OLD}", OLD, NEW)

    def test_branch_name(self):
        self.assertEqual(ctp.branch_name("anatomy"), "third-party/anatomy")

    def test_pr_body_has_compare_link_and_commits(self):
        tp = ctp.ThirdParty("ext", "o/ext", URL, OLD)
        body = ctp.render_pr_body(tp, OLD, NEW, FakeGh().compare("o/ext", OLD, NEW), [])
        self.assertIn(f"https://github.com/o/ext/compare/{OLD}...{NEW}", body)
        self.assertIn("bbbbbbb Add printing", body)
        self.assertNotIn("Long body", body)
        self.assertIn("ccccccc Fix bug", body)
        self.assertIn("kit/print.mjs", body)

    def test_major(self):
        self.assertEqual(ctp.major("7.0.2"), 7)
        self.assertEqual(ctp.major("v10.1"), 10)

    def test_releases_in_range_follow_compare_commits(self):
        releases = [{"tag": "v2", "sha": NEWER, "body": "", "url": "u2"},
                    {"tag": "v1", "sha": OLD, "body": "", "url": "u1"}]
        compare = FakeGh().compare("o/ext", OLD, NEWER)
        self.assertEqual([r["tag"] for r in ctp.releases_in(compare, releases)], ["v2"])

    def test_release_notes_quote_body_and_silence_mentions(self):
        lines = ctp.render_release_notes([{"tag": "v2", "sha": NEW, "body": "Thanks @alice\nmore", "url": "u"}])
        text = "\n".join(lines)
        self.assertIn("<summary>v2</summary>", text)
        self.assertIn("> more", text)
        self.assertNotIn("@alice", text)
        self.assertIn("alice", text)

    def test_release_notes_truncate_long_body(self):
        text = "\n".join(ctp.render_release_notes([{"tag": "v2", "sha": NEW, "body": "x" * 10000, "url": "u"}]))
        self.assertLess(len(text), 5000)
        self.assertIn("已截斷", text)

    def test_skill_usage_maps_our_skills_to_dependency_skills(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_repo(Path(tmp))
            self.assertEqual(ctp.skill_usage(root / "plugins", "superpowers"),
                             {"local:s": {"writing-plans", "gone"}})

    def test_latest_release_skips_prereleases(self):
        releases = [{"tag": "v3-rc1", "sha": NEWER, "prerelease": True}, {"tag": "v2", "sha": NEW}]
        self.assertEqual(ctp.latest_release(releases)["tag"], "v2")
        self.assertIsNone(ctp.latest_release([{"tag": "v3-rc1", "sha": NEWER, "prerelease": True}]))

    def test_is_major_bump(self):
        self.assertTrue(ctp.is_major_bump("v1.1.0", "v2.0.0"))
        self.assertFalse(ctp.is_major_bump("v1.1.0", "v1.2.0"))
        self.assertFalse(ctp.is_major_bump("nightly", "v2.0.0"))

    def test_skill_change(self):
        compare = {"files": [{"filename": "skills/engineering/tdd/SKILL.md"}]}
        paths = {"tdd": "skills/engineering/tdd", "grill": "skills/grill"}
        self.assertEqual(ctp.skill_change("tdd", paths, compare), "有修改")
        self.assertEqual(ctp.skill_change("grill", paths, compare), "沒有修改")
        self.assertEqual(ctp.skill_change("gone", paths, compare), "新版沒有這個 skill")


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

    def test_compare_failure_fails_run_but_checks_other_entries(self):
        mkt = self.root / ".claude-plugin/marketplace.json"
        data = json.loads(mkt.read_text())
        data["plugins"].insert(1, {"name": "ext0", "source": {"source": "url", "url": "https://github.com/o/ext0.git",
                                                             "sha": NEWER}})
        mkt.write_text(json.dumps(data, indent=2) + "\n")
        gh = FakeGh(heads={"ext0": NEW, "ext": NEW}, compare_error=RuntimeError("No common ancestor"),
                    failing="o/ext0")
        self.assertEqual(self.run_main(gh), 1)
        self.assertEqual([b for b, _ in gh.pushed], ["third-party/ext"])
        self.assertEqual(len(gh.created), 1)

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

    def test_third_party_pr_lists_release_notes(self):
        gh = FakeGh(heads={"ext": NEW}, releases={"o/ext": [{"tag": "v1.1.0", "sha": NEW, "body": "New dial", "url": "u"}]})
        self.run_main(gh)
        self.assertIn("<summary>v1.1.0</summary>", gh.created[0][2])
        self.assertIn("> New dial", gh.created[0][2])

    def test_pr_body_carries_target_marker(self):
        gh = FakeGh(heads={"ext": NEW})
        self.run_main(gh)
        self.assertEqual(ctp.read_target(gh.created[0][2]), NEW)


class ReleaseTrackingTests(RunTestCase):
    """An entry with `ref` follows upstream releases."""

    def setUp(self):
        super().setUp()
        mkt = self.root / ".claude-plugin/marketplace.json"
        data = json.loads(mkt.read_text())
        data["plugins"][1]["source"] = {"source": "url", "url": URL, "ref": "v1.1.0"}
        mkt.write_text(json.dumps(data, indent=2) + "\n")

    def releases(self, *items):
        return {"o/ext": [{"tag": tag, "sha": sha, "body": f"notes {tag}", "url": "u"} for tag, sha in items]}

    def test_new_release_opens_pr_bumping_ref(self):
        gh = FakeGh(heads={"ext": "f" * 40}, releases=self.releases(("v1.2.0", NEWER), ("v1.1.0", OLD)))
        self.assertEqual(self.run_main(gh), 0)
        written = json.loads(gh.pushed[0][1][".claude-plugin/marketplace.json"])
        self.assertEqual(written["plugins"][1]["source"], {"source": "url", "url": URL, "ref": "v1.2.0"})
        title, body = gh.created[0][1], gh.created[0][2]
        self.assertIn("bump ext to v1.2.0", title)
        self.assertNotIn("major", title)
        self.assertIn(f"compare/{OLD}...{NEWER}", body)
        self.assertEqual(ctp.read_target(body), "v1.2.0")

    def test_release_major_bump_warns(self):
        gh = FakeGh(releases=self.releases(("v2.0.0", NEWER), ("v1.1.0", OLD)))
        self.run_main(gh)
        self.assertIn("(major)", gh.created[0][1])
        self.assertIn("[!WARNING]", gh.created[0][2])

    def test_prerelease_is_not_proposed(self):
        releases = {"o/ext": [{"tag": "v2.0.0-rc1", "sha": NEWER, "prerelease": True},
                              {"tag": "v1.1.0", "sha": OLD}]}
        gh = FakeGh(releases=releases)
        self.assertEqual(self.run_main(gh), 0)
        self.assertEqual(gh.created, [])

    def test_at_latest_release_does_nothing(self):
        gh = FakeGh(releases=self.releases(("v1.1.0", OLD)))
        self.assertEqual(self.run_main(gh), 0)
        self.assertEqual(gh.created, [])

    def test_latest_release_behind_ref_waits(self):
        gh = FakeGh(releases=self.releases(("v1.0.9", NEW), ("v1.1.0", OLD)), status="behind")
        self.assertEqual(self.run_main(gh), 0)
        self.assertEqual((gh.pushed, gh.created, gh.edited), ([], [], []))

    def test_release_diverged_fails_run(self):
        gh = FakeGh(releases=self.releases(("v1.2.0", NEW), ("v1.1.0", OLD)), status="diverged")
        self.assertEqual(self.run_main(gh), 1)
        self.assertEqual(gh.created, [])

    def test_ref_that_is_not_a_release_fails_run(self):
        gh = FakeGh(releases=self.releases(("v1.2.0", NEWER)))
        self.assertEqual(self.run_main(gh), 1)
        self.assertEqual(gh.created, [])

    def test_upstream_without_releases_fails_run(self):
        gh = FakeGh(heads={"ext": NEW})  # a sha entry would open a PR here
        self.assertEqual(self.run_main(gh), 1)


class TrackCommandTests(RunTestCase):
    def source(self):
        return json.loads((self.root / ".claude-plugin/marketplace.json").read_text())["plugins"][1]["source"]

    def test_track_follows_latest_release_when_upstream_has_one(self):
        gh = FakeGh(releases={"o/ext": [{"tag": "v1-rc", "sha": NEWER, "prerelease": True},
                                        {"tag": "v1", "sha": NEW}]})
        self.assertEqual(self.run_main(gh, "--track", "ext"), 0)
        self.assertEqual(self.source(), {"source": "url", "url": URL, "ref": "v1"})

    def test_track_pins_branch_head_without_releases(self):
        gh = FakeGh(heads={"ext": NEWER})
        self.assertEqual(self.run_main(gh, "--track", "ext"), 0)
        self.assertEqual(self.source(), {"source": "url", "url": URL, "sha": NEWER})

    def test_track_pins_a_new_entry_that_only_has_a_url(self):
        mkt = self.root / ".claude-plugin/marketplace.json"
        data = json.loads(mkt.read_text())
        data["plugins"][1]["source"] = {"source": "url", "url": URL}
        mkt.write_text(json.dumps(data, indent=2) + "\n")
        self.assertEqual(self.run_main(FakeGh(heads={"ext": NEWER}), "--track", "ext"), 0)
        self.assertEqual(self.source(), {"source": "url", "url": URL, "sha": NEWER})

    def test_track_unknown_name_fails(self):
        self.assertEqual(self.run_main(FakeGh(), "--track", "nope"), 1)


class DependencyRunTests(RunTestCase):
    DEP = "superpowers@claude-plugins-official"

    def setUp(self):
        super().setUp()
        (self.root / "tested-dependencies.json").write_text(
            json.dumps({self.DEP: {"version": "7.0.2", "sha": OLD}}) + "\n")

    def gh(self, current, sha=NEW, prs=None, **kw):
        return FakeGh(
            heads={"ext": OLD}, prs=prs,
            official={"superpowers": {"source": {"source": "url", "url": "https://github.com/obra/superpowers.git", "sha": sha}}},
            versions={("obra/superpowers", sha): current},
            skills={("obra/superpowers", sha): {"writing-plans": "skills/writing-plans", "brainstorming": "skills/brainstorming"}},
            files=["skills/writing-plans/SKILL.md"], **kw,
        )

    def test_dependency_at_tested_commit_does_nothing(self):
        gh = self.gh("7.0.2", sha=OLD)
        self.assertEqual(self.run_main(gh), 0)
        self.assertEqual((gh.pushed, gh.created), ([], []))

    def test_dependency_minor_update_opens_pr(self):
        gh = self.gh("7.1.0")
        self.assertEqual(self.run_main(gh), 0)
        branch, files = gh.pushed[0]
        self.assertEqual(branch, "dependency/superpowers")
        self.assertEqual(json.loads(files["tested-dependencies.json"]), {self.DEP: {"version": "7.1.0", "sha": NEW}})
        title, body = gh.created[0][1], gh.created[0][2]
        self.assertIn("7.0.2 → 7.1.0", title)
        self.assertNotIn("major", title)
        self.assertNotIn("[!WARNING]", body)
        self.assertIn(f"https://github.com/obra/superpowers/compare/{OLD}...{NEW}", body)

    def test_dependency_major_update_warns(self):
        gh = self.gh("8.0.0")
        self.run_main(gh)
        title, body = gh.created[0][1], gh.created[0][2]
        self.assertIn("7.0.2 → 8.0.0 (major)", title)
        self.assertIn("[!WARNING]", body)

    def test_dependency_pr_lists_every_skill_we_use(self):
        gh = self.gh("7.1.0")
        self.run_main(gh)
        body = gh.created[0][2]
        self.assertIn("| `superpowers:gone` | 新版沒有這個 skill | `local:s` |", body)
        self.assertIn("| `superpowers:writing-plans` | 有修改 | `local:s` |", body)
        self.assertLess(body.index("superpowers:gone"), body.index("superpowers:writing-plans"))
        self.assertNotIn("superpowers:brainstorming", body)

    def test_dependency_pr_lists_release_notes(self):
        gh = self.gh("7.1.0", releases={"obra/superpowers": [
            {"tag": "v7.1.0", "sha": NEWER, "body": "Faster plans", "url": "u"},
            {"tag": "v7.0.2", "sha": OLD, "body": "Old news", "url": "u"}]})
        self.run_main(gh)
        body = gh.created[0][2]
        self.assertIn("> Faster plans", body)
        self.assertNotIn("Old news", body)

    def test_dependency_same_version_new_commit_opens_pr(self):
        gh = self.gh("7.0.2")
        self.run_main(gh)
        self.assertIn(f"7.0.2 → {NEW[:7]}", gh.created[0][1])
        self.assertIn(f"7.0.2 之後的 commit `{NEW[:7]}`", gh.created[0][2])

    def test_dependency_diverged_fails_run(self):
        gh = self.gh("7.1.0", status="diverged")
        self.assertEqual(self.run_main(gh), 1)
        self.assertEqual(gh.created, [])

    def test_dependency_existing_pr_updated(self):
        gh = self.gh("9.0.0", sha=NEWER, prs={"dependency/superpowers": (3, NEW)})
        self.run_main(gh)
        self.assertEqual(len(gh.edited), 1)
        self.assertEqual(gh.created, [])

    def test_dependency_existing_pr_current_is_noop(self):
        gh = self.gh("8.0.0", prs={"dependency/superpowers": (3, NEW)})
        self.run_main(gh)
        self.assertEqual((gh.pushed, gh.created, gh.edited), ([], [], []))


if __name__ == "__main__":
    unittest.main()
