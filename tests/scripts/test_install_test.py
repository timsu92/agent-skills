"""Runs the real install_test.sh, with a fake `claude` that says every plugin is installed."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import check_third_party as ctp  # noqa: E402

LOG_SH = "skills/show-me-your-work/scripts/log.sh"
LOG_SH_TEXT = r"""#!/usr/bin/env bash
touch "$LOG_SH_RAN"
file=$1; shift
mkdir -p "$(dirname "$file")"
printf 'ts\tphase\tdecision\twhy\tevidence\tresult\n' >> "$file"
printf '%s\t%s\t%s\t%s\t%s\t%s\n' 2026-01-02T03:04:05Z "$@" >> "$file"
"""
FAKE_CLAUDE = r"""#!/usr/bin/env bash
case "$*" in
  "plugin list --json") cat "$FAKE_PLUGIN_LIST" ;;
  "plugin details anatomy@"*) echo "  Skills (1)  anatomy" ;;
  "plugin details "*)
    plugin=${3%@*}
    echo "  Skills (0)  $(ls "$FAKE_PLUGINS/$plugin/skills" | paste -sd, | sed 's/,/, /g')" ;;
esac
"""


class InstallTestTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        tmp = Path(self._tmp.name)
        self.root, upstream, self.installed, self.log_sh_ran = tmp / "repo", tmp / "upstream", tmp / "pstack", tmp / "ran"
        for name in ("scripts", "plugins", ".claude-plugin"):
            shutil.copytree(REPO / name, self.root / name)
        (self.root / "scripts/validate.py").write_text("")

        marketplace = json.loads((self.root / ctp.MARKETPLACE).read_text())
        source = next(p for p in marketplace["plugins"] if p["name"] == "pstack")["source"]
        folder = upstream / source["path"]
        texts = {LOG_SH: LOG_SH_TEXT, "docs/harness/claude-code.md": "names",
                 "skills/poteto-mode/playbooks/prototype.md": "steps"}
        for name in ctp.skill_users(ctp.skill_usage(self.root / "plugins", "pstack")):
            texts[f"skills/{name}/SKILL.md"] = name
        for name, text in texts.items():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_text(text)
        (folder / LOG_SH).chmod(0o755)
        shutil.copytree(folder, self.installed)

        def git(*args):
            return subprocess.run(["git", "-C", str(upstream), "-c", "user.name=t", "-c", "user.email=t@example.com",
                                   "-c", "commit.gpgsign=false", *args],
                                  check=True, capture_output=True, text=True).stdout.strip()

        git("init", "-q")
        git("config", "uploadpack.allowFilter", "true")
        git("add", "-A")
        git("commit", "-q", "-m", "start")
        source["sha"] = git("rev-parse", "HEAD")
        self.update = {ctp.MARKETPLACE: json.dumps(marketplace)}

        (tmp / "bin").mkdir()
        (tmp / "bin/claude").write_text(FAKE_CLAUDE)
        (tmp / "bin/claude").chmod(0o755)
        plugins = [{"id": f"{p['name']}@timsu92", "enabled": True, "installPath": str(self.installed)}
                   for p in marketplace["plugins"]]
        for name, group in ("superpowers", ""), ("mattpocock-skills", "engineering/"):
            # mattpocock-skills nests its skills, where only its manifest's list finds them.
            skills = [f"skills/{group}{skill}" for skill in ctp.skill_users(ctp.skill_usage(self.root / "plugins", name))]
            for skill in skills:
                (tmp / name / skill).mkdir(parents=True)
                (tmp / name / skill / "SKILL.md").write_text(skill)
            if group:
                (tmp / name / ".claude-plugin").mkdir()
                (tmp / name / ".claude-plugin/plugin.json").write_text(json.dumps({"skills": [f"./{s}" for s in skills]}))
            plugins.append({"id": f"{name}@claude-plugins-official", "enabled": True, "installPath": str(tmp / name)})
        self.superpowers, self.mattpocock = tmp / "superpowers", tmp / "mattpocock-skills"
        (tmp / "list.json").write_text(json.dumps(plugins))
        env = mock.patch.dict(os.environ, {
            "PATH": f"{tmp / 'bin'}:{os.environ['PATH']}", "CI": "true", "LOG_SH_RAN": str(self.log_sh_ran),
            "FAKE_PLUGIN_LIST": str(tmp / "list.json"), "FAKE_PLUGINS": str(self.root / "plugins"),
            # check_pstack.py fetches the pinned commit from GitHub; serve it from `upstream`.
            "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": f"url.{upstream.as_uri()}.insteadOf",
            "GIT_CONFIG_VALUE_0": source["url"]})
        env.start()
        self.addCleanup(env.stop)

    def test_the_weekly_check_does_not_run_the_new_log_sh(self):
        ok, log = ctp.verify(self.root, self.update)
        self.assertTrue(ok, log)
        self.assertIn("install_test: OK", log)
        self.assertFalse(self.log_sh_ran.exists())

    def test_the_weekly_check_still_compares_the_content(self):
        (self.installed / "docs/harness/claude-code.md").write_text("something else")
        ok, log = ctp.verify(self.root, self.update)
        self.assertFalse(ok)
        self.assertIn("docs/harness/claude-code.md", log)

    def test_a_plain_install_test_runs_log_sh(self):
        (self.root / ctp.MARKETPLACE).write_text(self.update[ctp.MARKETPLACE])
        result = subprocess.run(["bash", str(self.root / "scripts/install_test.sh"), str(self.root)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(self.log_sh_ran.exists())

    def test_a_dependency_without_a_skill_we_name_fails(self):
        for installed, skill in ((self.superpowers, "skills/systematic-debugging"),
                                 (self.mattpocock, "skills/engineering/to-spec")):
            with self.subTest(skill):
                shutil.move(installed / skill, installed / "gone")
                if installed == self.mattpocock:
                    manifest = installed / ".claude-plugin/plugin.json"
                    skills = json.loads(manifest.read_text())["skills"]
                    manifest.write_text(json.dumps({"skills": [s for s in skills if s != f"./{skill}"]}))
                ok, log = ctp.verify(self.root, self.update)
                self.assertFalse(ok, log)
                self.assertIn(f"{installed.name}:{Path(skill).name}: not in the installed version", log)
                shutil.move(installed / "gone", installed / skill)
                if installed == self.mattpocock:
                    manifest.write_text(json.dumps({"skills": skills}))


if __name__ == "__main__":
    unittest.main()
