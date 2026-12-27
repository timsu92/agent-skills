"""One case of run.sh, in a container of its own: `cases.py <case>`. It overwrites ~/.claude.json and ~/.zshrc.

A main session, opened in tmux like a user does, runs open-owner.sh with its Bash tool. The fake API makes Claude do
whatever the prompt says: a prompt `CALL {"name": ..., "input": ...}` answers with that tool call, any other with "ok".
"""
import http.server
import json
import pathlib
import re
import shlex
import subprocess
import sys
import threading
import time

HOME = pathlib.Path.home()
SKILL = pathlib.Path("/repo/plugins/problem-router/skills/problem-router")
SCRIPT = str(SKILL / "open-owner.sh")
KEY = "sk-ant-api03-" + "fake" * 10 + "-FAKEKEY0000AA"  # nothing checks it, and the container has no network
REPO = HOME / "repo"
SECONDS = 2  # how long the fake API thinks

prompts = []  # the text of every user message the API saw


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


def sessions():
    return {s["name"]: s for s in json.loads(sh("claude", "agents", "--json"))}


def windows():
    return sh("tmux", "list-windows", "-a", "-F", "#{window_name}").split()


def type_in(target, text):
    sh("tmux", "send-keys", "-t", target, "-l", text)
    time.sleep(0.3)
    sh("tmux", "send-keys", "-t", target, "Enter")


def start_main(mode="default"):
    """The user's own session, called `main-session`."""
    sh("tmux", "new-session", "-d", "-s", "user", "-n", "main", "-x", "160", "-y", "50", "-c", str(REPO))
    wait("zsh", lambda: "ready>" in screen("user:main"))
    type_in("user:main", f"claude --name main-session --permission-mode {mode} hello")
    wait("the main session's first answer", lambda: "● ok" in screen("user:main"))


def main_calls(tool, arguments):
    """Has the main session use a tool, and gives back what the tool answered."""
    prompt = "CALL " + json.dumps({"name": tool, "input": arguments}, ensure_ascii=False)
    before = len(transcript())
    type_in("user:main", prompt)

    def result():
        for row in transcript()[before:]:
            if row.get("type") == "user" and isinstance(row["message"]["content"], list):
                for block in row["message"]["content"]:
                    if block["type"] == "tool_result":
                        content = block["content"]
                        return content if isinstance(content, str) else content[0]["text"]
    return wait(f"the result of {tool}", result, 110)


def transcript():
    session = sessions()["main-session"]["sessionId"]
    found = list((HOME / ".claude/projects").glob(f"*/{session}.jsonl"))
    return [json.loads(line) for line in found[0].read_text().splitlines()] if found else []


def open_owner(text="你是 owner。\n", name="75-main-flow", folder=REPO, env=""):
    path = HOME / "first.md"
    path.write_text(text)
    command = shlex.join(["bash", SCRIPT, name, str(folder), str(path)])
    return main_calls("Bash", {"command": f"{env} {command}; echo exit=$?", "description": "open the owner"})


def opened(**kwargs):
    """The name and pane of an owner that did start."""
    result = open_owner(**kwargs)
    match = re.fullmatch(r"pane: (%\d+)\nname: (\S+)\nexit=0", result.strip())
    expect(f"open-owner.sh succeeds, its output {result!r}", bool(match))
    environment = pathlib.Path(f"/proc/{sessions()[match[2]]['pid']}/environ").read_bytes().split(b"\0")
    expect("NO_FLICKER", b"CLAUDE_CODE_NO_FLICKER=1" in environment)
    return match[2], match[1]


def talk(owner):
    """A message in each direction arrives and starts a turn."""
    answer = main_calls("SendMessage", {"to": owner, "summary": "s", "message": "ping-to-owner"})
    expect(f"the message is accepted, answer {answer!r}", '"success":true' in answer.replace(" ", ""))
    wait("the owner to read the message", lambda: any("ping-to-owner" in p and "cross-session" in p for p in prompts))


def case_first_prompt():
    """The owner gets every character of the file, works by the time the script ends, and can be talked to both ways."""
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
    """Ctrl+Z in the owner's window goes back to zsh, and `fg` brings the owner back."""
    name, pane = opened()
    wait("the owner to be idle", lambda: sessions()[name]["status"] == "idle")
    sh("tmux", "send-keys", "-t", pane, "C-z")
    wait("zsh", lambda: "suspended" in screen(pane) and screen(pane).strip().endswith("ready>"))
    type_in(pane, "fg")
    wait("the owner", lambda: f" {name} ─" in screen(pane))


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
    """The folder is not trusted: the script says what Claude Code asked, and leaves no session without instructions."""
    folder = HOME / "other"
    folder.mkdir()
    result = open_owner(folder=folder, env="OPEN_OWNER_TIMEOUT=8")
    expect(f"it fails, output {result!r}", "exit=1" in result and "did not start working" in result)
    expect("it shows the question", "trust" in result.lower())
    expect("no window is left", windows(), ["main"])
    expect("no session is left", list(sessions()), ["main-session"])


def case_name_in_use():
    """Claude Code renames the second session of a name. The script prints the name that messages reach."""
    first, _ = opened()
    second, _ = opened()
    expect("another name", second != first and second.startswith(first))
    expect("windows", windows(), ["main", first, second])
    talk(second)


def case_own_name():
    """The command in owners.md prints the name that owners can send messages to."""
    command, = re.findall(r"^claude agents --json \|.*$", (SKILL / "owners.md").read_text(), re.M)
    expect("name", main_calls("Bash", {"command": command, "description": "own name"}).strip(), "main-session")


def case_dash_and_length():
    """An instruction that starts with - or has the longest length the script takes arrives whole."""
    for number, text in enumerate(["-p 開頭", "字" * 43690]):
        opened(text=text + "\n", name=f"owner-{number}")
        expect(f"instruction {number} arrived whole", text in prompts)


def set_up():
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
