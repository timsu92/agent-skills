#!/usr/bin/env python3
"""Prints the sections of a markdown file, one per line, as `START-END: ## Heading text`.

    md-outline.py FILE

START is the line of the heading, for a heading over `===` or `---` the line of its text. END is the
line before the next heading of the same or a higher level, or the last line of the file. Lines count
from 1. The text is the heading as written, so it can be copied into a link anchor.

What counts as a heading is what Obsidian 1.15.1 was measured to read as one: not a `#` line in
frontmatter, a code fence or an HTML block, and a line of text over `===` or `---` does count.
check-links.py in problem-router reads headings by the same rules and is in another plugin, so the
rules are written twice. The tests hold both to the same measured pages.
"""
import re
import sys
from collections import namedtuple
from pathlib import Path

ATX_HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*$")
CLOSING_HASHES = re.compile(r"(?:^|\s+)#+$")
SETEXT_UNDERLINE = re.compile(r"^ {0,3}(=+|-+)\s*$")
FENCE = re.compile(r"^\s*(?P<marks>```+|~~~+)(?P<info>.*)$")
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d{1,9}[.)])\s")
QUOTE_PREFIX = re.compile(r"^\s*(?:>\s?)+")
BLOCK_ID_ALONE = re.compile(r"^\s*\^[A-Za-z0-9-]+$")
TABLE_DELIMITER = re.compile(r"^\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)+\|?\s*$")
THEMATIC_BREAK = re.compile(r"^ {0,3}([-*_])(?:\s*\1){2,}\s*$")
# The HTML blocks of CommonMark. The first five kinds end on a line holding their closing text, the
# other two at a blank line.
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
HTML_LONE_TAG = re.compile(
    r"(?:<[A-Za-z][A-Za-z0-9-]*(?:\s+[A-Za-z_:][A-Za-z0-9_.:-]*(?:\s*=\s*(?:[^\s\"'=<>`]+|'[^']*'|\"[^\"]*\"))?)*\s*/?>"
    r"|</[A-Za-z][A-Za-z0-9-]*\s*>)\s*$")
UNTIL_BLANK = re.compile(r"(?!)")   # never matches: a blank line ends the block, not a text in it

Heading = namedtuple("Heading", "line level text")


def html_block_end(text, may_be_a_lone_tag):
    """The regex that finds the end of the HTML block `text` opens, or None when it opens none."""
    if len(text) - len(text.lstrip(" ")) > 3:
        return None
    text = text.lstrip(" ")
    for start, end in HTML_BLOCKS_WITH_AN_END:
        if start.match(text):
            return end
    if HTML_BLOCK_TAG.match(text) or (may_be_a_lone_tag and HTML_LONE_TAG.match(text)):
        return UNTIL_BLANK
    return None


class _Reader:
    """Follows the blocks of a page only as far as telling a heading from other text needs."""

    def __init__(self):
        self.headings = []
        self.open = None         # the kind of block the previous line was in, None after a blank line
        self.in_list = False
        self.single = None       # (line number, text) of the open paragraph while it is one line long
        self.previous = None     # what a lone HTML tag on the next line would interrupt
        self.html = None         # what ends the open HTML block
        self.html_indent = None  # the indent of the list item that block is in
        self.item_indent = self.text_column = 0

    def end_paragraph(self):
        self.open = self.single = self.previous = None

    def blank(self):
        self.end_paragraph()
        if self.html is UNTIL_BLANK:
            self.html = None

    def fence(self):
        self.end_paragraph()
        self.in_list = False

    def text(self, number, raw):
        inner = QUOTE_PREFIX.sub("", raw)
        quoted = inner != raw
        indent = len(inner) - len(inner.lstrip(" "))
        item = LIST_ITEM.match(inner)
        continuation = self.in_list and not item and indent > 0
        if item:
            self.item_indent, self.text_column = indent, item.end()
            inner = inner[item.end():]
        elif continuation:
            inner = " " * max(0, indent - self.text_column) + inner.lstrip()
        if item and self.html is not None and self.html_indent is not None and indent <= self.html_indent:
            self.html = None
        if self.html is UNTIL_BLANK and not inner.strip():
            self.html = None
        if self.html is None:
            interrupts = ("quote", "lazy") if quoted else ("item", "lazy") if continuation else ("para", "lazy", "item")
            self.html = html_block_end(inner, bool(item) or self.previous not in interrupts)
            if self.html is not None:
                self.html_indent = indent if item else self.item_indent if continuation else None
        in_html = self.html is not None
        self._block(number, raw, in_html)
        if in_html:
            if self.previous is not None:
                self.previous = "html"
            if self.html.search(inner):
                self.html = None

    def _block(self, number, raw, in_html):
        indented = raw[0] in " \t"
        if BLOCK_ID_ALONE.match(raw):
            self.previous = None
            self.in_list = self.in_list and indented
            return
        under, header = SETEXT_UNDERLINE.match(raw), self.single
        if under and header:
            self.headings.append(Heading(header[0], 1 if under.group(1)[0] == "=" else 2, header[1]))
            self.end_paragraph()
            return
        item = LIST_ITEM.match(raw)
        if not item and not indented:
            self.in_list = False
        self.single = None
        text = raw.strip()
        content = QUOTE_PREFIX.sub("", raw)
        atx = None if in_html else ATX_HEADING.match(raw)
        if atx:
            self.headings.append(Heading(number, len(atx.group(1)), CLOSING_HASHES.sub("", atx.group(2))))
            self.in_list, self.open, kind = False, None, "heading"
        elif item:
            self.in_list, self.open, kind = True, "item", "item"
        elif self.in_list:
            kind = "item"
        elif text.startswith(">"):
            self.open = kind = "quote"
        elif text.startswith("|") or self.open == "table" or (
                header and "|" in header[1] and TABLE_DELIMITER.match(raw)):
            self.open = kind = "table"
        else:
            if text.startswith("$$") or self.open != "para":
                self.single = (number, text)
            self.open = "para"
            kind = "lazy" if self.previous in ("quote", "item", "lazy") else "para"
        ends = THEMATIC_BREAK.match(content) or (kind == "quote" and not content.strip())
        self.previous = None if ends else kind


def frontmatter_length(lines):
    """How many lines the frontmatter at the top takes, 0 when there is none."""
    if lines and lines[0].strip() == "---":
        for i, line in enumerate(lines[1:], start=1):
            if line.strip() == "---":
                return i + 1
    return 0


def outline(text):
    """The headings of a page as [Heading(line, level, text)], with line numbers from 1."""
    lines = text.lstrip("\ufeff").split("\n")
    skipped = frontmatter_length(lines)
    reader = _Reader()
    fence = None                 # (character, length) of the open fence
    for number, line in enumerate(lines[skipped:], start=skipped + 1):
        line = line.rstrip("\r")
        m = FENCE.match(line)
        char, length, info = (m["marks"][0], len(m["marks"]), m["info"]) if m else ("", 0, "")
        if fence is not None:
            if char == fence[0] and length >= fence[1] and not info.strip():
                fence = None
        elif m and not (char == "`" and "`" in info):
            fence = (char, length)
            reader.fence()
        elif not line.strip():
            reader.blank()
        else:
            reader.text(number, line)
    return reader.headings


def sections(text):
    """The headings of a page as [(heading, end)], where end is the last line of its section."""
    headings = outline(text)
    last = text.count("\n") + (not text.endswith("\n"))
    return [(heading, next((later.line - 1 for later in headings[i:] if later.level <= heading.level), last))
            for i, heading in enumerate(headings, start=1)]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1 or argv[0] in ("-h", "--help"):
        print(__doc__.strip(), file=sys.stderr)
        return 0 if argv in (["-h"], ["--help"]) else 2
    try:
        # not read_text, which makes a lone carriage return a line of its own and Claude Code's Read does not
        text = Path(argv[0]).read_bytes().decode("utf-8", errors="replace")
    except OSError as error:
        print("md-outline.py: cannot read %s: %s" % (argv[0], error.strerror), file=sys.stderr)
        return 2
    for heading, end in sections(text):
        print("%d-%d: %s %s" % (heading.line, end, "#" * heading.level, heading.text))
    return 0


if __name__ == "__main__":
    sys.exit(main())
