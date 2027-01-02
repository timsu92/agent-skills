"""A tmux session has one coordinator. See test_open_owner.py, which holds what the open-owner tests share."""
import itertools
import json
import os
import shutil
import subprocess
import unittest
import uuid

from .test_open_owner import CI
from .test_open_owner_own_session import Outside


class Coordinator(Outside):
    def new_pane(self, name):
        """A window of the user's with a program that keeps running, as a coordinator does."""
        return self.tmux("new-window", "-d", "-P", "-F", "#{pane_id}", "-t", "=user:", "-n", name, "sleep 300")

    def coordinator(self, name, pane, config=None):
        """What the Bash tool of a live coordinator in that pane has in its environment."""
        session = str(uuid.uuid4())
        entry = {"pid": os.getpid(), "sessionId": session, "name": name, "kind": "interactive", "status": "idle",
                 "configDir": config}
        (self.tmp / "fake/sessions" / f"{session}.json").write_text(json.dumps(entry))
        env = {"TMUX_PANE": pane, "CLAUDE_CODE_SESSION_ID": session}
        return env | {"CLAUDE_CONFIG_DIR": config} if config else env

    def gone(self, coordinator):
        (self.tmp / "fake/sessions" / f"{coordinator['CLAUDE_CODE_SESSION_ID']}.json").unlink()

    def mark(self, session="=user:"):
        return self.tmux("show-options", "-qv", "-t", session, "@open-owner-coordinator")

    def of(self, pane, what):
        return self.tmux("display-message", "-p", "-t", pane, what)

    def paste(self, shell, command):
        env = {"PATH": os.environ["PATH"], "HOME": str(self.tmp / "home"), "TERM": "xterm-256color", "LANG": "C.UTF-8"}
        flags = ["-f"] if shell == "zsh" else ["--norc", "--noprofile"]
        subprocess.run([shutil.which(shell), *flags, "-c", command], env=env, check=True, capture_output=True,
                       timeout=20)

    def turned_away(self, coordinator, owner="owner"):
        """The line that moves the coordinator and the command that attaches to where it went."""
        before = self.windows(), self.mark()
        code, out, err = self.open(owner, **coordinator)
        self.assertEqual((code, out), (1, ""), err)
        self.assertEqual((self.windows(), self.mark()), before)
        *_, move, attach = err.splitlines()
        self.assertTrue(move.startswith("tmux "), err)
        self.err = err
        return move, attach.removeprefix("attach: ")

    def test_a_second_coordinator_is_turned_away_and_the_printed_line_moves_it(self):
        first = self.coordinator("main-session", self.new_pane("a"))
        self.opened(**first)
        shells = [shell for shell in ("bash", "zsh") if CI or shutil.which(shell)]
        for number, (base_index, shell) in enumerate(itertools.product("01", shells), 1):
            with self.subTest(shell, base_index=base_index):
                self.tmux("set-option", "-g", "base-index", base_index)
                pane = self.new_pane("b")
                second = self.coordinator("v1.2: 'b' $x #S 中;", pane)
                move, attach = self.turned_away(second)
                self.assertIn('already has a coordinator, "main-session" in window 1 (a)', self.err)
                running = self.of(pane, "#{pane_pid} #{window_width}x#{window_height}")
                self.paste(shell, move)
                new = "v1-2- 'b' -x #S 中;" + (f"-{number}" if number > 1 else "")
                self.assertEqual(self.of(pane, "#{session_name}"), new)
                self.assertEqual(self.tmux("list-windows", "-t", f"={new}:", "-F", "#{window_name}"), "b")
                self.assertEqual(self.of(pane, "#{pane_pid} #{window_width}x#{window_height}"), running)
                # $TMUX still names the session that it left. The owner's window gets the size that the coordinator had.
                self.opened(f"owner-{number}", **second)
                self.assertIn(f"{new}:owner-{number}", self.windows())
                self.assertEqual(self.of(f"={new}:owner-{number}", "#{window_width}x#{window_height}"), "150x40")
                self.assertEqual(self.mark(f"={new}:"), f"{pane} {second['CLAUDE_CODE_SESSION_ID']} -")
                self.assert_attaches(attach, new)

    def test_two_coordinators_in_one_window_are_taken_apart(self):
        pane = self.new_pane("a")
        first = self.coordinator("main-session", pane)
        self.opened(**first)
        with self.terminal(f"tmux -S '{self.socket_path}' a -t '=user'", "bash") as (tty, _):
            self.wait(lambda: tty in self.clients())
            # An unattached session that the line makes has to outlive it.
            self.tmux("set-option", "-g", "destroy-unattached", "on")
            for base_index, new in ("0", "second"), ("1", "coordinator"):
                with self.subTest(base_index=base_index):
                    self.tmux("set-option", "-g", "base-index", base_index)
                    other = self.tmux("split-window", "-d", "-P", "-F", "#{pane_id}", "-t", pane, "sleep 300")
                    # The list does not know the second one, so the session gets a name without it.
                    second = self.coordinator("second", other) if new == "second" else {
                        "TMUX_PANE": other, "CLAUDE_CODE_SESSION_ID": str(uuid.uuid4())}
                    move, attach = self.turned_away(second)
                    running = self.of(other, "#{pane_pid}")
                    self.paste("bash", move)
                    self.assertEqual(self.of(other, "#{session_name} #{window_panes} #{pane_pid}"), f"{new} 1 {running}")
                    self.assertEqual(self.tmux("list-windows", "-t", f"={new}:", "-F", "#{pane_id}"), other)
                    self.assertEqual(self.of(pane, "#{session_name} #{window_panes}"), "user 1")
                    self.assert_attaches(attach, new)

    def test_the_coordinator_itself_and_a_session_of_its_own_are_not_turned_away(self):
        pane = self.new_pane("a")
        self.opened("owner-1", **self.coordinator("main-session", pane))
        # The same pane with another session ID, as after /clear.
        again = self.coordinator("main-session", pane)
        self.opened("owner-2", **again)
        self.assertEqual(self.mark(), f"{pane} {again['CLAUDE_CODE_SESSION_ID']} -")
        # --resume keeps the session ID, and the pane it ran in before stays with its shell.
        pane = self.new_pane("c")
        self.opened("owner-3", **again | {"TMUX_PANE": pane})
        self.assertEqual(self.mark(), f"{pane} {again['CLAUDE_CODE_SESSION_ID']} -")
        held = self.mark()
        self.opened("apart", own=True, **self.coordinator("second", self.new_pane("b")))
        self.assertEqual((self.mark(), self.mark("=apart:")), (held, ""))

    def test_a_coordinator_that_is_gone_is_replaced(self):
        coordinators = []
        for number in range(5):
            pane = self.new_pane(f"c{number}")
            coordinators.append((pane, self.coordinator(f"c{number}", pane)))

        def takes_over(number):
            pane, env = coordinators[number]
            self.opened(f"owner-{number}", **env)
            self.assertEqual(self.mark(), f"{pane} {env['CLAUDE_CODE_SESSION_ID']} -")
        takes_over(0)
        self.gone(coordinators[0][1])
        takes_over(1)
        self.tmux("kill-pane", "-t", coordinators[1][0])
        takes_over(2)
        self.tmux("new-session", "-d", "-s", "elsewhere", "sleep 300")
        self.tmux("move-window", "-d", "-s", coordinators[2][0], "-t", "=elsewhere:")
        takes_over(3)
        # Without the list nobody can tell, so it opens and leaves the mark.
        held = self.mark()
        self.behave("list fails")
        self.opened("owner-4", **coordinators[4][1])
        self.assertEqual(self.mark(), held)

    def test_a_coordinator_with_another_config_folder_counts_as_long_as_it_runs(self):
        config = str(self.tmp / "c o'n \"#{x},} $y 中" / ("x" * 48))
        holder = self.coordinator("one", self.new_pane("a"), config)
        self.opened("owner-1", **holder)
        # Claude Code does not list the sessions of another config folder, so both ways round have to look in the other.
        for number, (name, folder) in enumerate((("two", None), ("three", config)), 2):
            with self.subTest(name):
                pane = self.new_pane(name)
                next_one = self.coordinator(name, pane, folder)
                move, _ = self.turned_away(next_one)
                self.assertIn(f'already has a coordinator, "{"one" if number == 2 else "two"}"', self.err)
                self.assertIn(f"'={name}:'", move)  # its own name, from its own folder
                self.gone(holder)
                self.opened(f"owner-{number}", **next_one)
                kept = folder.encode().hex() if folder else "-"
                self.assertEqual(self.mark(), f"{pane} {next_one['CLAUDE_CODE_SESSION_ID']} {kept}")
                holder = next_one

    def test_of_two_that_run_at_once_only_one_gets_the_mark(self):
        first = self.coordinator("main-session", self.new_pane("a"))
        self.opened(**first)
        self.gone(first)
        # A tmux that fixes the order that goes wrong when reading and writing the mark are two steps: both scripts read
        # the old mark before either writes, and the second writes only after the first has written and read it back.
        gate = self.tmp / "gate"
        gate.mkdir()
        (gate / "tmux").write_text(f"""#!/bin/sh
gate='{gate}'
case "$1 $*" in
  if-shell*@open-owner-coordinator* | set-option*@open-owner-coordinator*)
    if mkdir "$gate/writer" 2>/dev/null; then : >"$gate/writer/$PPID"
    else while [ ! -e "$gate/read-back" ]; do sleep 0.02; done
    fi ;;
esac
out=$('{shutil.which("tmux")}' "$@"); code=$?
if [ "$1" = show-options ]; then
  if [ -e "$gate/writer/$PPID" ]; then : >"$gate/read-back"
  else
    : >"$gate/reader-$PPID"
    while [ "$(ls "$gate" | grep -c '^reader-')" -lt 2 ]; do sleep 0.02; done
  fi
fi
[ -z "$out" ] || printf '%s\\n' "$out"
exit $code
""")
        (gate / "tmux").chmod(0o755)
        path = f"{self.tmp}/gate:{self.env['PATH']}"
        both = [self.popen(f"owner-{name}", PATH=path, **self.coordinator(name, self.new_pane(name)))
                for name in ("b", "c")]
        results = [(*process.communicate(timeout=50), process.returncode) for process in both]
        self.assertEqual(sorted(code for _, _, code in results), [0, 1], results)


if CI or shutil.which("bash"):
    class CoordinatorFromBash(Coordinator, unittest.TestCase):
        shell, rc = "bash", ".bash_profile"

if __name__ == "__main__":
    unittest.main()
