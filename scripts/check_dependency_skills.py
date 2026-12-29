#!/usr/bin/env python3
"""Check that an installed third-party plugin still has every skill and agent our markdown names.

Usage: python3 scripts/check_dependency_skills.py NAME DIR

DIR is where Claude Code installed the plugin NAME. No file of the plugin is run.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from check_third_party import plugin_parts, skill_usage

MANIFEST = ".claude-plugin/plugin.json"


def check_names(ours: Path, name: str, installed: Path) -> list[str]:
    manifest = installed / MANIFEST
    parts = plugin_parts(json.loads(manifest.read_text()) if manifest.is_file() else {},
                         [f.relative_to(installed).as_posix() for f in installed.rglob("*.md")])
    return [f"{name}:{skill}: not in the installed version, but {who} names it"
            for who, skills in sorted(skill_usage(ours, name).items()) for skill in sorted(skills - parts.keys())]


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("name", help="the plugin's name")
    parser.add_argument("dir", type=Path, help="where it is installed")
    args = parser.parse_args(argv)
    if not args.dir.is_dir():
        print(f"check_dependency_skills: {args.dir} is not a folder", file=sys.stderr)
        return 2
    errors = check_names(Path(__file__).resolve().parent.parent / "plugins", args.name, args.dir.resolve())
    for error in errors:
        print(f"check_dependency_skills: {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
