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
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

# Bound by main(), which reruns this script under uv when it cannot be imported.
pymupdf: Any = None

# Set on the rerun under uv, so a PyMuPDF that is still missing stops the run
# instead of looping.
RERUN_ENV = "PDF_RECT_RERUN_WITH_PYMUPDF"

# 1 is an anchor that is not found and 2 is argparse's, so neither can be
# mistaken for a missing PyMuPDF.
EXIT_MISSING_PYMUPDF = 3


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


# The uv fallback below has twins in this plugin's checking-drawio-diagrams/
# check-drawio-overlap.py (for Pillow) and in problem-router's
# linting-a-manual/check-links.py: the plugins are installed separately, so a
# fix to one belongs in the others too.
def uv_run_with_pymupdf(uv):
    """The uv command that runs Python with PyMuPDF available.

    PyMuPDF lands in uv's cache, not in the calling repo: --no-project keeps uv
    from creating a .venv or uv.lock there, and --python keeps the interpreter
    this script was started with, whatever a .python-version file says.

    The floor matters because uv counts a PyMuPDF already installed for that
    interpreter as meeting a bare `pymupdf`, and releases before 1.24.3 only
    have the `fitz` name.
    """
    return [uv, "run", "-q", "--no-project", "--python", sys.executable,
            "--with", "pymupdf>=1.24.3"]


def rerun_with_pymupdf(argv):
    """Replace this process with the same command under uv, with PyMuPDF.

    Returns only when that is impossible, with the reason. uv is tried first
    on a bare import, because when uv cannot fetch PyMuPDF (offline, say) it
    fails before running the script, with its own exit code.
    """
    if os.environ.get(RERUN_ENV):
        return "it is still missing after rerunning under uv"
    uv = shutil.which("uv")
    if uv is None:
        return "uv, which would fetch it, is not on PATH"
    run = uv_run_with_pymupdf(uv)
    probe = subprocess.run(run + ["python", "-c", "import pymupdf"],
                           capture_output=True, text=True)
    if probe.returncode != 0:
        lines = probe.stderr.strip().rstrip(".").splitlines()
        return "uv could not provide it:\n" + "\n".join("  " + l if l.strip() else "" for l in lines)
    os.environ[RERUN_ENV] = "1"
    os.execv(uv, run + ["python", str(Path(__file__).resolve()), *argv])


def missing_pymupdf_message(why):
    return f"""\
error: PyMuPDF is needed to read the PDF, and {why}.
Ask the user how to get PyMuPDF: install uv, let uv reach the network, or
install PyMuPDF for {sys.executable}. Then run this again."""


def parse_args(argv):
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
    return ap.parse_args(argv)


def main(argv=None):
    global pymupdf
    argv = sys.argv[1:] if argv is None else argv
    args = parse_args(argv)
    try:
        import pymupdf
    except ImportError:
        why = rerun_with_pymupdf(argv)
        print(missing_pymupdf_message(why), file=sys.stderr)
        return EXIT_MISSING_PYMUPDF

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
    sys.exit(main())
