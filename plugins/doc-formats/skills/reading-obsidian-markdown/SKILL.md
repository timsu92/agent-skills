---
name: reading-obsidian-markdown
description: Use when reading a long markdown note, or following a link to a heading or a `^block-id` in one - prints the note's outline with line numbers, so only the sections that matter are read
---

# Reading Obsidian Markdown

Read a long note by its outline: see the whole shape first, then open only the
sections the task needs.

`<skill-dir>` is the directory that contains this SKILL.md.

## Outline first

```bash
python3 <skill-dir>/md-outline.py NOTE.md
```

It prints every heading as `LINE: ## Heading text`:

```
1: # Report
9: ## Results
13: ### Per layer
21: ## Method
```

1. Pick the sections whose headings bear on the task.
2. Read each one whole. A section runs from its heading to the line before the
   next heading of the same or a higher level, so `## Results` above is lines 9 to 20.
3. When a section uses a term it does not explain, go back to the outline, find
   the section that introduces it, and read that one too.

You are done when every heading in the outline is either read or ruled out by its
title.

An empty outline means the note has no headings. Read it from the top.

## Following a link

| Link | Where it lands |
|---|---|
| `note.md#Per%20layer`, `[[note#Per layer]]` | The heading `Per layer`. Decode `%20` to a space, then find it in the outline |
| `[[note#Results#Per layer]]` | `Per layer`, a deeper heading somewhere after `Results` |
| `note.md#^3f9a1c`, `[[note#^3f9a1c]]` | The block marked `^3f9a1c`. Search the note for `^3f9a1c` |

A block id at the end of a line marks that paragraph or list item. On a line of its
own, it marks the block above it: a table, a code block, a quote or a whole list.

Obsidian ignores case in both headings and block ids, and ignores most punctuation in
headings, so match them the same way.
