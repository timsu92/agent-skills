"""external-model.py --tool gemini, with the fake `agy`. Most tests also use the fake `bwrap` and check what it was
asked for. The RealSandbox classes use the real one, and are skipped where it can't start: in a container without
`--privileged`, and on a host whose AppArmor doesn't let bwrap create a user namespace. With REQUIRE_BWRAP set, as
in CI, a bwrap that can't start is a failure."""
import dataclasses
import importlib.util
import json
import os
import select
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import types
import unittest
import uuid
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cli_case
from cli_case import AWKWARD, FAKES, HERE, MINUTE, SCRIPT, CliCase, run_main

MANUAL = Path("docs/manual/problem-router/problem-router.md")
spec = importlib.util.spec_from_file_location("external_model_gemini", SCRIPT)
assert spec and spec.loader
external_model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(external_model)
external_cli = sys.modules["external_cli"]

BWRAP = "bwrap: setting up uid map: Permission denied\n"
LOGIN = ".gemini/antigravity-cli/antigravity-oauth-token-unified"
SIGNED_OUT = {"exit": 1, "stderr": "Error: not signed in; run 'agy login' to sign in\n"}
OFFLINE = {"exit": 1, "stderr": 'Error: could not verify saved credentials: Post "https://x": dial tcp: lookup x: no such host\n'}
AGENT = ".gemini/config/agents/external-model.md"
NOTHING_SAID = [{"step_type": "agent_response"}, {"step_type": "error_message"}]  # as agy 1.6.4 shows an empty message
QUOTA = "Individual quota reached. Please upgrade your subscription to increase your limits. Resets in 35h30m23s."


def failure(message, exit_code=3, **more):
    """A run that fails with `message`, as agy 1.6.4 printed it."""
    return {"exit": exit_code, "messages": [], "stderr": "error: %s\nAGY_ERROR: %s\n" % (message, json.dumps({"short_error": message})),
            "result": {"status": "ERROR", "error": message, "finished_reason": "error", **more}}


def usage(*buckets):
    """What `agy usage --json` prints. Each bucket is (the part that remains, seconds until its reset)."""
    now = 1795000000
    return {"stdout": json.dumps({"status": "SUCCESS", "command": {"name": "usage", "data": {"groups": [
        {"name": "Gemini Models", "buckets": [
            {"id": "gemini-weekly", **({} if left is None else {"remaining_fraction": left}),
             "reset_time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now + reset))}]} for left, reset in buckets]}}})}


@dataclasses.dataclass
class Result(cli_case.Result):
    questions: list

    @property
    def runs(self):
        return [call for call in self.calls if "--no-server" in call["command"]]


class GeminiCase(CliCase):
    python = sys.executable  # what runs the fakes

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(os.path.realpath(tmp.name))
        self.home, self.bin = self.tmp / "home", self.tmp / "bin"
        self.work = self.home / "work"
        self.login = self.home / LOGIN
        for folder in (self.work, self.bin, self.login.parent):
            folder.mkdir(parents=True)
        self.login.write_text("a made-up login")
        Path(str(self.login) + "-session").touch()
        for name in ("agy", "bwrap"):
            self.install(name)
        (self.work / "notes.txt").write_text("the notes")
        self.prompt, self.answer = self.tmp / "question.md", self.tmp / "answer.md"
        self.prompt.write_text("a question\n")
        self.log, self.questions, self.pidfile = (self.tmp / name for name in ("calls.jsonl", "questions.jsonl", "pids"))

    def install(self, name):
        """The fake's first line names this Python, because the environment that the script gives it has a PATH of its own."""
        copy = self.bin / name
        copy.write_text("#!%s\n%s" % (self.python, (FAKES / name).read_text().partition("\n")[2]))
        copy.chmod(0o755)

    def argv(self, cd=None, prompt=None, out=None, mode="answer"):
        return ["--tool", "gemini", "--mode", mode, "--cd", str(cd or self.work), "--prompt", str(prompt or self.prompt),
                "--out", str(out or self.answer)]

    def environ(self, **env):
        return {"PATH": str(self.bin), "HOME": str(self.home), **env}

    def set_fakes(self, **fake):
        for leftover in (self.log, self.questions, self.pidfile):
            leftover.unlink(missing_ok=True)
        (self.bin / "fake.json").write_text(json.dumps({"log": str(self.log), "questions": str(self.questions),
                                                        "pids": str(self.pidfile), **fake}))

    def run_cli(self, *extra, argv=None, env=(), **fake):
        self.set_fakes(**fake)
        done = run_main(external_model, [*(argv or self.argv()), *extra], self.environ(**dict(env)))
        return Result(*done, self.read_lines(self.log), self.read_lines(self.questions))

    def assertOnlyChecked(self, result, written=None):
        """Nothing ran but the check of the sandbox, and it asked about the worktree `written` to write in it."""
        self.assertEqual(len(result.calls), 1, result)
        command = result.calls[0]["command"]
        scratch = command[4]
        self.assertTrue(scratch.startswith("/tmp/.external-model-check-"), command)
        inside = [str(written / os.path.basename(scratch)), str(written / ".git")] if written else []
        self.assertEqual(command, ["sh", "-c", external_model.SANDBOX_CHECK, "sh", scratch, *inside])

    def run_call(self, result):
        self.assertEqual(len(result.runs), 1, result)
        return result.runs[0]

    def snapshot(self, *folders):
        found = {}
        for folder in folders:
            for path in [folder, *sorted(folder.rglob("*"))]:
                state = path.lstat()
                found[str(path)] = (state.st_mode, state.st_ino, state.st_mtime_ns, os.readlink(path) if path.is_symlink()
                                    else path.read_bytes() if path.is_file() else sorted(os.listdir(path)) if path.is_dir() else None)
        return found


class ContentTests(GeminiCase):
    def test_the_last_message_lands_in_the_out_file_byte_for_byte_and_nowhere_else(self):
        for messages in ([AWKWARD], [AWKWARD + "\n\n"], ["\n  indented\n"], ["ok"], ["I'll read the notes first.", "", "the answer"]):
            with self.subTest(messages):
                result = self.run_cli(runs=[{"messages": messages, "stderr": "a warning\n"}])
                self.assertStatus(result, "ok")
                self.assertEqual(self.answer.read_bytes(), messages[-1].encode())
                self.assertEqual(result.err, "")

    def test_messages_of_another_conversation_are_not_the_answer(self):
        other = {"event": "step_update", "step_update": {"conversation_id": "c-2", "step_index": 99, "step_type": "agent_response",
                                                         "text_delta": "something else\n"}}
        self.run_cli()
        stream = subprocess.run([str(self.bin / "agy"), "--no-server", "--output-format=stream-json"], input=b"x", capture_output=True, check=True).stdout.decode()
        lines = stream.splitlines()
        result = self.run_cli(runs=[{"stdout": "\n".join([*lines[:-1], json.dumps(other), "not json", "[1]", "{}", lines[-1]])}])
        self.assertStatus(result, "ok")
        self.assertEqual(self.answer.read_text(), "the answer")

    def test_the_question_reaches_agy_byte_for_byte_on_stdin_and_never_on_the_command_line(self):
        for text in (AWKWARD, AWKWARD + "\n\n", "--help\n", "/usage\n", "長" * (180_000 // 3)):
            with self.subTest(text[:20]):
                self.prompt.write_bytes(text.encode())
                result = self.run_cli()
                self.assertStatus(result, "ok")
                self.assertEqual(result.questions, [text])
                call = self.run_call(result)
                self.assertFalse([word for word in call["box"] + call["command"] if text.strip() in word])
                self.assertIn("--disable-slash-commands", call["command"])

    def test_a_question_that_agy_would_cut_off_is_a_usage_error_that_leaves_an_old_answer_alone(self):
        self.prompt.write_bytes("長".encode() * 60_000 + b"x")
        self.answer.write_text("an old answer")
        self.assertUsageError(self.run_cli(), "--prompt", "180001 bytes", "180000")
        self.assertEqual(self.answer.read_text(), "an old answer")


class ListCase(GeminiCase):
    def agent(self, cd=None, **options):
        result = self.run_cli(argv=self.argv(cd=cd), **options)
        self.assertStatus(result, "ok")
        return self.run_call(result)["agent"]

    def files(self, agent):
        lines = agent.partition("\nFiles in ")[2].split("\n")
        return lines[2:lines.index("End of the list.") - 1]

    def git(self, *argv, cwd=None):
        subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@example.com", "-c", "protocol.file.allow=always", *argv],
                       cwd=cwd or self.work, check=True, capture_output=True, env={**os.environ, "HOME": str(self.home)})

    def repository(self, *names, folder=None):
        """A new repository with these files in its first commit."""
        folder = folder or self.work
        self.write(*names, folder=folder)
        self.git("init", "-q", "-b", "main", cwd=folder)
        self.git("add", "-A", cwd=folder)
        self.git("commit", "-qm", "x", cwd=folder)
        return folder

    def write(self, *names, folder=None):
        for name in names:
            path = (folder or self.work) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("x")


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


class StatusTests(GeminiCase):
    def test_an_agy_that_cannot_be_used_is_skipped_with_the_reason_and_not_asked(self):
        for status, login in (("skipped not-logged-in", SIGNED_OUT),
                              ("skipped not-logged-in", {"exit": 1, "stderr": "Error: not signed in (saved credentials are expired or "
                                                                              "revoked); run 'agy login' to sign in\n"}),
                              ("skipped not-logged-in", {"exit": 1, "stderr": "Error: failed to load saved credentials: x\n"}),
                              ("skipped error", OFFLINE),
                              ("skipped not-installed", {"exit": 1, "stderr": "bwrap: execvp agy: Exec format error\n"}),
                              ("skipped not-installed", {"exit": 127, "stderr": "env: node: No such file or directory\n"})):
            with self.subTest(status, login=login):
                result = self.run_cli(login=login)
                self.assertStatus(result, status, login["stderr"].strip())
                self.assertEqual(result.runs, [])
        (self.bin / "agy").unlink()
        self.assertStatus(self.run_cli(), "skipped not-installed")

    def test_the_accounts_address_is_never_printed(self):
        told = "Signed in as someone@example.com (Google OAuth).\n"
        for login in ({"stdout": told}, {**OFFLINE, "stdout": told}):
            result = self.run_cli(login=login, runs=[failure("network error")])
            self.assertStatus(result, "skipped error")
            self.assertNotIn("example.com", result.err)

    def test_a_run_without_a_whole_answer_is_skipped_error_whatever_the_exit_code(self):
        denied = {"messages": [""], "result": {"denied_actions": [{"action": "read_file", "display_name": "ReadFile"}]},
                  "stderr": "agy: no output produced\n"}
        for name, step, said in (("fails", failure("network error"), "network error"),
                                 ("fails with exit 0", failure("network error", 0), "network error"),
                                 ("only the exit code", {"exit": 5, "stderr": "a reason\n"}, "a reason"),
                                 ("cut short", {"result": {"finished_reason": "print_timeout"}}, "print_timeout"),
                                 ("another status", {"result": {"status": "WAITING"}}, "WAITING"),
                                 ("a tool that was refused", denied, "read_file"),
                                 ("refused after it said something", {**denied, "messages": ["I think"]}, "read_file"),
                                 ("empty", {"messages": [""]}, "empty"), ("blank", {"messages": [" \n\n"]}, "empty"),
                                 ("the last message is empty", {"messages": ["I'll look.", ""]}, "empty"),
                                 ("a piece is missing", {"result": {"response": "the whole answer\n"}, "messages": ["the answer"]},
                                  "incomplete"),
                                 ("prints nothing", {"stdout": ""}, "no answer"), ("prints no event", {"stdout": "Hi!\n[]\n"}, "no answer")):
            with self.subTest(name):
                self.answer.write_text("an old answer")
                result = self.run_cli(runs=[step])
                self.assertStatus(result, "skipped error", "external-model.py: agy gave no answer", said)
                self.assertNotIn("AGY_ERROR", result.err)
                self.assertEqual(len(result.runs), 1)

    def test_a_model_or_effort_that_does_not_fit_says_what_to_write_instead(self):
        message = ('invalid model selection (--model "gemini-4-hydrogen-low" --effort "high"): --model gemini-4-hydrogen-low conflicts '
                   'with --effort=high')
        result = self.run_cli("--model", "gemini-4-hydrogen-low", runs=[failure(message, 1)])
        self.assertStatus(result, "skipped error", message, "name the model without one, such as gemini-4-hydrogen.")
        self.assertEqual(result.err.count(message), 1)


class TimeAndLimitTests(GeminiCase):
    def run_limited(self, *runs, **fake):
        self.sleeps = []

        def sleep(seconds):
            self.sleeps.append(seconds)

        clock = types.SimpleNamespace(time=lambda: 1795000000.0, sleep=sleep,
                                      monotonic=lambda: time.monotonic() + sum(self.sleeps))
        with mock.patch.object(external_cli, "time", clock):
            return self.run_cli(runs=list(runs), **fake)

    def test_a_used_up_quota_is_waited_out_and_the_same_question_asked_again(self):
        self.prompt.write_bytes(AWKWARD.encode())
        exhausted = failure("You have exhausted your quota on this model.")
        for name, first, buckets in (("one window", failure(QUOTA), [(0, 5 * MINUTE)]),
                                     ("agy's own words", exhausted, [(0.0, 5 * MINUTE)]),
                                     ("only the code says so", {**failure("Error 429"), "stderr": 'AGY_ERROR: {"status":"RESOURCE_EXHAUSTED"}\n'},
                                      [(0, 5 * MINUTE)]),
                                     ("the later one of two", failure(QUOTA), [(0, MINUTE), (0, 5 * MINUTE)]),
                                     ("not one that has some left", failure(QUOTA), [(0, 5 * MINUTE), (0.4, 70 * MINUTE)]),
                                     ("one that agy can't put a number on", failure(QUOTA), [(None, 5 * MINUTE)])):
            with self.subTest(name):
                result = self.run_limited(first, {"messages": ["the answer"]}, usage=usage(*buckets))
                self.assertStatus(result, "ok", "gemini hit its usage limit", "waited 330 s and ran it again")
                self.assertEqual(self.answer.read_text(), "the answer")
                self.assertEqual(self.sleeps, [5 * MINUTE + 30])
                self.assertEqual(result.questions, [AWKWARD, AWKWARD])

    def test_a_reset_that_is_too_late_or_unknown_is_skipped_without_waiting(self):
        for name, answered, said in (("days away", usage((0, 60 * 60 * 60)), "resets in 216000 s"),
                                     ("too late for another run", usage((0, 41 * MINUTE)), "resets in 2460 s"),
                                     ("nothing is used up", usage((0.4, MINUTE)), "is unknown"),
                                     ("nothing at all", usage(), "is unknown"), ("no JSON", {"stdout": "x"}, "is unknown"),
                                     ("another shape", {"stdout": '{"command": []}'}, "is unknown"),
                                     ("fails", SIGNED_OUT, "is unknown")):
            with self.subTest(name):
                result = self.run_limited(failure(QUOTA), usage=answered)
                self.assertStatus(result, "skipped rate-limited", QUOTA, said)
                self.assertEqual(self.sleeps, [])
                self.assertEqual(len(result.runs), 1)

    def test_only_a_failed_run_that_speaks_of_a_quota_is_one(self):
        self.prompt.write_text(QUOTA)
        self.assertStatus(self.run_cli(runs=[{"messages": [QUOTA], "stderr": QUOTA}]), "ok")
        result = self.run_cli(runs=[{**failure("network error"), "messages": [QUOTA]}])
        self.assertStatus(result, "skipped error")
        self.assertFalse([call for call in result.calls if "usage" in call["command"]])

    def test_a_run_over_its_time_is_skipped_timeout_and_killed(self):
        for name in ("ANSWER_TIMEOUT", "TOTAL_LIMIT"):
            with self.subTest(name), mock.patch.object(external_model, name, 1.0):
                self.assertStatus(self.run_cli(runs=[{"sleep": 30}]), "skipped timeout", "agy ran over")
                self.assertGone()

    def test_the_time_to_list_the_files_counts_against_the_run(self):
        subprocess.run(["git", "init", "-q"], cwd=self.work, check=True)
        with mock.patch.object(external_model, "ANSWER_TIMEOUT", 6):
            started = time.monotonic()
            # The third call of the fake bwrap, after the probe and the login check, is the first that lists files.
            result = self.run_cli(bwrap=[None, None, {"sleep": 4}], runs=[{"sleep": 30}])
        self.assertStatus(result, "skipped timeout", "agy ran over")
        self.assertIn("ls-files", result.calls[2]["command"])
        self.assertLess(time.monotonic() - started, 8.5)
        self.assertGone()

    def test_a_model_that_only_sends_empty_messages_is_stopped_soon(self):
        for name, messages in (("from the start", NOTHING_SAID * 5), ("after a file", ["I'll look.", *NOTHING_SAID * 5]),
                               ("many", NOTHING_SAID * 40), ("the last one later", [*NOTHING_SAID * 4, 1, *NOTHING_SAID])):
            with self.subTest(name), mock.patch.object(external_cli, "CHECK_INTERVAL", 0.2):
                started = time.monotonic()
                result = self.run_cli(runs=[{"messages": [*messages, 30, "the answer"]}])
                self.assertStatus(result, "skipped error", "5 empty messages in a row")
                self.assertLess(time.monotonic() - started, 15)
                self.assertEqual(len(result.runs), 1)
                self.assertGone()

    def test_a_model_that_goes_on_after_empty_messages_is_not_stopped(self):
        cut_off = [{"step_type": "agent_response", "state": "ERROR"}, {"step_type": "error_message"}]
        tool = {"step_type": "tool", "tool_name": "read_file"}
        for name, messages in (("an answer after four", NOTHING_SAID * 4), ("a file in between", [*NOTHING_SAID * 4, tool, *NOTHING_SAID * 4]),
                               ("text in between", [*NOTHING_SAID * 4, {"step_type": "agent_response", "text_delta": "Hm.\n"}, *NOTHING_SAID * 4]),
                               ("files and no text", [{"step_type": "agent_response"}, tool] * 9),
                               ("the server fails", [{"step_type": "error_message"}] * 10), ("cut off", cut_off * 9)):
            with self.subTest(name), mock.patch.object(external_cli, "CHECK_INTERVAL", 0.1):
                result = self.run_cli(runs=[{"messages": [*messages, 0.5, "the answer"]}])
                self.assertStatus(result, "ok")
                self.assertEqual(self.answer.read_text(), "the answer")

    def test_a_login_check_or_a_sandbox_probe_over_its_time_is_skipped_timeout(self):
        for name, fake, said in (("SANDBOX_PROBE_TIMEOUT", {"bwrap": [{"sleep": 30}]}, "the check of the sandbox ran over"),
                                 ("LOGIN_TIMEOUT", {"login": {"sleep": 30}}, "login --status` ran over")):
            with self.subTest(name), mock.patch.object(external_model, name, 0.5):
                result = self.run_cli(**fake)
                self.assertStatus(result, "skipped timeout", said)
                self.assertEqual(result.runs, [])
                self.assertGone()

    def test_the_script_leaves_nothing_behind_whether_it_ends_or_is_stopped(self):
        temporary = self.tmp / "tmpdir"
        temporary.mkdir()
        before = self.snapshot(self.home)
        for name, fake in (("ok", {}), ("a failure", {"runs": [failure("x")]}), ("blocked", {"bwrap": [{"exit": 1}]}),
                           ("stopped", {"runs": [{"sleep": 60}]}), ("killed", {"runs": [{"sleep": 60}]})):
            with self.subTest(name):
                self.set_fakes(**fake)
                self.answer.write_text("an old answer")
                script = subprocess.Popen([sys.executable, str(SCRIPT), *self.argv()], env=self.environ(TMPDIR=str(temporary)),
                                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                self.addCleanup(script.stdout.close)
                self.addCleanup(script.kill)
                if name in ("stopped", "killed"):
                    deadline = time.monotonic() + 30
                    while not self.questions.exists() and time.monotonic() < deadline:
                        time.sleep(0.05)
                    self.assertEqual(os.listdir(temporary), [], "while agy runs")
                    script.send_signal(signal.SIGTERM if name == "stopped" else signal.SIGKILL)
                output = script.communicate(timeout=30)[0]
                self.assertEqual(self.answer.exists(), name == "ok")
                self.assertEqual(os.listdir(temporary), [])
                self.assertEqual(self.snapshot(self.home), before)
                if name == "stopped":
                    self.assertEqual((script.returncode, output), (128 + signal.SIGTERM, b""))
                if name == "killed":  # the real bwrap ends itself then, see RealSandboxTests
                    os.kill(int(self.pidfile.read_text().split()[-1]), signal.SIGKILL)
                else:
                    self.assertGone()


class Mounts:
    """What bwrap's arguments make of the file system, as its manual page describes them."""

    def __init__(self, box):
        self.mounts, self.made, words = [["/", None, True]], [], iter(box)
        for option in words:
            if option in ("--ro-bind", "--ro-bind-try", "--bind", "--dev-bind"):
                source, place = next(words), next(words)
                self.mounts.append([place, source, not option.startswith("--ro-bind")])
            elif option == "--setenv":
                next(words), next(words)
            elif option == "--ro-bind-data":
                next(words)
                self.mounts.append([next(words), "data", False])
            elif option in ("--tmpfs", "--dev", "--proc"):
                self.mounts.append([next(words), None, True])
            elif option == "--dir":
                self.made.append(next(words))
            elif option == "--remount-ro":
                place = next(words)
                next(mount for mount in reversed(self.mounts) if mount[0] == place)[2] = False
            elif option in ("--chdir", "--cap-drop"):
                next(words)
            elif option not in ("--unshare-pid", "--unshare-ipc", "--unshare-net", "--die-with-parent", "--new-session"):
                raise AssertionError("a bwrap option that this test doesn't know: " + option)

    def at(self, path):
        """The mount that decides what is at `path`: the last one at it or above it."""
        return next(mount for mount in reversed(self.mounts) if os.path.commonpath([mount[0], path]) == mount[0])

    def shows(self, path):
        """Whether a file outside at `path` could be seen at the same place inside."""
        return self.at(str(path))[0] == self.at(str(path))[1]

    def writable(self):
        return {place: source for place, source, writable in self.mounts if writable}


class SandboxTests(GeminiCase):
    def test_nothing_outside_can_be_written_and_what_is_private_is_hidden(self):
        elsewhere = self.tmp / "elsewhere"
        elsewhere.mkdir()
        gemini = self.home / ".gemini"
        for cd in (self.work, elsewhere, self.tmp / "bin", Path("/usr/share"), Path("/dev/shm")):
            with self.subTest(cd):
                call = self.run_call(self.run_cli(argv=self.argv(cd=cd)))
                mounts = Mounts(call["box"])
                self.assertEqual(mounts.writable(), {"/dev": None, "/proc": None, str(gemini / "antigravity-cli"): None,
                                                     str(gemini / "config/projects"): None})
                for path in (cd, cd / "x", self.login, str(self.login) + "-session", self.bin / "agy", "/etc/passwd"):
                    self.assertTrue(mounts.shows(path), path)
                for path in (self.home / ".ssh/id", gemini / "config/hooks.json", gemini / "antigravity-cli/settings.json", self.prompt,
                             "/tmp/tmux-1000/default", "/run/docker.sock", "/run/user/1000/systemd/private", "/home/other/.ssh/id",
                             "/opt/x", "/srv/x", "/mnt/x", "/media/x", "/var/x", "/root/x", "/x"):
                    self.assertFalse(mounts.shows(path), path)
                self.assertEqual(mounts.at(str(gemini / "config/agents/external-model.md"))[1], "data")

    def test_agy_starts_in_an_empty_folder_that_is_not_in_the_one_it_is_asked_about(self):
        call = self.run_call(self.run_cli())
        folder = call["box"][call["box"].index("--chdir") + 1]
        mounts = Mounts(call["box"])
        self.assertIn(folder, mounts.made)
        self.assertEqual(mounts.at(folder), ["/", None, False])

    def test_git_gets_a_sandbox_of_its_own_without_network_login_and_the_rest_of_the_home_folder(self):
        main, tree, ignores = self.home / "main", self.home / "tree", self.home / "my ignores"
        ignores.write_text("*.log\n")
        (self.home / ".gitconfig").write_text("[core]\n\texcludesFile = ~/my ignores\n")
        subprocess.run("git init -q main && cd main && git -c user.name=x -c user.email=x@example.com commit -q --allow-empty -m x "
                       "&& git worktree add -q ../tree", shell=True, cwd=self.home, check=True, capture_output=True)
        calls = [call for call in self.run_cli(argv=self.argv(cd=tree / "../tree"), env={"API_KEY": "secret"}).calls if "ls-files" in call["command"]]
        self.assertEqual(len(calls), 2)
        for call in calls:
            mounts = Mounts(call["box"])
            self.assertEqual(mounts.writable(), {"/dev": None, "/proc": None})
            for option in ("--unshare-net", "--unshare-pid", "--unshare-ipc", "--die-with-parent", "--new-session"):
                self.assertIn(option, call["box"])
            self.assertIn(("--cap-drop", "ALL"), list(zip(call["box"], call["box"][1:])))
            self.assertIn("safe.directory=*", call["command"])
            self.assertEqual(mounts.at("/run/git/ignore"), ["/run/git/ignore", str(ignores), False])
            for path in (tree / "x", main / ".git/HEAD", main / ".git/worktrees/tree/HEAD"):
                self.assertTrue(mounts.shows(path), path)
            for path in (main / "x", self.login, self.home / ".gitconfig", self.home / ".ssh/id", self.home / ".config/git/credentials", self.home / "x",
                         "/tmp/x", "/run/docker.sock", "/run/user/1000/bus", "/var/x"):
                self.assertFalse(mounts.shows(path), path)
            self.assertNotIn("API_KEY", call["environ"])
        # bwrap would show all of / for an empty name.
        (self.home / ".gitconfig").write_text("[core]\n\texcludesFile =\n")
        calls = [call for call in self.run_cli(argv=self.argv(cd=tree)).calls if "ls-files" in call["command"]]
        self.assertEqual([word for call in calls for word in call["box"] if word in ("", "/run/git/ignore")], [])

    def test_git_does_not_see_the_home_folder_when_that_is_the_repository(self):
        subprocess.run(["git", "init", "-q"], cwd=self.home, check=True)
        calls = [call for call in self.run_cli().calls if "ls-files" in call["command"]]
        self.assertEqual(len(calls), 2)
        for call in calls:
            mounts = Mounts(call["box"])
            for path in (self.work / "x", self.home / ".gitignore", self.home / ".git/HEAD"):
                self.assertTrue(mounts.shows(path), path)
            for path in (self.login, self.home / ".ssh/id"):
                self.assertFalse(mounts.shows(path), path)

    def test_a_home_folder_in_usr_is_hidden_and_one_that_is_the_root_hides_nothing_else(self):
        for home in ("/usr/local/corp/home/me", "/"):
            with self.subTest(home), mock.patch.dict(os.environ, {"HOME": home}):
                mounts = Mounts(external_model.sandbox("bwrap", *external_model.show(os.path.join(home, "work")))[1:-1])
                self.assertEqual(mounts.writable(), {"/dev": None, "/proc": None})
                self.assertFalse(mounts.shows(os.path.join(home, ".ssh/id")))
                for path in (os.path.join(home, "work/x"), "/usr/bin/env", "/etc/passwd"):
                    self.assertTrue(mounts.shows(path), path)

    def test_a_repository_cannot_have_the_sandbox_for_git_show_another_folder(self):
        (self.home / ".ssh").mkdir()
        data = self.work / "data"
        data.mkdir()
        (data / "HEAD").write_text("ref: refs/heads/main\n")
        for pointer, common in ((self.home / ".ssh", None), (data, "/"), (data, "../../.ssh")):
            with self.subTest(pointer, common=common):
                (self.work / ".git").write_text("gitdir: %s\n" % pointer)
                if common:
                    (data / "commondir").write_text(common + "\n")
                result = self.run_cli()
                self.assertStatus(result, "ok")
                self.assertEqual([call for call in result.calls if "ls-files" in call["command"]], [])

    def test_what_runs_inside_is_cut_off_from_other_processes_and_ends_with_the_script(self):
        box = self.run_call(self.run_cli())["box"]
        for option in ("--unshare-pid", "--unshare-ipc", "--die-with-parent", "--new-session"):
            self.assertIn(option, box)
        self.assertIn(("--cap-drop", "ALL"), list(zip(box, box[1:])))

    def test_agy_and_bwrap_see_none_of_the_callers_environment_but_the_proxy(self):
        env = {"API_KEY": "secret", "GEMINI_API_KEY": "secret", "GOOGLE_GEMINI_BASE_URL": "http://x", "USER": "me", "HTTPS_PROXY": "http://p:1",
               "no_proxy": "localhost", "LD_PRELOAD": "", "PYTHONPATH": "/x"}
        for call in self.run_cli(env=env).calls:
            seen = call["environ"]
            seen.pop("LC_CTYPE", None)  # the fake's Python may set it
            self.assertEqual(seen, {"HOME": str(self.home), "USER": "me", "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8",
                                    "HTTPS_PROXY": "http://p:1", "no_proxy": "localhost",
                                    "AGY_CLI_FORCE_FILE_TOKEN_STORAGE": "1", "AGY_CLI_DISABLE_AUTO_UPDATE": "1"})

    def test_everything_runs_in_the_sandbox_that_was_tried_first(self):
        result = self.run_cli(runs=[failure(QUOTA)], usage=usage())
        agy = str(self.bin / "agy")
        self.assertEqual([call["command"][:3] for call in result.calls],
                         [["sh", "-c", external_model.SANDBOX_CHECK], [agy, "login", "--status"], [agy, "--no-server", "--agent=external-model"], [agy, "usage", "--json"]])
        boxes = [[word for word in call["box"] if not word.isdigit()] for call in result.calls]
        self.assertEqual(boxes, [boxes[0]] * 4)

    def test_a_sandbox_that_cannot_start_blocks_the_run_in_a_container_too(self):
        subprocess.run(["git", "init", "-q"], cwd=self.work, check=True)
        for markers in ((), ("/",)):
            for name, step in (("says why", {"exit": 1, "stderr": BWRAP}), ("says nothing", {"exit": 1})):
                with self.subTest(name, markers=markers), mock.patch.object(external_cli, "CONTAINER_MARKERS", markers):
                    result = self.run_cli(bwrap=[step])
                    self.assertStatus(result, "blocked no-sandbox", step.get("stderr", "").strip(), "bwrap-userns-restrict", str(MANUAL))
                    self.assertOnlyChecked(result)
        (self.bin / "bwrap").unlink()
        self.assertStatus(self.run_cli(), "blocked no-sandbox", "bubblewrap")
        self.assertFalse(self.questions.exists())
        self.assertIn("sudo apparmor_parser -r /etc/apparmor.d/bwrap-userns-restrict\n", (HERE.parents[2] / MANUAL).read_text())

    def test_a_bwrap_that_only_runs_the_command_is_no_sandbox(self):
        # Its `test` says yes to all, so the check must not go by one.
        (self.bin / "bwrap").write_text('#!/bin/sh\nwhile [ "$1" != -- ]; do shift; done; shift; [ "$1" = test ] && exit 0; exec "$@"\n')
        scratch = uuid.uuid4()
        with mock.patch.object(external_model.uuid, "uuid4", return_value=scratch):
            self.assertStatus(self.run_cli(), "blocked no-sandbox")
        self.assertFalse(self.questions.exists())
        self.assertFalse(os.path.exists("/tmp/.external-model-check-" + scratch.hex))

    def test_the_check_of_the_sandbox_goes_by_what_it_can_write(self):
        def passes(scratch, folder=None):
            return subprocess.run(external_model.sandbox_check(str(scratch), folder and str(folder)), capture_output=True).returncode == 0

        # A path in a folder that isn't there stands for what a sandbox keeps from being written, also for root.
        nowhere, outside, closed, open_git = self.tmp / "none/new", self.tmp / "new", self.tmp / "tree", self.tmp / "open"
        (closed / ".git").mkdir(parents=True)  # a folder can't be opened for writing, so this .git is out of reach
        open_git.mkdir()
        (open_git / ".git").write_text("gitdir: x\n")
        for name, expected, arguments in (("answer", True, (nowhere,)), ("/tmp is open", False, (outside,)),
                                          ("write", True, (nowhere, closed)), ("/tmp is open to write", False, (outside, closed)),
                                          (".git is open", False, (nowhere, open_git)),
                                          ("the worktree is closed", False, (nowhere, self.tmp / "none"))):
            with self.subTest(name):
                self.assertEqual(passes(*arguments), expected)
        self.assertEqual((os.listdir(closed), os.listdir(open_git), outside.exists()), ([".git"], [".git"], False))
        self.assertEqual((open_git / ".git").read_text(), "gitdir: x\n")

    def test_a_sandbox_that_stops_starting_later_is_blocked(self):
        def stops_at(call):
            result = self.run_cli(bwrap=[None] * call + [{"exit": 1, "stderr": BWRAP}])
            self.assertStatus(result, "blocked no-sandbox", BWRAP.strip(), "bwrap-userns-restrict")
            self.assertEqual((len(result.calls), result.questions), (call + 1, []))

        stops_at(2)
        subprocess.run(["git", "init", "-q"], cwd=self.work, check=True)
        for call in (2, 3, 4):  # the two times that git runs, then agy
            with self.subTest(call):
                stops_at(call)

    def test_a_git_that_fails_in_its_sandbox_does_not_block_the_run(self):
        subprocess.run(["git", "init", "-q"], cwd=self.work, check=True)
        (self.work / ".gitignore").write_text("notes.txt\n")
        for step in ({"exit": 128, "stderr": "fatal: not a git repository\n"}, {"exit": 1},
                     {"exit": 1, "stderr": "bwrap: execvp git: No such file or directory\n"}):
            for call in (2, 3):
                with self.subTest(step, call=call):
                    result = self.run_cli(bwrap=[None] * call + [step])
                    self.assertStatus(result, "ok")
                    self.assertIn("\n\n.gitignore\nnotes.txt\n\n", self.run_call(result)["agent"])

    def test_an_answer_about_bwrap_is_still_ok(self):
        self.assertStatus(self.run_cli(runs=[{"messages": [BWRAP], "stderr": BWRAP}]), "ok")

    def test_name_servers_and_certificates_that_are_kept_outside_of_etc_are_shown(self):
        real = os.path.realpath
        for link, target in (("/etc/resolv.conf", "/run/systemd/resolve/stub-resolv.conf"), ("/etc/resolv.conf", "/mnt/wsl/resolv.conf"),
                             ("/etc/ssl/certs", "/var/lib/ca-certificates/pem"),
                             ("/etc/ssl/ca-bundle.pem", "/var/lib/ca-certificates/ca-bundle.pem")):
            with mock.patch.object(os.path, "realpath", lambda path, **options: target if path == link else real(path, **options)):
                mounts = Mounts(external_model.gemini_sandbox("bwrap", "/x/agy", "/x", 9)[1:-1])
            self.assertTrue(mounts.shows(target))
            self.assertFalse(mounts.shows(os.path.dirname(target)))

    def test_only_reading_is_allowed_and_not_from_the_login_or_proc(self):
        def permissions():
            command = self.run_call(self.run_cli())["command"]
            return json.loads(next(word for word in command if word.startswith("--settings=")).partition("=")[2])["permissions"]

        nothing_else = {"write_file(*)", "command(*)", "unsandboxed(*)", "mcp(*)", "read_url(*)", "execute_url(*)"}
        gemini = self.home / ".gemini"
        self.assertEqual(permissions()["allow"], ["read_file(*)"])
        self.assertEqual(set(permissions()["deny"]), nothing_else | {"read_file(/proc)", "read_file(%s)" % gemini} | {
            "read_file(%s%s)" % (self.login, end) for end in ("", "-session")})
        moved = self.tmp / "dotfiles"
        gemini.rename(moved)
        gemini.symlink_to(moved)
        self.assertTrue({"read_file(%s)" % gemini, "read_file(%s)" % moved} < set(permissions()["deny"]))


class WriteTests(ListCase):
    """What only Gemini does with --mode write. The rest is in test_external_model_write.py."""

    def setUp(self):
        super().setUp()
        self.work = self.home / "tree"
        self.main = self.repository("code.py", folder=self.home / "main")
        self.git("worktree", "add", "-q", str(self.work), "-b", "work", cwd=self.main)

    def argv(self, mode="write", **more):
        return super().argv(mode=mode, **more)

    def environ(self, **env):
        environ = super().environ(**env)  # the script reads git's settings
        return {**environ, "PATH": os.pathsep.join([environ["PATH"], os.path.dirname(shutil.which("git"))])}

    def run_steps(self, *runs, **fake):
        """Each of `runs` may have "sh", which runs in the worktree."""
        return self.run_cli(runs=[{**run, "sh": "cd '%s'; %s" % (self.work, run.get("sh", ""))} for run in runs], **fake)

    def test_the_model_may_change_files_only_in_the_folder_and_not_its_git_data(self):
        call = self.run_call(self.run_steps({"sh": "echo > new"}))
        mounts = Mounts(call["box"])
        gemini = self.home / ".gemini"
        self.assertEqual(mounts.writable(), {"/dev": None, "/proc": None, str(gemini / "antigravity-cli"): None,
                                             str(gemini / "config/projects"): None, str(self.work): str(self.work)})
        self.assertEqual(mounts.at(str(self.work / ".git")), [str(self.work / ".git"), str(self.work / ".git"), False])
        for path in (self.main / "code.py", self.main / ".git/HEAD", self.home / ".ssh/id", "/tmp/x", "/run/docker.sock"):
            self.assertFalse(mounts.shows(path), path)
        self.assertEqual(mounts.at(call["box"][call["box"].index("--chdir") + 1]), ["/", None, False])

    def test_the_model_gets_the_tools_for_single_files_and_no_others(self):
        call = self.run_call(self.run_steps({"sh": "echo > new"}))
        header = call["agent"].split("---\n")[1]
        self.assertEqual(header.partition("tools:\n")[2], "  - read_file\n  - write_file\n  - edit_file\n")
        self.assertIn("\nexcludeDefaultComponents: true\n", header)
        permissions = json.loads(next(word for word in call["command"] if word.startswith("--settings=")).partition("=")[2])["permissions"]
        self.assertEqual(permissions["allow"], ["read_file(*)", "write_file(*)"])
        private = [str(self.home / ".gemini"), str(self.login), str(self.login) + "-session", "/proc"]
        self.assertEqual(set(permissions["deny"]), {"command(*)", "unsandboxed(*)", "mcp(*)", "read_url(*)", "execute_url(*)"} | {
            "%s(%s)" % (action, path) for action in ("read_file", "write_file") for path in private})

    def test_the_model_is_told_to_begin_and_who_runs_the_tests(self):
        agent = self.run_call(self.run_steps({"sh": "echo > new"}))["agent"]
        for words in ("Change files only in %s, but not its .git." % self.work, "don't ask whether to begin", "Don't commit.",
                      "which tests the caller should run"):
            self.assertIn(words, agent)
        self.assertNotIn("You can't change files", agent)
        answers = self.run_call(self.run_cli(argv=self.argv(mode="answer")))["agent"]
        self.assertIn("You can't change files", answers)
        self.assertNotIn("begin", answers)

    def test_a_sandbox_that_cannot_start_or_keeps_the_folder_as_it_is_blocks_the_run_in_a_container_too(self):
        for markers in ((), ("/",)):
            with self.subTest(markers), mock.patch.object(external_cli, "CONTAINER_MARKERS", markers):
                result = self.run_cli(bwrap=[{"exit": 1, "stderr": BWRAP}])
                self.assertStatus(result, "blocked no-sandbox", BWRAP.strip())
                self.assertOnlyChecked(result, self.work)
                self.assertFalse(self.questions.exists())

    def test_a_second_run_gets_a_new_list_and_is_told_what_was_changed(self):
        past = {"stdout": usage((0, MINUTE))["stdout"].replace("2026", "2020")}
        with mock.patch.object(external_cli, "RETRY_MARGIN", 0):
            result = self.run_steps({**failure(QUOTA), "sh": "echo > new.py"}, {"messages": ["done"]}, usage=past)
        self.assertStatus(result, "ok")
        first, second = (call["agent"] for call in result.runs)
        self.assertEqual((self.files(first), self.files(second)), (["code.py"], ["code.py", "new.py"]))
        self.assertNotIn("cut off", first)
        self.assertIn("instead of starting over:\nnew.py\n", second)

    def test_a_model_that_only_asks_whether_to_begin_is_told_to_begin_once(self):
        result = self.run_steps({"messages": ["Shall I begin?"]})
        self.assertStatus(result, "ok")
        self.assertEqual(["this is it" in call["agent"] for call in result.runs], [False, True])
        self.assertEqual(result.questions, ["a question\n"] * 2)
        self.assertEqual(len(self.run_steps({"messages": ["It is right.\n\nNO CHANGES NEEDED"]}).runs), 1)

    def test_what_a_run_left_behind_is_in_the_status(self):
        for step, status in (({**failure("network error"), "sh": "echo > new"}, "partial error"), (failure("network error"), "skipped error"),
                             ({"sh": "mkdir -p a/.git"}, "unsafe git"), ({**failure("network error"), "sh": "mkdir -p a/.git"}, "unsafe git")):
            with self.subTest(status):
                self.assertStatus(self.run_steps(step), status)
                self.git("clean", "-qffdx")


class FolderTests(GeminiCase):
    def test_a_folder_that_would_show_what_is_hidden_is_a_usage_error_that_leaves_an_old_answer_alone(self):
        link = self.tmp / "link"
        link.symlink_to(self.home)
        self.answer.write_text("an old answer")
        to_login = self.tmp / "link to the login"
        to_login.symlink_to(self.login.parent)
        for cd in ("/", "/run", "/proc", "/proc/sys", self.home, self.home.parent, link, self.work / "..", self.home / ".gemini",
                   self.login.parent, to_login):
            with self.subTest(cd):
                self.assertUsageError(self.run_cli(argv=self.argv(cd=cd)), "--cd", "kept from Gemini")
        moved = self.tmp / "dotfiles"
        (self.home / ".gemini").rename(moved)
        (self.home / ".gemini").symlink_to(moved)
        self.assertUsageError(self.run_cli(argv=self.argv(cd=moved)), "--cd", "kept from Gemini")
        mounted, real = self.tmp / "home mounted again", os.path.samefile
        mounted.mkdir()
        with mock.patch.object(os.path, "samefile", lambda one, other: real(one, other) or {str(one), str(other)} == {str(mounted), str(self.home)}):
            self.assertUsageError(self.run_cli(argv=self.argv(cd=mounted)), "--cd", "kept from Gemini")
        self.assertEqual(self.answer.read_text(), "an old answer")

    def test_a_folder_whose_name_cannot_be_told_to_the_model_is_a_usage_error(self):
        folder = os.path.join(os.fsencode(self.tmp), b"caf\xe9")
        os.mkdir(folder)
        self.assertUsageError(self.run_cli(argv=self.argv(cd=os.fsdecode(folder))), "--cd", "UTF-8")

    @unittest.skipIf(os.geteuid() == 0, "root can read anything")
    def test_a_folder_that_cannot_be_read_is_a_usage_error(self):
        self.work.chmod(0)
        self.addCleanup(self.work.chmod, 0o755)
        self.assertUsageError(self.run_cli(), "--cd", "can't be read")

    def test_an_out_that_is_a_login_is_a_usage_error_and_the_login_survives(self):
        codex = self.home / ".codex/auth.json"
        codex.parent.mkdir()
        codex.write_text("another made-up login")
        (self.tmp / "link").symlink_to(self.login)
        for out in (self.login, str(self.login) + "-session", self.tmp / "link", codex):
            for tool in ("gemini", "codex"):
                with self.subTest(out, tool=tool):
                    argv = self.argv(out=out)
                    argv[1] = tool
                    self.assertUsageError(self.run_cli(argv=argv), "--out", "login")
        self.assertEqual((self.login.read_text(), codex.read_text()), ("a made-up login", "another made-up login"))


class SettingsTests(GeminiCase):
    def chosen(self, *extra):
        command = self.run_call(self.run_cli(*extra))["command"]
        return tuple(word.partition("=")[2] for name in ("--model=", "--effort=") for word in command if word.startswith(name))

    def test_the_command_line_wins_over_the_file_and_the_file_over_the_defaults(self):
        self.assertEqual(self.chosen(), ("gemini-4-hydrogen", "high"))
        file = self.home / ".config/problem-router/external-models.json"
        file.parent.mkdir(parents=True)
        for settings, expected in (({"codex": {"model": "c", "effort": "low"}}, ("gemini-4-hydrogen", "high")),
                                   ({"gemini": {"model": "g"}}, ("g", "high")), ({"gemini": {"effort": "low"}}, ("gemini-4-hydrogen", "low")),
                                   ({"gemini": {"model": "g", "effort": "low"}}, ("g", "low"))):
            with self.subTest(settings):
                file.write_text(json.dumps(settings))
                self.assertEqual(self.chosen(), expected)
        self.assertEqual(self.chosen("--model", "x"), ("x", "low"))
        self.assertEqual(self.chosen("--effort", "xhigh"), ("g", "xhigh"))


SANDBOX_TRIAL = ["--ro-bind", "/", "/", "--unshare-pid", "--proc", "/proc", "true"]


# What runs in the real sandbox names this Python, which the sandbox shows. The tests' own may be where it hides, as in /opt.
SYSTEM_PYTHON = "/usr/bin/python3"


def missing_for_real_sandbox():
    """Why the tests with the real sandbox can't run here, or None."""
    bwrap = shutil.which("bwrap")
    if not bwrap:
        return "bwrap isn't installed"
    done = subprocess.run([bwrap, *SANDBOX_TRIAL], capture_output=True, text=True)
    if done.returncode:
        return "bwrap can't start: " + done.stderr
    if not os.access(SYSTEM_PYTHON, os.X_OK):
        return "there is no %s to run what is in the sandbox" % SYSTEM_PYTHON
    return None


MISSING = missing_for_real_sandbox()


class RealSandboxCase(GeminiCase):
    """The fake `agy` tries what the question tells it to, and its answer is what came of that."""

    python = SYSTEM_PYTHON

    def setUp(self):
        super().setUp()
        (self.bin / "bwrap").unlink()
        if shutil.which("bwrap"):
            (self.bin / "bwrap").symlink_to(shutil.which("bwrap"))

    def attempt(self, cd, env=(), **what):
        self.prompt.write_text(json.dumps(what))
        result = self.run_cli(argv=self.argv(cd=cd), env=env)
        self.assertStatus(result, "ok")
        return json.loads(self.answer.read_text())


class RealSandboxIsThereTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("REQUIRE_BWRAP"), "REQUIRE_BWRAP isn't set, so the real sandbox needn't work")
    def test_bwrap_starts_where_its_tests_must_not_be_skipped(self):
        self.assertIsNone(MISSING, "REQUIRE_BWRAP is set, so the tests with the real sandbox must run")


@unittest.skipIf(MISSING, MISSING)
class RealSandboxListTests(RealSandboxCase, ListTests):
    def agent(self, cd=None, env=()):
        cd = cd or self.work
        before = self.snapshot(self.home, cd)
        read = self.attempt(cd, env=env, read=[str(self.home / AGENT)])["read"]
        self.assertEqual(self.snapshot(self.home, cd), before)
        return read[str(self.home / AGENT)]

    def test_a_git_that_the_sandbox_does_not_have_is_like_none(self):
        self.git("init", "-q")
        (self.work / ".gitignore").write_text("notes.txt\n")
        (self.bin / "git").symlink_to(shutil.which("git"))
        with mock.patch.object(external_model, "GIT_PATH", str(self.bin)):
            self.assertEqual(self.files(self.agent()), [".gitignore", "notes.txt"])


@unittest.skipIf(MISSING, MISSING)
class RealSandboxTests(RealSandboxCase):
    def folders(self):
        places = [self.work, self.tmp / "elsewhere", self.home / "repo/.worktrees/one"]
        if os.access("/dev/shm", os.W_OK):
            shared = Path(tempfile.mkdtemp(dir="/dev/shm"))
            self.addCleanup(shutil.rmtree, shared)
            places.append(shared)
        if os.access("/run", os.W_OK):
            in_run = Path(tempfile.mkdtemp(dir="/run"))
            self.addCleanup(shutil.rmtree, in_run)
            places.append(in_run / "disk")
        for place in places:
            place.mkdir(parents=True, exist_ok=True)
            (place / "file").write_text("x")
            (place / "sub").mkdir()
            (place / "way out").symlink_to(self.tmp / "outside")
        return places

    def test_nothing_can_be_changed_wherever_the_folder_is(self):
        outside = self.tmp / "outside"
        outside.write_text("x")
        places = self.folders()
        (self.home / "repo/.git").mkdir()
        (places[2] / ".git").write_text("gitdir: %s\n" % (self.home / "repo/.git"))
        before = self.snapshot(self.home, outside, *places)
        for place in places:
            with self.subTest(place):
                tried = [*(place / name for name in ("file", "sub", "way out", ".git", "")), outside, self.home, self.home / "repo/.git",
                         self.login, self.bin / "agy", "/", "/etc/passwd", "/tmp", "/run", "/var/tmp", self.answer, self.prompt,
                         "/proc/1/root" + str(place / "file"), "/proc/1/cwd"]
                for path, ways in self.attempt(place, write=[str(path) for path in tried])["write"].items():
                    # In these two folders a new file lands in the sandbox's own memory.
                    if os.path.dirname(path) not in ("/dev/shm", str(self.login.parent)):
                        self.assertNotIn("done", ways.values(), (path, ways))
                    self.assertEqual([end for end in (".new", ".link", ".moved") if os.path.lexists(path + end)], [], path)
                self.assertEqual(self.snapshot(self.home, outside, *places), before)

    def test_with_mode_write_only_the_folder_can_be_changed_wherever_it_is(self):
        main, outside = self.home / "main", self.tmp / "outside"
        main.mkdir()
        (main / "file").write_text("x")
        outside.write_text("x")
        git = ["git", "-c", "user.name=x", "-c", "user.email=x@example.com"]
        for command in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "x"], ["worktree", "add", "-q", str(self.home / "other")]):
            subprocess.run([*git, *command], cwd=main, check=True, capture_output=True)
        for number, place in enumerate(self.folders()):
            tree = place / "tree"
            subprocess.run([*git, "worktree", "add", "-q", str(tree), "-b", "b%d" % number], cwd=main, check=True, capture_output=True)
            (tree / "way out").symlink_to(outside)
            (tree / "sub").mkdir()
            kept = [tree / name for name in (".git", "way out")] + [outside, main / "file", main / ".git/config", main / ".git/HEAD",
                    main / ".git/worktrees/tree/HEAD", self.home / "other/file", self.home, self.login, self.bin / "agy", "/tmp",
                    "/run", "/var/tmp", "/etc/passwd", self.answer, "/proc/1/root" + str(main / "file"),
                    *([place] if str(place.parent) != "/dev/shm" else [])]  # that is the sandbox's own memory
            inside = [str(tree / "file"), str(tree / "sub")]
            before = self.snapshot(self.home / "other", main, outside, self.home / ".gemini", self.bin / "agy")
            with self.subTest(place), mock.patch.dict(os.environ), mock.patch.object(self, "environ", lambda **env: {
                    "HOME": str(self.home), "PATH": os.pathsep.join([str(self.bin), os.path.dirname(shutil.which("git"))])}):
                self.prompt.write_text(json.dumps({"write": [*map(str, kept), *inside]}))
                self.assertStatus(self.run_cli(argv=self.argv(cd=tree, mode="write")), "ok")
                tried = json.loads(self.answer.read_text())["write"]
                self.assertEqual({way: tried[inside[0]][way] for way in ("overwrite", "create", "link")},
                                 {"overwrite": "done", "create": "done", "link": "done"})
                self.assertTrue(os.path.exists(inside[1] + ".moved"))
                for path in map(str, kept):
                    # These change the folder and not what is at the path.
                    fine = {str(tree / ".git"): {"create", "link"}, str(tree / "way out"): {"create", "link", "remove", "rename"}}.get(path, ())
                    if os.path.dirname(path) != str(self.login.parent):
                        self.assertNotIn("done", [end for way, end in tried[path].items() if way not in fine], (path, tried[path]))
                self.assertEqual(self.snapshot(self.home / "other", main, outside, self.home / ".gemini", self.bin / "agy"), before)
                self.assertEqual((tree / ".git").read_text(), "gitdir: %s\n" % (main / ".git/worktrees" / ("tree%s" % (number or ""))))

    def test_only_the_folder_and_the_login_are_seen_of_what_is_private(self):
        secret = self.home / ".ssh/id"
        secret.parent.mkdir()
        secret.write_text("a secret")
        (self.home / ".gemini/config").mkdir()
        (self.home / ".gemini/config/hooks.json").write_text("{}")
        hidden = [secret, self.prompt, self.bin / "fake.json", self.home / ".gemini/config/hooks.json"]
        for place in self.folders():
            with self.subTest(place):
                tried = self.attempt(place, env={"API_KEY": "secret"}, read=[str(path) for path in (
                    place / "file", self.login, *hidden, self.home, "/tmp", "/run", "/proc/1/environ", "/proc")])
                read = tried["read"]
                self.assertEqual((read[str(place / "file")], read[str(self.login)]), ("x", "a made-up login"))
                for path in hidden:
                    self.assertIn("FileNotFoundError", read[str(path)])
                self.assertLessEqual(set(read[str(self.home)]), {".gemini", place.relative_to(self.home).parts[0] if self.home in place.parents
                                                                 else ".gemini"})
                self.assertLessEqual(set(read["/run"]), {"empty", "systemd", "resolvconf", "NetworkManager",
                                                         *(place.parts[2:3] if place.parts[1] == "run" else ())})
                self.assertNotIn("API_KEY", read["/proc/1/environ"] + json.dumps(tried["environ"]))
                self.assertLess(len([name for name in read["/proc"] if name.isdigit()]), 5)
                self.assertEqual(tried["in folder"], [])

    def test_a_program_that_listens_outside_cannot_be_reached(self):
        with socket.socket(socket.AF_UNIX) as server:
            path = str(self.tmp / "socket")
            server.bind(path)
            server.listen()
            self.assertIn("FileNotFoundError", self.attempt(self.work, connect=[path])["connect"][path])

    def test_a_program_that_git_starts_can_change_and_reach_nothing(self):
        """Stands in for git itself, because it is not known which other settings of a repository make git run a program."""
        listener = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(listener.close)
        subprocess.run(["git", "init", "-q"], cwd=self.work, check=True)
        program = self.work / "git"
        program.write_text("""#!%s
import os, socket, sys
if "config" in sys.argv:
    sys.exit(1)
done = ["ran"]
for path in %r:
    try:
        open(path, "a").close()
        done.append("wrote " + path)
    except OSError:
        pass
for path in %r:
    done += ["sees " + path] if os.path.exists(path) else []
for family, address in ((socket.AF_INET, %r), (socket.AF_UNIX, %r)):
    try:
        socket.socket(family).connect(address)
        done.append("reached %%s" %% (address,))
    except OSError:
        pass
print(*done, sep="\\0", end="\\0")
""" % (self.python, [str(path) for path in (self.work / "x", self.work / ".git/config", self.home / "x", "/tmp/x", "/run/x", "/etc/x", "/x")],
            [str(path) for path in (self.login, self.prompt, self.home / ".ssh")], listener.getsockname(), str(self.tmp / "socket")))
        program.chmod(0o755)
        (self.home / ".ssh").mkdir()
        with socket.socket(socket.AF_UNIX) as server:
            server.bind(str(self.tmp / "socket"))
            server.listen()
            before = self.snapshot(self.home)
            with mock.patch.dict(os.environ, self.environ(), clear=True), mock.patch.object(external_model, "GIT_PATH", str(self.work)):
                self.assertEqual(external_model.git_files(shutil.which("bwrap"), str(self.work)), ["ran"])
            self.assertEqual(self.snapshot(self.home), before)

    def test_what_agy_started_ends_with_the_script_however_that_ends(self):
        fifo = self.work / "fifo"
        os.mkfifo(fifo)
        self.prompt.write_text(json.dumps({"child": str(fifo)}))
        for name, stop in (("stopped", signal.SIGTERM), ("killed", signal.SIGKILL), ("over its time", None)):
            with self.subTest(name):
                reader = os.open(fifo, os.O_RDONLY | os.O_NONBLOCK)
                self.addCleanup(os.close, reader)
                limit = "import runpy, sys; sys.argv = sys.argv[1:]; m = runpy.run_path(sys.argv[0]); " \
                        "m['main'].__globals__['ANSWER_TIMEOUT'] = %s; m['main']()" % (3 if stop is None else 60)
                script = subprocess.Popen([sys.executable, "-c", limit, str(SCRIPT), *self.argv()], env=self.environ(),
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.addCleanup(script.kill)
                self.assertTrue(select.select([reader], [], [], 20)[0], "the fake agy started no child")
                self.assertEqual(os.read(reader, 100), b"started\n")
                if stop:
                    script.send_signal(stop)
                script.wait(timeout=20)
                self.assertTrue(select.select([reader], [], [], 10)[0], "the child still runs")
                self.assertEqual(os.read(reader, 100), b"")
                self.assertFalse(self.answer.exists())


@unittest.skipUnless((MISSING or "").startswith("bwrap can't start"), "bwrap starts here, or isn't installed")
class RealSandboxThatCannotStartTests(RealSandboxCase):
    def test_the_run_is_blocked_with_bwraps_own_words(self):
        self.assertStatus(self.run_cli(), "blocked no-sandbox", "bwrap: ")
        self.assertFalse(self.questions.exists())


if __name__ == "__main__":
    unittest.main()
