"""What the test files of external-model.py --tool gemini share: the script, the fake `agy` and `bwrap`, and reading what
the sandbox was asked for."""
import dataclasses
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import cli_case
from cli_case import FAKES, SCRIPT, CliCase, run_main


spec = importlib.util.spec_from_file_location("external_model_gemini", SCRIPT)
assert spec and spec.loader
external_model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(external_model)
external_cli = sys.modules["external_cli"]

LOGIN = ".gemini/antigravity-cli/antigravity-oauth-token-unified"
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
        copy.write_text("#!%s -S\n%s" % (self.python, (FAKES / name).read_text().partition("\n")[2]))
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
        with self.new_out():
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
