#!/usr/bin/env python3
"""Has a model that never saw the conversation review a draft written for people.

    review-draft.py review DRAFT --kind KIND --reader TEXT --authors N [--round N]
                           [--section LINE]... [--frozen LINE]... [--report-only]
    review-draft.py collect WORKSPACE

`review` copies DRAFT into an empty folder and lets Codex or agy (the Antigravity CLI) edit the copy
there. Odd rounds ask Codex first and even rounds agy, and the other one steps in when the first can't
be used. The first line printed is the status, and the exit code is 0 for both:

    ok codex | ok agy    the report and the diff follow, and DRAFT holds the edits unless it says otherwise
    unavailable          neither could be used. The next line names a workspace: have a subagent follow
                         WORKSPACE/prompt.md in WORKSPACE/room, save its report as WORKSPACE/report.md,
                         then run `collect WORKSPACE`, which goes on as if a model had answered (`ok subagent`)

--section limits the review to the section whose heading is on that line, and --frozen names one that
may be reported on but not changed. DRAFT is left alone when a frozen section was edited or when
DRAFT itself changed during the review. A model gets 20 minutes, so run this in the background.
"""
import argparse
import difflib
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
KINDS = {"teaching": "教材", "teaching-narration": "教學影片的旁白", "document": "文件或報告", "slides": "簡報文字", "narration": "影片旁白"}
TAUGHT = ("teaching", "teaching-narration")   # gets teaching.md
READ_AS_A_PAGE = ("teaching", "document")     # can link to its own sections
MARKDOWN = (".md", ".markdown")
OWN_RULES = ("寫作", "寫文件")   # the sections of the user's CLAUDE.md about writing for people
TIMEOUT = 20 * 60   # seconds one model may take
# Pinned because agy's default model is whatever was last picked in its UI.
AGY_MODEL = "gemini-4-hydrogen-high"
AGY_SETTINGS = '{"permissions":{"deny":["command(*)"]}}'
INSIDE_CODEX = ("CODEX_THREAD_ID", "CODEX_SESSION_ID")
REPORT_MARK = "交回作者"   # a heading review-prompt.md asks every report to have
LINK_RULE = """   - 提到同一份稿子的其他小節時，寫成連到標題的連結，錨點照抄標題原文，只把空白寫成 `%20`，例如 `[版本邊界](#Match%20可以比對什麼)`。稿子裡已經用 `[[#標題]]` 時跟著用
"""


class Unusable(Exception):
    """This reviewer gave no review, for the reason in the message."""


def load_outline():
    path = HERE.parent / "writing-obsidian-markdown" / "md-outline.py"
    spec = importlib.util.spec_from_file_location("md_outline", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.outline


outline = load_outline()


def split_lines(text):
    """The lines as outline() numbers them. str.splitlines() also breaks at characters like U+2028."""
    return text.removesuffix("\n").split("\n")


def section(headings, line, last):
    """(first, last line) of the section whose heading is on `line`, its subsections included."""
    start = next(h for h in headings if h.line == line)
    return line, next((h.line - 1 for h in headings if h.line > line and h.level <= start.level), last)


def section_text(text, line):
    """The section whose heading is on `line`, without the empty lines around it."""
    lines = split_lines(text)
    first, last = section(outline(text), line, len(lines))
    return "\n".join(lines[first - 1:last]).strip("\n")


def with_neighbours(headings, span, last):
    """`span` widened by the heading's worth of text on either side."""
    before = [h.line for h in headings if h.line < span[0]]
    after = [h.line for h in headings if h.line > span[1]]
    return before[-1] if before else 1, after[1] - 1 if len(after) > 1 else last


def lines_of(span):
    return "第 %d 到 %d 行" % span


def describe_scope(text, name, markdown, sections, frozen):
    """The part of the prompt that says what to read, what to review and what may not change."""
    headings = outline(text) if markdown else []
    last = len(split_lines(text))
    if sections:
        parts = ["- **要審的範圍**：只有下面列出的部分。先把每一項連同前後的小節一次讀完，其他小節需要時再照目錄去讀"]
        for line in sections:
            span = section(headings, line, last)
            parts.append("  - 審%s，先讀%s" % (lines_of(span), lines_of(with_neighbours(headings, span, last))))
    else:
        parts = ["- **要審的範圍**：整份 %s，從頭到尾一次讀完" % name]
    if frozen:
        parts.append("- **不能改的部分**：%s已經定稿，有問題只回報，一個字都不要改" % "、".join(
            lines_of(section(headings, line, last)) for line in frozen))
    if headings:
        parts += ["", "整份稿子的目錄，前面的數字是行號：", "", "```"]
        parts += ["%d: %s %s" % (h.line, "#" * h.level, h.text) for h in headings]
        parts.append("```")
    return "\n".join(parts)


def users_own_rules():
    """The writing sections of the user's CLAUDE.md as they are now, or ""."""
    path = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "CLAUDE.md"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return ""
    return "\n\n".join(section_text(text, h.line) for h in outline(text)
                       if h.level == 2 and h.text.startswith(OWN_RULES))


def build_prompt(args, text, name):
    rules = [(HERE / "rules.md").read_text(encoding="utf-8").strip()]
    if args.kind in TAUGHT:
        rules.append((HERE / "teaching.md").read_text(encoding="utf-8").strip()
                     + "\n\n缺少比喻或情境時交回作者補，不要自己編。")
    own = users_own_rules()
    if own:
        rules.append("# 使用者自己的寫作規則\n\n跟上面的規則衝突時，以這一份為準。\n\n" + own)
    markdown = Path(name).suffix.lower() in MARKDOWN
    values = {
        "draft": name, "kind": KINDS[args.kind], "reader": args.reader, "authors": str(args.authors),
        "scope": describe_scope(text, name, markdown, args.section, args.frozen),
        "links": LINK_RULE if markdown and args.kind in READ_AS_A_PAGE else "",
    }
    prompt = (HERE / "review-prompt.md").read_text(encoding="utf-8")
    for key, value in values.items():
        prompt = prompt.replace("{%s}" % key, value)
    return prompt + "\n\n".join(rules) + "\n"


def run_bounded(argv, room, prompt=None):
    """Run a reviewer in `room`. It starts children of its own, so its whole group is killed when it
    takes too long or this script is stopped."""
    process = subprocess.Popen(argv, cwd=room, text=True, encoding="utf-8", errors="replace", start_new_session=True,
                               stdin=subprocess.DEVNULL if prompt is None else subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    limit = float(os.environ.get("REVIEW_DRAFT_TIMEOUT", TIMEOUT))
    try:
        out, err = process.communicate(prompt, timeout=limit)
    except BaseException as error:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()
        if isinstance(error, subprocess.TimeoutExpired):
            raise Unusable("took over %g s and was stopped" % limit) from None
        raise
    if process.returncode != 0:
        raise Unusable("exit code %d\n%s" % (process.returncode, "\n".join((err or out).splitlines()[-10:])))
    return out, err


def ask_codex(room, prompt, workspace):
    if any(os.environ.get(name) for name in INSIDE_CODEX):
        raise Unusable("this session already runs inside Codex")
    answer = workspace / "codex-answer.md"
    _, err = run_bounded(["codex", "exec", "-s", "workspace-write", "--skip-git-repo-check", "--ephemeral",
                          "-o", str(answer), "-"], room, prompt)
    if any(line.lstrip().startswith("bwrap:") for line in err.splitlines()):
        raise Unusable("its sandbox can't start on this machine")
    return answer.read_text(encoding="utf-8", errors="replace") if answer.exists() else ""


def ask_agy(room, prompt, workspace):
    return run_bounded(["agy", "-p=" + prompt, "--mode", "accept-edits", "--model", AGY_MODEL,
                        "--settings", AGY_SETTINGS], room)[0]


REVIEWERS = {"codex": ask_codex, "agy": ask_agy}


def fresh_room(workspace, name, original):
    room = workspace / "room"
    shutil.rmtree(room, ignore_errors=True)
    room.mkdir()
    (room / name).write_bytes(original)
    return room


def ask(reviewer, workspace, name, original, prompt):
    """Let one reviewer edit a fresh copy of the draft. Returns its report."""
    if shutil.which(reviewer) is None:
        raise Unusable("not installed")
    room = fresh_room(workspace, name, original)
    try:
        report = REVIEWERS[reviewer](room, prompt, workspace)
    except OSError as error:
        raise Unusable(str(error)) from None
    check_answer(report, room / name)
    return report


def check_answer(report, edited):
    """Raise Unusable unless there is a review and the edited copy still holds a draft."""
    if REPORT_MARK not in report:
        raise Unusable("its answer is not a review: %s" % (report.strip()[:300] or "(empty)"))
    if not edited.is_file() or not edited.read_bytes().strip():
        raise Unusable("it removed or emptied the draft")


def kept(frozen, old, new):
    """Whether every frozen section is still a whole section of the edited draft, heading included. Sections
    with the same text can't be told apart, so none of them may have changed."""
    before, now = ([section_text(text, h.line) for h in outline(text)] for text in (old, new))
    return all(now.count(part) >= before.count(part) for part in frozen)


def finish(workspace, reviewer, report):
    """Print the status, the report and the diff, and put the edits into the draft when that is safe."""
    task = json.loads((workspace / "task.json").read_text(encoding="utf-8"))
    draft, original = Path(task["draft"]), (workspace / "original").read_bytes()
    edited_path = workspace / "room" / task["name"]
    edited = edited_path.read_bytes()
    old, new = (data.decode("utf-8", errors="replace") for data in (original, edited))
    print("ok " + reviewer)
    print(report.strip())
    print()
    if edited == original:
        print("稿子沒有修改")
        shutil.rmtree(workspace)
        return
    print("差異：\n")
    print("\n".join(difflib.unified_diff(old.splitlines(), new.splitlines(), "修改前", "修改後", lineterm="")))
    print()
    if task["report_only"]:
        problem = "這次只回報"
    elif not kept(task["frozen"], old, new):
        problem = "審稿的模型改到了不能改的部分"
    elif not draft.is_file() or draft.read_bytes() != original:
        problem = "審稿期間原稿被改過"
    else:
        draft.write_bytes(edited)
        print("修改已經寫回 %s" % draft)
        shutil.rmtree(workspace)
        return
    print("沒有寫回原稿：%s\n改過的稿子：%s" % (problem, edited_path))


def review(args, parser):
    draft = Path(args.draft).resolve()
    try:
        original = draft.read_bytes()
        text = original.decode("utf-8")
    except (OSError, UnicodeDecodeError) as error:
        parser.error("cannot read %s: %s" % (args.draft, error))
    name = "draft" + draft.suffix
    headings = outline(text) if draft.suffix.lower() in MARKDOWN else []
    for line in args.section + args.frozen:
        if line not in [h.line for h in headings]:
            parser.error("line %d of %s is not a heading; md-outline.py lists them" % (line, args.draft))
    prompt = build_prompt(args, text, name)
    frozen = [section_text(text, line) for line in args.frozen]

    workspace = Path(tempfile.mkdtemp(prefix="review-draft-"))
    keep, problems = False, []
    try:
        (workspace / "original").write_bytes(original)
        (workspace / "prompt.md").write_text(prompt, encoding="utf-8")
        (workspace / "task.json").write_text(json.dumps(
            {"draft": str(draft), "name": name, "frozen": frozen, "report_only": args.report_only}), encoding="utf-8")
        for reviewer in ("codex", "agy") if args.round % 2 else ("agy", "codex"):
            try:
                report = ask(reviewer, workspace, name, original, prompt)
            except Unusable as error:
                problems.append("review-draft.py: %s: %s" % (reviewer, error))
                continue
            keep = True   # finish() removes it, unless the edits are only there
            finish(workspace, reviewer, report)
            return
        fresh_room(workspace, name, original)
        keep = True
        print("unavailable\nworkspace：%s" % workspace)
    finally:
        # Last, because the status has to be the first line when both streams go to one file.
        sys.stdout.flush()
        if problems:
            print("\n".join(problems), file=sys.stderr)
        if not keep:
            shutil.rmtree(workspace, ignore_errors=True)


def collect(args, parser):
    workspace = Path(args.workspace)
    if not (workspace / "task.json").is_file():
        parser.error("%s is not a workspace of this script" % workspace)
    path = workspace / "report.md"
    report = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    name = json.loads((workspace / "task.json").read_text(encoding="utf-8"))["name"]
    try:
        check_answer(report, workspace / "room" / name)
    except Unusable as error:
        parser.error("cannot use the subagent's review in %s: %s" % (workspace, error))
    finish(workspace, "subagent", report)


def stop(signum, frame):
    raise SystemExit(128 + signum)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    reviewing = commands.add_parser("review", help="have Codex or agy review a draft")
    reviewing.add_argument("draft")
    reviewing.add_argument("--kind", choices=KINDS, required=True)
    reviewing.add_argument("--reader", required=True, help="who reads it and what they already know")
    reviewing.add_argument("--authors", type=int, required=True, help="how many people wrote it")
    reviewing.add_argument("--round", type=int, default=1)
    reviewing.add_argument("--section", type=int, action="append", default=[], metavar="LINE")
    reviewing.add_argument("--frozen", type=int, action="append", default=[], metavar="LINE")
    reviewing.add_argument("--report-only", action="store_true")
    collecting = commands.add_parser("collect", help="finish a review a subagent did")
    collecting.add_argument("workspace")
    args = parser.parse_args(argv)
    signal.signal(signal.SIGTERM, stop)
    (review if args.command == "review" else collect)(args, parser)
    return 0


if __name__ == "__main__":
    sys.exit(main())
