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
from collections import defaultdict, namedtuple

# [text](target) — text may contain one level of nested brackets, as a
# citation like [[R-13]] often does. Bare autolinks and images both match.
MD_LINK = re.compile(r"!?\[(?:[^\]\[]|\[[^\]]*\])*\]\(\s*<?([^()<>\s]*)>?\s*\)")
# [[target]] or [[target|alias]], with or without a leading ! for an embed.
WIKILINK = re.compile(r"!?\[\[([^\]\[|]+)(?:\|[^\]\[]*)?\]\]")
ATX_HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*$")
SETEXT_UNDERLINE = re.compile(r"^ {0,3}(=+|-+)\s*$")
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d{1,9}[.)])\s")
# A block id counts only at the very end of the line: any space or tab after it
# makes it plain text. In a table it ends a cell instead.
ID_ALONE = re.compile(r"^\s*\^([A-Za-z0-9-]+)$")
ID_AT_END = re.compile(r"(?:^|\s)\^([A-Za-z0-9-]+)$")
ID_IN_CELL = re.compile(r"(?:^|\s)\^([A-Za-z0-9-]+)\s*(?=\|)")
# The line under a table header, `--- | ---`. Its edge pipes are optional, so a table need not start with one.
TABLE_DELIMITER = re.compile(r"^\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)+\|?\s*$")
QUOTE_PREFIX = re.compile(r"^\s*(?:>\s?)+")
# `***`, `___`, `---` and `- - -`: it ends a paragraph, in a quote too.
THEMATIC_BREAK = re.compile(r"^ {0,3}([-*_])(?:\s*\1){2,}\s*$")
HEADING_PUNCTUATION = re.compile(r"[!\"#$%&()*+,.:;<=>?@^`{|}~/\[\]\\\r\n]")
EXTERNAL = ("http://", "https://", "mailto:", "tel:", "data:")
FENCE = re.compile(r"^\s*(?P<marks>```+|~~~+)(?P<info>.*)$")
BACKTICK_RUN = re.compile(r"`+")
TABLE_PIPE = re.compile(r"(?<!\\)\|")
# The HTML blocks of CommonMark, which Obsidian 1.15.1 follows. Markdown is not read inside one.
# Kinds 1 to 5 each end on a line holding their own closing text, kinds 6 and 7 at a blank line.
HTML_BLOCKS_WITH_AN_END = (
    (re.compile(r"<(?:script|pre|style|textarea)(?:\s|>|$)", re.I), re.compile(r"</(?:script|pre|style|textarea)>", re.I)),
    (re.compile(r"<!--"), re.compile(r"-->")),
    (re.compile(r"<\?"), re.compile(r"\?>")),
    (re.compile(r"<![A-Za-z]"), re.compile(r">")),
    (re.compile(r"<!\[CDATA\["), re.compile(r"\]\]>")),
)
HTML_BLOCK_TAG = re.compile(
    r"</?(?:address|article|aside|base|basefont|blockquote|body|caption|center|col|colgroup|dd|details|dialog|dir|div"
    r"|dl|dt|fieldset|figcaption|figure|footer|form|frame|frameset|h[1-6]|head|header|hr|html|iframe|legend|li|link"
    r"|main|menu|menuitem|nav|noframes|ol|optgroup|option|p|param|search|section|summary|table|tbody|td|tfoot|th"
    r"|thead|title|tr|track|ul)(?:\s|/?>|$)", re.I)
# A whole open or closing tag alone on its line. Unlike the others it cannot interrupt a paragraph.
HTML_LONE_TAG = re.compile(
    r"(?:<[A-Za-z][A-Za-z0-9-]*(?:\s+[A-Za-z_:][A-Za-z0-9_.:-]*(?:\s*=\s*(?:[^\s\"'=<>`]+|'[^']*'|\"[^\"]*\"))?)*\s*/?>"
    r"|</[A-Za-z][A-Za-z0-9-]*\s*>)\s*$")
UNTIL_BLANK = re.compile(r"(?!)")   # never matches: those blocks end at a blank line, which the reader sees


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
    """A heading, or one part of a link's `#…`, as Obsidian compares it.

    Obsidian blanks `!"#$%&()*+,.:;<=>?@^`{|}~/[]\\`, collapses the spaces and
    ignores case, so `[[a#hello world]]` finds `## Hello World` and `#Q What`
    finds `## Q: What?`. It compares the heading as written, so the `**` or
    backticks in `## The **bold** idea` are blanked like any other punctuation:
    a link written against the rendered text `The bold idea` does not find it.
    """
    return " ".join(HEADING_PUNCTUATION.sub(" ", text).split()).lower()


def block_key(block_id):
    """A block id as Obsidian compares it: without regard to case."""
    return block_id.lower()


# What a page offers to a link: its headings as (level, key) in order, and the
# keys of its block ids.
Targets = namedtuple("Targets", "headings blocks")
# What an inline code span on one line may not leave: the block it is in, how many scope ends
# (blank lines, fences, thematic breaks) came before it, and the kind of that block.
Scope = namedtuple("Scope", "block ends kind")
NO_TARGETS = Targets((), frozenset())


def resolves(targets, anchor):
    """Whether a link's `#…` part finds something on the page, as Obsidian does.

    `#^id` finds a block id, and when there is none it is read as a heading
    called `id`. Otherwise the parts between `#` are headings, found in order,
    each one deeper than the heading before it that matched. It need not be
    inside it: in `# A`, `## B`, `# C`, `## D` the link `#A#D` still resolves.
    """
    parts = [p for p in anchor.split("#") if p]
    if not parts:
        return True
    if len(parts) == 1 and parts[0].startswith("^") and block_key(parts[0][1:]) in targets.blocks:
        return True
    level, i = 0, 0
    for heading_level, key in targets.headings:
        if heading_level > level and key == heading_key(parts[i]):
            i += 1
            level = heading_level
            if i == len(parts):
                return True
    return False


def html_block_start(text, can_start_a_lone_tag):
    """What ends the HTML block that `text` opens, as a regex that finds it in a line, or None if it opens none.

    UNTIL_BLANK stands for the blocks that only a blank line ends.

    `text` is a line without its quote marker or list marker. Four spaces make
    it code, not HTML.
    """
    if len(text) - len(text.lstrip(" ")) > 3:
        return None
    text = text.lstrip(" ")
    for start, end in HTML_BLOCKS_WITH_AN_END:
        if start.match(text):
            return end
    if HTML_BLOCK_TAG.match(text) or (can_start_a_lone_tag and HTML_LONE_TAG.match(text)):
        return UNTIL_BLANK
    return None


class PageReader:
    """Reads a page a line at a time, as far as headings and block ids go.

    A block keeps only the last id written for it, whether that id ends one of
    its lines or stands alone on a line after it. A list item is a block of its
    own, apart from the list it is in. A line holding only `^id` marks the
    latest block before it, and there is none at the top of the page.
    """

    def __init__(self):
        self.headings = []   # (level, key) in order
        self._ids = {}       # block -> its id
        self._count = 0
        self._open = None    # (kind, block) the previous line was in, None after a blank line
        self._last = None    # the latest block: what a line holding only `^id` marks
        self._list = None    # the whole list, while its items and what is between them go on
        self._item = None    # the latest list item
        self._single = None  # the text of the open paragraph while it is one line long
        self.scopes = []     # one per row: its Scope, or None for a row that ends one
        self._scope_ends = 0  # what ends an inline code scope so far: blank lines, fences, HTML blocks and the like
        self._html = None    # what ends the HTML block the previous line was in, None outside one
        self._html_indent = None   # the indent of the list item that HTML block is in, None if it is in none
        self._item_indent = 0      # the indent and the text column of the latest list item
        self._content_col = 0

    def _end_inline_code_scope(self):
        self._scope_ends += 1
        self.scopes.append(None)

    def read(self, rows):
        """Read the (line, in_fence, opens) rows of fence_lines(). Returns Targets."""
        for line, in_fence, opens in rows:
            raw = line.rstrip("\r")
            if in_fence:
                # Obsidian reads nothing in a fence as a heading or a block id,
                # but the fence is still a block that a following `^id` marks.
                self._end_inline_code_scope()
                if opens:
                    self._start("fence")
                    self._list = self._item = self._single = None
            elif not raw.strip():
                self._end_inline_code_scope()
                self._open = self._single = None   # ends a paragraph, quote or table, not a list
                if self._html is UNTIL_BLANK:
                    self._html = None
            else:
                self._read_row(raw)
        return Targets(tuple(self.headings), frozenset(block_key(i) for i in self._ids.values()))

    def _read_row(self, raw):
        """A line with text on it: read it for anchors, and note whether it is HTML."""
        inner = QUOTE_PREFIX.sub("", raw)           # without a quote's `>` and a list item's marker
        quoted = inner != raw
        indent = len(inner) - len(inner.lstrip(" "))
        item = LIST_ITEM.match(inner)
        continuation = self._list is not None and not item and indent > 0
        if item:
            self._item_indent, self._content_col = indent, item.end()
            inner = inner[item.end():]
        elif continuation:
            # only what is indented past the item's own text counts: four more spaces is not HTML
            inner = " " * max(0, indent - self._content_col) + inner.lstrip()
        if item and self._html is not None and self._html_indent is not None and indent <= self._html_indent:
            self._html = None                       # a new item ends the HTML block in the one before
            self._scope_ends += 1
        if self._html is UNTIL_BLANK and not inner.strip():
            self._html = None                       # a quote line holding only `>` is blank
        if self._html is None:
            # a lone tag cannot interrupt the paragraph of its own quote or list item
            kinds = ("quote", "lazy") if quoted else ("item", "lazy") if continuation else ("para", "lazy", "item")
            previous = self.scopes[-1] if self.scopes else None
            paragraph_before = not item and previous is not None and previous.kind in kinds
            self._html = html_block_start(inner, not paragraph_before)
            if self._html is not None:
                self._scope_ends += 1
                self._html_indent = indent if item else self._item_indent if continuation else None
        in_html = self._html is not None
        self._read_text(raw)
        if in_html:
            if self.scopes[-1] is not None:
                self.scopes[-1] = Scope(0, self._scope_ends, "html")
            if self._html is not None and self._html.search(inner):
                self._html = None
                self._scope_ends += 1

    def _start(self, kind):
        self._count += 1
        self._open = (kind, self._count)
        self._last = self._count
        return self._count

    def _continue(self, kind):
        return self._open[1] if self._open and self._open[0] == kind else self._start(kind)

    def _mark(self, block, block_id):
        if block is not None:
            self._ids[block] = block_id

    def _read_text(self, raw):
        """Read a line of text. In an HTML block it holds no heading and no block id, whatever it looks like."""
        in_html = self._html is not None
        indented = raw[0] in " \t"
        alone = ID_ALONE.match(raw)
        if alone:
            self._end_inline_code_scope()
            if not in_html:
                self._mark(self._item if self._list is not None and indented else self._last, alone.group(1))
            if not indented:
                self._list = self._item = None
            return

        under, header = SETEXT_UNDERLINE.match(raw), self._single
        if under and header:
            # `Title` over `=====` or `-----`. Obsidian does not do this for two lines of text.
            self._end_inline_code_scope()
            self.headings.append((1 if under.group(1)[0] == "=" else 2, heading_key(header)))
            self._open = self._single = None
            return

        item = LIST_ITEM.match(raw)
        if self._list is not None and not item and not indented:
            self._list = self._item = None
        self._single = None
        text = raw.strip()
        content = QUOTE_PREFIX.sub("", raw)       # what is in a quote, if it is one
        table = self._open is not None and self._open[0] == "table"

        previous = self.scopes[-1] if self.scopes else None
        scope = None   # what an inline code span on this line may not leave, when not the block
        goes_on = None  # the block this line is one more line of, if it is
        atx = None if in_html else ATX_HEADING.match(raw)
        if atx:
            block = self._start("heading")
            kind = "heading"
            self._list = self._item = None
            self.headings.append((len(atx.group(1)), heading_key(atx.group(2))))
            self._open = None
        elif item:
            if self._list is None:
                self._list = self._start("list")
            self._count += 1
            block = self._item = self._count
            kind = "item"
            self._open = ("item", block)
        elif self._list is not None and indented:
            block = self._item                    # goes on with the list item
            kind = "item"
            if self._open == ("item", block):
                goes_on = block
        elif text.startswith(">"):
            if self._open and self._open[0] == "quote":
                goes_on = self._open[1]
            block = self._continue("quote")
            kind = "quote"
        elif text.startswith("|") or table:
            block = self._continue("table")
            kind = "table"
        elif header and "|" in header and TABLE_DELIMITER.match(raw):
            block = self._open[1]                 # the paragraph above was the table header
            kind = "table"
            self.scopes[-1] = self.scopes[-1]._replace(kind=kind)
            self._open = ("table", block)
        else:
            if text.startswith("$$"):
                self._open = None                 # a math block is a block of its own
            fresh = self._open is None or self._open[0] != "para"
            block = self._continue("para")
            kind = "para"
            if fresh:
                self._single = text
            else:
                goes_on = block
            if previous and previous.kind in ("quote", "item", "lazy"):
                scope, kind = previous.block, "lazy"  # a quote or a list item goes on without its `>` or indent

        if not in_html and not THEMATIC_BREAK.match(content):
            # an id counts at the end of its block, so a line that goes on with the block takes it back,
            # while a rule or an HTML block that starts here is a block of its own
            for earlier in (goes_on, scope):
                self._ids.pop(earlier, None)

        if THEMATIC_BREAK.match(content) or (kind == "quote" and not content.strip()):
            self._end_inline_code_scope()       # a thematic break, or a `>` with nothing after it, ends the paragraph
        else:
            self.scopes.append(Scope(block if scope is None else scope, self._scope_ends, kind))
        if in_html:
            return
        if table or content.lstrip().startswith("|") or (self._open and self._open[0] == "table"):
            for cell in ID_IN_CELL.finditer(content):
                self._mark(block, cell.group(1))
        end = ID_AT_END.search(raw)
        if end:
            self._mark(block, end.group(1))


def collect_targets(path):
    """The Targets of a page: its headings and the block ids it ends up with."""
    lines = path.read_text(encoding="utf-8", errors="replace").lstrip("\ufeff").split("\n")
    first = 0
    if lines and lines[0].strip() == "---":      # frontmatter is not part of the page
        for j in range(1, len(lines)):
            if lines[j].strip() == "---":
                first = j + 1
                break
    return PageReader().read(fence_lines("\n".join(lines[first:])))


def fence_lines(text):
    """Yield (line, in_fence, opens) for every line of the page.

    The opening and closing fence lines count as inside, and a fence that is
    never closed runs to the end. `opens` marks the line a fence starts on.
    This is the one place that decides what is code, so the anchors a page
    offers and the links it contains agree on it.

    Obsidian follows CommonMark here (measured, see issue #64): a line of
    backticks followed by text with a backtick in it is inline code, not a
    fence, and a fence ends only on a line of the same character, at least as
    long as the opening one, with nothing after it.
    """
    fence = None                                 # (character, length) of the open fence
    for line in text.split("\n"):
        m = FENCE.match(line)
        char, length, info = (m["marks"][0], len(m["marks"]), m["info"]) if m else (None, 0, "")
        if fence is None:
            if m and not (char == "`" and "`" in info):
                fence = (char, length)
                yield line, True, True
                continue
            yield line, False, False
            continue
        yield line, True, False
        if m and char == fence[0] and length >= fence[1] and not info.strip():
            fence = None


def strip_code(text):
    """Blank out fenced blocks and inline code, keeping the line count.

    Without this, bash `[ -z "$(ls)" ]` and C++ `[[nodiscard]]` read as links,
    and a page that documents the link syntax reports its own examples.
    Inline code never leaves its block: a backtick with no partner in its own
    paragraph, list item, quote or table cell is plain text, and cannot hide the
    links in the paragraphs after it.
    """
    rows = list(fence_lines(text))
    reader = PageReader()
    reader.read(rows)
    lines = ["" if in_fence else line for line, in_fence, _ in rows]
    scopes = defaultdict(list)   # what a span may not leave -> its (row, start, end) pieces
    for i, scope in enumerate(reader.scopes):
        if scope is None:
            continue
        if scope.kind == "html":                 # Markdown is not read inside an HTML block
            lines[i] = " " * len(lines[i])
            continue
        if scope.kind != "table":
            scopes[(scope.block, scope.ends)].append((i, 0, len(lines[i])))
            continue
        start = 0
        for n, pipe in enumerate([*TABLE_PIPE.finditer(lines[i]), None]):   # a cell of its own each
            end = len(lines[i]) if pipe is None else pipe.start()
            scopes[(scope.block, scope.ends, i, n)].append((i, start, end))
            start = end + 1
    for pieces in scopes.values():
        text_of_scope = "\n".join(lines[i][a:b] for i, a, b in pieces)
        blanked = list(text_of_scope)
        for a, b in code_spans(text_of_scope):
            blanked[a:b] = [c if c == "\n" else " " for c in blanked[a:b]]
        parts = "".join(blanked).split("\n")
        for (i, a, b), part in zip(pieces, parts):
            lines[i] = lines[i][:a] + part + lines[i][b:]
    return "\n".join(lines)


def code_spans(text):
    """The (start, end) of every inline code span in one block of text.

    A run of backticks opens a span and the next run of the same length closes
    it. With no run of that length after it, the longest shorter one closes it
    (the first of them), and a longer one never does. A run that closes nothing
    is plain text. A backslash escapes a backtick outside a span and means
    nothing inside one. All of this is what Obsidian 1.15.1 does, measured,
    which is not quite what CommonMark says about runs of different lengths.
    """
    runs = [(m.start(), m.end() - m.start()) for m in BACKTICK_RUN.finditer(text)]
    spans, i = [], 0
    while i < len(runs):
        start, size = runs[i]
        before = text[:start]
        if (len(before) - len(before.rstrip("\\"))) % 2:
            start, size = start + 1, size - 1     # the first backtick of the run is escaped
        closer = closing_run(runs, i, size) if size else None
        if closer is None:
            i += 1
        else:
            spans.append((start, runs[closer][0] + runs[closer][1]))
            i = closer + 1
    return spans


def closing_run(runs, opener, size):
    """The index of the run that closes the span a run of `size` backticks opens, or None."""
    best = None
    for j in range(opener + 1, len(runs)):
        if runs[j][1] == size:
            return j
        if runs[j][1] < size and (best is None or runs[j][1] > runs[best][1]):
            best = j
    return best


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
            if not resolves(anchors.get(tgt, NO_TARGETS), want):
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
