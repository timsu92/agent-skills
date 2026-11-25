#!/usr/bin/env python3
"""Link health-check for an Obsidian vault of markdown pages.

Covers three of the skill's checks that are mechanical enough to automate:
broken links, orphan pages, and reverse-link direction.

    check-links.py ROOT [options]

Everything repo-specific (which folders are frozen, which pages may be
orphans) arrives as a flag — the script itself knows nothing about any
particular repo.
"""
import argparse
import fnmatch
import os
import pathlib
import re
import shutil
import subprocess
import sys
import urllib.parse
from collections import defaultdict

# [text](target) — text may contain one level of nested brackets, as a
# citation like [[R-13]] often does. Bare autolinks and images both match.
MD_LINK = re.compile(r"!?\[(?:[^\]\[]|\[[^\]]*\])*\]\(\s*<?([^()<>\s]*)>?\s*\)")
# [[target]] or [[target|alias]], with or without a leading ! for an embed.
WIKILINK = re.compile(r"!?\[\[([^\]\[|]+)(?:\|[^\]\[]*)?\]\]")
HEADING = re.compile(r"^#{1,6}\s+(.*?)\s*$")
BLOCK_ID = re.compile(r"(?:^|\s)\^([A-Za-z0-9-]+)\s*$")
HEADING_PUNCTUATION = re.compile(r"[!\"#$%&()*+,.:;<=>?@^`{|}~/\[\]\\\r\n]")
EXTERNAL = ("http://", "https://", "mailto:", "tel:", "data:")
FENCE = re.compile(r"^(\s*)(```+|~~~+).*$")
INLINE_CODE = re.compile(r"(`+)(?:(?!\1).)*?\1", re.S)


def parse_args(argv):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("root", type=pathlib.Path,
                   help="vault root (the folder holding .obsidian/)")
    p.add_argument("--ignore", action="append", default=[], metavar="GLOB",
                   help="skip files whose vault-relative path matches; repeatable")
    p.add_argument("--scope", action="append", default=[], metavar="DIR",
                   help="restrict orphan and reverse-link checks to this subtree; "
                        "repeatable. Without it those two checks are skipped")
    p.add_argument("--orphan-exempt", action="append", default=[], metavar="GLOB",
                   help="pages allowed to have no inbound link; repeatable")
    p.add_argument("--no-link-to", action="append", default=[], metavar="REGEX",
                   help="a target in scope must not point at; repeatable. "
                        "Matched against the raw target text")
    return p.parse_args(argv)


def matches_any(rel, globs):
    return any(fnmatch.fnmatch(rel, g) for g in globs)


def in_scope(rel, scopes):
    return not scopes or any(rel == s or rel.startswith(s.rstrip("/") + "/")
                             for s in scopes)


def heading_key(text):
    """A heading, or the heading part of a link, as Obsidian compares it.

    Obsidian blanks `!"#$%&()*+,.:;<=>?@^`{|}~/[]\\`, collapses the spaces and
    ignores case, so `[[a#hello world]]` finds `## Hello World` and `#Q What`
    finds `## Q: What?`.
    """
    return " ".join(HEADING_PUNCTUATION.sub(" ", text).split()).lower()


def block_key(block_id):
    """A block id, with its `^`, as Obsidian compares it: without regard to case.

    It never collides with a heading_key, which has no `^` left in it.
    """
    return "^" + block_id.lower()


def anchor_key(anchor):
    """The key a link's `#…` part looks up in collect_targets()."""
    return block_key(anchor[1:]) if anchor.startswith("^") else heading_key(anchor)


def collect_targets(path):
    """Keys (see anchor_key) of the headings and block ids a link can anchor to."""
    anchors = set()
    seen_content = False
    text = path.read_text(encoding="utf-8", errors="replace")
    for line, in_fence in fence_lines(text):
        if in_fence:
            # Obsidian reads nothing in a fence as a heading or a block id, but
            # the fence is still the block that a following `^id` marks.
            seen_content = True
            continue
        h = HEADING.match(line)
        if h:
            anchors.add(heading_key(h.group(1)))
            # A link to `## Node Kind：`prim::`` is written against the rendered
            # text, so the code and bold markers are not part of the anchor.
            anchors.add(heading_key(re.sub(r"`|\*\*|__", "", h.group(1))))
        b = BLOCK_ID.search(line)
        # A line holding only `^id` marks the block before it (a code block, a
        # list, a quote, a table), so it needs a block before it: Obsidian
        # drops one that opens the file.
        alone_on_its_line = b and line.strip() == b.group(0).strip()
        if b and (seen_content or not alone_on_its_line):
            anchors.add(block_key(b.group(1)))
        seen_content = seen_content or bool(line.strip())
    return anchors


def fence_lines(text):
    """Yield (line, in_fence) for every line of the page.

    The opening and closing fence lines count as inside, and a fence that is
    never closed runs to the end. This is the one place that decides what is
    code, so the anchors a page offers and the links it contains agree on it.
    """
    fence = None
    for line in text.split("\n"):
        m = FENCE.match(line)
        if fence is None and m:
            fence = m.group(2)[0] * 3
            yield line, True
            continue
        if fence is not None:
            yield line, True
            if m and m.group(2).startswith(fence):
                fence = None
            continue
        yield line, False


def strip_code(text):
    """Blank out fenced blocks and inline code, keeping the line count.

    Without this, bash `[ -z "$(ls)" ]` and C++ `[[nodiscard]]` read as links,
    and a page that documents the link syntax reports its own examples.
    """
    out = ["" if in_fence else line for line, in_fence in fence_lines(text)]
    return INLINE_CODE.sub(lambda m: " " * len(m.group(0)), "\n".join(out))


def resolve_wikilink(src, path_part, root, by_suffix):
    """Find a wikilink's target the way Obsidian does.

    Obsidian tries the path as written (relative to the page, then to the
    vault root), adds `.md` when the link names a note without its extension,
    and finally accepts any file whose path ends with the link text. So
    `![[graphs/x.drawio]]` resolves to `wiki/a/graphs/x.drawio` from anywhere.
    When several files share that suffix, the one closest to the page wins.
    """
    for base in (src.parent, root):
        for cand in (path_part, path_part + ".md"):
            p = (base / cand).resolve()
            if p.exists():
                return p
    for cand in (path_part, path_part + ".md"):
        hits = by_suffix.get(cand.lstrip("./").lower(), [])
        if hits:
            src_parts = src.parts
            def shared(p):
                n = 0
                for a, b in zip(p.parts, src_parts):
                    if a != b:
                        break
                    n += 1
                return n
            return max(hits, key=lambda p: (shared(p), -len(p.parts)))
    return None


def build_suffix_index(root, ignore):
    """Every vault file, keyed by each trailing run of its path components."""
    index = defaultdict(list)
    for f in root.rglob("*"):
        rel = f.relative_to(root)
        if (not f.is_file() or rel.parts[0] in (".git", ".obsidian", ".trash")
                or matches_any(rel.as_posix(), ignore)):
            continue
        parts = rel.as_posix().lower().split("/")
        for i in range(len(parts)):
            index["/".join(parts[i:])].append(f.resolve())
    return index


class MissingPyMuPDF(Exception):
    """A #page= link needs checking but PyMuPDF cannot be imported."""

    def __init__(self, rel, target):
        super().__init__(f"{rel} -> {target}")
        self.rel, self.target = rel, target


UNREADABLE = object()


def pdf_page_count(path, cache):
    """The PDF's page count, or UNREADABLE if PyMuPDF cannot open it.

    Raises ImportError when `pymupdf` cannot be imported, which includes an
    old PyMuPDF that only has the `fitz` name: that is not a property of the
    link, so it must stop the run rather than pass silently.
    """
    if path not in cache:
        import pymupdf
        try:
            with pymupdf.open(path) as doc:
                cache[path] = len(doc)
        except Exception:
            cache[path] = UNREADABLE
    return cache[path]


# Not 1 (findings) and not 2 (argparse's own exit code for bad arguments).
EXIT_MISSING_PYMUPDF = 3


# Set on the rerun under uv, so a PyMuPDF that is still missing stops the run
# instead of rerunning forever.
RERUN_ENV = "CHECK_LINKS_RERUN_WITH_PYMUPDF"


# The uv fallback below has twins in doc-formats' writing-obsidian-markdown/pdf-rect.py
# and checking-drawio-diagrams/check-drawio-overlap.py (for Pillow): the plugins
# are installed separately, so a fix to one belongs in the others too.
def uv_run_with_pymupdf(uv):
    """`uv run` with PyMuPDF on the interpreter running this script.

    PyMuPDF lands in uv's cache, not in the calling repo: --no-project keeps uv
    from using or creating that repo's project environment, and --python keeps
    a .python-version in the working directory from picking another one.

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
    os.execv(uv, run + ["python", str(pathlib.Path(__file__).resolve()), *argv])


def missing_pymupdf_message(error, why):
    return f"""\
error: PyMuPDF is needed to check #page= links (first one: {error}),
and {why}.
Ask the user how to get PyMuPDF: install uv, let uv reach the network, or
install PyMuPDF for {sys.executable}. Then run this again."""


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    args = parse_args(argv)
    try:
        return check(args)
    except MissingPyMuPDF as error:
        why = rerun_with_pymupdf(argv)
        print(missing_pymupdf_message(error, why), file=sys.stderr)
        return EXIT_MISSING_PYMUPDF


def check(args):
    root = args.root.resolve()
    if not (root / ".obsidian").is_dir() and not os.environ.get(RERUN_ENV):
        print(f"warning: {root} has no .obsidian/ — is this a vault root?",
              file=sys.stderr)

    pages = []
    for f in sorted(root.rglob("*.md")):
        rel = f.relative_to(root).as_posix()
        if not matches_any(rel, args.ignore):
            pages.append(f)
    anchors = {f.resolve(): collect_targets(f) for f in pages}
    by_suffix = build_suffix_index(root, args.ignore)

    findings = defaultdict(list)          # kind -> [(rel, detail)]
    inbound = defaultdict(int)            # resolved path -> count
    pdf_cache = {}
    checked = 0

    for f in pages:
        rel = f.relative_to(root).as_posix()
        text = strip_code(f.read_text(encoding="utf-8", errors="replace"))
        scoped = in_scope(rel, args.scope)

        raw = [(m, False) for m in MD_LINK.findall(text)]
        raw += [(m, True) for m in WIKILINK.findall(text)]

        for target, is_wiki in raw:
            target = target.strip()
            if not target:
                findings["empty"].append((rel, "[…]() with no target"))
                continue
            if target.startswith(EXTERNAL):
                if scoped:
                    for pat in args.no_link_to:
                        if re.search(pat, target):
                            findings["reverse"].append((rel, target))
                continue
            checked += 1

            path_part, _, anchor = target.partition("#")
            # A wikilink is never percent-encoded; a markdown link always is.
            decode = (lambda s: s) if is_wiki else urllib.parse.unquote
            path_part = decode(path_part)

            if scoped:
                for pat in args.no_link_to:
                    if re.search(pat, target):
                        findings["reverse"].append((rel, target))

            if not path_part:
                tgt = f
            elif is_wiki:
                tgt = resolve_wikilink(f, path_part, root, by_suffix) or (f.parent / path_part)
            else:
                tgt = (f.parent / path_part).resolve()
            if not tgt.exists():
                findings["missing-file"].append((rel, target))
                continue
            if tgt.is_dir():
                findings["directory"].append((rel, target))
                continue
            if path_part:
                inbound[tgt] += 1

            if not anchor:
                continue
            if tgt.suffix.lower() == ".pdf":
                page = re.search(r"page=(\d+)", anchor)
                if not page:
                    continue
                try:
                    n = pdf_page_count(tgt, pdf_cache)
                except ImportError:
                    raise MissingPyMuPDF(rel, target) from None
                if n is UNREADABLE:
                    findings["pdf-unreadable"].append((rel, target))
                elif not 1 <= int(page.group(1)) <= n:
                    findings["pdf-page"].append(
                        (rel, f"{target} (the PDF has {n} pages)"))
                continue
            if tgt.suffix.lower() != ".md":
                continue
            want = urllib.parse.unquote(anchor) if not is_wiki else anchor
            if anchor_key(want) not in anchors.get(tgt, set()):
                kind = "missing-block" if want.startswith("^") else "missing-anchor"
                findings[kind].append((rel, target))

    if args.scope:
        for f in pages:
            rel = f.relative_to(root).as_posix()
            if not in_scope(rel, args.scope):
                continue
            if matches_any(rel, args.orphan_exempt):
                continue
            if inbound[f.resolve()] == 0:
                findings["orphan"].append((rel, "no inbound link"))

    labels = {
        "missing-file": "target file does not exist",
        "directory": "link points at a folder, not its folder note",
        "missing-anchor": "heading anchor not found (Obsidian uses the heading's own text)",
        "missing-block": "block id ^… not found",
        "pdf-page": "#page= is outside the PDF",
        "pdf-unreadable": "the PDF cannot be opened, so #page= was not checked",
        "empty": "empty link target",
        "orphan": "orphan page",
        "reverse": "reverse link — this page must not point here",
    }
    total = 0
    for kind in ("missing-file", "directory", "missing-anchor", "missing-block",
                 "pdf-page", "pdf-unreadable", "empty", "reverse", "orphan"):
        rows = findings.get(kind)
        if not rows:
            continue
        print(f"\n## {labels[kind]}  ({len(rows)})")
        for rel, detail in rows:
            print(f"  {rel}  ->  {detail}")
        total += len(rows)

    print(f"\npages {len(pages)}, links checked {checked}, findings {total}")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
