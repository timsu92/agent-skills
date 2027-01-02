import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import check_pstack  # noqa: E402
from check_third_party import ThirdParty  # noqa: E402

FOLDER = "harness/pstack/claude-code"
LOG = "skills/show-me-your-work/scripts/log.sh"
PROTOTYPE = "skills/poteto-mode/playbooks/prototype.md"
LOG_SH = r"""#!/usr/bin/env bash
file=$1; shift
mkdir -p "$(dirname "$file")"
[ -s "$file" ] || printf 'ts\tphase\tdecision\twhy\tevidence\tresult\n' >> "$file"
printf '%s\t%s\t%s\t%s\t%s\t%s\n' 2026-01-02T03:04:05Z "$@" >> "$file"
"""


class PstackTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        tmp = Path(self._tmp.name)
        self.upstream, self.installed, self.ours = tmp / "upstream", tmp / "installed", tmp / "plugins"
        self.git("init", "-q", "-b", "main", str(self.upstream), repo=False)
        self.git("config", "uploadpack.allowFilter", "true")
        folder = self.upstream / FOLDER
        for name, text in {"skills/how/SKILL.md": "how", "agents/critic.md": "critic",
                           "docs/harness/claude-code.md": "names", PROTOTYPE: "steps", LOG: LOG_SH}.items():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_text(text)
        (folder / LOG).chmod(0o755)
        (self.upstream / "README.md").write_text("the rest of the repo")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "start")
        self.git("clone", "-q", str(self.upstream), str(tmp / "copy"), repo=False)
        (tmp / "copy" / FOLDER).rename(self.installed)
        self.name_in_our_skill("Follow `pstack:how`, then ask `pstack:critic`.")

    def git(self, *args, repo=True):
        where = ["-C", str(self.upstream)] if repo else []
        return subprocess.run(["git", *where, "-c", "user.name=t", "-c", "user.email=t@example.com",
                               "-c", "commit.gpgsign=false", *args],
                              check=True, capture_output=True, text=True).stdout.strip()

    def name_in_our_skill(self, text):
        skill = self.ours / "local/skills/s/SKILL.md"
        skill.parent.mkdir(parents=True, exist_ok=True)
        skill.write_text(text)

    def errors(self, **options):
        tp = ThirdParty("pstack", "o/mono", self.upstream.as_uri(), self.git("rev-parse", "HEAD"), path=FOLDER)
        return check_pstack.check(tp, self.ours, self.installed, **options)

    def assertError(self, needle):
        errors = self.errors()
        self.assertTrue(any(needle in e for e in errors), f"{needle!r} not in {errors}")

    def test_the_pinned_folder_passes(self):
        self.assertEqual(self.errors(), [])

    def test_another_commit_than_the_pinned_one(self):
        (self.upstream / FOLDER / "skills/how/SKILL.md").write_text("how, but newer")
        self.git("commit", "-q", "-a", "-m", "newer")
        self.assertError("skills/how/SKILL.md")

    def test_missing_and_extra_files(self):
        (self.installed / "agents/critic.md").rename(self.installed / "agents/other.md")
        self.assertError("agents/critic.md")
        self.assertError("agents/other.md")

    def test_files_claude_code_adds_do_not_count(self):
        (self.installed / ".in_use").mkdir()
        (self.installed / ".in_use/123").write_text("")
        self.assertEqual(self.errors(), [])

    def test_lost_execute_permission(self):
        (self.installed / LOG).chmod(0o644)
        self.assertError(LOG)

    def test_a_name_our_skills_use_that_is_gone(self):
        self.name_in_our_skill("Follow `pstack:how` and `pstack:gone`.")
        self.assertError("pstack:gone")
        self.assertFalse(any("pstack:how" in e for e in self.errors()))

    def test_a_skill_that_moved_deeper_is_gone_even_when_the_manifest_lists_it(self):
        for folder in (self.upstream / FOLDER, self.installed):
            (folder / "skills/deep").mkdir()
            (folder / "skills/how").rename(folder / "skills/deep/how")
            (folder / ".claude-plugin").mkdir()
            (folder / ".claude-plugin/plugin.json").write_text('{"skills": ["./skills/deep/how"]}')
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "nest a skill")
        self.assertEqual(self.errors(), ["pstack:how: not in this version, but local:s names it"])

    def test_the_page_that_maps_cursor_names_moved(self):
        page = self.installed / "docs/harness/claude-code.md"
        page.rename(page.with_name("claude.md"))
        self.assertError("docs/harness/claude-code.md: missing")

    def test_the_prototype_steps_moved_in_a_new_version(self):
        for folder in (self.upstream / FOLDER, self.installed):
            (folder / PROTOTYPE).rename(folder / "skills/poteto-mode/prototype.md")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "move a playbook")
        self.assertEqual(self.errors(), [f"{PROTOTYPE}: missing"])

    def test_log_sh_that_moved_is_found_without_running_it(self):
        for folder in (self.upstream / FOLDER, self.installed):
            (folder / LOG).rename(folder / "log.sh")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "move log.sh")
        self.assertEqual(self.errors(upstream_code=False), [f"{LOG}: missing"])

    def test_log_sh_that_writes_other_columns(self):
        for old, new in (("\\tresult\\n", "\\tstatus\\n"), ("'%s\\t%s\\t%s\\t%s\\t%s\\t%s\\n'", "'%s,%s,%s,%s,%s,%s\\n'"),
                         ("2026-01-02T03:04:05Z", "yesterday"), ('"$@"', '"$2" "$1" "$3" "$4" "$5"')):
            with self.subTest(new=new):
                self.assertIn(old, LOG_SH)
                for folder in (self.upstream / FOLDER, self.installed):
                    (folder / LOG).write_text(LOG_SH.replace(old, new))
                self.git("commit", "-q", "-a", "-m", "change the columns")
                self.assertError(f"{LOG}: expected")

    def test_log_sh_is_not_run_when_the_folder_differs_from_the_pinned_commit(self):
        ran = self.installed.parent / "ran"
        (self.installed / LOG).write_text(f"{LOG_SH}touch '{ran}'\n")
        errors = self.errors()
        self.assertFalse(ran.exists())
        self.assertEqual(errors[-1], f"{LOG}: not run, because the folder differs from the pinned commit")

    def test_log_sh_is_run_when_only_a_name_or_a_path_is_wrong(self):
        ran = self.installed.parent / "ran"
        for folder in (self.upstream / FOLDER, self.installed):
            (folder / LOG).write_text(f"{LOG_SH}touch '{ran}'\n")
            (folder / PROTOTYPE).rename(folder / "skills/poteto-mode/prototype.md")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "leave a mark and move a playbook")
        self.name_in_our_skill("Follow `pstack:gone`.")
        self.assertEqual(self.errors(), ["pstack:gone: not in this version, but local:s names it",
                                         f"{PROTOTYPE}: missing"])
        self.assertTrue(ran.exists())

    def test_the_command_line_needs_a_folder(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertNotEqual(check_pstack.main([str(self.installed / "nope")]), 0)


if __name__ == "__main__":
    unittest.main()
