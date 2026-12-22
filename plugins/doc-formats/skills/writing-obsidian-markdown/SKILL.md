---
name: writing-obsidian-markdown
description: Use when creating or editing a markdown file inside an Obsidian vault (any directory that contains a .obsidian/ folder), especially when the edit adds or touches a table, a link, bold text, a math formula, a diagram, a PDF++ highlight citing a source, or YAML frontmatter/properties
---

# Writing Obsidian Markdown

## Overview

Obsidian rewrites any table you edit in its table editor into a canonical form. If
your table is not already in that form, the next human edit reformats it and git
shows a diff with no content change.

**Obsidian pads columns by character count, not display width.** A CJK codepoint
counts as 1, exactly like `a`. So a table aligned to look right in a monospace
terminal is never the form Obsidian writes back.

```
  Obsidian:   | 規則      | ← 規則(2) + 6 spaces = 9 chars, matches | **PDR** |
  Eyeballed:  | 規則       | ← padded to display width 9, which is 11 chars
```

You cannot get this right by looking at the text. Run the script.

## Frontmatter

Every note in this vault that has YAML frontmatter (properties) writes it with no
blank line between the closing `---` and the body's first line — this applies
regardless of whether the note has a table or a link:

```
---
type: note
tags:
  - test
---
# Note Title
```

**A note carrying an `updated:` field expects it to match the day you changed the
content.** It is what a reader uses to judge whether the page has gone stale, so a
stale value is worse than no field at all. Bump it in the same edit that changes
the body — the field is invisible while you work in the body, and going back for
it later never happens.

**Bump it only when what the page says has changed.** The test: would someone who
read the old version need to read this page again? A mechanical edit leaves the
date alone, because bumping it tells readers to re-read a page that says nothing
new: replacing a line number with a symbol name, adding a link or block id,
reformatting a table, fixing a typo, adding a `sources` entry, changing `type` or
`tags`.

## The recipe

In a long note, print the outline first and read only the sections you need. It
gives the line number, level and exact text of every heading:

```bash
python3 <skill-dir>/md-outline.py FILE
```

1. Edit the file with your normal tools (Read/Edit/Write) — do not route edits
   through the Obsidian CLI, which has no replace command and bypasses file tracking.
2. Run the formatter on **only the files you touched** (`<skill-dir>` is the
   directory that contains this SKILL.md):
   ```bash
   python3 <skill-dir>/fmt-tables.py FILE...
   ```
   Add `--check` to report without writing (exit 1 if anything would change).
3. Commit.

Formatting files you did not otherwise edit turns one review into a
several-hundred-file whitespace commit. Let untouched tables converge as they are
edited.

## Canonical form

Verified against Obsidian's own output. One space inside each pipe, then:

| Rule | Value |
| --- | --- |
| Column width | longest cell in the column, by `len()` |
| CJK / full-width | 1 character |
| Minimum width | 3 |
| Escaped `\|` | 2 characters |
| Separator dashes | fill the column width; `:` markers count toward it |
| `:---` | explicit left marker is preserved, not normalized away |
| Alignment | `:-:` / `--:` pad header and body cells, not just the render |
| Centering remainder | goes to the right (`str.center` puts it left — do not use it) |

Emoji and other astral-plane characters are unverified; check the result if a table
contains them.

## Tables that silently break

**Every `|` inside a cell is written `\|`**: in inline code and links alike. An
unescaped one ends the cell, so the rest of the cell lands in the next column or
disappears (`rd = rs1 | rs2` renders as `rd = rs1`). A math formula is the
exception, see [Math](#Math).

**A table inside a blockquote or callout does not render.** Obsidian has no
consistent support for it
(<https://forum.obsidian.md/t/table-in-blockquotes/2010/2>). Put the table outside
the quote and keep the quote's heading as a plain paragraph.

## Bold next to CJK punctuation

A closing `**` that follows punctuation only closes when whitespace or more
punctuation comes right after it (CommonMark's flanking rule). Full-width
punctuation counts, so `**結果。**接著` does not close there: the `**` pairs with
the next `**` in the paragraph and everything in between turns bold. An opening
`**` followed by punctuation (`是**「X」**`) fails the same way. Keep the
punctuation outside the bold:

```
**存取模式**：每次讀取…     ← closes; the ** follows a letter
**存取模式：**每次讀取…     ← does not close; 每次讀取… turns bold
```

## Math

Obsidian renders math with MathJax: `$...$` inline, `$$...$$` as a block (it also
works inside a list item or a callout). Write math in MathJax's syntax. Do not put
it in inline code, because the reader then sees raw source instead of a formula.

**Math is a mathematical object or expression**: a formula, a variable, a
subscript or superscript, a Greek letter, a set, an inequality. **Inline code stays
for the program side**: a command, a file name, an identifier, a register name, and
an expression that describes what a program does (`rd = rs1 | rs2`). The test is
whether the sentence is about mathematics or about something in a program.

**A `$$` block goes on lines of its own**, not in the middle of a sentence:

```
The loss is

$$
L = \frac{1}{n} \sum_{i=1}^{n} (y_i - \hat{y}_i)^2
$$

where $n$ is the number of samples.
```

**A `$` that is not math is written `\$`**: `costs \$5`. A lone `$5` is safe, but
once the same paragraph holds a formula, the dollar sign pairs with the formula's
`$` and swallows everything between them. A `$` inside inline code (`` `$HOME` ``)
needs no escape.

**In a table cell, a bar inside a formula is not `\|`.** An unescaped `|` ends the
cell, and `\|` keeps the cell but means a double bar (‖) in math. Use the command
for the bar you mean: `\vert` or `\lvert x \rvert` for a single bar or an absolute
value, `\mid` for "divides" and "such that":

```
| $\lvert x \rvert$ | $P(A \vert B)$ | $a \mid b$ |
```

## Diagrams

Both text-based ways of drawing fail silently in Obsidian:

- **Mermaid** overlaps labels and loses nesting, with no error.
- **ASCII art with CJK labels** misaligns. A CJK character's width differs
  between the editor font and the monospace grid it was drawn on, so lines stop
  meeting their boxes and the reader cannot trace what connects to what.

When the vault has the drawio-editor plugin (`.obsidian/plugins/drawio-editor/`),
draw a `.drawio` file instead and verify it with the `doc-formats:checking-drawio-diagrams`
skill. Embed it as a wikilink, `![[path/to/figure.drawio]]`, even in a vault set to
markdown links: like a PDF fragment, only the plugin resolves it. Without the
plugin, ask the human what to use.

What becomes a `.drawio` figure:

- box-and-arrow diagrams: datapaths, pipelines, flows, architectures, state
  machines, trees whose nodes are connected
- bit-field and instruction formats
- timing grids: cycle-by-cycle tables, staggered pipeline stages, stalls and flushes
- tables drawn with box characters, memory maps, stack frames, section stacks,
  address-field breakdowns
- charts, plots, matrix grids, UI mockups

What stays text: directory trees, command output and logs, code, hex dumps, plain
formulas and step-by-step calculations, step lists.

When replacing an existing ASCII figure, keep every label, node, arrow and
grouping it had. Where the original is plainly wrong, draw what it meant and tell
the human what differs.

## Links

Which link syntax a vault uses is a setting, not a preference. Read
`.obsidian/app.json` in the vault root and follow `useMarkdownLinks`: `true` means
`[text](note.md#heading)`, `false` means `[[note#heading]]`.

A vault may also carry a written convention that overrides the setting — a repo
that renders the same files on GitHub often mandates markdown links regardless of
`useMarkdownLinks`, because GitHub does not resolve `[[wikilinks]]`. Look for a
README or contributing note in the vault root before assuming the setting wins.

**An anchor to a heading is the heading's own text, percent-encoded.** Obsidian
resolves `#...` against the literal heading, so the GitHub slug that lowercases
and hyphenates it silently resolves to nothing:

```
[版本邊界](#Match%20可以比對什麼)     ← the heading is `### Match 可以比對什麼`
[版本邊界](#match-可以比對什麼)       ← GitHub's slug; dead in Obsidian
```

Copy the heading verbatim (case, spaces, punctuation) from the output of
`md-outline.py` (see [The recipe](#The%20recipe)) and encode only the spaces.
Obsidian is lenient about case and about the punctuation it blanks (`#hello world`
finds `## Hello World`, `#Q%20What` finds `## Q: What?`), but copy the text exactly
anyway, so the link reads as what it points at.

**When the link points at one specific sentence or list item, link to the block,
not its heading.** A heading anchor drops the reader at the top of a section and
leaves them to find which of its items you meant; a block reference lands on the
item itself. Link to a heading only when you mean the whole section.

Mark the target by appending a space and `^id` to the end of its line, then link
`[text](#^id)` within the note or `[text](note.md#^id)` across notes:

```
還沒查證的是[兩個 shared meter 能不能串起來](#^d45382)。
...
- **兩個 shared meter 能不能這樣串。** 文件只說… ^d45382
```

A block that is more than a paragraph or one list item (a code block, a table, a
quote, a callout, a whole list) cannot take the id at the end of its own line.
Put `^id` on a line by itself right after the block, with a blank line before
and after it. It marks the block above it, so a page cannot open with one:

````
```bash
make test
```

^3f9a1c
````

Nothing may follow the id on its line, not even a space, or it is plain text. A
block keeps only the last id written for it, so a second `^id` on the same block
(at the end of one of its lines and again on a line after it) silently kills the
first and every link to it. A list item is a block of its own, apart from the
list it is in.

The id only has to be unique within its note, since a cross-note link carries
the file name, and Obsidian ignores case when it matches one, so `^Ab` and `^ab`
are the same id. Generate it in Obsidian's own shape (six lowercase hex-ish
characters) and redraw until it is unused in the target note:

```bash
f=TARGET.md; while id=$(head -c3 /dev/urandom | od -An -tx1 | tr -d ' \n'); grep -q "\^$id\b" "$f"; do :; done; echo "$id"
```

GitHub does not understand block ids: it shows the trailing `^id` as literal
text and a `#^id` link opens the top of the page. A heading anchor written as
the heading's own text does not jump on GitHub either, so this costs only the
visible `^id`, not a working link.

**A link inside a table cell escapes its `|`.** Both syntaxes use `|` as their
display-text separator, and a table uses `|` as its column separator, so an
unescaped link spills the rest of its text into the next column:

```
| [[note#heading\|display]] |     ← survives
| [[note#heading|display]]  |     ← "display]]" lands in the next column
```

**Links to source PDFs are the exception, and stay wikilinks even in a vault set
to markdown links.** They are read only inside Obsidian — no other renderer
resolves a `#page=&rect=` fragment — so the markdown form buys nothing and costs
percent-encoding on every space in the filename and every comma in the rect.
Write them by hand; if the editor inserts the markdown form, convert it back.

## PDF++ highlights

A citation that points at the exact passage in a source PDF is a link with a
rect:

```
[[FILE.pdf#page=76&rect=152,506,473,530|the note's own wording]]
```

The display text is the note's own explanation or sentence. The rect marks the
passage that justifies writing it, so the two need not share any words.

Prefix with `!` to embed the crop as an image instead of linking to it.

**Never derive the rect by eye, from a drawing bbox, or from a rendered
screenshot.** PDF coordinates put the origin at the bottom-left and PyMuPDF puts
it at the top-left, so a y value that looks right is upside down. Run the script:

```bash
python3 <skill-dir>/pdf-rect.py FILE.pdf "ANCHOR" [--lines N] [--col X0:X1]
```

`ANCHOR` is a distinctive substring of the **first** line you want highlighted;
`--lines N` extends the rect down to cover a quote that wraps.

The script needs PyMuPDF. When this Python cannot import `pymupdf` (not
installed, or an old PyMuPDF that only has the `fitz` name), the script reruns
itself with `uv run --no-project --with 'pymupdf>=1.24.3'` on the same Python, so PyMuPDF
lands in uv's cache rather than in the repo. It stops with exit code 3 only
when `uv` is not on PATH or cannot fetch PyMuPDF (offline, say); then ask the
user how to get PyMuPDF, as its message says.

**The script prints `captured:`. Read it back before pasting the rect** — that
line is what the rect actually encloses, and it is the only check that the
highlight lands on the passage you meant.

Two traps the script exists to handle:

- **Multi-column tables.** PyMuPDF folds a narrow neighbouring cell into the same
  line object, so the rect swallows the column beside your quote. Narrow it with
  `--col X0:X1` (points), then confirm via `captured:`.
- **A phrase that repeats on the page.** Unioning `search_for` hits — the obvious
  hand-rolled approach — spans every row containing the phrase, silently
  producing a rect covering half the page. The script selects consecutive text
  lines instead, which is why `--lines` exists rather than a second anchor.

**Verify every highlight yourself; do not hand the ranges to the human.** A
highlight is right when `captured:` contains the whole quote. A few words of the
neighbouring line at either edge are fine, since a rect covers whole lines. When
`captured:` misses part of the quote, or pulls in a different passage, adjust
`--lines` or `--col` and run it again. Mention a highlight to the human only when
you cannot get it right: figures, equations, or text that spans columns, where
`captured:` cannot show what the rect really covers.

## Common mistakes

- Aligning by what looks right in the terminal — this is the failure the skill exists for.
- Running the formatter across the whole vault to "clean things up".
- Eyeballing a PDF rect, or trusting one without reading `captured:` back.
- Changing what a note says and leaving its `updated:` field on the old date, or
  bumping it for a purely mechanical edit.
- Writing a heading anchor as a GitHub slug (`#match-可以比對什麼`) instead of the
  heading's own text.
- Linking to a section's heading when you mean one item in it, or reusing a
  block id that already exists in the target note.
- Treating existing tables as the reference. A vault mixes Obsidian's output with
  hand-written tables; only Obsidian's output is authoritative.
- Inserting a blank line between the frontmatter's closing `---` and the body's
  first line — a markdown-in-general habit, not this vault's convention.
- Ending bold with full-width punctuation (`**結果。**接著`), which turns the
  following text bold.
- Leaving a bare `|` in a table cell, or putting a table inside a quote or callout.
- Drawing with mermaid or CJK-labelled ASCII art when the vault has drawio.
- Writing a formula in inline code instead of `$...$`.
- Turning a program's expression (`rd = rs1 | rs2`) into math.
- In a table cell, writing a formula's bar as `\|` (a double bar) or bare `|`
  (breaks the cell) instead of `\vert`, `\lvert x \rvert` or `\mid`.
- Leaving a dollar amount as a bare `$` in a paragraph that also holds a formula.
