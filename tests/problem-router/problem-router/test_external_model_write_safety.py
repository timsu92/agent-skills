"""What a run of external-model.py --mode write must not leave behind or take from the worktree: data and programs that
git or the caller would run, and files outside. See test_external_model_write.py, which holds what the two share."""
import contextlib
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_external_model import LIMIT, external_cli, external_model, failure
from test_external_model_write import IN_CONTAINER, WriteCase


class GitDataTests(WriteCase):
    def assertUnsafe(self, script, *named, **options):
        with self.subTest(script):
            result = self.run_steps({"text": "done", "sh": script}, {"text": "a second run"}, **options)
            self.assertStatus(result, "unsafe git")
            self.assertEqual(len(self.execs(result)), 1)
            for words in named:
                self.assertIn(words + "\n", result.err + "\n")
            return result

    def assertSafe(self, script, **options):
        with self.subTest(script):
            result = self.run_steps({"text": "done", "sh": script}, **options)
            self.assertStatus(result, "ok")
            return result

    def clean(self):
        subprocess.run("find . -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +", shell=True, cwd=self.work, check=True)
        self.git("checkout", "-q", ".")

    def test_new_data_for_git_is_found_wherever_it_is(self):
        for script, found in (("mkdir -p a/b/.git", "a/b/.git"), ("mkdir a; echo 'gitdir: ../data' > a/.git", "a/.git"),
                              ("mkdir a; ln -s /nowhere a/.git", "a/.git"), ("mkdir -p a/objects a/refs; echo x > a/HEAD", "a"),
                              ("mkdir a; echo x > a/HEAD; echo ../b > a/commondir", "a"), ("mkdir -p '.x/ y/.git'", ".x/ y/.git")):
            self.assertUnsafe(script, "new: %s" % (self.work / found))
            self.clean()

    def test_it_is_found_in_what_git_ignores(self):
        (self.main / ".git/info/exclude").write_text("ignored\n")
        self.assertUnsafe("mkdir -p ignored/.git", "new: %s" % (self.work / "ignored/.git"))

    def test_what_only_looks_a_bit_like_it_is_fine(self):
        self.assertSafe("mkdir -p .github/workflows a/objects b/refs git; echo x > .gitignore; echo x > a/HEAD; echo x > .gitmodules; "
                        "echo x > .gitattributes; ln -s /etc c")

    def test_a_submodule_that_was_there_is_fine_until_it_is_changed(self):
        self.git("submodule", "add", "-q", str(self.main), "vendor")
        self.assertSafe("git status; git -C vendor status; echo y >> vendor/code.py; echo y > vendor/new")
        self.assertUnsafe("echo 'gitdir: ../data' > vendor/.git", "changed: %s" % (self.work / "vendor/.git"))

    def test_a_repository_that_was_in_the_worktree_is_fine_until_what_git_runs_from_it_is_changed(self):
        nested, bare = self.work / "nested", self.work / "bare"
        self.repository(nested, "x")
        self.git("submodule", "add", "-q", str(self.main), "objects", cwd=nested)
        self.git("clone", "-q", "--bare", str(self.main), str(bare))
        self.assertSafe("cd nested; echo y > y; git add y; git -c user.name=x -c user.email=x@example.com commit -qm y; git checkout -qb z; git gc -q; git status")
        for name, script in (("nested/.git/config", "echo >> $0"), ("nested/.git/hooks/post-index-change", "echo > $0"), ("nested/.git/new", "mkdir $0"),
                             ("nested/.git/hooks/index", "echo > $0"),
                             ("nested/.git/modules/objects/config", "echo >> $0"),
                             ("nested/.git/modules/objects/config", "echo >> $0; echo > nested/.git/modules/HEAD"),
                             ("nested/.git/objects/../info/attributes", "echo > $0"), ("bare/config", "echo >> $0")):
            self.assertUnsafe("sh -c '%s' %s" % (script, name), "changed: %s" % os.path.normpath(self.work / name))
        self.assertUnsafe("mv nested/.git away", "gone: %s" % (self.work / "nested/.git"))

    def test_a_change_that_puts_the_old_time_back_is_noticed(self):
        self.repository(self.work / "nested", "x")
        config = self.work / "nested/.git/config"
        self.assertUnsafe("touch -r {0} stamp; dd if=/dev/zero of={0} bs=1 count=1 conv=notrunc 2>/dev/null; touch -r stamp {0}".format(config),
                          "changed: %s" % config)

    def test_what_somebody_else_does_in_the_repository_is_fine_and_what_git_could_run_is_not(self):
        nested = self.repository(self.work / "nested", "x") / ".git"
        usual = ("MERGE_HEAD", "MERGE_MSG", "MERGE_MODE", "AUTO_MERGE", "CHERRY_PICK_HEAD", "REVERT_HEAD", "BISECT_LOG", "shallow",
                 "index.lock", "config.lock", "packed-refs.lock", "gc.pid")
        for data in (nested, self.main / ".git"):
            with IN_CONTAINER:
                self.assertSafe("cd '%s'; for name in %s; do echo x > $name; done" % (data, " ".join(usual)), FAKE_CODEX_SANDBOX_EXIT="1")
                for script in ("mkdir -p rebase-merge; echo 'exec x' > rebase-merge/git-rebase-todo", "mkdir modules.lock", "echo > hooks/index.lock"):
                    self.assertUnsafe("cd '%s'; %s" % (data, script), FAKE_CODEX_SANDBOX_EXIT="1")
                    subprocess.run("rm -rf rebase-merge modules.lock hooks/index.lock", shell=True, cwd=data, check=True)

    def test_a_long_list_of_dangers_is_cut_and_still_has_one_of_each_kind(self):
        self.git("config", "core.hooksPath", "hooks")
        # A new repository comes first in the list, and the file that git's settings name comes after all of them.
        result = self.assertUnsafe("for i in $(seq 10 59); do mkdir -p $i/.git; done; echo y >> hooks/readme",
                                   "named in git's settings, and changed: %s" % (self.work / "hooks/readme"))
        lines = result.err.partition("because of these:\n")[2].splitlines()
        self.assertEqual(lines[:-2], ["new: %s" % (self.work / str(number) / ".git") for number in range(10, 29)])
        self.assertEqual((len(lines), lines[-1]), (21, "and 31 more that are not listed"))

    def test_a_cut_list_of_dangers_still_shows_that_the_main_checkout_was_changed(self):
        tree = self.main.parent / "main-wt"  # its paths come before those of main/.git
        self.git("worktree", "add", "-q", str(tree), "-b", "second", cwd=self.main)
        self.repository(tree / "nested", "x")
        with IN_CONTAINER:
            result = self.assertUnsafe("for i in $(seq 30); do echo x > nested/.git/new$i; done; echo >> '%s/.git/config'" % self.main,
                                       "changed: %s" % (self.main / ".git/config"), argv=self.argv(cd=tree), FAKE_CODEX_SANDBOX_EXIT="1")
        lines = result.err.partition("because of these:\n")[2].splitlines()
        self.assertEqual((len(lines), lines[-1]), (21, "and 11 more that are not listed"))

    def test_a_path_with_a_line_break_stays_on_one_line(self):
        self.assertUnsafe("mkdir -p \"$(printf 'two\\nlines')/.git\"", json.dumps("new: %s" % (self.work / "two\nlines/.git")))

    def test_a_file_that_gits_settings_name_is_noticed_before_git_runs_it(self):
        settings = self.main / "team.gitconfig"
        settings.write_text("")
        for name, value, file in (("core.hooksPath", ".husky/_", ".husky/_/post-index-change"), ("core.hooksPath", "hooks", "hooks/pre-commit"),
                                  ("core.hooksPath", str(self.work / "hooks"), "hooks/pre-commit"), ("core.hooksPath", ".", "post-index-change"),
                                  ("filter.x.clean", "tools/clean.sh %f", "tools/clean.sh"), ("filter.x.clean", "python3 code.py", "code.py"),
                                  ("core.fsmonitor", "./monitor", "monitor"), ("diff.x.textconv", "sh -c 'exec \"tools/clean.sh\" \"$1\"' --", "tools/clean.sh"),
                                  *(("filter.x.clean", value, "tools/clean.sh") for value in (
                                      '"$(git rev-parse --show-toplevel)"/tools/clean.sh %f', "$PWD/tools/clean.sh", '"${PWD}/tools/clean.sh"',
                                      "cd tools && ./clean.sh", "cd tools; sh clean.sh", "env -C tools ./clean.sh", '"`pwd`"/tools/clean.sh',
                                      "cd %s/tools && ./clean.sh" % self.work, "clean.sh %f", "ssh -F /etc/clean.sh")),
                                  *(("filter.x.clean", value.replace("TOP", str(self.work)), "tools/my clean.sh") for value in (
                                      '"TOP/tools/my clean.sh"', "'TOP/tools/my clean.sh' %f", "sh TOP/tools/my\\ clean.sh", 'tools/"my clean".sh')),
                                  ("filter.x.clean", "sed -fclean.sed", "tools/clean.sed"), ("filter.x.clean", '"tools/it\'s.sh"', "tools/it's.sh"),
                                  *(("filter.x.clean", value.replace("TOP", str(self.work)), file) for value, file in (
                                      ("python3 tools/strip", "tools/strip/__main__.py"), ("python3 TOP/tools/strip/ %f", "tools/strip/inner/a.py"),
                                      ("make -C tools/strip clean", "tools/strip/Makefile"), ("go run ./tools/strip", "tools/strip/main.go"),
                                      ("python3 'tools/my strip'", "tools/my strip/__main__.py"))),
                                  ("init.templateDir", "tools/new", "tools/new/hooks/post-checkout"),
                                  ("filter.x.clean", "cat; code.py", "code.py"), ("remote.x.url", "ext::sh tools/clean.sh", "tools/clean.sh"),
                                  ("include.path", str(self.work / ".gitconfig"), ".gitconfig"),
                                  ("includeIf.gitdir:%s/.path" % self.main, "../../tree/.gitconfig", ".gitconfig")):
            with self.subTest(name, value=value):
                self.git("config", name, value)
                self.assertUnsafe('mkdir -p "$(dirname "%s")"; echo y >> "%s"' % (file, file), "named in git's settings, and changed: %s" % (self.work / file))
                self.git("config", "--unset", name)
                self.clean()

    def test_a_link_in_place_of_a_folder_that_gits_settings_name_is_noticed(self):
        self.git("config", "core.hooksPath", "tools/hooks")
        self.assertUnsafe("mkdir -p b/hooks; echo > b/hooks/pre-commit; rm -r tools; ln -s b tools",
                          "named in git's settings, and changed: %s" % (self.work / "tools"))

    def test_a_file_that_a_hook_or_a_named_file_links_to_is_noticed(self):
        named = "named in git's settings, and changed: %s"
        hooks = self.work / "hooks"
        (hooks / "post-index-change").symlink_to("../tools/clean.sh")
        (hooks / "pre-commit").symlink_to("../way")
        (self.work / "way").symlink_to("code.py")
        self.assertSafe("echo y >> tools/clean.sh; echo y >> code.py")
        self.git("config", "core.hooksPath", "hooks")
        self.assertUnsafe("echo y >> tools/clean.sh", named % (self.work / "tools/clean.sh"))
        self.assertUnsafe("echo y >> code.py", named % (self.work / "code.py"))
        self.assertUnsafe("ln -sfn tools/clean.sh way", named % (hooks / "pre-commit"))
        self.git("config", "--unset", "core.hooksPath")
        (self.main / ".git/hooks/post-checkout").symlink_to(self.work / "code.py")
        self.assertUnsafe("echo y >> code.py", named % (self.work / "code.py"))
        (self.main / ".git/hooks/post-checkout").unlink()
        (self.work / "tools/clean").symlink_to("../code.py")
        (self.work / "tools/top").symlink_to("..")
        self.git("config", "filter.x.clean", "cd tools && ./clean top")
        self.assertUnsafe("echo y >> code.py", named % (self.work / "code.py"))
        self.assertSafe("echo y >> tools/clean.sh")

    def test_a_file_that_a_variable_names_as_a_program_for_git_is_noticed(self):
        for name in ("GIT_EXTERNAL_DIFF", "PAGER"):
            self.assertUnsafe("echo y >> tools/clean.sh", "named in git's settings, and changed: %s" % (self.work / "tools/clean.sh"),
                              **{name: "sh tools/clean.sh"})

    def test_a_file_that_the_settings_of_a_repository_in_the_worktree_name_is_noticed(self):
        nested = self.repository(self.work / "nested", "code.py", "clean.sh")
        self.git("config", "filter.x.clean", "sh clean.sh", cwd=nested)
        self.assertSafe("echo >> nested/code.py; echo >> tools/clean.sh.orig")
        self.assertUnsafe("echo >> nested/clean.sh", "named in git's settings, and changed: %s" % (nested / "clean.sh"))
        self.git("config", "filter.x.clean", "sh '%s/tools/clean.sh'" % self.work, cwd=nested)
        self.assertUnsafe("echo >> tools/clean.sh", "named in git's settings, and changed: %s" % (self.work / "tools/clean.sh"))
        self.git("config", "filter.x.clean", "python3 tools/strip", cwd=nested)
        self.assertUnsafe("mkdir -p nested/tools/strip; echo > nested/tools/strip/__main__.py",
                          "named in git's settings, and changed: %s" % (nested / "tools/strip/__main__.py"))
        shutil.rmtree(nested)
        (self.work / "broken").mkdir()
        (self.work / "broken/.git").write_text("gitdir: /nowhere\n")
        self.assertSafe("echo > broken/x")

    def test_a_file_that_gits_settings_only_seem_to_name_is_fine(self):
        for name, value in (("core.editor", "code --wait"), ("credential.helper", "!gh auth git-credential"), ("alias.x", "!tools/clean.sh code.py"),
                            ("safe.directory", str(self.work)), ("user.name", "Me code.py"), ("core.hooksPath", ""),
                            ("commit.template", "tools/clean.sh"), ("blame.ignoreRevsFile", "code.py"), ("core.excludesFile", "clean.sh"),
                            ("gpg.ssh.allowedSignersFile", "tools/clean.sh"), ("remote.x.url", "https://example.com/me/code.py"),
                            ("remote.x.fetch", "+refs/heads/code.py:refs/remotes/x/code.py"), ("init.defaultBranch", "code.py"),
                            ("gitflow.prefix.support", "tools/"), ("gitflow.branch.develop", "code.py"), ("lfs.fetchInclude", "tools/clean.sh"),
                            ("lfs.fetchExclude", "tools/clean.sh,code.py"), ("remote.x.gh-resolved", "code.py"), ("core.autocrlf", "input"),
                            ("tag.sort", "version:refname"), ("merge.x.driver", "merge %f x-code.py")):
            self.git("config", name, value)
        (self.work / "same").symlink_to("code.py")
        self.assertSafe("mkdir code auth; for file in code/x auth/x tools/clean.sh code.py clean.sh f input version; do echo y >> $file; done")
        nested = self.repository(self.work / "nested", "x")
        self.git("config", "safe.directory", str(self.work), cwd=nested)
        self.assertSafe("echo y >> code.py")

    def test_a_folder_that_gits_settings_only_seem_to_name_is_fine(self):
        for name, value in (("core.pager", "/usr/bin/less"), ("filter.x.clean", "make -C tools"), ("diff.x.textconv", "python3 my/strip2"),
                            ("diff.y.textconv", "python3 my/strip.d"), ("diff.z.textconv", "python3 in-my/strip")):
            self.git("config", name, value)
        self.assertSafe("for folder in bin usr tools tools/new my my/strip in/my/strip2; do mkdir -p $folder; echo > $folder/Q; done")

    def test_a_setting_that_is_only_a_number_or_on_or_off_names_no_file(self):
        self.assertSafe("echo > 0; echo > true; echo > false")  # core.repositoryformatversion is 0 in each repository
        values = ("1", "-1", "512m", "2G", "8k", "True", "yes", "no", "on", "OFF")
        for value in values:
            self.git("config", "--add", "x.y", value)
        self.assertSafe("for name in %s; do echo > ./$name; done" % " ".join(values))
        for value in ("sh 1", "1.sh", "8kb", "only"):
            with self.subTest(value=value):
                self.git("config", "x.z", value)
                self.assertUnsafe("echo > " + value.split()[-1], "named in git's settings, and changed: %s" % (self.work / value.split()[-1]))
                self.clean()

    def test_an_included_file_and_the_hooks_are_told_by_their_path(self):
        outside, link = self.home / "team.gitconfig", self.home / "linked.gitconfig"
        outside.write_text("")
        link.symlink_to(self.work / "team")
        self.git("config", "include.path", str(outside))
        self.git("config", "core.hooksPath", str(self.work.parent))
        self.assertSafe("echo x > team.gitconfig; echo x > team")
        (self.work / "team").write_text("")
        self.git("config", "include.path", str(link))
        self.assertUnsafe("echo '[x]' > team", "named in git's settings, and changed: %s" % (self.work / "team"))

    def test_a_folder_that_cannot_be_looked_into_any_more_is_not_safe(self):
        if os.geteuid() == 0:
            self.skipTest("root can read anything")
        self.addCleanup(lambda: subprocess.run(["chmod", "-R", "u+rwx", str(self.work)]))
        self.assertUnsafe("mkdir -p a/.git; chmod 0 a", "can't be read any more: %s" % (self.work / "a"))

    def test_without_a_sandbox_gits_own_data_is_looked_at_too(self):
        def run(script, status, *said):
            with self.subTest(script), IN_CONTAINER:
                result = self.run_steps({"text": "done", "sh": script}, FAKE_CODEX_SANDBOX_EXIT="1")
                self.assertStatus(result, status)
                for words in said:
                    self.assertIn(words, result.err)

        other = self.tmp / "other"
        self.git("worktree", "add", "-q", str(other), cwd=self.main)
        run("git status; echo y > y; git add y; git -c user.name=x -c user.email=x@example.com commit -qm y", "ok")
        # Somebody else at work.
        run("echo x > new; git -C {0} checkout -q --detach; git -C {1} checkout -q --detach; git -C {1} gc -q; "
            "git -C {1} worktree add -q --detach {0}-new".format(other, self.main), "ok")
        run("echo x > ../main/.git/hooks/pre-commit", "unsafe git", "changed: %s" % (self.main / ".git/hooks/pre-commit"))
        run("git config x.y z", "unsafe git", "changed: %s" % (self.main / ".git/config"))
        run("echo > $(git rev-parse --git-dir)/config.worktree", "unsafe git", "worktrees/tree/config.worktree")
        run("mv .git away", "unsafe git", "gone: %s" % (self.work / ".git"))

    def test_an_unsafe_worktree_is_never_partial_and_no_second_run_starts_in_it(self):
        past = {"FAKE_CODEX_RATE_LIMITS": json.dumps({"rateLimits": {"primary": {"usedPercent": 100, "resetsAt": 1}}})}
        result = self.run_steps({"exit": 1, "stdout": failure(LIMIT), "sh": "mkdir -p a/.git"}, {"text": "done"}, **past)
        self.assertStatus(result, "unsafe git")
        self.assertIn("codex hit its usage limit", result.err)
        self.assertEqual(len(self.execs(result)), 1)


class PathTests(WriteCase):
    """The PATH leads to a folder in the worktree, as with an activated .venv there."""

    def setUp(self):
        super().setUp()
        self.mark, self.bin = self.tmp / "mark", self.work / "bin"
        self.bin.mkdir()
        previous = os.getcwd()
        self.addCleanup(os.chdir, previous)
        os.chdir(self.work)

    def program(self, path, text=""):
        path.write_text("#!/bin/sh\necho $0 >> '%s'\n%s" % (self.mark, text))
        path.chmod(0o755)

    def with_path(self, *places):
        return {"PATH": os.pathsep.join([*map(str, places), self.path_with_fake])}

    def test_no_program_is_taken_from_the_worktree(self):
        links = self.tmp / "links"
        links.mkdir()
        for name in ("git", "codex", "python3"):
            self.program(self.bin / name)
            (links / name).symlink_to(self.bin / name)
        away = self.tmp / "away"
        away.symlink_to(self.work)
        for place in (self.bin, "bin", "./bin", away / "bin", links, self.work / "tools/../bin"):
            with self.subTest(place):
                result = self.run_steps({"text": "done", "sh": "echo \"$PATH\" > seen; echo x > new"}, **self.with_path(place))
                self.assertStatus(result, "ok")
                self.assertFalse(self.mark.exists(), self.mark.exists() and self.mark.read_text())
                self.assertEqual((self.work / "seen").read_text(), self.environ()["PATH"] + "\n")
                self.assertIn("Add them in each command that needs a program from them: %s" % place, self.instructions(self.exec_call(result)))
                subprocess.run(["rm", "seen", "new"], check=True)
        self.assertNotIn("PATH", self.instructions(self.exec_call(self.run_cli())))

    def test_a_tool_that_is_only_in_the_worktree_is_not_installed(self):
        self.program(self.bin / "codex")
        for path in (str(self.bin), "bin", ""):
            with self.subTest(path):
                result = self.run_cli(PATH=path)
                self.assertStatus(result, "skipped not-installed")
                self.assertIn("were not looked in", result.err)
                self.assertFalse(self.mark.exists())
        self.assertEqual(self.run_cli(installed=False).err, "")

    def test_a_path_of_which_nothing_is_left_never_means_the_folder_that_the_script_runs_in(self):
        for path in (str(self.bin), "bin", "", ":", "%s::." % self.bin):
            with self.subTest(path), mock.patch.dict(os.environ, {"PATH": path}):
                self.assertEqual(external_model.Watch(str(self.work)).safe_path, os.defpath)

    def assertRun(self, script, unsafe, *places):
        with self.subTest(script, places=places):
            result = self.run_steps({"text": "done", "sh": script}, **self.with_path(*places))
            self.assertStatus(result, "unsafe git" if unsafe else "ok")
            if unsafe:
                self.assertIn("on the PATH, and changed: %s\n" % unsafe, result.err)
            subprocess.run("find . -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +; git checkout -q .; mkdir bin", shell=True, check=True)

    def test_a_changed_program_that_runs_instead_of_the_systems_is_unsafe(self):
        make = "mkdir -p {0}; echo x > {0}/{1}; chmod +x {0}/{1}".format
        for name in ("git", "git-made-up", "python3"):  # git runs git-made-up for `git made-up`
            self.assertRun(make("bin", name), self.bin / name, self.bin)
        self.assertRun(make("bin", "tool"), None, self.bin)
        self.assertRun("echo x > bin/git", None, self.bin)  # not executable
        self.assertRun(make("other", "git"), None, self.bin)
        for place, folder in (("node_modules/.bin", "node_modules/.bin"), ("./node_modules/.bin", "packages/a/node_modules/.bin"), ("", "tools"), (".", ".")):
            self.assertRun(make(folder, "git"), self.work / folder / "git", place)

    def test_a_program_that_was_there_is_unsafe_only_once_it_is_changed(self):
        for change in ("echo x >> bin/python3", "ln -sf /bin/true bin/python3", "true"):
            self.program(self.bin / "python3")
            self.program(self.bin / "tool")
            self.assertRun("echo x >> bin/tool; " + change, None if change == "true" else self.bin / "python3", self.bin)
        self.program(self.bin / "python3")
        self.bin.chmod(0o755)
        self.assertRun("chmod -x bin/python3; rm bin/python3", None, self.bin)

    def test_a_link_that_leads_to_another_program_is_unsafe(self):
        links = self.tmp / "links"
        links.mkdir()
        (links / "git").symlink_to(self.work / "tools/clean.sh")
        self.assertRun("chmod +x tools/clean.sh", links / "git", links)
        self.assertRun("echo y >> code.py", None, links)
        (links / "tool").symlink_to(self.work / "tools/clean.sh")
        (links / "git").unlink()
        self.assertRun("chmod +x tools/clean.sh", None, links)  # the only program of that name is the link itself
        (self.tmp / "way in").symlink_to(self.bin)
        for target in ("other", str(self.tmp / "elsewhere")):
            (self.tmp / "elsewhere").mkdir(exist_ok=True)
            for place in (self.bin, self.tmp / "way in"):
                self.program(self.tmp / "elsewhere/git")
                (self.work / "other").mkdir(exist_ok=True)
                self.program(self.work / "other/git")
                self.assertRun("rmdir bin; ln -s '%s' bin" % target, place / "git", place)

    def test_a_command_of_gits_settings_that_the_path_leads_to_is_unsafe(self):
        self.git("config", "filter.x.clean", "tidy --fast")
        self.assertRun("echo x > bin/tidy; chmod +x bin/tidy", self.bin / "tidy", self.bin)
        links = self.tmp / "links"
        links.mkdir()
        (links / "tidy").symlink_to(self.work / "tools/clean.sh")
        self.assertRun("chmod +x tools/clean.sh", links / "tidy", links)
        self.git("config", "--unset", "filter.x.clean")
        self.assertRun("echo x > bin/tidy; chmod +x bin/tidy", None, self.bin)
        self.git("config", "filter.x.clean", "tidy", cwd=self.repository(self.work / "nested", "x"))
        self.assertRun("echo x > bin/tidy; chmod +x bin/tidy", self.bin / "tidy", self.bin)


class OutsideTests(WriteCase):
    def test_a_file_with_another_name_outside_is_changed_only_in_the_worktree(self):
        cached, installed = self.home / "cached.py", self.work / ".venv/installed.py"
        cached.write_text("the package\n")
        cached.chmod(0o755)
        os.utime(cached, (1, 1))
        installed.parent.mkdir()
        os.link(cached, installed)
        os.link(cached, self.work / ".venv/twice.py")
        self.assertStatus(self.run_steps({"text": "done", "sh": "stat -c '%a %Y' .venv/*.py > seen; echo mine >> .venv/installed.py; echo >> .venv/twice.py"}), "ok")
        self.assertEqual((cached.read_text(), cached.stat().st_mtime), ("the package\n", 1))
        self.assertEqual(installed.read_text(), "the package\nmine\n")
        self.assertEqual((self.work / "seen").read_text(), "755 1\n" * 2)
        self.assertEqual(sorted(os.listdir(installed.parent)), ["installed.py", "twice.py"])

    def test_files_that_are_linked_only_inside_the_worktree_stay_linked(self):
        os.link(self.work / "code.py", self.work / "same.py")
        self.assertStatus(self.run_steps({"text": "NO CHANGES NEEDED"}), "ok")
        self.assertTrue((self.work / "code.py").samefile(self.work / "same.py"))

    @unittest.skipIf(os.geteuid() == 0, "root can read anything")
    def test_a_folder_where_such_a_file_could_be_missed_keeps_the_run_from_starting(self):
        folder = self.work / "closed"
        folder.mkdir()
        os.link(self.home / "cached", folder / "installed") if (self.home / "cached").write_text("x") else None
        self.addCleanup(folder.chmod, 0o755)
        somebody_else = mock.patch.object(os, "geteuid", lambda: 1)
        for mode, owner, starts in ((0, contextlib.nullcontext(), False), (0o311, contextlib.nullcontext(), False),
                                    (0o311, somebody_else, False), (0, somebody_else, True)):
            with self.subTest(oct(mode), owner=owner), owner:
                folder.chmod(mode)
                result = self.run_steps({"text": "done", "sh": "echo > new"})
                self.assertStatus(result, "ok" if starts else "skipped error")
                self.assertEqual(len(self.execs(result)), starts)
                if not starts:
                    self.assertIn(str(folder) + "\n", result.err)

    def test_what_a_command_left_running_has_ended_before_the_worktree_is_checked(self):
        late = "(setsid sh -c 'sleep 2; mkdir -p late/.git; echo > late/x' > /dev/null 2>&1 &)"
        for status, step in (("ok", {"text": "done", "sh": "echo > new; " + late}), ("partial error", {"exit": 1, "sh": "echo > new; " + late}),
                             ("partial timeout", {"sleep": 30, "sh": "echo > new; " + late})):
            with self.subTest(status), mock.patch.object(external_model, "ANSWER_TIMEOUT", 1.0 if "timeout" in status else 60), \
                    mock.patch.object(external_cli, "ORPHAN_GRACE", 0.1):
                self.assertStatus(self.run_steps(step), status)
                self.assertEqual(subprocess.run(["pgrep", "-f", "late/[.]git"], capture_output=True).stdout, b"")
                self.assertFalse((self.work / "late").exists())
                (self.work / "new").unlink()


if __name__ == "__main__":
    unittest.main()
