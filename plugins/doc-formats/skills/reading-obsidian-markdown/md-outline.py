#!/usr/bin/env python3
"""Prints the sections of a markdown file, one per line, as `START-END: ## Heading text`.

    md-outline.py FILE

START is the line of the heading, for a heading over `===` or `---` the line of its text. END is the
line before the next heading of the same or a higher level, or the last line of the file. Lines count
from 1. The text is the heading as written, so it can be copied into a link anchor. What counts as a
heading is what Obsidian reads as one, so a `#` line in frontmatter, code, HTML, a comment, a formula,
a quote or a list item does not.
"""
import re
import sys
from collections import namedtuple
from pathlib import Path

# These rules are what Obsidian 1.16.2 was measured to do. Several are not CommonMark's, so change one
# only with a page measured in Obsidian: obsidian_headings.json, next to this script's tests.
# check-links.py in problem-router reads headings by a copy of its own, since each plugin is installed
# alone. The tests hold both to the same pages.
ATX_HEADING = re.compile(r"(#{1,6})(?:[ \t]+(.*))?$")
CLOSING_HASHES = re.compile(r"(?:^|[ \t]+)#+$")
SETEXT_UNDERLINE = re.compile(r"(?:=+|-+)$")
THEMATIC_BREAK = re.compile(r"([-*_])(?:[ \t]*\1){2,}[ \t]*$")
FENCE = re.compile(r"(?P<marks>```+(?=[^`]*$)|~~~+)")
LIST_MARKER = re.compile(r"(?:[-*+]|(?P<number>\d{1,9})[.)])(?= |$)")
FOOTNOTE = re.compile(r"\[\^[^\]\s]+\]:")
TABLE_DELIMITER = re.compile(r"\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?\s*$")
UNTIL_BLANK = re.compile(r"^[ \t]*$")
COMMENT = re.compile(r"%%(?!%)(?!.*%%)")
COMMENT_END = re.compile("%%")
MATH = re.compile(r"(\$\$+)[^$]*$")
# The HTML blocks of CommonMark, each with what a line holds that ends it.
HTML_BLOCKS = (
    (re.compile(r"<(?:script|pre|style|textarea)(?:\s|>|$)", re.I), re.compile(r"</(?:script|pre|style|textarea)>", re.I)),
    (re.compile(r"<!--"), re.compile(r"-->")),
    (re.compile(r"<\?"), re.compile(r"\?>")),
    (re.compile(r"<![A-Za-z]"), re.compile(r">")),
    (re.compile(r"<!\[CDATA\["), re.compile(r"\]\]>")),
    (re.compile(
        r"</?(?:address|article|aside|base|basefont|blockquote|body|caption|center|col|colgroup|dd|details|dialog|dir"
        r"|div|dl|dt|fieldset|figcaption|figure|footer|form|frame|frameset|h[1-6]|head|header|hr|html|iframe|legend|li"
        r"|link|main|menu|menuitem|nav|noframes|ol|optgroup|option|p|param|search|section|summary|table|tbody|td|tfoot"
        r"|th|thead|title|tr|track|ul)(?:\s|/?>|$)"
        r"|</pre(?:\s|/?>|$)", re.I), UNTIL_BLANK),
)
HTML_LONE_TAG = re.compile(
    r"(?:<[A-Za-z][A-Za-z0-9-]*(?:\s+[A-Za-z_:][A-Za-z0-9_.:-]*(?:\s*=\s*(?:[^\s\"'=<>`]+|'[^']*'|\"[^\"]*\"))?)*\s*/?>"
    r"|</[A-Za-z][A-Za-z0-9-]*\s*>)\s*$")

Heading = namedtuple("Heading", "line level text")


def html_end(text, may_be_a_lone_tag):
    """The regex that finds the end of the HTML block `text` opens, or None when it opens none."""
    for start, end in HTML_BLOCKS:
        if start.match(text):
            return end
    return UNTIL_BLANK if may_be_a_lone_tag and HTML_LONE_TAG.match(text) else None


class _Reader:
    """Follows the blocks of a page only as far as telling a heading from other text needs."""

    def __init__(self):
        self.headings = []
        self.after_blank = False
        self.over = None         # the previous line, when `===` or `---` under it would make it a heading
        self._begin()

    def _begin(self, literal=None, inside=None, width=0, table=False):
        """Begin a block, which ends the one before."""
        self.literal = literal   # finds, in a line, the end of the open code, HTML, comment or formula
        self.inside = inside     # "quote", "item" or "footnote"
        self.width = width       # the indent that keeps a line in the item or the footnote
        self.table = table
        self.paragraph = []      # the lines of the open paragraph

    def read(self, number, line):
        over, self.over = self.over, None
        text = line.expandtabs(4)
        if over and SETEXT_UNDERLINE.match(line):
            self.headings.append(over._replace(level=1 if line[0] == "=" else 2))
            self._begin()
        elif self.literal:
            if self.literal.search(line):
                self.literal = None
        elif not text.strip(" "):
            self.after_blank = True
            self._begin(inside=None if self.inside == "quote" else self.inside, width=self.width)
        else:
            self._read_text(number, line, text.lstrip(" "), len(text) - len(text.lstrip(" ")))
            self.after_blank = False

    def _read_text(self, number, line, text, indent):
        if self.inside in ("item", "footnote"):
            if indent >= self.width:
                return
            if self.after_blank:
                # Obsidian keeps `1.2.0 / 2026-01-31` in the list above it, underlined or not. Not
                # followed here: it would drop the version headings of a changelog.
                self.inside = None
        if line.startswith(("    ", "\t")) or (self.paragraph and indent > 3):
            return
        fence, marker, math = FENCE.match(text), LIST_MARKER.match(text), MATH.match(text)
        atx = ATX_HEADING.match(line.strip(" \t"))
        if fence:
            self._begin(re.compile(r"^ {0,3}%s{%d,}[ \t]*$" % (text[0], len(fence["marks"]))))
        elif atx:
            self._begin()
            self.headings.append(Heading(number, len(atx[1]), CLOSING_HASHES.sub("", atx[2] or "").strip()))
        elif THEMATIC_BREAK.match(text):
            self._begin()
        elif marker and (marker["number"] in (None, "1")
                         or not self.paragraph and self.inside not in ("quote", "footnote")):
            after = text[marker.end():]
            spaces = len(after) - len(after.lstrip(" "))
            self._begin(inside="item", width=indent + marker.end() + (spaces if spaces < 5 else 1))
        elif COMMENT.match(text) and self.inside != "footnote":
            self._begin(COMMENT_END)
        elif self.inside == "item":
            return               # without a blank line before it, a line goes on with the item at any indent
        elif text.startswith(">"):
            self._begin(inside="quote")
        elif math:
            self._begin(re.compile(r"^[^$]*\${%d,}[ \t]*$" % len(math[1])))
        elif self.table and "|" in text:
            return
        elif self._is_under_a_table_header(text):
            self._begin(table=True)
        else:
            html = html_end(text, not self.paragraph and not self.inside)
            if html:
                self._begin(None if html.search(text) else html)
            elif not self.inside:
                if FOOTNOTE.match(text) and not self.paragraph:
                    self._begin(inside="footnote", width=4)
                else:
                    self.paragraph.append(text)
            if len(self.paragraph) < 2 and not marker:
                self.over = Heading(number, 0, line.strip())

    def _is_under_a_table_header(self, text):
        if len(self.paragraph) != 1 or "|" not in text or not TABLE_DELIMITER.match(text):
            return False
        header = self.paragraph[0]
        return "|" in header and header.startswith("|") == text.startswith("|")


def frontmatter_length(lines):
    """How many lines the frontmatter at the top takes, 0 when there is none."""
    if lines and lines[0].rstrip("\r") == "---":
        for i, line in enumerate(lines[1:], start=1):
            if line.startswith("---") and not line[3:].strip():
                return i + 1
    return 0


def outline(text):
    """The headings of a page as [Heading(line, level, text)], with line numbers from 1."""
    lines = text.lstrip("\ufeff").split("\n")
    skipped = frontmatter_length(lines)
    reader = _Reader()
    for number, line in enumerate(lines[skipped:], start=skipped + 1):
        reader.read(number, line.rstrip("\r"))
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
        print(("%d-%d: %s %s" % (heading.line, end, "#" * heading.level, heading.text)).rstrip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
