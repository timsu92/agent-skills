"""Every test runs its own tmux server with `-L` or `-S` and `-f /dev/null`, so it never touches the developer's tmux.
In CI (CI=true) a missing tmux or zsh fails instead of being left out, so the checks cannot silently stop. What the real
Claude Code does with the command is checked by open-owner-real/run.sh. The tests run from bash here and from zsh in
test_open_owner_zsh.py. Keep each shell in a file of its own: CI runs test files side by side and is meant to take
under two minutes. What --own-session does is tested in test_open_owner_own_session.py and its zsh file."""
import json
import os
import pathlib
import shutil
import signal
import subprocess
import tempfile
import time
import unittest
import uuid

ROOT = pathlib.Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "plugins/problem-router/skills/problem-router/open-owner.sh"
FAKES = pathlib.Path(__file__).with_name("fakes")
CI = os.environ.get("CI") == "true"

if shutil.which("tmux") is None and not CI:
    raise unittest.SkipTest("tmux is not installed")


class Tmux:
    """The user's tmux with one window that the script runs in, and a fake claude."""
    shell = rc = ask = plain = None

    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        for name in "home", "repo", "fake/sessions", "fake/calls":
            (self.tmp / name).mkdir(parents=True)
        self.env = {
            "PATH": f"{FAKES}:{os.environ['PATH']}", "HOME": str(self.tmp / "home"), "LANG": "C.UTF-8",
            "TERM": "xterm-256color", "FAKE_CLAUDE_DIR": str(self.tmp / "fake"), "OPEN_OWNER_TIMEOUT": "15",
        }
        # Ubuntu's global zshrc runs compinit, which can stop the startup with a question of its own
        (self.tmp / "home" / ".zshenv").write_text("skip_global_compinit=1\n")
        self.write_rc("")
        self.start_server("-L", f"open-owner-test-{uuid.uuid4().hex[:8]}")
        self.file = self.tmp / "first.md"
        self.file.write_text("你是這一組的 owner。\n")

    def start_server(self, *server):
        """The user's tmux from here on, with one window that the script runs in."""
        self.server = list(server)
        self.tmux("start-server", ";", "set-option", "-g", "default-shell", shutil.which(self.shell), ";",
                  "new-session", "-d", "-s", "user", "-n", "main", "-x", "150", "-y", "40", "sleep 300")
        path, pid, self.pane = self.tmux(
            "display-message", "-p", "-t", "=user:", "#{socket_path}\t#{pid}\t#{pane_id}").split("\t")
        # tmux writes a \ before some $ in what it prints.
        self.socket_path = server[1] if server[0] == "-S" else path
        self.addCleanup(pathlib.Path(self.socket_path).unlink, missing_ok=True)
        self.addCleanup(subprocess.run, ["tmux", "-S", self.socket_path, "kill-server"], capture_output=True)
        self.env |= {"TMUX": f"{self.socket_path},{pid},0", "TMUX_PANE": self.pane}

    def write_rc(self, first):
        # /etc/profile sets PATH again in a login shell.
        (self.tmp / "home" / self.rc).write_text(f"{first}\nPATH='{self.env['PATH']}'\nPS1='ready> '\n")

    def tmux(self, *args):
        env = {k: v for k, v in self.env.items() if not k.startswith("TMUX")}
        return subprocess.run(["tmux", *self.server, "-f", "/dev/null", *args], env=env, check=True,
                              capture_output=True, text=True).stdout.strip()

    def windows(self):
        return self.tmux("list-windows", "-a", "-F", "#{session_name}:#{window_name}").splitlines()

    def sessions(self):
        return sorted(self.tmux("list-sessions", "-F", "#{session_name}").splitlines())

    def popen(self, name="75-main-flow", folder=None, file=None, own=False, **env):
        command = ["bash", str(SCRIPT), *["--own-session"] * own, name, str(folder or self.tmp / "repo"),
                   str(file or self.file)]
        return subprocess.Popen(command, env={k: v for k, v in (self.env | env).items() if v is not None},
                                cwd=self.tmp, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def open(self, *args, **kwargs):
        process = self.popen(*args, **kwargs)
        out, err = process.communicate(timeout=50)
        return process.returncode, out, err

    def opened(self, *args, **kwargs):
        code, self.out, self.err = self.open(*args, **kwargs)
        self.assertEqual(code, 0, self.err)
        newest = max((self.tmp / "fake/calls").iterdir(), key=lambda path: path.stat().st_mtime_ns)
        return json.loads(newest.read_text())

    def refused(self, text, *args, **kwargs):
        code, out, err = self.open(*args, **kwargs)
        self.assertEqual((code, out), (1, ""), err)
        self.assertIn(text, err)
        self.assertEqual(self.windows(), ["user:main"])
        return err

    def behave(self, *how):
        (self.tmp / "fake/behaviour").write_text(", ".join(how))
        (self.tmp / "fake/failed").unlink(missing_ok=True)

    def wait(self, condition):
        deadline = time.monotonic() + 15
        while not condition():
            self.assertLess(time.monotonic(), deadline, "waited 15 seconds")
            time.sleep(0.05)

    def screen(self):
        return self.tmux("capture-pane", "-p", "-t", "user:75-main-flow")

    def looks(self, process, more):
        """Returns once the script has read the list that many more times, or has ended."""
        looked = self.tmp / "fake/looked"
        count = lambda: len(looked.read_text().splitlines()) if looked.exists() else 0
        start = count()
        self.wait(lambda: process.poll() is not None or count() >= start + more)

    def let_go(self, process, what, result):
        """Lets the fake go on, and returns once the script has looked at the result, or has ended."""
        (self.tmp / "fake" / what).touch()
        self.wait(lambda: any(result in path.read_text() for folder in ("fake/sessions", "home/.claude/projects/-repo")
                              for path in (self.tmp / folder).glob("*.json*")))
        self.looks(process, 3)

    def pause(self, process):
        """Stops the script between two looks, until SIGCONT. Nothing that it started still runs then."""
        os.kill(process.pid, signal.SIGSTOP)
        state = lambda pid: pathlib.Path(f"/proc/{pid}/stat").read_text().rsplit(") ", 1)[1][0]
        children = pathlib.Path(f"/proc/{process.pid}/task/{process.pid}/children")
        self.wait(lambda: state(process.pid) == "T" and all(state(pid) == "Z" for pid in children.read_text().split()))

    def stopped(self, process):
        process.terminate()
        return process.communicate(timeout=50)


class OpenOwner(Tmux):
    def test_the_owner_gets_the_file_as_its_first_prompt(self):
        text = "a\tb `date` $HOME $(date) \"q\" 's' \\ !! 中文；結尾;\n\n第二段\n;"
        self.file.write_text(text + "\n")
        call = self.opened()
        self.assertEqual(call["argv"][1:], ["--name=75-main-flow", "--", text])
        self.assertEqual(call["cwd"], str(self.tmp / "repo"))
        self.assertEqual(call["env"]["CLAUDE_CODE_NO_FLICKER"], "1")

    def test_prints_the_pane_and_the_name_once_the_owner_is_working(self):
        self.opened()
        self.assertGreater(time.time(), float((self.tmp / "fake/started").read_text()))
        pane = self.tmux("list-panes", "-t", "user:75-main-flow", "-F", "#{pane_id}")
        self.assertEqual(self.out, f"pane: {pane}\nname: 75-main-flow\n")

    def test_opens_in_the_callers_tmux_session_without_taking_the_screen(self):
        self.tmux("new-session", "-d", "-s", "newer", "-n", "main", "sleep 300")
        self.opened()
        self.assertEqual(self.windows(), ["newer:main", "user:main", "user:75-main-flow"])
        self.assertEqual(self.tmux("display-message", "-p", "-t", "user:", "#{window_name}"), "main")

    def test_the_owner_runs_under_the_shell(self):
        self.opened()
        pid = self.tmux("display-message", "-p", "-t", "user:75-main-flow", "#{pane_pid}")
        self.assertIn(self.shell, pathlib.Path(f"/proc/{pid}/comm").read_text())

    def test_waits_for_a_question_the_shell_asks_at_startup(self):
        self.write_rc(self.ask)
        process = self.popen()
        self.wait(lambda: "user:75-main-flow" in self.windows() and "update?" in self.screen())
        time.sleep(1)
        self.assertNotIn("claude", self.screen())
        self.tmux("send-keys", "-t", "user:75-main-flow", "n")
        out, err = process.communicate(timeout=40)
        self.assertEqual((process.returncode, out.splitlines()[-1]), (0, "name: 75-main-flow"), err)

    def test_says_so_when_nobody_answers_the_question(self):
        self.write_rc(self.ask)
        self.assertIn("update?", self.refused("not ready for a command", OPEN_OWNER_TIMEOUT="2"))

    def test_waits_for_a_program_of_the_startup_files_that_reads_keys(self):
        # Both leave the terminal the way a line editor does.
        raw = "stty raw -echo; printf 'update? ' >&2; key=$(head -c1); stty sane", ["n"]
        readline = "read -e -p 'update? ' key", ["n", "Enter"]
        script, got = self.tmp / "ask.sh", self.tmp / "got"
        cases = ((raw, '"{}"'), (readline, '"{}"'), (raw, 'x=$("{}" </dev/tty)'),
                 # The process whose ID the pipeline's process group has ends first. zsh would feed the pipe to a script
                 # whose stdin is redirected, so this one redirects its read itself.
                 ((readline[0] + " </dev/tty", readline[1]), 'set -m; true | "{}"'),
                 # In a process group of its own. `read -e` catches the signal of Ctrl+Z, as full-screen programs do.
                 (readline, 'set -m; "{}"'))
        for number, ((ask, keys), call) in enumerate(cases):
            with self.subTest(ask, call=call):
                script.write_text(f"#!/usr/bin/env bash\n{ask}\nprintf %s \"$key\" >'{got}'\n")
                script.chmod(0o755)
                got.unlink(missing_ok=True)
                self.write_rc(call.format(script))
                process = self.popen(f"owner-{number}")
                self.wait(lambda: f"user:owner-{number}" in self.windows()
                          and "update?" in self.tmux("capture-pane", "-p", "-t", f"user:owner-{number}"))
                time.sleep(1)
                self.tmux("send-keys", "-t", f"user:owner-{number}", *keys)
                out, err = process.communicate(timeout=40)
                self.assertEqual(process.returncode, 0, err)
                self.assertEqual(got.read_text(), "n")

    def test_what_the_startup_files_leave_running_does_not_hold_it_up(self):
        # The last one starts another shell without exec, so the owner is opened in that one.
        for number, line in enumerate(("sleep 300 &", 'exec > >(tee -a "$HOME/log")',
                                       f"PATH='{self.env['PATH']}' {self.shell} {self.plain}")):
            with self.subTest(line):
                self.write_rc(line)
                self.opened(f"owner-{number}")

    def test_a_trap_of_the_startup_files_on_ctrl_z_does_not_hold_it_up(self):
        self.write_rc("trap 'x=1' TSTP")
        self.opened()

    def test_shows_the_screen_when_the_owner_does_not_start(self):
        self.behave("trust")
        self.assertIn("Trust this folder?", self.refused("did not start working", OPEN_OWNER_TIMEOUT="3"))

    def test_an_owner_that_has_begun_is_never_closed(self):
        dead = {"sessionId": "x", "name": "old", "kind": "background", "state": "working"}
        (self.tmp / "fake/sessions/dead.json").write_text(json.dumps(dead))
        for how in [], ["never busy"], ["no transcript"], ["list fails", "some work"], ["list hangs", "some work"]:
            with self.subTest(how):
                self.behave(*how)
                name = "-".join(["owner", *how]).replace(" ", "-")
                self.opened(name)
                self.assertIn(f"name: {name}\n", self.out)
                self.assertIn(f"user:{name}", self.windows())

    def test_an_owner_whose_first_answer_is_an_error_has_not_begun(self):
        self.behave("never busy", "api error")
        self.assertIn("Not logged in", self.refused("did not start working", OPEN_OWNER_TIMEOUT="4"))

    def test_says_what_went_wrong_with_looking_even_when_later_looks_work(self):
        for how in ["list fails"], ["list fails", "only once"]:
            with self.subTest(how):
                self.behave("trust", *how)
                self.assertIn("the list is broken", self.refused("did not start working", OPEN_OWNER_TIMEOUT="3"))

    def test_leaves_the_window_when_it_is_stopped_after_the_owner_began(self):
        self.behave("no transcript", "never busy")
        process = self.popen()
        self.wait((self.tmp / "fake/started").exists)
        session, = (self.tmp / "fake/sessions").glob("*.json")
        self.pause(process)
        taken = {"name": "75-main-flow-quiet-river", "status": "busy"}
        session.write_text(json.dumps({**json.loads(session.read_text()), **taken}))
        process.send_signal(signal.SIGTERM)
        process.send_signal(signal.SIGCONT)
        out, err = process.communicate(timeout=20)
        self.assertIn('the owner "75-main-flow-quiet-river" has begun', err)
        self.assertEqual(self.windows(), ["user:main", "user:75-main-flow"])

    def test_leaves_the_window_when_nobody_reads_the_result(self):
        process = self.popen()
        process.stdout.close()
        self.wait(lambda: process.poll() is not None)
        process.stderr.close()
        self.assertEqual(self.windows(), ["user:main", "user:75-main-flow"])

    def test_closes_the_window_when_it_is_stopped_halfway(self):
        self.behave("trust")
        process = self.popen()
        self.wait(lambda: any((self.tmp / "fake/calls").iterdir()))
        process.send_signal(signal.SIGTERM)
        process.communicate(timeout=20)
        self.assertEqual(self.windows(), ["user:main"])

    def test_a_name_in_use_gives_the_name_the_owner_really_has(self):
        self.opened()
        self.opened()
        self.assertIn("name: 75-main-flow-quiet-river\n", self.out)
        self.assertEqual(self.windows(), ["user:main", "user:75-main-flow", "user:75-main-flow-quiet-river"])

    def test_the_real_name_is_known_from_the_list_or_the_transcript_alone(self):
        self.opened()
        for how, name in (("list fails, some work", "75-main-flow-quiet-river"),
                          ("no transcript", "75-main-flow-quiet-river-2")):
            with self.subTest(how):
                self.behave(how)
                self.opened()
                self.assertIn(f"name: {name}\n", self.out)

    def test_what_python_writes_to_stderr_does_not_end_up_in_the_name(self):
        # Python says at its start that it does not know the category, and with PYTHONVERBOSE it also writes at its end.
        settings = ({"PYTHONWARNINGS": "default"}, {"PYTHONDEVMODE": "1"},
                    {"PYTHONWARNINGS": "ignore::no.such.Warning"}, {"PYTHONVERBOSE": "1"})
        for number, setting in enumerate(settings):
            with self.subTest(setting):
                self.opened(f"owner-{number}", **setting)
                self.assertIn(f"name: owner-{number}\n", self.out)
                self.assertNotIn("Warning", self.err)

    def test_what_python_writes_to_stderr_is_not_the_reason_of_a_failure(self):
        self.behave("trust")
        err = self.refused("did not start working", OPEN_OWNER_TIMEOUT="3", PYTHONWARNINGS="ignore::no.such.Warning")
        self.assertNotIn("went wrong", err)

    def test_the_owner_gets_the_callers_permission_mode(self):
        folder = self.tmp / "config/projects/-repo"
        folder.mkdir(parents=True)
        rows = [{"type": "permission-mode", "permissionMode": "default"},
                {"type": "user", "permissionMode": "bypassPermissions", "message": {}},
                {"type": "user", "toolUseResult": {"permissionMode": "plan"}},
                {"type": "assistant", "message": {"content": '"permissionMode":"plan"'}}]
        (folder / "abc.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows)
                                          + '{"type": "user", "permissionMode": "pl')  # still being written
        config = str(self.tmp / "config")
        call = self.opened(CLAUDE_CONFIG_DIR=config, CLAUDE_CODE_SESSION_ID="abc")
        self.assertEqual(call["argv"][2:5], ["--permission-mode", "bypassPermissions", "--"])
        self.assertEqual(call["env"]["CLAUDE_CONFIG_DIR"], config)
        self.assertEqual(self.err, "")

    def test_the_owner_uses_the_callers_config_folder_whatever_the_shell_sets(self):
        self.write_rc(f"export CLAUDE_CONFIG_DIR='{self.tmp}/other'")
        self.assertNotIn("CLAUDE_CONFIG_DIR", self.opened()["env"])
        config = str(self.tmp / "config 1")
        self.assertEqual(self.opened(CLAUDE_CONFIG_DIR=config)["env"]["CLAUDE_CONFIG_DIR"], config)

    def test_a_claude_that_the_user_wrapped_is_not_used(self):
        for wrapped in "alias claude='echo wrapped'", "claude() { echo wrapped; }":
            with self.subTest(wrapped):
                self.write_rc(wrapped)
                self.opened()

    def test_says_so_when_the_callers_permission_mode_is_unknown(self):
        self.assertNotIn("--permission-mode", self.opened()["argv"])
        self.assertIn("permission mode", self.err)

    def test_takes_relative_paths_and_odd_characters(self):
        folder = self.tmp / "c #H 'x' !! 專案"
        folder.mkdir()
        self.file.rename(folder / "first $x.md")
        call = self.opened("第 1 組", folder.name, f"{folder.name}/first $x.md")
        self.assertEqual(call["argv"][1:], ["--name=第 1 組", "--", "你是這一組的 owner。"])
        self.assertEqual(call["cwd"], str(folder))

    def test_names_that_mean_something_to_tmux(self):
        for name in "a#S", "-t", "b;", "c\\;":
            with self.subTest(name):
                self.assertEqual(self.opened(name)["argv"][1], f"--name={name}")
                self.assertEqual((self.out.splitlines()[1], self.err.count("\n")), (f"name: {name}", 1), self.err)
                shown = self.windows()[-1]
                self.assertEqual(shown.replace("\\\\", "\\"), f"user:{name}")

    def test_folders_that_mean_something_to_the_shell_or_tmux(self):
        for name in "a;", "b\\;", "#S":
            with self.subTest(name):
                (self.tmp / name).mkdir()
                self.assertEqual(self.opened(folder=self.tmp / name)["cwd"], str(self.tmp / name))
        (self.tmp / "other/repo").mkdir(parents=True)
        self.assertEqual(self.opened(folder="repo", CDPATH=str(self.tmp / "other"))["cwd"], str(self.tmp / "repo"))

    def test_says_so_at_once_when_the_shell_ends(self):
        self.write_rc("exit")
        for keep in "off", "on":
            self.tmux("set-option", "-g", "remain-on-exit", keep)
            start = time.monotonic()
            self.assertNotIn("No such file", self.refused("the shell ended"))
            self.assertLess(time.monotonic() - start, 5)

    def test_an_instruction_may_start_with_a_dash(self):
        self.file.write_text("-p 開頭\n")
        self.assertEqual(self.opened()["argv"][-2:], ["--", "-p 開頭"])

    def test_refuses_what_would_not_arrive_as_an_instruction(self):
        self.refused("cannot read", file="nothing.md")
        self.refused("cannot read", file=self.tmp / "repo")
        self.refused("no such folder", folder="nothing")
        self.refused("needs a name", name="")
        self.refused("not inside tmux", TMUX=None)
        for text, reason in (("\n \n", "empty"), ("/problem-router 開工\n", "starts with /"),
                             ("\n \t/cost\n", "starts with /"), ("\u3000\u00a0/cost\n", "starts with /"),
                             ("字" * 43691, "128 KiB")):
            self.file.write_text(text)
            self.refused(reason)

    def test_the_longest_instruction_arrives(self):
        text = "字" * 43690
        self.file.write_text(text + "\n")
        self.assertEqual(self.opened()["argv"][-1], text)

    def test_wrong_usage_exits_2(self):
        for arguments in ["x"], ["--own-session", "x", "y"]:
            result = subprocess.run(["bash", str(SCRIPT), *arguments], env=self.env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 2, arguments)
            self.assertIn("usage", result.stderr)


if CI or shutil.which("bash"):
    class OpenOwnerFromBash(OpenOwner, unittest.TestCase):
        shell, rc, plain = "bash", ".bash_profile", "--norc"
        ask = "read -rsn1 -p 'update? [y/n] '"

if __name__ == "__main__":
    unittest.main()
