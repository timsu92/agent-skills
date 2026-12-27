#!/usr/bin/env bash
# open-owner.sh <name> <folder> <file with the first instruction>
#
# Opens a window in the tmux session this runs in, starts Claude Code under the user's shell (zsh or bash) there, and
# gives it the file's text as its first prompt. Run it from the session the owner will talk to: the owner gets the same
# permission mode and config folder, because Claude Code holds messages between a session that skips permission prompts
# and one that does not, and sessions with different config folders do not see each other.
#
# Once the owner is working on the instruction, prints `pane: <pane>` and `name: <name>`, exit 0. The name is not
# <name> when another session already had that one. Otherwise says why on stderr, leaves no window behind, exit 1.
#
# $OPEN_OWNER_TIMEOUT is how many seconds the shell, and then the owner, may take to get ready (default 50 each).
set -uo pipefail

pane='' tty='' actual=''
trap '[ -z "$pane" ] || tmux kill-pane -t "$pane"' EXIT

fail() {
  echo "open-owner.sh: $1" >&2
  if [ -n "$pane" ]; then
    echo "The window is closed again. This was on it:" >&2
    tmux capture-pane -p -J -t "$pane" | grep -v '^ *$' >&2
  fi
  exit 1
}

wait_until() {
  local end=$((SECONDS + ${OPEN_OWNER_TIMEOUT:-50}))
  until "$@"; do
    [ "$SECONDS" -lt "$end" ] || return 1
    sleep 0.3
  done
}

# Keys typed before the shell reads a command line go to whatever its startup files run, such as a question. Only the
# line editor of zsh turns inlcr on, and that of bash turns icrnl off. A question by `read` does neither.
shell_ready() {
  case $(tmux display-message -p -t "$pane" '#{pane_current_command}'):$(stty -a <"$tty") in
    zsh:*[[:space:]]inlcr* | bash:*-icrnl*) ;;
    *) return 1 ;;
  esac
}

# The name is final by the time a session is busy.
owner_working() {
  actual=$(claude agents --json | python3 -c '
import json, subprocess, sys
for session in json.load(sys.stdin):
    ps = subprocess.run(["ps", "-o", "tty=", "-p", str(session["pid"])], capture_output=True, text=True)
    if "/dev/" + ps.stdout.strip() == sys.argv[1] and session["status"] == "busy":
        print(session["name"])' "$tty" 2>/dev/null)
  [ -n "$actual" ]
}

# The mode of the last prompt in this session's transcript, whose last line may still be half written.
permission_mode() {
  [ -n "${CLAUDE_CODE_SESSION_ID:-}" ] || return 0
  cat "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/projects/*/"$CLAUDE_CODE_SESSION_ID.jsonl" 2>/dev/null | python3 -c '
import json, sys
mode = ""
for line in sys.stdin:
    if "\"permissionMode\"" in line and line.endswith("\n"):
        mode = json.loads(line).get("permissionMode") or mode
print(mode)' 2>/dev/null
}

[ $# -eq 3 ] || { echo "usage: open-owner.sh <name> <folder> <file with the first instruction>" >&2; exit 2; }
name=$1 file=$3
[ -n "$name" ] || fail "the owner needs a name"
folder=$(CDPATH='' cd -- "$2" 2>/dev/null && pwd) || fail "no such folder: $2"
case $file in /*) ;; *) file=$PWD/$file ;; esac
[ -f "$file" ] && [ -r "$file" ] || fail "cannot read the instruction file: $file"
# Linux takes at most 128 KiB in one argument.
[ "$(wc -c <"$file")" -lt 131072 ] || fail "the instruction is too long: $file has 128 KiB or more"
case $(<"$file") in
  /*) fail "the instruction starts with /, so Claude Code would run it as a command. Put a sentence first" ;;
  *[![:space:]]*) ;;
  *) fail "the instruction file is empty: $file" ;;
esac
[ -n "${TMUX:-}" ] || fail "this session is not inside tmux, so there is nowhere to open a window"

mode=$(permission_mode)
[ -n "$mode" ] || echo "open-owner.sh: this session's permission mode is unknown, so the owner starts in your default mode" >&2

# In -c, tmux expands what follows a #.
window=(new-window -d -P -F '#{pane_id}' -n "$name" -c "${folder//#/##}")
[ -z "${CLAUDE_CONFIG_DIR:-}" ] || window+=(-e "CLAUDE_CONFIG_DIR=$CLAUDE_CONFIG_DIR")
pane=$(tmux "${window[@]}") || fail "tmux did not open a window"
tty=$(tmux display-message -p -t "$pane" '#{pane_tty}')

wait_until shell_ready || fail "the shell is not ready for a command. It has to be zsh or bash"
# Under the shell, so that Ctrl+Z goes back to it. NO_FLICKER: without it, keys that a hook sends to the pane get lost
# while the user has scrolled up.
tmux send-keys -t "$pane" -l "CLAUDE_CODE_NO_FLICKER=1 command claude --name=$(printf %q "$name")${mode:+ --permission-mode $mode} -- \"\$(<$(printf %q "$file"))\""
tmux send-keys -t "$pane" Enter
wait_until owner_working || fail "the owner did not start working"

tmux rename-window -t "$pane" "$actual"
printf 'pane: %s\nname: %s\n' "$pane" "$actual"
pane=''
