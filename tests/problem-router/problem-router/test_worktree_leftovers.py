"""worktree-leftovers.sh against real git: every case removes something for good when the worktree is deleted."""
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
        self.assert_lists(work, "stash@{0}")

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
        self.assert_lists(work, "lib")

    def test_lists_the_commits_of_a_submodule_without_a_remote(self):
        work = self.worktree()
        git(work / "lib", "remote", "remove", "origin")
        self.assert_lists(work, "lib")

    def test_a_check_that_fails_is_not_silent(self):
        work = self.worktree()
        (work / "lib/.git").write_text("garbage\n")
        self.assert_lists(work, "fatal:")
        for path in (self.tmp / "missing", self.tmp):
            with self.subTest(path=path.name):
                result = self.check(path)
                self.assertEqual(result.returncode, 1)
                self.assertNotEqual(result.stdout, "")

    def test_changes_nothing(self):
        work = self.worktree()
        (work / ".env").write_text("x\n")
        before = sorted(p.relative_to(work) for p in work.rglob("*"))
        self.assert_lists(work, ".env")
        self.assertEqual(sorted(p.relative_to(work) for p in work.rglob("*")), before)
        self.assertEqual(git(self.repo, "worktree", "list").count("\n"), 2)


if __name__ == "__main__":
    unittest.main()
