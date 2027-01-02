#!/usr/bin/env bash
# open-owner.sh [--own-session] <name> <folder> <file with the first instruction>
#
# Opens a window in the tmux session this runs in, starts Claude Code under the user's shell (zsh or bash) there, and
# gives it the file's text as its first prompt. Run it from the session the owner will talk to: the owner gets the same
# permission mode and config folder, because Claude Code holds messages between a session that skips permission prompts
# and one that does not, and sessions with different config folders do not see each other.
#
# With --own-session it opens a tmux session of its own instead, for a Claude Code that the user looks after. The
# session is named after <name>, with - for what tmux would read as something else, and a number when that name is taken.
#
# A tmux session has one coordinator, the Claude Code that opens owners in it. Without --own-session the caller is
# recorded as that. Where another live one is already, nothing is opened, and it prints a line that moves the caller into
# a tmux session of its own.
#
# Once the owner is working on the instruction, prints `pane: <pane>` and `name: <name>`, exit 0. The name is not
# <name> when another session already had that one. With --own-session a third line, `attach: <command>`, opens the
# session from a terminal outside tmux, in zsh and bash. Otherwise says why on stderr, closes the window or the tmux
# session again unless it can see that the owner has begun, exit 1. Wrong usage exits 2.
#
# $OPEN_OWNER_TIMEOUT is how many seconds the shell, and then the owner, may take to get ready (default 50 each).
set -uo pipefail

pane='' shell='' tty='' actual='' trouble='' begun='' settled='' known='["", []]'
own='' who='the owner' place=window
id=$(python3 -c 'import uuid; print(uuid.uuid4())')

fail() {
  echo "open-owner.sh: $1" >&2
  exit 1
}

# An owner that has begun may already have changed files, so this looks once more, also when the script gets stopped.
close_window() {
  local screen
  [ -n "$pane" ] || return
  if owner_begun; then
    local stays="window $pane stays open. Do not open it again"
    [ -z "$own" ] || stays="tmux session stays open. Do not open it again. attach: $(attach_command "$pane")"
    echo "open-owner.sh: $who \"$actual\" has begun, so its $stays" >&2
    return
  fi
  screen=$(tmux capture-pane -p -J -t "$pane" 2>/dev/null | grep -v '^ *$')
  tmux kill-pane -t "$pane" 2>/dev/null
  echo "The $place is closed again.${screen:+ This was on it:}" >&2
  [ -z "$screen" ] || printf '%s\n' "$screen" >&2
}
trap close_window EXIT

still_there() {
  case $'\n'$(tmux list-panes -a -F '#{pane_id} #{pane_dead}')$'\n' in
    *$'\n'"$pane 0"$'\n'*) ;;
    *) fail "the shell ended, and the $place with it" ;;
  esac
}

wait_until() {
  local end=$((SECONDS + ${OPEN_OWNER_TIMEOUT:-50}))
  until "$@"; do
    still_there
    [ "$SECONDS" -lt "$end" ] || return 1
    sleep 0.3
  done
}

# A program that the startup files run can set the terminal the way a line editor does. Linux tells which process group
# has the terminal, and where its leader sleeps. An interactive shell ignores SIGTSTP (bit 19 of SigIgn) and a script
# does not. A trap of the startup files makes the pane's shell catch it instead (SigCgt). Full-screen programs catch it
# too, so that counts for the pane's shell only. A bash that runs its startup files is in one group with what it runs, so
# it must also not be waiting for a child or a pipe. A leader that has ended is not the shell. What else /proc does not
# tell counts as ready, also on a system without /proc.
shell_has_the_terminal() {
  local stat ignored caught=''
  stat=$(cat "/proc/$shell/stat" 2>/dev/null) || return 0
  # The sixth field after the name is the terminal's foreground process group.
  set -- ${stat##*) }
  [ -e "/proc/$6" ] || return 1
  ignored=$(sed -n 's/^SigIgn:[[:space:]]*//p' "/proc/$6/status" 2>/dev/null)
  [ "$6" != "$shell" ] || caught=$(sed -n 's/^SigCgt:[[:space:]]*//p' "/proc/$6/status" 2>/dev/null)
  [ -z "$ignored" ] || (((0x$ignored | 0x${caught:-0}) & 1 << 19)) || return 1
  case $(cat "/proc/$6/wchan" 2>/dev/null) in *do_wait* | *sigsuspend* | *pipe_*) return 1 ;; esac
}

# Keys typed before the shell reads a command line go to whatever its startup files run, such as a question. The line
# editor of zsh turns inlcr on, and that of bash turns icrnl off. A question by `read` does neither.
shell_ready() {
  case $(tmux display-message -p -t "$pane" '#{pane_current_command}'):$({ stty -a <"$tty"; } 2>/dev/null) in
    zsh:*[[:space:]]inlcr* | bash:*-icrnl*) shell_has_the_terminal ;;
    *) return 1 ;;
  esac
}

# Looks once, and sets:
#   $begun    the owner has been seen working, so it may have changed files. Only an error as its one answer, or a hook
#             that turned the prompt down, takes that back, not a look that cannot tell
#   $settled  a later look would not change the outcome
#   $known    the other name that the owner took, and the names of the other live sessions in the last list. Claude Code
#             takes another name only once, when the one asked for is in use, and the first prompt can come before that
#   $trouble  the last thing that went wrong with looking, also when later looks work
#
# The list says `busy` before the hooks of the prompt run, and `idle` once the turn is over or a hook turned the prompt
# down. The transcript exists only after those hooks, and the prompt and the answer are in it about 0.1 s after the list
# changed. So the transcript decides, and the prompt is being worked on only if it was there before the list said so.
# The user can turn transcripts off, and then only the list knows. The caller has no transcript either then, because both
# use the same config folder. The transcript's last line may still be half written.
owner_working() {
  local seen status
  settled=''
  seen=$(python3 -W ignore -c '
import glob, json, os, subprocess, sys
owner, caller, wanted, begun, known = sys.argv[1:]
config = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")

def transcript(session):
    return glob.glob(glob.escape(config) + "/projects/*/" + session + ".jsonl")

def read():
    name, asked, answered, failed = "", False, False, False
    for path in transcript(owner):
        with open(path, encoding="utf-8", errors="replace") as lines:
            rows = [json.loads(line) for line in lines if line.endswith("\n")]
        for row in rows:
            if row.get("type") == "agent-name":
                name = row["agentName"]
            elif row.get("type") in ("user", "assistant") and not row.get("isMeta"):
                error = bool(row.get("isApiErrorMessage"))
                answered = answered or row["type"] == "assistant" and not error
                asked, failed = True, error and not answered
    return name, asked, answered, failed

asked_before = read()[1]
(renamed, taken), mine, trouble = json.loads(known), {}, ""
try:
    result = subprocess.run(["claude", "agents", "--json"], capture_output=True, text=True, timeout=5)
    trouble = result.stderr.strip()
    sessions = json.loads(result.stdout)
    mine = next((s for s in sessions if s.get("sessionId") == owner), {})
    taken = [s.get("name") for s in sessions if s is not mine and "pid" in s]
except Exception as error:
    trouble = trouble or str(error)
exists, status = transcript(owner), mine.get("status")
own_name, asked, answered, failed = read()
working = status not in (None, "idle")
# The list can have a name that Claude Code made up for a moment, also when it first says `busy`. So the name there
# counts only if the owner had begun before this look read the list. Up to `settled`, `begun` is what earlier looks saw.
listed_name = mine.get("name") if begun or asked_before else ""
renamed = next((n for n in (listed_name, own_name) if n and n != wanted), renamed)
name = renamed or wanted
settled = answered or asked_before and working or begun and mine and not exists and not transcript(caller)
if failed or exists and not asked and status == "idle":
    begun = ""
elif asked or status == "busy":
    begun = "1"
# The shell reads the last two lines, because Python can write to stderr before them. After _exit it writes nothing.
print(name if begun else trouble.split("\n")[-1])
print(json.dumps([renamed, taken]), flush=True)
os._exit(4 if not begun else 0 if settled and name not in taken else 3)' \
    "$id" "${CLAUDE_CODE_SESSION_ID:-}" "$name" "$begun" "$known" 2>&1)
  status=$?
  case $status in
    0 | 3) begun=1 known=${seen##*$'\n'} seen=${seen%$'\n'*} actual=${seen##*$'\n'} ;;
    4) begun='' known=${seen##*$'\n'} seen=${seen%$'\n'*} seen=${seen##*$'\n'} trouble=${seen:-$trouble} ;;
    *) seen=${seen##*$'\n'} trouble=${seen:-$trouble} ;;
  esac
  [ "$status" != 0 ] || settled=1
  [ -n "$begun" ]
}

owner_settled() {
  owner_working && [ -n "$settled" ]
}

# For when there is no later look. The one that first sees the owner working does not take its name from the list yet.
owner_begun() {
  { [ -n "$begun" ] || owner_working; } && owner_working
}

# The transcript's last line may still be half written.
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

# An argument of tmux that ends in ; ends the command, unless a \ stands before it.
no_end() {
  case $1 in
    *\;) printf %s "${1%;}\;" ;;
    *) printf %s "$1" ;;
  esac
}

# In names and folders, tmux also expands what follows a #.
literal() {
  no_end "${1//#/##}"
}

# One word in zsh and bash. Quoted also when it begins with =, which zsh would take for the name of a command.
quoted() {
  printf "'%s'" "$(printf %s "$1" | sed "s/'/'\\\\''/g")"
}

# `-S <socket> `, or nothing for the default server, which is where a plain `tmux` goes. The socket comes from $TMUX,
# because tmux writes a \ before some $ in what it prints.
server_option() {
  local socket=${TMUX%,*,*}
  [ -z "${TMUX_TMPDIR:-}" ] && [ "$socket" = "/tmp/tmux-$(id -u)/default" ] || printf -- '-S %s ' "$(quoted "$socket")"
}

# The = keeps tmux from taking another session whose name begins the same way.
attach_to() {
  printf 'tmux %sa -t %s' "$(server_option)" "$(quoted "$(no_end "=$1")")"
}

# Without -u, tmux writes _ for letters that the locale does not have.
attach_command() {
  attach_to "$(tmux -u display-message -p -t "$1" '#{session_name}')"
}

# Prints the pane. With destroy-unattached on, tmux removes a session that nobody is attached to, so it is turned off in
# the same command. Without -t, that would change the caller's session. The session gets its name afterwards, because
# tmux writes some names differently from how it was given them.
new_session() {
  tmux new-session -d -P -F '#{pane_id}' -s "open-owner-$id" -n "$(literal "$name")" -c "$(literal "$folder")" \; \
    set-option -t "=open-owner-$id:" destroy-unattached off
}

# A . or : in a target names a window or pane, and a $ at its start a session by number. Renaming fails when the name is
# taken, also by a script that runs at the same time.
name_session() {
  local base=${name//[.:\$]/-} number=1 said
  local new=$base
  until said=$(tmux rename-session -t "$pane" -- "$(literal "$new")" 2>&1); do
    case $said in *'duplicate session'*) ;; *) still_there; fail "tmux did not name the session: $said" ;; esac
    number=$((number + 1))
    new=$base-$number
  done
}

# Prints the name of the live Claude Code with that session ID. Exit 1 when there is none, 2 when the list cannot tell.
# Claude Code lists the sessions of its own config folder only, so $2, as the mark keeps it, says where to look.
live_name() {
  python3 -c '
import json, os, subprocess, sys
try:
    env = dict(os.environ)
    if len(sys.argv) > 2:
        env.pop("CLAUDE_CONFIG_DIR", None)
        if sys.argv[2] != "-":
            env["CLAUDE_CONFIG_DIR"] = os.fsdecode(bytes.fromhex(sys.argv[2]))
    listed = subprocess.run(["claude", "agents", "--json"], env=env, capture_output=True, text=True, timeout=5,
                            check=True)
    names = [s["name"] for s in json.loads(listed.stdout) if s.get("sessionId") == sys.argv[1] and "pid" in s]
except Exception:
    sys.exit(2)
print(*names[:1])
sys.exit(not names)' "$@"
}

# The line moves the caller's window, with what runs in it, into a tmux session that it makes. Two coordinators in one
# window are taken apart instead. Each command of the line runs only when the one before worked.
turn_away() {
  local other=$1 other_name=$2 own_name where width height window base number=1 new move
  where=$(tmux -u display-message -p -t "$other" '#{window_index} (#{window_name})')
  read -r width height window <<<"$(tmux display-message -p -t "$TMUX_PANE" '#{window_width} #{window_height} #{window_id}')"
  own_name=$(live_name "${CLAUDE_CODE_SESSION_ID:-}") || own_name=coordinator
  base=${own_name//[.:\$\\[:cntrl:]]/-}
  new=$base
  while tmux has-session -t "$(no_end "=$new")" 2>/dev/null; do
    number=$((number + 1))
    new=$base-$number
  done
  if [ "$(tmux display-message -p -t "$other" '#{window_id}')" = "$window" ]; then
    move="break-pane -d -s $TMUX_PANE -t $(quoted "=$new:") \\; kill-window -t $(quoted "=$new:^")"
  else
    move="move-window -k -s $window -t $(quoted "=$new:^")"
  fi
  echo "open-owner.sh: this tmux session already has a coordinator, \"$other_name\" in window $where, and it has only one, so nothing was opened. Move into a tmux session of your own with the first line, then run this again:" >&2
  printf 'tmux %snew-session -d -s %s -x %s -y %s \\; set-option -t %s destroy-unattached off \\; %s\n' \
    "$(server_option)" "$(quoted "$(literal "$new")")" "$width" "$height" "$(quoted "=$new:")" "$move" >&2
  printf 'attach: %s\n' "$(attach_to "$new")" >&2
  exit 1
}

# The tmux session keeps its coordinator's pane, session ID and config folder in a user option, where the coordinators
# of other repositories see them too. The folder is in hex, or - for none, so that nothing in it means something to tmux.
# tmux compares and sets the option in one step, so of two that run at once only one gets it. The same session ID is the
# same coordinator, also after --resume in another pane. It does not stand in the way when it cannot tell whether the
# other one still runs.
take_coordinator() {
  local session held other id kept other_name me folder=- attempt mark=@open-owner-coordinator
  [ -n "${TMUX_PANE:-}" ] || return 0
  session=$(tmux display-message -p '#{session_id}')
  [ -z "${CLAUDE_CONFIG_DIR:-}" ] || folder=$(printf %s "$CLAUDE_CONFIG_DIR" | od -An -v -tx1 | tr -d ' \n')
  me="$TMUX_PANE ${CLAUDE_CODE_SESSION_ID:-} $folder"
  for attempt in 1 2 3; do
    held=$(tmux show-options -qv -t "$session" $mark)
    read -r other id kept <<<"$held"
    if [ -n "$held" ] && [ "$other" != "$TMUX_PANE" ] && [ "$id" != "${CLAUDE_CODE_SESSION_ID:-}" ] &&
      tmux list-panes -s -t "$session" -F '#{pane_id}' | grep -qx "$other"; then
      other_name=$(live_name "$id" "$kept")
      case $? in
        0) turn_away "$other" "$other_name" ;;
        2) return 0 ;;
      esac
    fi
    [ -n "${CLAUDE_CODE_SESSION_ID:-}" ] || return 0
    tmux if-shell -F -t "$session:" "#{==:#{$mark},$held}" "set-option -t '$session' $mark '$me'"
    [ "$(tmux show-options -qv -t "$session" $mark)" != "$me" ] || return 0
  done
}

[ "${1:-}" != --own-session ] || { own=1 who='Claude Code' place='tmux session'; shift; }
[ $# -eq 3 ] || {
  echo "usage: open-owner.sh [--own-session] <name> <folder> <file with the first instruction>" >&2
  exit 2
}
name=$1 file=$3
[ -n "$name" ] || fail "$who needs a name"
folder=$(CDPATH='' cd -- "$2" 2>/dev/null && pwd) || fail "no such folder: $2"
case $file in /*) ;; *) file=$PWD/$file ;; esac
[ -f "$file" ] && [ -r "$file" ] || fail "cannot read the instruction file: $file"
# Linux takes at most 128 KiB in one argument.
[ "$(wc -c <"$file")" -lt 131072 ] || fail "the instruction is too long: $file has 128 KiB or more"
# Claude Code leaves out every kind of space at the start, more kinds than the shell knows.
case $(python3 -c '
import sys
with open(sys.argv[1], encoding="utf-8", errors="replace") as file:
    text = file.read().strip()
print("command" if text.startswith("/") else "text" if text else "empty")' "$file") in
  command) fail "the instruction starts with /, so Claude Code would run it as a command. Put a sentence first" ;;
  empty) fail "the instruction file is empty: $file" ;;
esac
[ -n "${TMUX:-}" ] || fail "this session is not inside tmux, so there is nowhere to open a window"

[ -n "$own" ] || take_coordinator

mode=$(permission_mode)
[ -n "$mode" ] || echo "open-owner.sh: this session's permission mode is unknown, so $who starts in your default mode" >&2

if [ -z "$own" ]; then
  pane=$(tmux new-window -d -P -F '#{pane_id}' -n "$(literal "$name")" -c "$(literal "$folder")") || fail "tmux did not open a window"
else
  pane=$(new_session) || fail "tmux did not open a session"
  name_session
fi
read -r shell tty <<<"$(tmux display-message -p -t "$pane" '#{pane_pid} #{pane_tty}')"

wait_until shell_ready || fail "the shell is not ready for a command. It has to be zsh or bash"
# Under the shell, so that Ctrl+Z goes back to it. `env` gets past the user's aliases and functions, and past a config
# folder that the shell's startup files set. NO_FLICKER: without it, keys that a hook sends to the pane get lost while
# the user has scrolled up.
config="-u CLAUDE_CONFIG_DIR"
[ -z "${CLAUDE_CONFIG_DIR:-}" ] || config=CLAUDE_CONFIG_DIR=$(printf %q "$CLAUDE_CONFIG_DIR")
tmux send-keys -t "$pane" -l "env $config CLAUDE_CODE_NO_FLICKER=1 claude --session-id=$id --name=$(printf %q "$name")${mode:+ --permission-mode $mode} -- \"\$(<$(printf %q "$file"))\""
tmux send-keys -t "$pane" Enter
wait_until owner_settled || owner_begun || fail "$who did not start working${trouble:+. Looking at it went wrong at least once, the last time with: $trouble}"

opened=$pane pane=''
tmux rename-window -t "$opened" -- "$(literal "$actual")"
printf 'pane: %s\nname: %s\n' "$opened" "$actual"
[ -z "$own" ] || printf 'attach: %s\n' "$(attach_command "$opened")"
