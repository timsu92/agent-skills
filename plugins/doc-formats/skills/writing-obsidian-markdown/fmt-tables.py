#!/usr/bin/env python3
"""Rewrite markdown tables into Obsidian's canonical form.

Obsidian pads every cell in a column to the same *character count* -- a CJK
codepoint counts as 1, exactly like an ASCII letter -- so a table that looks
aligned in a monospace terminal is not the form Obsidian writes back.
"""

from __future__ import annotations

import re
import sys
from typing import Final

MIN_WIDTH: Final[int] = 3
FENCE: Final[re.Pattern[str]] = re.compile(r"^\s*(```|~~~)")
SEPARATOR: Final[re.Pattern[str]] = re.compile(r"^\s*\|[\s:|-]*-[\s:|-]*\|\s*$")
UNESCAPED_PIPE: Final[re.Pattern[str]] = re.compile(r"(?<!\\)\|")


def split_row(line: str) -> list[str]:
    """Split a table row on unescaped pipes, dropping the outer empties."""
    return [c.strip() for c in UNESCAPED_PIPE.split(line.strip())[1:-1]]


def markers(spec: str) -> tuple[bool, bool]:
    """The leading/trailing colons of a separator cell, kept verbatim."""
    return spec.startswith(":"), spec.endswith(":") and spec != ":"


def alignment(spec: str) -> str:
    left, right = markers(spec)
    return "center" if left and right else "right" if right else "left"


def separator_cell(spec: str, width: int) -> str:
    left, right = markers(spec)
    dashes = "-" * (width - left - right)
    return f"{':' if left else ''}{dashes}{':' if right else ''}"


def pad(cell: str, width: int, align: str) -> str:
    """Pad to width. Obsidian breaks a centering tie to the right, str.center to the left."""
    margin = width - len(cell)
    if align == "right":
        return " " * margin + cell
    if align == "center":
        return " " * (margin // 2) + cell + " " * (margin - margin // 2)
    return cell + " " * margin


def format_table(rows: list[str], sep_index: int) -> list[str]:
    cells = [split_row(r) for r in rows]
    columns = max(len(c) for c in cells)
    cells = [c + [""] * (columns - len(c)) for c in cells]

    widths = [MIN_WIDTH] * columns
    for i, row in enumerate(cells):
        if i == sep_index:
            continue
        for j, cell in enumerate(row):
            widths[j] = max(widths[j], len(cell))

    aligns = [alignment(c) for c in cells[sep_index]]

    out: list[str] = []
    for i, row in enumerate(cells):
        if i == sep_index:
            body = [separator_cell(c, widths[j]) for j, c in enumerate(row)]
        else:
            body = [pad(c, widths[j], aligns[j]) for j, c in enumerate(row)]
        out.append("| " + " | ".join(body) + " |")
    return out


def format_text(text: str) -> str:
    lines = text.split("\n")
    out: list[str] = []
    i = 0
    in_fence = False
    while i < len(lines):
        line = lines[i]
        if FENCE.match(line):
            in_fence = not in_fence
        if in_fence or not line.strip().startswith("|"):
            out.append(line)
            i += 1
            continue

        block: list[str] = []
        while i < len(lines) and lines[i].strip().startswith("|") and not FENCE.match(lines[i]):
            block.append(lines[i])
            i += 1

        sep_index = next((j for j, b in enumerate(block) if SEPARATOR.match(b)), -1)
        out.extend(format_table(block, sep_index) if sep_index >= 0 else block)
    return "\n".join(out)


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: fmt-tables.py FILE...  (--check to only report)", file=sys.stderr)
        return 2
    check = "--check" in sys.argv
    changed = 0
    for path in (a for a in sys.argv[1:] if not a.startswith("--")):
        with open(path, encoding="utf-8") as f:
            original = f.read()
        formatted = format_text(original)
        if formatted == original:
            continue
        changed += 1
        print(f"{'would reformat' if check else 'reformatted'}: {path}")
        if not check:
            with open(path, "w", encoding="utf-8") as f:
                f.write(formatted)
    return 1 if (check and changed) else 0


if __name__ == "__main__":
    raise SystemExit(main())
