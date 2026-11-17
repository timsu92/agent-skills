#!/usr/bin/env python3
"""Compute the rect for a PDF++ highlight link, and show what it captures.

    pdf-rect.py FILE.pdf ANCHOR [--lines N] [--page N] [--col X0:X1]

ANCHOR is a distinctive substring of the FIRST line you want highlighted.
--lines N extends the rect down N text lines (default 1) to cover a quote
that wraps.

Prints the page, the rect, and the text the rect actually encloses. Paste the
rect into `[[FILE.pdf#page=N&rect=RECT|display text]]` and read the captured
text back to confirm it is the passage you meant.
"""
import argparse
import sys

import pymupdf


def page_lines(page, xmin, xmax):
    """Text lines on a page, top to bottom, optionally limited to a column."""
    out = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            # Monospace listings put every token in its own span, so a plain
            # join yields runs of spaces that no anchor will match.
            text = " ".join(" ".join(s["text"] for s in line["spans"]).split())
            rect = pymupdf.Rect(line["bbox"])
            if text and rect.x0 >= xmin and rect.x1 <= xmax:
                out.append((text, rect))
    return sorted(out, key=lambda tr: round(tr[1].y0))


def find(doc, anchor, n_lines, only_page, xmin, xmax, pad=1):
    pages = [only_page - 1] if only_page else range(doc.page_count)
    for pno in pages:
        page = doc[pno]
        lines = page_lines(page, xmin, xmax)
        for i, (text, _) in enumerate(lines):
            if anchor not in text:
                continue
            chosen = lines[i : i + n_lines]
            x0 = min(r.x0 for _, r in chosen) - pad
            x1 = max(r.x1 for _, r in chosen) + pad
            fy0 = min(r.y0 for _, r in chosen) - pad
            fy1 = max(r.y1 for _, r in chosen) + pad
            # PDF coordinates put the origin bottom-left; PyMuPDF puts it top-left.
            height = page.rect.height
            rect = "{:.0f},{:.0f},{:.0f},{:.0f}".format(
                x0, height - fy1, x1, height - fy0
            )
            captured = page.get_text("text", clip=pymupdf.Rect(x0, fy0, x1, fy1))
            return pno + 1, rect, " ".join(captured.split())
    return None, None, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("anchor")
    ap.add_argument("--lines", type=int, default=1)
    ap.add_argument("--page", type=int)
    ap.add_argument(
        "--col",
        help="limit to a column, as X0:X1 in points, when a table row bleeds "
        "into a neighbouring cell",
    )
    args = ap.parse_args()

    xmin, xmax = 0.0, 1e9
    if args.col:
        lo, hi = args.col.split(":")
        xmin, xmax = float(lo), float(hi)

    doc = pymupdf.open(args.pdf)
    page, rect, captured = find(doc, args.anchor, args.lines, args.page, xmin, xmax)
    if page is None:
        sys.exit(f"anchor not found: {args.anchor!r}")

    print(f"page={page}")
    print(f"rect={rect}")
    print(f"captured: {captured}")


if __name__ == "__main__":
    main()
