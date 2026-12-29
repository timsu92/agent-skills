import json
import os
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parents[2] / "plugins/problem-router/skills/problem-router"
REVIEW = ["codex-review.py", "review", "--base", "main", "--spec", "docs/spec.md"]
ANSWER = ["external-model.py", "--tool", "codex", "--mode", "answer", "--cd", ".", "--prompt", "question.md",
          "--out", "answer.md"]


class ScriptCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.server_log = self.tmp / "server.jsonl"
        (self.tmp / "question.md").write_text("a question\n")
        (self.tmp / "docs").mkdir()
        (self.tmp / "docs/spec.md").write_text("a spec\n")
        self.python = shutil.which("python3") or sys.executable
        self.env = {"PATH": os.pathsep.join([str(HERE / "fakes"), os.path.dirname(self.python)]),
                    "FAKE_CODEX_LOG": str(self.tmp / "calls.log"), "FAKE_CODEX_STDIN": str(self.tmp / "stdin.log"),
                    "FAKE_CODEX_EXEC_TEXT": "the answer", "HOME": str(self.tmp),
                    "FAKE_CODEX_APP_SERVER_LOG": str(self.server_log)}

    def run_script(self, folder, script, *args, command=(), **env):
        return subprocess.run([*command, str(folder / script), *args], env={**self.env, **env}, cwd=self.tmp,
                              capture_output=True, text=True)


class InstalledCopyTests(ScriptCase):
    def test_a_copy_of_the_skill_folder_runs_from_anywhere_and_leaves_nothing_in_it(self):
        installed = self.tmp / "cache/problem-router/skills/problem-router"
        shutil.copytree(SKILL, installed, ignore=shutil.ignore_patterns("__pycache__"))
        files = sorted(os.listdir(installed))
        for name, command, env in (("directly", (), {}), ("through python3", (self.python,), {}),
                                   ("in safe-path mode", (self.python,), {"PYTHONSAFEPATH": "1"})):
            for script, *args in (["codex-review.py", "check"], ANSWER):
                with self.subTest(name, script=script):
                    (self.tmp / "answer.md").unlink(missing_ok=True)
                    done = self.run_script(installed, script, *args, command=command, **env)
                    self.assertEqual((done.returncode, done.stdout, done.stderr), (0, "ok\n", ""))
                    self.assertEqual(sorted(os.listdir(installed)), files)


class StoppingTests(ScriptCase):
    def test_what_codex_started_is_stopped_along_with_it(self):
        fifo = self.tmp / "fifo"
        os.mkfifo(fifo)
        for script, *args in (REVIEW, ANSWER):
            with self.subTest(script):
                # The end of the FIFO is the child's end: a killed child that nobody reaped still has a pid.
                reader = os.open(fifo, os.O_RDONLY | os.O_NONBLOCK)
                self.addCleanup(os.close, reader)
                process = subprocess.Popen([str(SKILL / script), *args], cwd=self.tmp, stdout=subprocess.DEVNULL,
                                           env={**self.env, "FAKE_CODEX_CHILD": str(fifo), "FAKE_CODEX_EXEC_SLEEP": "30"})
                self.addCleanup(process.kill)
                self.assertTrue(select.select([reader], [], [], 20)[0], "the fake codex started no child")
                self.assertEqual(os.read(reader, 100), b"started\n")
                process.send_signal(signal.SIGTERM)
                process.wait(timeout=20)
                self.assertTrue(select.select([reader], [], [], 10)[0], "the child still runs")
                self.assertEqual(os.read(reader, 100), b"")


class CallerNameTests(ScriptCase):
    def test_the_limits_query_and_the_diagnostic_carry_the_name_of_the_script_that_ran(self):
        limits = {"rateLimits": {"primary": {"usedPercent": 100, "resetsAt": time.time() + 80 * 60}}}
        for script, *args in (REVIEW, ANSWER):
            with self.subTest(script):
                self.server_log.unlink(missing_ok=True)
                done = self.run_script(SKILL, script, *args, FAKE_CODEX_EXEC_EXIT="1",
                                       FAKE_CODEX_STDERR="You've hit your usage limit\n",
                                       FAKE_CODEX_RATE_LIMITS=json.dumps(limits))
                self.assertEqual(done.stdout, "skipped rate-limited\n")
                self.assertIn(script + ": codex hit its usage limit, which resets in", done.stderr)
                first = json.loads(self.server_log.read_text().splitlines()[0])
                self.assertEqual(first["params"]["clientInfo"]["name"], script.removesuffix(".py"))


if __name__ == "__main__":
    unittest.main()
