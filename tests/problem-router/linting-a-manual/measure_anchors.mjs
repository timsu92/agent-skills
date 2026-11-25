// Re-measure which headings and block ids a link can point at in a real Obsidian,
// and write the result as obsidian_anchors.json, which test_check_links.py reads.
//
//   node measure_anchors.mjs <scratch dir> [out.json]
//
// Needs Obsidian, xvfb-run and node >= 22, see obsidian_harness.mjs for how Obsidian is
// started (in a profile of its own, so the one you normally use is not touched).
//
// Every case is a page and the anchors to try on it. An anchor is live when
// workspace.openLinkText('<page>#<anchor>') moves the editor cursor to a line of the
// page, and dead when the cursor stays where it was. The cursor starts once on the first
// line and once on the last, and the link counts as live only when both runs end on the
// same line, so a target on the first or the last line is not mistaken for a link that
// did nothing. A '^id' anchor also counts as live when the id is in metadataCache blocks.
//
// The cases measured earlier (issues 56 to 63) are read back from obsidian_anchors.json and
// measured again, so a change in Obsidian shows up as a warning here and as red tests
// there. Cases of this script are added after them, see HTML_CASES.
import fs from 'node:fs';
import path from 'node:path';
import { openObsidian } from './obsidian_harness.mjs';

const work = path.resolve(process.argv[2] ?? '');
if (!process.argv[2]) { console.error('usage: node measure_anchors.mjs <scratch dir> [out.json]'); process.exit(2); }
const stored = new URL('./obsidian_anchors.json', import.meta.url).pathname;
const outFile = path.resolve(process.argv[3] ?? stored);
const PORT = 9362;

const T = '# T\n\n';

// HTML blocks, one per start condition of CommonMark. [start line, end line]. The end line
// of types 6 and 7 means nothing to the block (a blank line ends them), it is just text there.
const HTML_BLOCKS = {
  'pre': ['<pre>', '</pre>'],
  'script': ['<script>', '</script>'],
  'comment': ['<!--', '-->'],
  'php': ['<?php', '?>'],
  'declaration': ['<!FOO', 'x>'],
  'cdata': ['<![CDATA[', ']]>'],
  'div': ['<div>', '</div>'],
  'custom-tag': ['<custom-tag>', '</custom-tag>'],
};

// The pages for issue 67: what an HTML block does to the headings and block ids written in it
// and after it. Obsidian is the oracle, a page here carries no expectation of its own.
const HTML_CASES = { 'html-none': { content: `${T}# Head\n\npara ^x\n\n# After\n\npara after ^y\n`, anchors: ['Head', '^x', 'After', '^y'] } };
for (const [kind, [start, end]] of Object.entries(HTML_BLOCKS)) {
  HTML_CASES[`html-${kind}-blank-lines`] = {
    content: `${T}${start}\n\n# Head\n\npara ^x\n${end}\n\n# After\n\npara after ^y\n`,
    anchors: ['Head', '^x', 'After', '^y'],
  };
  HTML_CASES[`html-${kind}-no-blank-lines`] = {
    content: `${T}${start}\n# Head\npara ^x\n${end}\n\n# After\n\npara after ^y\n`,
    anchors: ['Head', '^x', 'After', '^y'],
  };
}
Object.assign(HTML_CASES, {
  'html-pre-standalone-block-id': { content: `${T}<pre>\n\ntext\n\n^id\n</pre>\n\n# After\n\npara after ^y\n`, anchors: ['^id', 'After', '^y'] },
  'html-div-then-dashes': { content: `${T}<div>\n---\n`, anchors: ['div'] },
  'html-pre-setext-dashes': { content: `${T}<pre>\nHead\n---\n</pre>\n`, anchors: ['Head'] },
  'html-pre-setext-equals': { content: `${T}<pre>\nHead\n===\n</pre>\n`, anchors: ['Head'] },
  'html-div-interrupts-paragraph': { content: `${T}para\n<div>\n# Head\npara ^x\n</div>\n\n# After\n\npara after ^y\n`, anchors: ['Head', '^x', 'After', '^y'] },
  'html-custom-tag-in-paragraph': { content: `${T}para\n<custom-tag>\n# Head\npara ^x\n</custom-tag>\n\n# After\n\npara after ^y\n`, anchors: ['Head', '^x', 'After', '^y'] },
  'html-pre-in-quote': { content: `${T}> <pre>\n>\n> # Head\n>\n> para ^x\n> </pre>\n\n# After\n\npara after ^y\n`, anchors: ['Head', '^x', 'After', '^y'] },
  'html-div-in-quote-blank-line': { content: `${T}> <div>\n>\n> # Head\n>\n> para ^x\n\n# After\n\npara after ^y\n`, anchors: ['Head', '^x', 'After', '^y'] },
  'html-div-in-quote-no-blank-line': { content: `${T}> <div>\n> # Head\n> para ^x\n\n# After\n\npara after ^y\n`, anchors: ['Head', '^x', 'After', '^y'] },
  'html-pre-in-bullet-item': { content: `${T}- <pre>\n\n  # Head\n\n  para ^x\n  </pre>\n\n# After\n\npara after ^y\n`, anchors: ['Head', '^x', 'After', '^y'] },
  'html-div-in-bullet-item': { content: `${T}- <div>\n  # Head\n  para ^x\n\n# After\n\npara after ^y\n`, anchors: ['Head', '^x', 'After', '^y'] },
  'html-div-ended-by-next-item': { content: `${T}- <div>\n- # Head\n\n# After\n\npara after ^y\n`, anchors: ['Head', 'After', '^y'] },
  // what is left of the block structure: which block a standalone `^id` marks, the setext underline, an id that ends an HTML line
  'html-pre-then-standalone-block-id': { content: `${T}<pre>\ntext\n</pre>\n\n^id\n`, anchors: ['^id'] },
  'html-div-then-standalone-block-id': { content: `${T}<div>\ntext\n\n^id\n`, anchors: ['^id'] },
  'html-pre-then-dashes': { content: `${T}<pre>\n---\n</pre>\n`, anchors: ['pre'] },
  'html-div-trailing-block-id': { content: `${T}<div>text ^x\n\n# After\n`, anchors: ['^x', 'After'] },
  'html-comment-one-line-trailing-block-id': { content: `${T}<!-- c --> ^x\n\n# After\n`, anchors: ['^x', 'After'] },
  // not about HTML: an id that ends a line of a paragraph with more lines after it
  'block-id-before-the-last-line-of-a-paragraph': { content: `${T}para ^x\nmore\n`, anchors: ['^x'] },
  'block-id-on-the-last-line-of-a-paragraph': { content: `${T}para\nmore ^x\n`, anchors: ['^x'] },
});

const HOW = "Each case is a page a.md. 'live' links reach their target in a real Obsidian, 'dead' ones do not. Measured by opening each link with workspace.openLinkText in an isolated Obsidian profile and reading the editor cursor (a link that resolves moves it to the target, one that does not leaves it where it was), and by reading metadataCache blocks and headings. A '^id' link also counts as live when the id is in metadataCache blocks. Re-measure with measure_anchors.mjs, which sits next to this file. See issues 56 to 63 and 67 on timsu92/agent-skills.";

// the cases measured before this script existed: same pages, same anchors, measured again
const earlier = JSON.parse(fs.readFileSync(stored, 'utf8')).cases;
const PAGES = new Map();
for (const c of earlier) PAGES.set(c.name, { content: c.content, anchors: [...c.live, ...c.dead] });
for (const [name, c] of Object.entries(HTML_CASES)) PAGES.set(name, c);

const files = Object.fromEntries([...PAGES].map(([n, c]) => [n + '.md', c.content]));
const obsidian = await openObsidian({ work, port: PORT, files });

// runs inside Obsidian: measures one page
const measureOne = (name, anchors) => `(async (name, anchors) => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const file = app.vault.getAbstractFileByPath(name + '.md');
  for (let i = 0; i < 50 && !app.metadataCache.getFileCache(file); i++) await sleep(200);
  const cache = app.metadataCache.getFileCache(file);
  const blocks = Object.keys(cache.blocks || {});
  const result = { blocks, headings: (cache.headings || []).map(h => h.heading), jumps: {} };
  for (const anchor of anchors) {
    const ends = [];
    for (const from of ['first', 'last']) {
      const leaf = app.workspace.getLeaf(false);
      await leaf.openFile(file);
      const editor = leaf.view.editor;
      const last = editor.lastLine();
      if (last < 1) throw new Error(name + ' has one line, the cursor cannot tell a jump from staying');
      editor.setCursor({ line: from === 'first' ? 0 : last, ch: 0 });
      await app.workspace.openLinkText(name + '#' + anchor, '', false);
      await sleep(200);
      const now = app.workspace.activeEditor && app.workspace.activeEditor.editor;
      ends.push(now ? now.getCursor().line : null);
    }
    result.jumps[anchor] = ends;
  }
  return result;
})(${JSON.stringify(name)}, ${JSON.stringify(anchors)})`;

try {
  const version = (await obsidian.evalJs('(navigator.userAgent.match(/obsidian\\/([\\d.]+)/i) || [])[1]')).result?.result?.value;
  const cases = [];
  for (const [name, { content, anchors }] of PAGES) {
    const reply = await obsidian.evalJs(measureOne(name, anchors));
    const m = reply.result?.result?.value;
    if (!m) throw new Error(`measure failed on ${name}: ${JSON.stringify(reply).slice(0, 600)}`);
    const live = [], dead = [];
    for (const anchor of anchors) {
      const [a, b] = m.jumps[anchor];
      const jumped = a !== null && a === b;
      const inBlocks = anchor.startsWith('^') && m.blocks.includes(anchor.slice(1).toLowerCase());
      (jumped || inBlocks ? live : dead).push(anchor);
      if (jumped !== inBlocks && anchor.startsWith('^')) console.warn(`  note: ${name} ${anchor} jumped=${jumped} inBlocks=${inBlocks} ends=${a},${b}`);
    }
    cases.push({ name, content, live, dead });
    process.stdout.write('.');
  }
  process.stdout.write('\n');

  // what changed against the cases measured before
  for (const c of earlier) {
    const now = cases.find(x => x.name === c.name);
    if (JSON.stringify([c.live, c.dead]) !== JSON.stringify([now.live, now.dead]) && !(c.name in HTML_CASES)) {
      console.warn(`changed: ${c.name}\n   before live=${JSON.stringify(c.live)} dead=${JSON.stringify(c.dead)}\n   now    live=${JSON.stringify(now.live)} dead=${JSON.stringify(now.dead)}`);
    }
  }
  fs.writeFileSync(outFile, JSON.stringify({ obsidian: version, how: HOW, cases }, null, 1) + '\n');
  console.log(`wrote ${cases.length} cases (Obsidian ${version}) to ${outFile}`);
} finally {
  obsidian.close();
}
