#!/usr/bin/env python3
"""Check an installed copy of pstack against marketplace.json and our skills.

Usage: python3 scripts/check_pstack.py [--no-upstream-code] DIR

DIR is where Claude Code or Codex installed pstack. Our skills find LOG_SH,
CURSOR_NAMES and PROTOTYPE by path, and the progress file has the columns in
LOG_HEADER, so when a new pstack changes one of them, changing it here alone is
not enough.

--no-upstream-code skips the one check that runs a file of pstack, log.sh.
That check is also skipped when DIR differs from the pinned commit.
"""
from __future__ import annotations

import argparse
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
PROTOTYPE = "skills/poteto-mode/playbooks/prototype.md"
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
    # No manifest: our skills read skills/<name>/SKILL.md by path, so one that only its list finds is gone for them.
    parts = plugin_parts({}, files)
    return [f"{NAME}:{name}: not in this version, but {who} names it"
            for who, names in sorted(skill_usage(ours, NAME).items()) for name in sorted(names - parts.keys())]


def check_paths(installed: Path) -> list[str]:
    return [f"{path}: missing" for path in (CURSOR_NAMES, LOG_SH, PROTOTYPE) if not (installed / path).is_file()]


def run_log_sh(installed: Path) -> list[str]:
    cells = ["#1.1", "what", "why", "abc1234", "done: tests pass"]
    with tempfile.TemporaryDirectory() as tmp:
        log = Path(tmp) / "progress/group.tsv"
        try:
            subprocess.run([str(installed / LOG_SH), str(log), *cells], check=True)
            rows = [line.split("\t") for line in log.read_text().splitlines()]
        except (OSError, subprocess.CalledProcessError) as exc:
            return [f"{LOG_SH}: {exc}"]
    if len(rows) != 2 or rows[0] != LOG_HEADER or rows[1][1:] != cells \
            or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", rows[1][0]):
        return [f"{LOG_SH}: expected a {LOG_HEADER} header and one row with a UTC time, got {rows}"]
    return []


def check(tp: ThirdParty, ours: Path, installed: Path, upstream_code: bool = True) -> list[str]:
    differences = check_content(tp, installed)
    errors = differences + check_names(ours, installed) + check_paths(installed)
    if not upstream_code:
        return errors
    if differences:
        return errors + [f"{LOG_SH}: not run, because the folder differs from the pinned commit"]
    return errors + run_log_sh(installed)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("dir", type=Path, help="where pstack is installed")
    parser.add_argument("--no-upstream-code", action="store_true", help="do not run log.sh")
    args = parser.parse_args(argv)
    if not args.dir.is_dir():
        print(f"check_pstack: {args.dir} is not a folder", file=sys.stderr)
        return 2
    root = Path(__file__).resolve().parent.parent
    marketplace = json.loads((root / MARKETPLACE).read_text())
    tp = next(t for t in find_third_party(marketplace) if t.name == NAME)
    errors = check(tp, root / "plugins", args.dir.resolve(), upstream_code=not args.no_upstream_code)
    for error in errors:
        print(f"check_pstack: {error}", file=sys.stderr)
    if not errors:
        print(f"check_pstack: OK, {tp.sha or tp.ref}" + (", log.sh was not run" if args.no_upstream_code else ""))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
