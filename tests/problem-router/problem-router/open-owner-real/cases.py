"""One case of run.sh, in a container of its own: `cases.py <case>`. It overwrites ~/.claude.json,
~/.claude/settings.json and ~/.zshrc.

A main session, opened in tmux like a user does, runs open-owner.sh with its Bash tool. The fake API makes Claude do
whatever the prompt says: a prompt `CALL {"name": ..., "input": ...}` answers with that tool call, any other with "ok".
"""
import contextlib
import fcntl
import http.server
import json
import os
import pathlib
import re
import shlex
import signal
import socket
import struct
import subprocess
import sys
import termios
import threading
import time

HOME = pathlib.Path.home()
SKILL = pathlib.Path("/repo/plugins/problem-router/skills/problem-router")
SCRIPT = str(SKILL / "open-owner.sh")
KEY = "sk-ant-api03-" + "fake" * 10 + "-FAKEKEY0000AA"
REPO = HOME / "repo"
SECONDS = 2  # how long the fake API thinks
CONTAINER = "open-owner-real"  # the host name that run.sh gives it

prompts = []


class Api(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    def answer(self, body, kind="application/json"):
        self.send_response(200)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.answer(b"{}")

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or b"{}")
        if not self.path.split("?")[0].endswith("/v1/messages"):
            return self.answer(b'{"input_tokens": 1}')
        block = {"type": "text", "text": "ok"}
        if request.get("tools"):
            content = [m["content"] for m in request["messages"] if m["role"] == "user"][-1]
            content = [{"type": "text", "text": content}] if isinstance(content, str) else content
            texts = [b["text"] for b in content if b["type"] == "text"]
            prompts.extend(texts)
            time.sleep(SECONDS)
            call = next((t for t in texts if t.startswith("CALL ")), None)
            if call:
                block = {"type": "tool_use", "id": f"toolu_{time.time_ns()}", **json.loads(call[5:])}
        stop = "tool_use" if block["type"] == "tool_use" else "end_turn"
        message = {"id": f"msg_{time.time_ns()}", "type": "message", "role": "assistant", "model": request["model"],
                   "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}
        if not request.get("stream"):
            return self.answer(json.dumps({**message, "content": [block], "stop_reason": stop}).encode())
        if stop == "tool_use":
            delta = {"type": "input_json_delta", "partial_json": json.dumps(block["input"])}
            empty = {**block, "input": {}}
        else:
            delta, empty = {"type": "text_delta", "text": block["text"]}, {"type": "text", "text": ""}
        events = [{"type": "message_start", "message": {**message, "content": [], "stop_reason": None}},
                  {"type": "content_block_start", "index": 0, "content_block": empty},
                  {"type": "content_block_delta", "index": 0, "delta": delta},
                  {"type": "content_block_stop", "index": 0},
                  {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None},
                   "usage": {"output_tokens": 1}},
                  {"type": "message_stop"}]
        self.answer("".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode(),
                    "text/event-stream")


def sh(*args, check=True):
    return subprocess.run(args, check=check, capture_output=True, text=True).stdout


def wait(what, condition, seconds=40):
    end = time.time() + seconds
    while time.time() < end:
        if found := condition():
            return found
        time.sleep(0.2)
    raise AssertionError(f"waited {seconds} s for {what}")


def expect(what, got, wanted=True):
    if got != wanted:
        raise AssertionError(f"{what}: wanted {wanted!r}, got {got!r}")


def screen(target):
    return sh("tmux", "capture-pane", "-p", "-J", "-t", target)


def sessions(config=None):
    folder = [] if config is None else ["env", f"CLAUDE_CONFIG_DIR={config}"]
    return {s["name"]: s for s in json.loads(sh(*folder, "claude", "agents", "--json"))}


def windows():
    return sh("tmux", "list-windows", "-a", "-F", "#{window_name}").split()


def type_in(target, text):
    sh("tmux", "send-keys", "-t", target, "-l", text)
    time.sleep(0.3)
    sh("tmux", "send-keys", "-t", target, "Enter")


def start_main(mode="default"):
    sh("tmux", "new-session", "-d", "-s", "user", "-n", "main", "-x", "160", "-y", "50", "-c", str(REPO))
    wait("zsh", lambda: "ready>" in screen("user:main"))
    type_in("user:main", f"claude --name main-session --permission-mode {mode} hello")
    wait("the main session's first answer", lambda: "● ok" in screen("user:main"))


MAIN = ("user:main", "main-session")


def main_calls(tool, arguments, caller=MAIN):
    target, name, *config = caller  # the third is its config folder, when it has one of its own
    prompt = "CALL " + json.dumps({"name": tool, "input": arguments}, ensure_ascii=False)
    before = len(transcript(name, *config))
    type_in(target, prompt)

    def result():
        for row in transcript(name, *config)[before:]:
            if row.get("type") == "user" and isinstance(row["message"]["content"], list):
                for block in row["message"]["content"]:
                    if block["type"] == "tool_result":
                        content = block["content"]
                        return content if isinstance(content, str) else content[0]["text"]
    return wait(f"the result of {tool}", result, 110)


def transcript(name, config=None):
    session = sessions(config)[name]["sessionId"]
    found = list((pathlib.Path(config or HOME / ".claude") / "projects").glob(f"*/{session}.jsonl"))
    return [json.loads(line) for line in found[0].read_text().splitlines()] if found else []


def open_owner(text="你是 owner。\n", name="75-main-flow", folder=REPO, env="", options=(), caller=MAIN):
    path = HOME / "first.md"
    path.write_text(text)
    command = shlex.join(["bash", SCRIPT, *options, name, str(folder), str(path)])
    return main_calls("Bash", {"command": f"{env} {command}; echo exit=$?", "description": "open the owner"}, caller)


def opened(more="", **kwargs):
    """The owner's name and pane, and what the pattern `more` finds in the lines after them."""
    result = open_owner(**kwargs)
    match = re.fullmatch(rf"pane: (%\d+)\nname: (\S+)\n{more}exit=0", result.strip())
    expect(f"open-owner.sh succeeds, its output {result!r}", bool(match))
    environment = pathlib.Path(f"/proc/{sessions()[match[2]]['pid']}/environ").read_bytes().split(b"\0")
    expect("NO_FLICKER", b"CLAUDE_CODE_NO_FLICKER=1" in environment)
    return (match[2], match[1], *match.groups()[2:])


def talk(owner):
    answer = main_calls("SendMessage", {"to": owner, "summary": "s", "message": "ping-to-owner"})
    expect(f"the message is accepted, answer {answer!r}", '"success":true' in answer.replace(" ", ""))
    wait("the owner to read the message", lambda: any("ping-to-owner" in p and "cross-session" in p for p in prompts))


def case_first_prompt():
    text = "a\tb `date` $HOME $(date) \"q\" 's' \\ !! 中文；結尾;\n\n第二段\n;"
    name, pane = opened(text=text + "\n")
    expect("the owner had its first prompt when the script ended", text in prompts)
    expect("name", name, "75-main-flow")
    talk(name)
    wait("the owner to be idle", lambda: sessions()[name]["status"] == "idle")
    type_in(pane, 'CALL {"name": "SendMessage", "input": {"to": "main-session", "summary": "s", "message": "pong-to-main"}}')
    wait("the main session to read the answer", lambda: any("pong-to-main" in p and "cross-session" in p for p in prompts))


def case_bypass():
    """From a session that skips permission prompts, the owner skips them too, so messages are not held."""
    name, _ = opened()
    talk(name)


def case_ctrl_z():
    name, pane = opened()
    wait("the owner to be idle", lambda: sessions()[name]["status"] == "idle")
    sh("tmux", "send-keys", "-t", pane, "C-z")
    wait("zsh", lambda: "suspended" in screen(pane) and screen(pane).strip().endswith("ready>"))
    type_in(pane, "fg")
    wait("the owner", lambda: f" {name} ─" in screen(pane))


@contextlib.contextmanager
def terminal(command, columns, rows):
    """Runs the command in a terminal of that size outside tmux. Gives what types into it."""
    master, slave = os.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, 0, 0))
    env = {"PATH": os.environ["PATH"], "HOME": str(HOME), "TERM": "xterm-256color", "LANG": "C.UTF-8"}
    process = subprocess.Popen(["zsh", "-f", "-c", command], stdin=slave, stdout=slave, stderr=slave, env=env,
                               start_new_session=True, preexec_fn=lambda: fcntl.ioctl(0, termios.TIOCSCTTY, 0))
    os.close(slave)

    def read():
        with contextlib.suppress(OSError):
            while os.read(master, 65536):
                pass
        # Closed here and not below, or the next pipe could get the number while this still reads from it.
        os.close(master)
    threading.Thread(target=read, daemon=True).start()
    try:
        yield lambda keys: os.write(master, keys.encode())
    finally:
        process.kill()
        process.wait()


def case_own_session():
    """A session of its own starts at 80x24. The printed command attaches a larger terminal to it, Claude Code draws at
    the new width and takes what is typed there, and Ctrl+Z goes back to the shell."""
    def size():
        return sh("tmux", "display-message", "-p", "-t", pane, "#{window_width}x#{window_height}").strip()

    def widest_rule():
        return max(map(len, re.findall("─+", screen(pane))), default=0)

    name, pane, command = opened(more=r"attach: (.+)\n", options=["--own-session"])
    expect("the command", command, "tmux a -t '=75-main-flow'")
    expect("the windows", sh("tmux", "list-windows", "-a", "-F", "#{session_name}:#{window_name}").split(),
           [f"75-main-flow:{name}", "user:main"])
    expect("the size with nobody attached", size(), "80x24")
    wait("the session to be idle", lambda: sessions()[name]["status"] == "idle")
    wait("the screen drawn at 80 columns", lambda: widest_rule() == 80)
    with terminal(command, 200, 50) as send:
        wait("the client", lambda: sh("tmux", "list-clients", "-F", "#{session_name}").split() == ["75-main-flow"])
        wait("the window to take the terminal's size", lambda: size() == "200x49")
        wait("the screen drawn again at 200 columns", lambda: widest_rule() == 200)
        send("typed-in-the-terminal")
        wait("the text in the input box", lambda: "typed-in-the-terminal" in screen(pane))
        send("\r")
        wait("the message to arrive", lambda: "typed-in-the-terminal" in prompts)
        wait("the answer on the screen", lambda: re.search(r"typed-in-the-terminal\s+● ok", screen(pane)))
        send("\x1a")
        wait("zsh", lambda: "suspended" in screen(pane) and screen(pane).strip().endswith("ready>"))
        send("fg\r")
        wait("Claude Code", lambda: f" {name} ─" in screen(pane))


def case_second_coordinator():
    """Another main session in the same tmux session is turned away. The printed line moves it into a tmux session of its
    own, where it keeps running and opens its owner. The first one, resumed in another window, is still the
    coordinator."""
    def option():
        return sh("tmux", "show-options", "-qv", "-t", "=user:", "@open-owner-coordinator").split()

    opened()
    expect("who the tmux session records", option()[1], sessions()["main-session"]["sessionId"])
    sh("tmux", "new-window", "-d", "-n", "second", "-t", "=user:", "-c", str(REPO))
    wait("zsh", lambda: "ready>" in screen("user:second"))
    type_in("user:second", "claude --name second-session --permission-mode default hello")
    wait("its first answer", lambda: "● ok" in screen("user:second"))
    pane = sh("tmux", "display-message", "-p", "-t", "user:second", "#{pane_id}").strip()

    result = open_owner(name="owner-2", caller=("user:second", "second-session"))
    expect(f"it is turned away, output {result!r}",
           "exit=1" in result and 'already has a coordinator, "main-session" in window 0 (main)' in result)
    move, attach = re.findall(r"^(tmux new-session .+)\nattach: (.+)$", result, re.M)[0]
    expect("no owner yet", "owner-2" in windows(), False)
    sh("zsh", "-f", "-c", move)
    expect("the command to attach", attach, "tmux a -t '=second-session'")
    expect("where it is now", sh("tmux", "display-message", "-p", "-t", pane, "#{session_name}").strip(),
           "second-session")
    with terminal(attach, 160, 50):
        wait("the client", lambda: sh("tmux", "list-clients", "-F", "#{session_name}").split() == ["second-session"])
        opened(name="owner-2", caller=(pane, "second-session"))
    expect("the windows of the new session",
           sh("tmux", "list-windows", "-t", "=second-session:", "-F", "#{window_name}").split(), ["second", "owner-2"])
    expect("the first one keeps its mark", option()[1], sessions()["main-session"]["sessionId"])

    first = sessions()["main-session"]
    os.kill(first["pid"], signal.SIGTERM)
    wait("the first one to end", lambda: "main-session" not in sessions())
    sh("tmux", "new-window", "-d", "-n", "resumed", "-t", "=user:", "-c", str(REPO))
    wait("zsh", lambda: "ready>" in screen("user:resumed"))
    type_in("user:resumed", f"claude --resume {first['sessionId']} --name main-session --permission-mode default")
    wait("its history", lambda: "● ok" in screen("user:resumed"))
    expect("the session ID after --resume", sessions()["main-session"]["sessionId"], first["sessionId"])
    opened(name="owner-3", caller=("user:resumed", "main-session"))
    expect("the mark moves with it", option()[0],
           sh("tmux", "display-message", "-p", "-t", "user:resumed", "#{pane_id}").strip())


def case_config_folders():
    """Claude Code lists only the sessions of its own config folder. A coordinator is turned away by one with another
    folder while that one runs, both ways round, and takes its place once it has ended."""
    other = HOME / "other config"
    other.mkdir()
    (other / ".claude.json").write_text((HOME / ".claude.json").read_text())
    (other / "settings.json").write_text((HOME / ".claude/settings.json").read_text())

    def holder():
        return sh("tmux", "show-options", "-qv", "-t", "=user:", "@open-owner-coordinator").split()[1:]

    def coordinator(name, config=None):
        sh("tmux", "new-window", "-d", "-n", name, "-t", "=user:", "-c", str(REPO))
        wait("zsh", lambda: "ready>" in screen(f"user:{name}"))
        folder = f"CLAUDE_CONFIG_DIR={shlex.quote(str(config))} " if config else ""
        type_in(f"user:{name}", f"{folder}claude --name {name} --permission-mode default hello")
        wait("its first answer", lambda: "● ok" in screen(f"user:{name}"))
        return (f"user:{name}", name, config) if config else (f"user:{name}", name)

    def leave(name, config=None):
        os.kill(sessions(config)[name]["pid"], signal.SIGTERM)
        wait(f"{name} to end", lambda: name not in sessions(config))

    def turned_away(caller, by):
        result = open_owner(name="owner-x", caller=caller)
        expect(f"{caller[1]} is turned away by {by}, output {result!r}",
               "exit=1" in result and f'already has a coordinator, "{by}"' in result)

    def takes_over(caller, owner, config=None):
        result = open_owner(name=owner, caller=caller)
        expect(f"{caller[1]} opens its owner, output {result!r}", "exit=0" in result)
        expect("who the tmux session records", holder(), [sessions(config)[caller[1]]["sessionId"],
                                                          str(config).encode().hex() if config else "-"])

    opened()
    elsewhere = coordinator("elsewhere", other)
    turned_away(elsewhere, "main-session")
    leave("main-session")
    takes_over(elsewhere, "owner-2", other)
    third = coordinator("third")
    turned_away(third, "elsewhere")
    leave("elsewhere", other)
    takes_over(third, "owner-3")


def case_startup_question():
    """zsh asks something before it is ready. The question does not swallow the start of the command."""
    with (HOME / ".zshrc").open("a") as rc:
        rc.write("read -q '?update? [y/n] '\n")
    threading.Thread(target=lambda: (
        wait("the question", lambda: "75-main-flow" in windows() and "update?" in screen("user:75-main-flow")),
        time.sleep(3), sh("tmux", "send-keys", "-t", "user:75-main-flow", "n")), daemon=True).start()
    opened()
    expect("the owner got its instruction", "你是 owner。" in prompts)


def case_untrusted_folder():
    folder = HOME / "other"
    folder.mkdir()
    result = open_owner(folder=folder, env="OPEN_OWNER_TIMEOUT=8")
    expect(f"it fails, output {result!r}", "exit=1" in result and "did not start working" in result)
    expect("it shows the question", "trust" in result.lower())
    expect("no window is left", windows(), ["main"])
    expect("no session is left", list(sessions()), ["main-session"])


def case_not_logged_in():
    """The transcript has an answer, but it only says that there is no login."""
    rc = HOME / ".zshrc"
    rc.write_text(rc.read_text().replace("ANTHROPIC_API_KEY=", "NO_KEY="))
    result = open_owner(env="OPEN_OWNER_TIMEOUT=8")
    expect(f"it fails, output {result!r}", "exit=1" in result and "did not start working" in result)
    expect("it shows why", "login" in result.lower())
    expect("no window is left", windows(), ["main"])


def prompt_hook(command):
    """Claude Code runs this before it takes a prompt. The list says `busy` by then, and there is no transcript yet."""
    settings = HOME / ".claude/settings.json"
    hooks = {"UserPromptSubmit": [{"hooks": [{"type": "command", "command": command}]}]}
    settings.write_text(json.dumps({**json.loads(settings.read_text()), "hooks": hooks}))


def case_prompt_hook():
    prompt_hook("sleep 1")
    name, _ = opened()
    expect("the owner had its first prompt when the script ended", "你是 owner。" in prompts)
    talk(name)


def case_prompt_hook_not_logged_in():
    prompt_hook("sleep 1")
    case_not_logged_in()


def case_prompt_hook_turns_it_down():
    prompt_hook("sleep 1; ! grep -q turn-this-down || { echo the-hook-said-no >&2; exit 2; }")
    result = open_owner(text="turn-this-down\n", env="OPEN_OWNER_TIMEOUT=8")
    expect(f"it fails, output {result!r}", "exit=1" in result and "did not start working" in result)
    expect("it shows why", "the-hook-said-no" in result)
    expect("no window is left", windows(), ["main"])


def case_transcripts_turned_off():
    """Then only the list tells that the owner has begun, and the script does not wait for its limit of 50 seconds."""
    with (HOME / ".zshrc").open("a") as rc:
        rc.write("export CLAUDE_CODE_SKIP_PROMPT_HISTORY=1\n")
    sh("tmux", "new-window", "-d", "-n", "second", "-t", "=user:", "-c", str(REPO))
    wait("zsh", lambda: "ready>" in screen("user:second"))
    type_in("user:second", "claude --name second-session --permission-mode default hello")
    wait("its first answer", lambda: "● ok" in screen("user:second"))
    first, said = HOME / "first.md", HOME / "said"
    first.write_text("你是 owner。\n")
    command = f"{shlex.join(['bash', SCRIPT, 'owner', str(REPO), str(first)])} >{said} 2>&1; echo exit=$? >>{said}"
    type_in("user:second", "CALL " + json.dumps({"name": "Bash", "input": {"command": command, "description": "open"}}))
    wait("the script to end", lambda: said.exists() and "exit=" in said.read_text(), 30)
    expect(f"it succeeds, output {said.read_text()!r}", "name: owner\nexit=0" in said.read_text())
    expect("no transcript but the main session's", len(list((HOME / ".claude/projects").glob("*/*.jsonl"))), 1)


def case_name_in_use():
    """Claude Code renames the second session of a name."""
    first, _ = opened()
    second, _ = opened()
    expect("another name", second != first and second.startswith(first))
    expect("windows", windows(), ["main", first, second])
    talk(second)


def case_quick_first_turn():
    """The first turn is over before anyone can see the owner busy."""
    global SECONDS
    SECONDS = 0
    name, _ = opened()
    talk(name)


def case_background_session_without_process():
    """Claude Code lists a background session whose process died without a pid, until it starts it again."""
    global SECONDS
    SECONDS = 60  # keeps the background session working
    sh("zsh", "-ic", f"cd {REPO} && claude --bg --name old hello")
    wait("the background session", lambda: "old" in sessions())
    SECONDS = 2

    def keep_killing():
        while True:
            if pid := sessions().get("old", {}).get("pid"):
                os.kill(pid, signal.SIGKILL)
            time.sleep(0.2)
    threading.Thread(target=keep_killing, daemon=True).start()
    wait("the session without a process", lambda: "pid" not in sessions()["old"])
    name, _ = opened()
    expect("the name of the main session", own_name(), "main-session")
    talk(name)


def own_name():
    command, = re.findall(r"^claude agents --json \|.*$", (SKILL / "main-session.md").read_text(), re.M)
    return main_calls("Bash", {"command": command, "description": "own name"}).strip()


def case_own_name():
    expect("name", own_name(), "main-session")


def case_dash_and_length():
    """An instruction that starts with - or has the longest length the script takes arrives whole."""
    for number, text in enumerate(["-p 開頭", "字" * 43690]):
        opened(text=text + "\n", name=f"owner-{number}")
        expect(f"instruction {number} arrived whole", text in prompts)


def set_up():
    if socket.gethostname() != CONTAINER:
        sys.exit("cases.py replaces settings of Claude Code and zsh in the home folder, so it only runs inside the "
                 "container that run.sh starts")
    REPO.mkdir()
    sh("git", "init", "-q", str(REPO))
    (HOME / ".claude").mkdir(exist_ok=True)
    (HOME / ".claude/settings.json").write_text(json.dumps({
        "permissions": {"allow": ["Bash", "SendMessage"]}, "skipDangerousModePermissionPrompt": True}))
    (HOME / ".claude.json").write_text(json.dumps({
        "hasCompletedOnboarding": True, "theme": "dark", "customApiKeyResponses": {"approved": [KEY[-20:]]},
        "projects": {str(REPO): {"hasTrustDialogAccepted": True, "hasCompletedProjectOnboarding": True}}}))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Api)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    (HOME / ".zshrc").write_text(
        f"export ANTHROPIC_BASE_URL=http://127.0.0.1:{server.server_port} ANTHROPIC_API_KEY={KEY}\n"
        "export DISABLE_AUTOUPDATER=1 CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 SHELL=/usr/bin/zsh\nPS1='ready> '\n")


if __name__ == "__main__":
    case = globals()[f"case_{sys.argv[1]}"]
    set_up()
    try:
        start_main("bypassPermissions" if case is case_bypass else "default")
        case()
    except Exception as error:
        print(f"{type(error).__name__}: {error}")
        for pane in sh("tmux", "list-panes", "-a", "-F", "#{pane_id}").split():
            print(f"--- {pane}\n" + "\n".join(line for line in screen(pane).splitlines() if line.strip()))
        sys.exit(1)
