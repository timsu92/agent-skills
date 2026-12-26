import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "plugins/problem-router/skills/problem-router/worktree-leftovers.sh"
ENV = {
    "PATH": os.environ["PATH"], "HOME": "/nonexistent", "LC_ALL": "C",
    "GIT_AUTHOR_NAME": "x", "GIT_AUTHOR_EMAIL": "x@example.com",
    "GIT_COMMITTER_NAME": "x", "GIT_COMMITTER_EMAIL": "x@example.com",
    # Cloning a submodule from a folder is off by default.
    "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "protocol.file.allow", "GIT_CONFIG_VALUE_0": "always",
}


def git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], env=ENV, check=True, capture_output=True, text=True).stdout


def commit(repo, message):
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", message)


class WorktreeLeftoversTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)
        git(self.tmp, "init", "-q", "--bare", "-b", "main", "lib.git")
        git(self.tmp, "init", "-q", "-b", "main", "lib")
        lib = self.tmp / "lib"
        (lib / "lib.txt").write_text("1\n")
        (lib / ".gitignore").write_text("*.log\n")
        commit(lib, "lib")
        git(lib, "push", "-q", str(self.tmp / "lib.git"), "main")
        git(self.tmp, "init", "-q", "-b", "main", "repo")
        self.repo = self.tmp / "repo"
        (self.repo / ".gitignore").write_text(".env\nnode_modules/\n")
        git(self.repo, "submodule", "--quiet", "add", str(self.tmp / "lib.git"), "lib")
        commit(self.repo, "first")

    def worktree(self, init=True):
        path = self.tmp / "work tree"
        git(self.repo, "worktree", "add", "-q", str(path), "-b", "ticket/1")
        if init:
            git(path, "submodule", "--quiet", "update", "--init")
        return path

    def check(self, path):
        return subprocess.run(["bash", str(SCRIPT), str(path)], env=ENV, capture_output=True, text=True)

    def assert_nothing(self, path):
        result = self.check(path)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def assert_lists(self, path, text):
        result = self.check(path)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(text, result.stdout)

    def test_prints_nothing_for_an_untouched_worktree(self):
        self.assert_nothing(self.worktree())

    def test_prints_nothing_when_the_submodule_was_never_initialised(self):
        self.assert_nothing(self.worktree(init=False))

    def test_prints_nothing_in_a_repo_without_submodules(self):
        git(self.tmp, "init", "-q", "-b", "main", "plain")
        plain = self.tmp / "plain"
        (plain / "a.txt").write_text("a\n")
        commit(plain, "first")
        git(plain, "worktree", "add", "-q", str(self.tmp / "w"), "-b", "ticket/2")
        self.assert_nothing(self.tmp / "w")

    def test_lists_uncommitted_and_ignored_files(self):
        work = self.worktree()
        (work / "new.txt").write_text("x\n")
        (work / ".env").write_text("x\n")
        self.assert_lists(work, "?? new.txt")
        self.assert_lists(work, "!! .env")

    def test_lists_untracked_files_even_when_git_is_told_not_to_show_them(self):
        work = self.worktree()
        for folder in (work, work / "lib"):
            git(folder, "config", "status.showUntrackedFiles", "no")
            (folder / "new.txt").write_text("x\n")
        self.assertEqual(self.check(work).stdout.splitlines(), ["?? new.txt", "lib: ?? new.txt"])

    def test_lists_commits_first_and_ignored_files_last(self):
        git(self.repo, "submodule", "--quiet", "add", str(self.tmp / "lib.git"), "a lib")
        commit(self.repo, "add a lib")
        work = self.worktree()
        (work / "a lib/run.log").write_text("x\n")
        (work / "lib/lib.txt").write_text("2\n")
        commit(work / "lib", "fix: !! only here")
        (work / ".env").write_text("x\n")
        (work / "lib/run.log").write_text("x\n")
        (work / "lib/new.txt").write_text("x\n")
        lines = self.check(work).stdout.splitlines()
        self.assertIn("only here", lines[0])
        self.assertEqual(sorted(lines[-3:]), ["!! .env", "a lib: !! run.log", "lib: !! run.log"])
        self.assertIn("lib: ?? new.txt", lines)

    def test_lists_a_commit_of_the_worktree_itself_that_is_on_no_branch(self):
        work = self.worktree()
        git(work, "checkout", "-q", "--detach")
        self.assert_nothing(work)
        (work / "a.txt").write_text("a\n")
        commit(work, "only detached")
        self.assert_lists(work, "only detached")
        git(work, "tag", "kept-in-the-main-repo")
        self.assert_nothing(work)

    def test_lists_an_ignored_folder_as_one_line(self):
        work = self.worktree()
        (work / "node_modules").mkdir()
        for name in "abc":
            (work / "node_modules" / name).write_text("x\n")
        self.assertEqual(self.check(work).stdout, "!! node_modules/\n")

    def commit_only_in_the_submodule(self, work):
        (work / "lib/lib.txt").write_text("2\n")
        commit(work / "lib", "only here")
        commit(work, "bump lib")
        self.assertEqual(git(work, "status", "--porcelain"), "")

    def test_lists_a_submodule_commit_that_was_never_pushed(self):
        work = self.worktree()
        git(work / "lib", "checkout", "-q", "-b", "fix")
        self.commit_only_in_the_submodule(work)
        self.assertRegex(self.check(work).stdout, r"\Alib: [0-9a-f]+ \(HEAD -> fix\) only here\n\Z")

    def test_lists_a_submodule_commit_after_switching_away_and_back(self):
        work = self.worktree()
        self.commit_only_in_the_submodule(work)
        for switch in (("--detach", "main"), ("ticket/1",)):
            git(work, "checkout", "-q", *switch)
            git(work, "submodule", "--quiet", "update")
        self.assertEqual(git(work, "status", "--porcelain"), "")
        self.assert_lists(work, "only here")

    def test_lists_a_submodule_commit_that_is_on_no_branch(self):
        work = self.worktree()
        self.commit_only_in_the_submodule(work)
        self.assert_lists(work, "only here")

    def test_lists_a_submodule_branch_that_is_not_checked_out(self):
        work = self.worktree()
        git(work / "lib", "checkout", "-q", "-b", "other")
        (work / "lib/lib.txt").write_text("2\n")
        commit(work / "lib", "only on other")
        git(work / "lib", "checkout", "-q", "--detach", "origin/main")
        self.assert_lists(work, "only on other")

    def test_lists_a_submodule_stash(self):
        work = self.worktree()
        (work / "lib/lib.txt").write_text("2\n")
        git(work / "lib", "stash", "-q")
        self.assert_lists(work, "refs/stash")

    def test_lists_submodule_changes_that_gitmodules_hides(self):
        work = self.worktree()
        git(work, "config", "-f", ".gitmodules", "submodule.lib.ignore", "all")
        commit(work, "hide changes in lib")
        (work / "lib/lib.txt").write_text("2\n")
        self.assertEqual(git(work, "status", "--porcelain"), "")
        self.assert_lists(work, "lib.txt")

    def test_lists_a_moved_submodule_that_gitmodules_hides(self):
        lib = self.tmp / "lib"
        (lib / "lib.txt").write_text("2\n")
        commit(lib, "second")
        git(lib, "push", "-q", str(self.tmp / "lib.git"), "main")
        work = self.worktree()
        git(work, "config", "-f", ".gitmodules", "submodule.lib.ignore", "all")
        commit(work, "hide changes in lib")
        git(work / "lib", "checkout", "-q", "--detach", "origin/main")
        self.assertEqual(git(work, "status", "--porcelain"), "")
        self.assert_lists(work, " M lib")

    def test_lists_an_ignored_file_inside_a_submodule(self):
        work = self.worktree()
        (work / "lib/run.log").write_text("x\n")
        self.assert_lists(work, "run.log")

    def test_lists_files_in_a_submodule_folder_that_was_never_initialised(self):
        work = self.worktree(init=False)
        (work / "lib/note.txt").write_text("x\n")
        self.assert_lists(work, "lib/note.txt")

    def test_lists_a_deinitialised_submodule_whose_data_is_still_there(self):
        work = self.worktree()
        self.commit_only_in_the_submodule(work)
        git(work, "submodule", "--quiet", "deinit", "-f", "lib")
        self.assert_lists(work, "only here")

    def test_finds_the_data_of_a_submodule_whose_name_is_not_its_path(self):
        git(self.repo, "submodule", "--quiet", "add", "--name", "shared/.lib", str(self.tmp / "lib.git"), "vendor/lib")
        commit(self.repo, "add vendor/lib")
        work = self.worktree()
        self.assert_nothing(work)
        (work / "vendor/lib/lib.txt").write_text("2\n")
        commit(work / "vendor/lib", "only here")
        commit(work, "bump vendor/lib")
        self.assert_lists(work, "only here")
        git(work, "submodule", "--quiet", "deinit", "-f", "vendor/lib")
        self.assert_lists(work, "only here")

    def test_a_part_of_a_submodule_name_is_not_taken_for_a_git_file(self):
        names = {"shared/config/lib": "one", "shared/objects/lib": "two", "shared/HEAD/lib": "three"}
        for name, path in names.items():
            git(self.repo, "submodule", "--quiet", "add", "--name", name, str(self.tmp / "lib.git"), path)
        commit(self.repo, "add three")
        work = self.worktree()
        for path in names.values():
            (work / path / "lib.txt").write_text("2\n")
            commit(work / path, f"only in {path}")
        commit(work, "bump three")
        git(work, "submodule", "--quiet", "deinit", "-f", "--all")
        output = self.check(work).stdout
        for path in names.values():
            self.assertIn(f"only in {path}", output)
        self.assertNotIn("fatal", output)

    def test_lists_an_untouched_shallow_submodule_because_no_remote_branch_holds_its_commit(self):
        lib = self.tmp / "lib"
        git(self.repo, "submodule", "--quiet", "add", f"file://{self.tmp}/lib.git", "shallow")
        git(self.repo, "config", "-f", ".gitmodules", "submodule.shallow.shallow", "true")
        commit(self.repo, "add shallow")
        (lib / "lib.txt").write_text("2\n")
        commit(lib, "second")
        git(lib, "push", "-q", str(self.tmp / "lib.git"), "main")
        work = self.worktree()
        self.assert_lists(work, "shallow: ")

    def test_lists_a_submodule_commit_that_only_a_tag_points_to(self):
        work = self.worktree()
        (work / "lib/lib.txt").write_text("2\n")
        commit(work / "lib", "only tagged")
        git(work / "lib", "tag", "keep")
        git(work / "lib", "checkout", "-q", "--detach", "origin/main")
        self.assertEqual(git(work, "status", "--porcelain"), "")
        self.assert_lists(work, "only tagged")

    def test_lists_a_commit_in_a_nested_submodule(self):
        git(self.tmp, "init", "-q", "--bare", "-b", "main", "outer.git")
        git(self.tmp, "init", "-q", "-b", "main", "outer")
        outer = self.tmp / "outer"
        git(outer, "submodule", "--quiet", "add", str(self.tmp / "lib.git"), "inner")
        commit(outer, "outer")
        git(outer, "push", "-q", str(self.tmp / "outer.git"), "main")
        git(self.repo, "submodule", "--quiet", "add", str(self.tmp / "outer.git"), "outer")
        commit(self.repo, "add outer")
        work = self.worktree()
        git(work, "submodule", "--quiet", "update", "--init", "--recursive")
        self.assert_nothing(work)
        (work / "outer/inner/lib.txt").write_text("2\n")
        commit(work / "outer/inner", "only here")
        git(work, "submodule", "--quiet", "deinit", "-f", "outer")
        self.assert_lists(work, "only here")

    def test_lists_the_commits_of_a_submodule_that_was_removed_from_the_repo(self):
        work = self.worktree()
        self.commit_only_in_the_submodule(work)
        git(work, "rm", "-q", "lib")
        commit(work, "drop lib")
        self.assert_lists(work, "only here")

    def test_prints_nothing_after_removing_a_submodule_that_had_nothing_of_its_own(self):
        work = self.worktree()
        git(work, "rm", "-q", "lib")
        commit(work, "drop lib")
        self.assert_nothing(work)

    def test_lists_the_commits_of_a_submodule_that_keeps_its_own_git_folder(self):
        work = self.worktree()
        git(work, "clone", "-q", str(self.tmp / "lib.git"), "new")
        (work / "new/lib.txt").write_text("2\n")
        commit(work / "new", "only here")
        git(work, "submodule", "--quiet", "add", str(self.tmp / "lib.git"), "new")
        commit(work, "add new")
        self.assertTrue((work / "new/.git").is_dir())
        self.assertEqual(git(work, "status", "--porcelain"), "")
        self.assert_lists(work, "only here")

    def test_a_branch_called_like_a_git_file_is_not_taken_for_git_data(self):
        lib = self.tmp / "lib"
        for branch in ("config", "HEAD-1/config", "modules/x"):
            git(lib, "push", "-q", str(self.tmp / "lib.git"), f"main:refs/heads/{branch}")
        self.assert_nothing(self.worktree())

    def test_lists_the_commits_of_a_submodule_without_a_remote(self):
        work = self.worktree()
        git(work / "lib", "remote", "remove", "origin")
        self.assert_lists(work, "lib")

    def test_a_check_that_fails_is_not_silent(self):
        work = self.worktree()
        link = (work / "lib/.git").read_text()
        (work / "lib/.git").write_text("garbage\n")
        self.assert_lists(work, "fatal:")
        (work / "lib/.git").write_text(link)
        git(work, "submodule", "--quiet", "deinit", "-f", "lib")
        for lost in ("HEAD", "objects"):
            with self.subTest(lost=lost):
                data = pathlib.Path(git(work, "rev-parse", "--absolute-git-dir").strip()) / "modules/lib" / lost
                data.rename(data.with_name("lost"))
                try:
                    self.assert_lists(work, "lib: fatal: not a git repository")
                finally:
                    data.with_name("lost").rename(data)
        head = data.with_name("HEAD")
        head.write_text("ref: refs/heads/gone\n")
        self.assert_lists(work, "lib: fatal:")
        head.unlink()
        data.with_name("config").unlink()
        self.assert_lists(work, "lib: fatal: not a git repository")
        for path in (self.tmp / "missing", self.tmp):
            with self.subTest(path=path.name):
                result = self.check(path)
                self.assertEqual(result.returncode, 1)
                self.assertNotEqual(result.stdout, "")

    def test_lists_the_commits_of_a_submodule_whose_git_config_is_missing(self):
        work = self.worktree()
        self.commit_only_in_the_submodule(work)
        (pathlib.Path(git(work, "rev-parse", "--absolute-git-dir").strip()) / "modules/lib/config").unlink()
        self.assert_lists(work, "only here")

    def test_changes_nothing(self):
        work = self.worktree()
        (work / ".env").write_text("x\n")
        before = sorted(p.relative_to(work) for p in work.rglob("*"))
        self.assert_lists(work, ".env")
        self.assertEqual(sorted(p.relative_to(work) for p in work.rglob("*")), before)
        self.assertEqual(git(self.repo, "worktree", "list").count("\n"), 2)


if __name__ == "__main__":
    unittest.main()
