"""The list of files that external-model.py --tool gemini puts in the agent file, with the fake `agy` and `bwrap`."""
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gemini_case import ListCase, Mounts, external_model


class ListTests(ListCase):
    def test_the_list_has_what_git_does_not_ignore(self):
        library = self.repository("inner/code.c", folder=self.tmp / "library")
        self.git("init", "-q")
        self.write("src/a.py", "src/deleted.py", "ignored.log", "nested/own.txt")
        (self.work / ".gitignore").write_text("*.log\n")
        (self.work / "link").symlink_to("src")
        self.git("submodule", "add", "-q", str(library), "vendor")
        self.git("add", "src", "link", ".gitignore")
        self.git("init", "-q", cwd=self.work / "nested")
        (self.work / "src/deleted.py").unlink()
        self.assertEqual(self.files(self.agent()), [".gitignore", ".gitmodules", "link", "nested/", "notes.txt", "src/a.py",
                                                    "vendor/inner/code.c"])
        self.write("src/ignored.log")
        self.assertEqual(self.files(self.agent(cd=self.work / "src")), ["a.py"])
        self.assertEqual(self.files(self.agent(cd=self.work / "vendor/inner")), ["code.c"])

    def test_a_linked_worktree_is_listed_though_its_data_is_elsewhere(self):
        library = self.repository("code.c", folder=self.tmp / "library")
        main = self.repository("inner/a.txt", folder=self.tmp / "main")
        (main / ".gitignore").write_text("*.log\n")
        self.git("add", "-A", cwd=main)
        self.git("submodule", "add", "-q", str(library), "vendor", cwd=main)
        self.git("commit", "-qm", "y", cwd=main)
        tree = self.home / "tree"
        self.git("worktree", "add", "-q", str(tree), "-b", "other", cwd=main)
        self.git("submodule", "update", "-q", "--init", cwd=tree)
        self.write("new.txt", "inner/new.txt", "x.log", "inner/x.log", folder=tree)
        self.assertEqual(self.files(self.agent(cd=tree)), [".gitignore", ".gitmodules", "inner/a.txt", "inner/new.txt", "new.txt",
                                                           "vendor/code.c"])
        self.assertEqual(self.files(self.agent(cd=tree / "inner")), ["a.txt", "new.txt"])
        self.assertEqual(self.files(self.agent(cd=tree / "vendor")), ["code.c"])

    def test_a_home_folder_that_is_a_repository_is_listed_as_git_does(self):
        self.git("init", "-q", cwd=self.home)
        (self.home / ".gitignore").write_text("*.log\n")
        self.write("x.log", "inner/a.txt")
        self.assertEqual(self.files(self.agent()), ["inner/a.txt", "notes.txt"])

    def test_what_the_user_told_git_to_ignore_everywhere_is_not_in_the_list(self):
        self.git("init", "-q")
        self.write("x.log")
        default, elsewhere, xdg = self.home / ".config/git/ignore", self.home / "my ignores", self.tmp / "xdg/git/ignore"
        chosen, included = "[core]\n\texcludesFile = ~/my ignores\n", self.home / "included"
        for name, file, config, env in (("default", default, "", {}), ("XDG_CONFIG_HOME", xdg, "", {"XDG_CONFIG_HOME": str(self.tmp / "xdg")}),
                                        ("excludesFile", elsewhere, chosen, {}), ("included", elsewhere, "[include]\n\tpath = included\n", {})):
            with self.subTest(name):
                included.write_text(chosen)
                (self.home / ".gitconfig").write_text(config)
                self.assertIn("x.log", self.files(self.agent(env=env)))
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text("*.log\n")
                self.assertEqual(self.files(self.agent(env=env)), ["notes.txt"])
                if name == "default":
                    (self.home / ".gitconfig").write_text("[core]\n\texcludesFile =\n")
                    self.assertIn("x.log", self.files(self.agent()), "turned off")
                (self.work / ".git/none").touch()
                self.git("config", "core.excludesFile", str(self.work / ".git/none"))
                self.assertIn("x.log", self.files(self.agent(env=env)), "the repository's own setting wins")
                self.git("config", "--unset", "core.excludesFile")
                file.unlink()

    def test_the_git_of_the_system_is_used_whatever_comes_first_on_the_path(self):
        self.git("init", "-q")
        self.write("x.log")
        (self.work / ".gitignore").write_text("*.log\n")
        (self.bin / "git").write_text("#!/bin/sh\nexit 1\n")
        (self.bin / "git").chmod(0o755)
        self.assertEqual(self.files(self.agent()), [".gitignore", "notes.txt"])

    def test_a_folder_that_git_knows_nothing_about_is_walked(self):
        self.write("a/b/c.txt", "ignored/x.txt")
        (self.work / "out").symlink_to(self.tmp)
        (self.work / "loop").symlink_to("loop")
        os.mkfifo(self.work / "pipe")
        (self.work / ".git").mkdir()
        self.write(".git/config")
        expected = ["a/b/c.txt", "ignored/x.txt", "notes.txt"]
        self.assertEqual(self.files(self.agent()), expected, "a broken repository")
        shutil.rmtree(self.work / ".git")
        self.assertEqual(self.files(self.agent()), expected, "no repository")
        for pointer in ("gitdir: %s" % self.tmp, "gitdir: /a\0b", "x"):
            (self.work / ".git").write_text(pointer)
            self.assertEqual(self.files(self.agent()), [".git", *expected], pointer)
        (self.work / ".git").unlink()
        self.git("init", "-q")
        (self.work / ".gitignore").write_text("ignored\n")
        with mock.patch.object(external_model, "GIT_PATH", str(self.bin)):
            self.assertEqual(self.files(self.agent()), [".gitignore", *expected], "no git")

    def test_a_list_that_is_empty_is_explained_and_names_no_ignored_file(self):
        self.write("ignored/x.txt")
        self.assertNotIn("The list is empty", self.agent())
        self.git("init", "-q")
        (self.work / ".gitignore").write_text("ignored\n")
        (self.work / "bare").mkdir()
        for name in ("ignored", "bare"):
            agent = self.agent(cd=self.work / name)
            self.assertEqual(self.files(agent), [])
            self.assertIn("The list is empty, because the folder has no files or git ignores all of them. Read the ones", agent)
            self.assertNotIn("x.txt", agent)

    def test_a_name_that_could_be_taken_for_something_else_is_quoted(self):
        names = ["a\nb.txt", ' lead.txt', '"q".txt', "trail ", "二 空格.txt", "a\u2028b", "---"]
        self.write(*names)
        with open(os.fsencode(self.work) + b"/caf\xe9.txt", "w"):
            pass
        for repository in (False, True):
            with self.subTest(repository=repository):
                if repository:
                    self.git("init", "-q")
                found = self.files(self.agent())
                self.assertEqual(sorted(json.loads(line) if line[0] == '"' else line for line in found),
                                 sorted([*names, "caf\ufffd.txt", "notes.txt"]))
                self.assertIn("二 空格.txt", found)
                self.assertEqual([line for line in found if line.splitlines() != [line]], [])

    def test_a_list_that_is_too_long_keeps_what_is_nearest_to_the_folder_and_says_so(self):
        self.write(*("deep/er/%s%04d.txt" % ("x" * 90, number) for number in range(600)), "top.txt", "area/near.txt", "zone/near.txt")
        self.assertNotIn("not complete", self.agent(cd=self.work / "zone"))
        for repository in (False, True):
            with self.subTest(repository=repository):
                if repository:
                    self.git("init", "-q")
                agent = self.agent()
                files = self.files(agent)
                self.assertIn("The list is not complete", agent)
                self.assertTrue({"top.txt", "area/near.txt", "zone/near.txt", "notes.txt"} < set(files), files[:5])
                self.assertLessEqual(len("\n".join(files).encode()), 50_000)
                self.assertGreater(len(files), 400)

    def test_a_list_that_takes_too_long_is_cut_and_says_so(self):
        with mock.patch.object(external_model, "FILE_LIST_TIMEOUT", -1):
            self.assertIn("The list is not complete", self.agent())
        self.git("init", "-q")
        (self.bin / "git").write_text("#!/bin/sh\nexec /bin/sleep 30\n")
        (self.bin / "git").chmod(0o755)
        with mock.patch.object(external_model, "FILE_LIST_TIMEOUT", 0.5), mock.patch.object(external_model, "GIT_PATH", str(self.bin)):
            self.assertEqual(self.files(self.agent()), ["notes.txt"], "a git that hangs")

    def program(self):
        """(a file that is there once the program ran, the program)"""
        ran, program = self.tmp / "ran", self.tmp / "program"
        program.write_text("#!/bin/sh\n: > '%s'\nexit 1\n" % ran)
        program.chmod(0o755)
        return ran, program

    def test_making_the_list_runs_no_file_system_monitor_and_changes_nothing(self):
        ran, program = self.program()
        library = self.repository("code.c", folder=self.tmp / "library")
        self.repository()
        self.git("submodule", "add", "-q", str(library), "vendor")
        for folder in (self.work, self.work / "vendor"):
            self.git("config", "core.fsmonitor", str(program), cwd=folder)
            self.git("status", cwd=folder)
            self.assertTrue(ran.exists(), "git runs nothing here, so the test shows nothing")
            ran.unlink()
        before = self.snapshot(self.work)
        self.assertEqual(self.files(self.agent()), [".gitmodules", "notes.txt", "vendor/code.c"])
        self.assertFalse(ran.exists())
        self.assertEqual(self.snapshot(self.work), before)

    def test_making_the_list_fetches_nothing(self):
        """In a partial clone with a sparse index, git needs the trees outside the sparse part to list the files. Without
        them it asks the server, or first the bundle that the repository's config names, and then runs a hook."""
        ran, program = self.program()
        origin, clone = self.repository("in/a.txt", "out/b.txt", folder=self.tmp / "origin"), self.tmp / "clone"
        self.git("config", "uploadpack.allowFilter", "true", cwd=origin)
        self.git("bundle", "create", "-q", str(self.tmp / "bundle"), "main", cwd=origin)
        self.git("clone", "-q", "--filter=tree:0", "--sparse", "file://%s" % origin, str(clone))
        self.git("sparse-checkout", "set", "--cone", "--sparse-index", "in", cwd=clone)
        missing = subprocess.run(["git", "rev-parse", "HEAD:out"], cwd=clone, capture_output=True, text=True, check=True).stdout.strip()
        packs = clone / ".git/objects/pack"
        for pack in [path.rename(self.tmp / path.name) for path in packs.iterdir()]:
            if pack.suffix == ".pack":
                with open(pack, "rb") as file:
                    subprocess.run(["git", "unpack-objects", "-q"], cwd=clone, stdin=file, check=True)
        (clone / ".git/objects" / missing[:2] / missing[2:]).unlink()
        for name, settings in (("server", {"remote.origin.url": "ext::%s" % program, "protocol.ext.allow": "always"}),
                               ("bundle", {"fetch.bundleURI": str(self.tmp / "bundle")})):
            with self.subTest(name):
                there, tried = (self.tmp / (name + end) for end in (" clone", " tried"))
                shutil.copytree(clone, there)
                shutil.copy(program, there / ".git/hooks/reference-transaction")
                for setting, value in settings.items():
                    self.git("config", setting, value, cwd=there)
                ran.unlink(missing_ok=True)
                shutil.copytree(there, tried)
                subprocess.run(["git", "ls-files"], cwd=tried, capture_output=True)
                self.assertTrue(ran.exists(), "git fetches nothing here, so the test shows nothing")
                ran.unlink()
                self.assertIn("in/a.txt", self.files(self.agent(cd=there)))
                self.assertFalse(ran.exists())

    def test_the_callers_git_variables_do_not_lead_to_another_repository(self):
        self.write("other.txt", folder=self.tmp / "other")
        self.git("init", "-q", cwd=self.tmp / "other")
        self.git("init", "-q")
        env = {"GIT_DIR": str(self.tmp / "other/.git"), "GIT_WORK_TREE": str(self.tmp / "other")}
        self.assertEqual(self.files(self.agent(env=env)), ["notes.txt"])


class AgentFileTests(ListCase):
    def test_the_model_gets_no_tool_but_the_one_that_reads_files(self):
        header = self.agent().split("---\n")[1]
        self.assertEqual(header.partition("tools:\n")[2], "  - read_file\n")
        self.assertIn("\nexcludeDefaultComponents: true\n", header)
        self.assertIn("\nmainAgent: true\n", header)
        name = header.partition("name: ")[2].partition("\n")[0]
        call = self.run_call(self.run_cli())
        self.assertIn("--agent=" + name, call["command"])
        self.assertIn(str(self.home / ".gemini/config/agents" / (name + ".md")), call["box"])

    def test_the_projects_instructions_are_named_only_when_there_are_any(self):
        self.assertNotIn(".md first", self.agent())
        for name in ("CLAUDE.md", "GEMINI.md", "AGENTS.md"):  # each wins over the ones before it
            self.write(name)
            self.assertIn("Read %s first" % (self.work / name), self.agent())

    def test_a_folder_reached_through_a_link_is_named_by_its_real_path_and_by_the_callers(self):
        link = self.tmp / "link"
        link.symlink_to(self.work)
        call = self.run_call(self.run_cli(argv=self.argv(cd=link)))
        self.assertIn("about the folder %s. The question may call it %s." % (self.work, link), call["agent"])
        self.assertTrue(Mounts(call["box"]).shows(self.work))
        self.assertNotIn("may call it", self.agent())
        previous = os.getcwd()
        self.addCleanup(os.chdir, previous)
        os.chdir(self.home)
        self.assertIn("about the folder %s." % self.work, self.agent(cd="work"))


if __name__ == "__main__":
    unittest.main()
