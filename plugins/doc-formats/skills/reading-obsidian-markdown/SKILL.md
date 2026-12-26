---
name: reading-obsidian-markdown
description: Use when about to open a markdown file (manual, spec, README, changelog, notes) to answer a question or to find the section to change, also when the user just says "read X.md", unless the file is already known to be short, and when following a link to a heading or a `^block-id` in one - prints the line range of every section, so only the sections that matter are read
---

# Reading Obsidian Markdown

Read a note by its outline: see the whole shape first, then open only the sections the
task needs.

`<skill-dir>` is the directory that contains this SKILL.md.

## Outline first

```bash
python3 <skill-dir>/md-outline.py NOTE.md
```

It prints every section as `START-END: ## Heading text`:

```
5-34: # Report
9-20: ## Results
13-20: ### Per layer
21-34: ## Method
```

A section runs from its heading to the line before the next heading of the same or a
higher level, so it holds its deeper sections: `## Results` holds `### Per layer`. Its
**own lines** stop earlier, at the line before the next heading in the outline: 9 to 12
for `## Results`.

1. Read what comes before the first heading. When that heading is the title, its range
   holding all the others, read on through its own lines: 1 to 8 above.
2. Pick the smallest sections whose headings bear on the task, and read each one whole:
   from line START, END - START + 1 lines. Read the own lines of every section around it
   too, since what they say holds for it: 9 to 12 for `### Per layer`.
3. When a section uses a term it does not explain, go back to the outline, find
   the section that introduces it, and read that one too.

You are done when every heading in the outline is either read or ruled out by its
title, and the own lines of every section around the ones you read are read too.

No output means the note has no headings. Read it from the top.

## Following a link

| Link | Where it lands |
|---|---|
| `note.md#Per%20layer`, `[[note#Per layer]]` | The first heading `Per layer` in the outline. Decode `%20` to a space |
| `[[note#Results#Per layer]]` | The first `Per layer` after `Results` that is deeper than it |
| `note.md#^3f9a1c`, `[[note#^3f9a1c]]` | The block marked `^3f9a1c`. Search with a literal `^`: `grep -niF '^3f9a1c' NOTE.md`. The hit that ends its line is the mark, the others are links to it |

Then read the section it lands in, with the own lines around it. For a block that is the
last section listed whose range holds its line. When none does, it is before the first
heading: read from line 1 to there.

A block id at the end of a line marks that paragraph or list item. On a line of its
own, it marks the block above it: a table, a code block, a quote or a whole list.

Obsidian ignores case in both headings and block ids, and ignores most punctuation in
headings, so match them the same way.
