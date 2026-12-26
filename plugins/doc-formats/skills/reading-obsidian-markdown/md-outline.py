#!/usr/bin/env python3
"""Prints the sections of a markdown file, one per line, as `START-END: ## Heading text`.

    md-outline.py FILE

START is the line of the heading, for a heading over `===` or `---` the line of its text. END is the
line before the next heading of the same or a higher level, or the last line of the file. Lines count
from 1. The text is the heading as written, markup included, without the `#`s that may close it.

What counts as a heading is what Obsidian reads as one, so a `#` line in frontmatter, code, HTML, a
comment, a formula, a quote or a list item does not. One kind is printed that Obsidian reads as part of
a list: an underlined version such as `1.4.0 / 2026-01-31`, after a list and a blank line.
"""
import re
import sys
from collections import namedtuple
from pathlib import Path

# These rules are what Obsidian was measured to do. Several are not CommonMark's, so change one only with
# a page measured in Obsidian: obsidian_headings.json, next to this script's tests.
# check-links.py in problem-router has its own version of them, since each plugin is installed alone, so
# a change here may be needed there too. The tests compare the two.
ATX_HEADING = re.compile(r"(#{1,6})(?:[ \t]+(.*))?$")
CLOSING_HASHES = re.compile(r"(?:^|[ \t]+)#+$")
SETEXT_UNDERLINE = re.compile(r"(?:=+|-+)$")
THEMATIC_BREAK = re.compile(r"([-*_])(?: *\1){2,} *$")
FENCE = re.compile(r"(?P<marks>```+(?=[^`]*$)|~~~+)")
LIST_MARKER = re.compile(r"(?:[-*+]|(?P<number>\d+)[.)])(?=[ \t]|$)")
FOOTNOTE = re.compile(r"\[\^[^\]\s]+\]:(?P<text>.?)")
LINK_DEFINITION = re.compile(
    r"\[(?!\^)(?:[^\]\\]|\\.)+\]:[ \t]*(?:<[^<>]*>|[^\s<]\S*)(?:[ \t]+(?:\"[^\"]*\"|'[^']*'|\([^()]*\)))?[ \t]*$")
TABLE_DELIMITER = re.compile(r"\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?\s*$")
UNTIL_EMPTY = re.compile(r"^$")
COMMENT = re.compile(r" *%%(?!%)(?!.*%%)")
COMMENT_END = re.compile("%%")
MATH = re.compile(r" *(\$\$+)[^$]*$")
# CommonMark's HTML blocks without <textarea> and <search>, and with <hgroup>, <meta>, <source>, <pre/> and </pre>.
HTML_BLOCKS = (
    (re.compile(r"<(?:script|pre|style)(?:\s|>|$)", re.I), re.compile(r"</(?:script|pre|style)>", re.I)),
    (re.compile(r"<!--"), re.compile(r"-->")),
    (re.compile(r"<\?"), re.compile(r"\?>")),
    (re.compile(r"<![A-Za-z]"), re.compile(r">")),
    (re.compile(r"<!\[CDATA\["), re.compile(r"\]\]>")),
    (re.compile(
        r"</?(?:address|article|aside|base|basefont|blockquote|body|caption|center|col|colgroup|dd|details|dialog|dir"
        r"|div|dl|dt|fieldset|figcaption|figure|footer|form|frame|frameset|h[1-6]|head|header|hgroup|hr|html|iframe"
        r"|legend|li|link|main|menu|menuitem|meta|nav|noframes|ol|optgroup|option|p|param|pre|section|source|summary"
        r"|table|tbody|td|tfoot|th|thead|title|tr|track|ul)(?:\s|/?>|$)", re.I), UNTIL_EMPTY),
)
HTML_LONE_TAG = re.compile(
    r"(?:<[A-Za-z][A-Za-z0-9-]*(?:\s+[A-Za-z_:][A-Za-z0-9_.:-]*(?:\s*=\s*(?:[^\s\"'=<>`]+|'[^']*'|\"[^\"]*\"))?)*\s*/?>"
    r"|</[A-Za-z][A-Za-z0-9-]*\s*>)\s*$")

Heading = namedtuple("Heading", "line level text")


def html_end(text, may_be_a_lone_tag):
    for start, end in HTML_BLOCKS:
        if start.match(text):
            return end
    return UNTIL_EMPTY if may_be_a_lone_tag and HTML_LONE_TAG.match(text) else None


class _Reader:
    def __init__(self):
        self.headings = []
        self.after_blank = False
        self.over = None         # what `===` or `---` makes of the line before it: a Heading, or what to _begin
        self._begin()

    def _begin(self, literal=None, inside=None, width=0, marker="", table=None):
        self.literal = literal   # finds, in a line, the end of the open code, HTML, comment or formula
        self.inside = inside
        self.width = width       # the indent that keeps a line in the item or the footnote
        self.marker = marker     # the last character of the item's marker
        self.table = table       # in a table: whether its lines start with a `|`
        self.paragraph = []      # the lines of the open paragraph, or in an item a U+3000 line that may start one

    def read(self, number, line):
        over, self.over = self.over, None
        if over and SETEXT_UNDERLINE.match(line):
            if isinstance(over, Heading):
                self.headings.append(over._replace(level=1 if line[0] == "=" else 2))
                self._begin()
            else:
                self._begin(**over)
                self.read(number, line)
        elif self.literal:
            end = self.literal.search(line)
            if end:
                self.literal = None
                if end.re is COMMENT_END and line[end.end():].strip(" \t"):
                    self._read_text(number, line[end.end():])
        elif self._is_blank(line):
            self.after_blank = True
            self._begin(inside=None if self.inside == "quote" else self.inside, width=self.width, marker=self.marker)
        else:
            self._read_text(number, line)

    def _is_blank(self, line):
        """Not every line of spaces is: a tab goes on with a paragraph, five columns go on with a footnote."""
        if line.strip(" \t"):
            return False
        if self.paragraph and not self.inside:
            return "\t" not in line
        return self.inside != "footnote" or len(line.expandtabs(4)) < 5

    def _read_text(self, number, line):
        after_blank, self.after_blank = self.after_blank, False
        text = line.lstrip(" \t")
        indent = len(line[:len(line) - len(text)].expandtabs(4))
        is_code = line.startswith(("    ", "\t"))
        is_space = not text.strip()          # holds only other spaces, such as U+3000
        fence, marker, rule = FENCE.match(text), LIST_MARKER.match(text), THEMATIC_BREAK.match(text)
        atx = ATX_HEADING.match(text.rstrip(" \t"))
        comment, math = COMMENT.match(line), MATH.match(line)      # in `line`: a tab before one makes it text
        item = marker and dict(inside="item", width=item_width(text, indent, marker), marker=marker[0][-1])

        if self.inside == "item":
            # Obsidian counts a `-`, `*` or `+` that starts the line as indent. It does so with the `1.` of
            # `1.4.0 / 2026-01-31` too, which keeps that line in the list above it. Not followed here: a changelog
            # would lose its version headings.
            reach = indent + (text[0] in "-*+")
            if indent >= self.width or not marker and (reach >= self.width or reach > 4):
                self.after_blank = is_space
                self.paragraph = []
                return
            if marker and marker[0][-1] == self.marker:
                is_code = False
            elif is_space:
                self.after_blank = True
                self.paragraph = [line]
                self.over = Heading(number, 0, "")
                return
            elif marker or after_blank or fence or atx or rule or comment:
                self.inside = None
            else:
                return               # without a blank line before it, a line goes on with the item at any indent
        elif self.inside == "footnote":
            if indent >= self.width:
                return
            if after_blank:
                self._begin()
        elif self.inside == "quote":
            if text.startswith(">"):
                return
            if is_space:
                self._begin()
        if self.table is not None:
            if "|" in line[1:] and text.startswith("|") == self.table:
                return
            self._begin()
        if self._is_under_a_table_header(line, text):
            self._begin(table=text.startswith("|"))
            return
        if self.paragraph and indent > 3:
            self.paragraph.append(line)
            return
        if is_space and not self.inside:
            self._begin()

        if is_code:
            self._begin()
        elif fence:
            self._begin(re.compile(r"^ {0,3}%s{%d,}[ \t]*$" % (text[0], len(fence["marks"]))))
        elif atx:
            self._begin()
            self.headings.append(Heading(number, len(atx[1]), CLOSING_HASHES.sub("", atx[2] or "").strip()))
        elif rule:
            self._begin()
        elif marker and (marker["number"] in (None, "1")
                         or not self.paragraph and self.inside not in ("quote", "footnote")):
            self._begin(**item)
        elif comment and self.inside != "footnote":
            self._begin(COMMENT_END)
        elif text.startswith(">"):
            self._begin(inside="quote")
        elif math:
            self._begin(re.compile(r"^[^$]*\${%d,} *$" % len(math[1])))
        else:
            html = html_end(text, not self.paragraph and not self.inside)
            if html:
                self._begin(None if html.search(text) else html)
            elif self.inside != "quote" and not self.paragraph and LINK_DEFINITION.match(text):
                self._begin()
            elif not self.inside:
                footnote = not self.paragraph and FOOTNOTE.match(text)
                if footnote:
                    self._begin(inside="footnote", width=4)
                    self.after_blank = not footnote["text"]
                else:
                    self.paragraph.append(line)
            if len(self.paragraph) < 2:
                # `2.` in a quote or a footnote, and `%%` in a footnote, are text unless they have an underline
                self.over = item or (dict(literal=COMMENT_END) if comment else Heading(number, 0, line.strip()))

    def _is_under_a_table_header(self, line, text):
        if len(self.paragraph) != 1 or "|" not in line[1:] or not TABLE_DELIMITER.match(text):
            return False
        header = self.paragraph[0]
        return "|" in header[1:] and header.lstrip(" \t").startswith("|") == text.startswith("|")


def item_width(text, indent, marker):
    start = indent + marker.end()
    after = text[marker.end():]
    if after.startswith("\t"):
        return (start // 4 + 1) * 4
    spaces = len(after) - len(after.lstrip(" "))
    return start + (spaces if spaces < 5 else 1)


def frontmatter_length(lines):
    if lines and lines[0].rstrip("\r") == "---":
        for i, line in enumerate(lines[1:], start=1):
            if re.match(r"---[ \t]*\r?$", line):
                return i + 1
    return 0


def outline(text):
    lines = text.lstrip("\ufeff").split("\n")
    skipped = frontmatter_length(lines)
    reader = _Reader()
    for number, line in enumerate(lines[skipped:], start=skipped + 1):
        reader.read(number, line.rstrip("\r"))
    return reader.headings


def sections(text):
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
    sys.stdout.reconfigure(encoding="utf-8")     # or a heading the locale's encoding lacks would end the output
    sys.exit(main())
