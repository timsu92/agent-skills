// Re-measure which links a real Obsidian recognises around inline-code backticks,
// and write the result as obsidian_inline_code.json, which test_check_links.py reads.
//
//   node measure_inline_code.mjs <scratch dir> [out.json]
//
// Needs Obsidian, xvfb-run and node >= 22 (global WebSocket and fetch). The scratch
// dir is wiped first. Obsidian runs under Xvfb in a profile of its own (a fresh
// --user-data-dir with a throwaway vault), so the Obsidian you normally use is not
// touched. Set OBSIDIAN_BIN when it is not /snap/bin/obsidian.
//
// Every page holds the same two links, `[m](x1.md)` and `[[w1]]`, so a case reads
// as "is the link still a link when the backticks are arranged like this". A link
// counts as live when metadataCache.links has it and the reading-mode DOM has an
// anchor for it, and clicking that anchor opens the page it points at. The script
// stops when the three disagree.
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';

const work = path.resolve(process.argv[2] ?? '');
if (!process.argv[2]) { console.error('usage: node measure_inline_code.mjs <scratch dir> [out.json]'); process.exit(2); }
const outFile = path.resolve(process.argv[3] ?? new URL('./obsidian_inline_code.json', import.meta.url).pathname);
const BIN = process.env.OBSIDIAN_BIN ?? '/snap/bin/obsidian';
const PORT = 9361;

const MD = '[m](x1.md)';
const WIKI = '[[w1]]';
const L = `${MD} ${WIKI}`;
const B = '`';

const CASES = {
  // no backtick at all, the control
  'plain': `para\n\n${L}\n`,
  // a backtick with no partner in its paragraph is plain text
  'stray-blank-stray': `a stray ${B} backtick\n\n${L}\n\nanother ${B} stray\n`,
  'stray-then-link': `a stray ${B}\n\n${L}\n`,
  'stray-double-then-link': `${B}${B}a stray\n\n${L}\n`,
  'stray-then-pair-later': `a ${B}stray\n\n${B}code${B} ${L}\n`,
  'three-singles-link-last': `a ${B} b ${B} c ${B} ${L}\n`,
  // a pair is code, and the paragraph is the limit of a pair
  'pair-same-line': `${B}${L}${B}\n`,
  'pair-across-newline': `${B}a\n${L}\nb${B}\n`,
  'pair-across-blank': `${B}a\n\n${L}\n\nb${B}\n`,
  'link-between-two-pairs': `a ${B}x${B} ${L} ${B}y${B}\n`,
  'four-singles-link-in-second-pair': `a ${B} b ${B} c ${B} ${L} ${B} d\n`,
  'two-paragraphs-stray-each': `p ${B}one\n\n${L}\n\nq ${B}two\n\nlast\n`,
  // other blocks end a paragraph too
  'heading-stray': `# h ${B}stray\n${L}\nnext ${B} x\n`,
  'heading-then-paragraph-closer': `# h ${B}a\nb${B} ${L}\n`,
  'paragraph-then-heading': `a ${B}x\n# h\n${L} b ${B} y\n`,
  'list-items': `- a ${B}stray\n- ${L}\n- b ${B} y\n`,
  'ordered-list-items': `1. a ${B}stray\n2. ${L}\n3. b ${B} y\n`,
  'paragraph-then-list': `a ${B}x\n- ${L}\n- b ${B} y\n`,
  'list-item-continuation-pair': `- a ${B}x\n  ${L}\n  b${B} y\n`,
  'list-item-continuation-after-blank': `- a ${B}x\n\n  ${L}\n\n  b${B} y\n`,
  'quote-empty-marker-line': `> a ${B}x\n>\n> ${L} b${B} y\n`,
  'quote-empty-marker-line-with-space': `> a ${B}x\n> \n> ${L} b${B} y\n`,
  'quote-empty-marker-line-two-strays': `> stray ${B}\n>\n> ${L}\n>\n> another ${B}\n`,
  'quote-thematic-break': `> a ${B}x\n> ***\n> ${L} b${B} y\n`,
  'thematic-break-stars': `a ${B}x\n***\n${L} b${B} y\n`,
  'thematic-break-underscores': `a ${B}x\n___\n${L} b${B} y\n`,
  'thematic-break-spaced-dashes': `a ${B}x\n- - -\n${L} b${B} y\n`,
  'thematic-break-spaced-stars': `a ${B}x\n* * *\n${L} b${B} y\n`,
  'setext-underline-dashes': `a ${B}x\n---\n${L} b${B} y\n`,
  'list-item-thematic-break-stars': `- a ${B}x\n  ***\n  ${L} b${B} y\n`,
  'list-item-thematic-break-underscores': `- a ${B}x\n  ___\n  ${L} b${B} y\n`,
  'ordered-list-item-thematic-break': `1. a ${B}x\n   ***\n   ${L} b${B} y\n`,
  'list-then-thematic-break-unindented': `- a ${B}x\n***\n${L} b${B} y\n`,
  // an HTML block: Markdown is not read inside it
  'html-block-link-inside': `<div>\n${L}\n</div>\n`,
  'html-div-interrupts-paragraph': `a ${B}x\n<div>\n${L} b${B} y\n`,
  'html-div-interrupts-paragraph-plain': `para\n<div>\n${L}\n`,
  'html-div-link-after-blank': `<div>\nfoo\n</div>\n\n${L}\n`,
  'html-div-link-after-closing-tag-line': `<div>\nx\n</div>\n${L}\n`,
  'html-pre-block-ends-at-closing-tag': `<pre>\n${MD}\n</pre>\n${WIKI}\n`,
  'html-pre-block-with-blank-inside': `<pre>\nx\n\n${MD}\n</pre>\n${WIKI}\n`,
  'html-comment-multiline': `<!--\n${MD}\n-->\n${WIKI}\n`,
  'html-comment-line-then-link': `a ${B}x\n<!-- c -->\n${L} b${B} y\n`,
  'html-comment-line-with-text-after': `<!-- c --> ${L}\n`,
  'html-unknown-tag-line-starts-block': `<custom-tag>\n${L}\n`,
  'html-unknown-tag-line-cannot-interrupt-paragraph': `para\n<custom-tag>\n${L}\n`,
  'html-inline-tag-in-paragraph': `a <b>x</b> ${L}\n`,
  'html-div-in-quote': `> <div>\n> ${L}\n`,
  'html-div-in-list-item': `- <div>\n  ${L}\n`,
  'html-indented-four-is-code-not-html': `    <div>\n\n${L}\n`,
  // an HTML block and the container (quote or list item) it is in
  'html-lone-tag-after-quote-paragraph': `> text\n> <span>\n> ${L}\n`,
  'html-lone-tag-after-list-paragraph': `- text\n  <span>\n  ${L}\n`,
  'html-lone-tag-after-paragraph-then-quote': `para\n> <span>\n> ${L}\n`,
  'html-lone-tag-after-paragraph-then-list-item': `para\n- <span>\n  ${L}\n`,
  'html-lone-tag-in-quote-first-line': `> <span>\n> ${L}\n`,
  'html-div-in-list-ended-by-next-item': `- <div>\n- ${L}\n`,
  'html-div-in-nested-item-ended-by-outer-item': `- a\n  - <div>\n- ${L}\n`,
  'html-div-in-list-continued-by-nested-item': `- <div>\n  - ${L}\n`,
  'html-div-in-quote-ended-by-unquoted-line': `> <div>\n${L}\n`,
  'html-div-in-quote-ended-by-marker-only-line': `> <div>\n>\n> ${L}\n`,
  'html-div-in-list-then-unindented-text': `- <div>\ntext\n${L}\n`,
  'html-list-continuation-indented-six-after-paragraph': `- item\n      <div>\n      ${L}\n`,
  'html-list-continuation-indented-six-after-blank': `- a\n\n      <div>\n\n  ${L}\n`,
  'html-list-continuation-indented-two': `- a\n\n  <div>\n  ${L}\n`,
  'html-declaration-uppercase': `<!FOO> ${L}\n`,
  'html-declaration-lowercase': `<!foo> ${L}\n`,
  'list-item-lazy-continuation': `- a ${B}x\n${L} b${B} y\n`,
  'ordered-list-item-lazy-continuation': `1. a ${B}x\n${L} b${B} y\n`,
  'quote-pair': `> a ${B}x\n> ${L}\n> b${B} y\n`,
  'quote-lazy-continuation-pair': `> a ${B}x\n${L} b${B} y\n`,
  'quote-then-paragraph': `> a ${B}x\n\n${L} b${B} y\n`,
  'table-cells': `| a | ${B}stray |\n| --- | --- |\n| ${L} | b ${B} |\n`,
  'table-no-outer-pipes': `a | ${B}b\n--- | ---\n${L} | c ${B} d\n`,
  'table-escaped-pipe-in-pair': `| a | b |\n| --- | --- |\n| ${B}x\\|y ${L}${B} | z |\n`,
  'table-bare-pipe-in-pair': `| a | b |\n| --- | --- |\n| ${B}x|y ${L}${B} | z |\n`,
  'fence-between-strays': `a ${B}stray\n${B}${B}${B}\ncode\n${B}${B}${B}\n${L} b ${B} y\n`,
  // a backslash escapes a backtick outside code, and means nothing inside it
  'escaped-backticks': `a \\${B}b\n\n${L}\n\nc \\${B}d\n`,
  'backslash-inside-span': `${B}a\\${B}${L}\n`,
  // runs of different lengths
  'double-contains-single': `${B}${B}a ${B} ${L}${B}${B} b\n`,
  'single-pair-inside-double-run': `${B}a${B}${B}${L}${B}${B}b${B}\n`,
  'double-run-pair': `${B}${B} a ${B} b ${B}${B} ${L}\n`,
  'double-opener-single-closer': `${B}${B}${L}${B}\n`,
  'single-opener-double-closer': `${B}${L}${B}${B}\n`,
  'single-opener-double-pair': `${B} a ${B}${B} ${L} ${B}${B}\n`,
  'double-then-single-pair-glued': `${B}${B}a${B}${L}${B}b\n`,
  'double-then-single-pair-spaced': `${B}${B}a ${B}${L}${B} b\n`,
  'double-then-pair-in-next-paragraph': `${B}${B}a\n\n${B}${L}${B}\n`,
  'double-closer-in-next-paragraph': `${B}${B}a ${L} ${B}\n\nb ${B}${B} c\n`,
  'double-opener-triple-closer': `${B}${B}a ${L} ${B}${B}${B}b\n`,
  // not at the start of the line, where three backticks would open a fence instead
  'triple-then-single-pair': `x ${B}${B}${B}a ${B}${L}${B} b\n`,
  'triple-double-single': `x ${B}${B}${B}a ${B}${B} ${L} ${B} x\n`,
  'triple-single-double': `x ${B}${B}${B}a ${B} ${L} ${B}${B} x\n`,
  'double-triple-single': `${B}${B}a ${B}${B}${B} ${L} ${B} x\n`,
  // fences: a backtick fence whose info string has a backtick is not a fence (issue 64)
  'fence-line-with-backtick-in-info-string': `${B}${B}${B}a ${B}${L}${B} b\n`,
  'fence-four-with-backtick-in-info-string': `${B}${B}${B}${B}a ${B}${L}${B} b\n`,
  'fence-indented-with-backtick-in-info-string': `  ${B}${B}${B}a ${B}${L}${B} b\n`,
  'fence-tilde-with-backtick-in-info-string': `~~~a ${B}${L}${B} b\n`,
  'fence-backtick-info-string-without-backtick': `${B}${B}${B}js\n${L}\n`,
  // how a fence ends: the closing line has no info string and is at least as long as the opening one
  'fence-closer-with-text': `${B}${B}${B}\ncode\n${B}${B}${B} x\n${L}\n`,
  'fence-closer-with-backtick': `${B}${B}${B}\ncode\n${B}${B}${B} ${B}\n${L}\n`,
  'fence-closer-shorter-than-opener': `${B}${B}${B}${B}\ncode\n${B}${B}${B}\n${L}\n`,
  'fence-closer-longer-than-opener': `${B}${B}${B}\ncode\n${B}${B}${B}${B}\n${L}\n`,
  'fence-tilde-closer-with-text': `~~~\ncode\n~~~ x\n${L}\n`,
  'fence-tilde-closer-shorter-than-opener': `~~~~\ncode\n~~~\n${L}\n`,
  'fence-closer-trailing-spaces': `${B}${B}${B}\ncode\n${B}${B}${B}  \n${L}\n`,
  // where a fence may start: up to three spaces of indent, and inside a quote or a list item
  'fence-indented-three': `   ${B}${B}${B}\n${L}\n`,
  'fence-in-quote-then-paragraph': `> ${B}${B}${B}\n> code\n\n${L}\n`,
  'fence-in-bullet-item-then-paragraph': `- ${B}${B}${B}\n  code\n\n${L}\n`,
};

// Pages where check-links.py does not read links the way Obsidian does, and is not meant to yet.
// They are measured like the others, but kept apart: the tests check that the script still differs,
// so that closing a gap shows up as a red test and the case moves to CASES.
// All of these come from fence_lines() not knowing about containers: it takes any indent as a fence,
// and does not see a fence inside a quote or a list item. Tightening the indent alone would stop
// a fence indented under a list item from being one, so it needs the container to be known (issue 64).
const WHY_CONTAINERS = 'fence_lines() reads a fence by its own line only, so it does not know the container it is in.';
const GAPS = {
  'fence-indented-four': {
    content: `    ${B}${B}${B}\n${L}\n`,
    why: `Four spaces of indent is not a fence in Obsidian (an indented code block), the script opens one. ${WHY_CONTAINERS}`,
  },
  'fence-indented-tab': {
    content: `\t${B}${B}${B}\n${L}\n`,
    why: `A tab of indent is not a fence in Obsidian, the script opens one. ${WHY_CONTAINERS}`,
  },
  'fence-closer-indented-four': {
    content: `${B}${B}${B}\ncode\n    ${B}${B}${B}\n${L}\n`,
    why: `A closing fence indented four spaces does not close it in Obsidian, the script closes it. ${WHY_CONTAINERS}`,
  },
  'fence-in-quote': {
    content: `> ${B}${B}${B}\n> ${L}\n`,
    why: `A fence inside a quote is a fence in Obsidian, the script does not see it. ${WHY_CONTAINERS}`,
  },
  'fence-in-bullet-item': {
    content: `- ${B}${B}${B}\n  ${L}\n`,
    why: `A fence inside a bullet item is a fence in Obsidian, the script does not see it. ${WHY_CONTAINERS}`,
  },
  'fence-in-ordered-item': {
    content: `1. ${B}${B}${B}\n   ${L}\n`,
    why: `A fence inside an ordered item is a fence in Obsidian, the script does not see it. ${WHY_CONTAINERS}`,
  },
};
const PAGES = { ...CASES, ...Object.fromEntries(Object.entries(GAPS).map(([n, g]) => [n, g.content])) };

const HOW = 'Each case is a page whose two links are `[m](x1.md)` and `[[w1]]`. `live` lists the links a real Obsidian recognises, `dead` the ones it does not. Measured by opening each page in an isolated Obsidian profile, reading app.metadataCache links and the reading-mode DOM anchors, and clicking each anchor to see which file it opens. The three agreed on every case. Re-measure with measure_inline_code.mjs, which sits next to this file. See issue 61 on timsu92/agent-skills.';

fs.rmSync(work, { recursive: true, force: true });
const ud = path.join(work, 'ud');
const vault = path.join(work, 'vault');
fs.mkdirSync(path.join(vault, '.obsidian'), { recursive: true });
fs.mkdirSync(ud, { recursive: true });
fs.writeFileSync(path.join(vault, '.obsidian', 'app.json'), '{}');
fs.writeFileSync(path.join(ud, 'obsidian.json'),
  JSON.stringify({ vaults: { ffff6161aaaa6161: { path: vault, ts: 1, open: true } } }));
for (const [n, c] of Object.entries(PAGES)) fs.writeFileSync(path.join(vault, n + '.md'), c);
fs.writeFileSync(path.join(vault, 'x1.md'), 'x\n');
fs.writeFileSync(path.join(vault, 'w1.md'), 'w\n');

const log = fs.openSync(path.join(work, 'obsidian.log'), 'w');
const proc = spawn('xvfb-run', ['-a', BIN, `--user-data-dir=${ud}`, `--remote-debugging-port=${PORT}`, '--no-sandbox'],
  { detached: true, stdio: ['ignore', log, log] });
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function waitPage() {
  for (let i = 0; i < 120; i++) {
    try {
      const list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
      const p = list.find(p => p.type === 'page' && p.url.startsWith('app://obsidian.md'));
      if (p) return p;
    } catch {}
    await sleep(500);
  }
  throw new Error('Obsidian did not expose a page');
}

try {
  const page = await waitPage();
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise(r => (ws.onopen = r));
  let id = 0; const pend = new Map();
  ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); } };
  const evalJs = expr => new Promise(r => {
    const i = ++id; pend.set(i, r);
    ws.send(JSON.stringify({ id: i, method: 'Runtime.evaluate', params: { expression: expr, awaitPromise: true, returnByValue: true } }));
  });

  const first = Object.keys(PAGES)[0];
  for (let i = 0; i < 120; i++) {
    const r = await evalJs(`!!(window.app && app.vault && app.vault.getAbstractFileByPath(${JSON.stringify(first + '.md')}))`);
    if (r.result?.result?.value) break;
    await sleep(500);
  }

  const expr = `(async (names) => {
    const sleep = ms => new Promise(r => setTimeout(r, ms));
    const out = { version: (navigator.userAgent.match(/obsidian\\/([\\d.]+)/i) || [])[1], cases: {} };
    for (const n of names) {
      const f = app.vault.getAbstractFileByPath(n + '.md');
      for (let i = 0; i < 50 && !app.metadataCache.getFileCache(f); i++) await sleep(200);
      const c = app.metadataCache.getFileCache(f);
      await app.workspace.openLinkText(n, '', false, { state: { mode: 'preview' } });
      await sleep(700);
      const leaf = app.workspace.getMostRecentLeaf();
      const el = leaf && leaf.view && leaf.view.containerEl.querySelector('.markdown-preview-view');
      const anchors = el ? [...el.querySelectorAll('a')].map(a => a.getAttribute('data-href') || a.getAttribute('href')) : [];
      // third evidence: click each rendered link and see which file Obsidian opens
      const clicked = [];
      for (let k = 0; k < anchors.length; k++) {
        await app.workspace.openLinkText(n, '', false, { state: { mode: 'preview' } });
        await sleep(500);
        const again = app.workspace.getMostRecentLeaf();
        const view = again && again.view && again.view.containerEl.querySelector('.markdown-preview-view');
        [...view.querySelectorAll('a')][k].click();
        await sleep(600);
        const opened = app.workspace.getActiveFile();
        clicked.push(opened ? opened.path : null);
      }
      out.cases[n] = {
        links: (c.links || []).map(l => l.original),
        anchors,
        clicked,
      };
    }
    return out;
  })(${JSON.stringify(Object.keys(PAGES))})`;
  const res = await evalJs(expr);
  const value = res.result?.result?.value;
  if (!value || !value.cases) throw new Error('measure failed: ' + JSON.stringify(res).slice(0, 600));

  const cases = [];
  const gaps = [];
  for (const [name, content] of Object.entries(PAGES)) {
    const m = value.cases[name];
    const byCache = [MD, WIKI].filter(l => m.links.includes(l));
    const byDom = [['x1.md', MD], ['w1', WIKI]].filter(([h]) => m.anchors?.includes(h)).map(([, l]) => l);
    // a link counts as live by click when clicking its anchor opens the page it points at
    const byClick = [['x1.md', 'x1.md', MD], ['w1', 'w1.md', WIKI]]
      .filter(([h, file]) => m.anchors.some((a, k) => a === h && m.clicked[k] === file)).map(([, , l]) => l);
    if (JSON.stringify(byCache) !== JSON.stringify(byDom) || JSON.stringify(byCache) !== JSON.stringify(byClick)) {
      throw new Error(`metadataCache, the reading-mode DOM and a click disagree on ${name}: ${JSON.stringify(m)}`);
    }
    const row = { name, content, live: byCache, dead: [MD, WIKI].filter(l => !byCache.includes(l)) };
    if (name in GAPS) gaps.push({ ...row, why: GAPS[name].why });
    else cases.push(row);
  }
  fs.writeFileSync(outFile, JSON.stringify({ obsidian: value.version, how: HOW, cases, gaps }, null, 1) + '\n');
  console.log(`wrote ${cases.length} cases and ${gaps.length} gaps (Obsidian ${value.version}) to ${outFile}`);
  ws.close();
} finally {
  try { process.kill(-proc.pid, 'SIGTERM'); } catch {}
}
