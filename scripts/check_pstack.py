#!/usr/bin/env python3
"""Check an installed copy of pstack against marketplace.json and our skills.

Usage: python3 scripts/check_pstack.py DIR

DIR is where Claude Code or Codex installed pstack. The install tests run this
after installing it, also for the PRs of the weekly check, so a new pstack that
no longer has what our skills rely on shows up there:

1. The files and their permissions are those of the pinned commit.
2. Every `pstack:<name>` in our skills is a skill or agent it has.
3. What our skills reach by path is where they look for it, and log.sh still
   writes the six columns of the progress file.

It fetches the pinned commit from GitHub.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from check_third_party import MARKETPLACE, ThirdParty, find_third_party, plugin_parts, skill_usage

NAME = "pstack"
LOG_SH = "skills/show-me-your-work/scripts/log.sh"
CURSOR_NAMES = "docs/harness/claude-code.md"
LOG_HEADER = ["ts", "phase", "decision", "why", "evidence", "result"]


def check_content(tp: ThirdParty, installed: Path) -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        def git(*args: str) -> str:
            return subprocess.run(["git", "--git-dir", tmp, "--work-tree", str(installed), *args], cwd=installed,
                                  check=True, stdout=subprocess.PIPE, text=True).stdout.strip()

        git("init", "--quiet")
        git("fetch", "--quiet", "--depth", "1", "--filter=blob:none", tp.clone_url, tp.sha or tp.ref or "HEAD")
        # .in_use is Claude Code's own bookkeeping in the install folder.
        git("add", "--all", "--force", "--", ".", ":!.in_use")
        changed = git("diff", "--name-status", "--no-renames", f"FETCH_HEAD:{tp.path}", git("write-tree"))
    return [f"differs from the pinned commit: {line}" for line in changed.splitlines()]


def check_names(ours: Path, installed: Path) -> list[str]:
    files = [f.relative_to(installed).as_posix() for f in installed.rglob("*.md")]
    parts = plugin_parts({}, files)
    return [f"{NAME}:{name}: not in this version, but {who} names it"
            for who, names in sorted(skill_usage(ours, NAME).items()) for name in sorted(names - parts.keys())]


def check_paths(installed: Path) -> list[str]:
    errors = [] if (installed / CURSOR_NAMES).is_file() else [f"{CURSOR_NAMES}: missing"]
    cells = ["#1.1", "what", "why", "abc1234", "done: tests pass"]
    with tempfile.TemporaryDirectory() as tmp:
        log = Path(tmp) / "progress/group.tsv"
        try:
            subprocess.run([str(installed / LOG_SH), str(log), *cells], check=True)
            rows = [line.split("\t") for line in log.read_text().splitlines()]
        except (OSError, subprocess.CalledProcessError) as exc:
            return [*errors, f"{LOG_SH}: {exc}"]
    if len(rows) != 2 or rows[0] != LOG_HEADER or rows[1][1:] != cells \
            or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", rows[1][0]):
        errors.append(f"{LOG_SH}: expected a {LOG_HEADER} header and one row with a UTC time, got {rows}")
    return errors


def check(tp: ThirdParty, ours: Path, installed: Path) -> list[str]:
    return check_content(tp, installed) + check_names(ours, installed) + check_paths(installed)


def main(argv: list[str]) -> int:
    if len(argv) != 1 or not Path(argv[0]).is_dir():
        print("usage: check_pstack.py DIR (where pstack is installed)", file=sys.stderr)
        return 2
    root = Path(__file__).resolve().parent.parent
    marketplace = json.loads((root / MARKETPLACE).read_text())
    tp = next(t for t in find_third_party(marketplace) if t.name == NAME)
    errors = check(tp, root / "plugins", Path(argv[0]).resolve())
    for error in errors:
        print(f"check_pstack: {error}", file=sys.stderr)
    if not errors:
        print(f"check_pstack: OK, {tp.sha or tp.ref}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
