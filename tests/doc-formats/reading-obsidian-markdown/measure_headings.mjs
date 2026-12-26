// Re-measure which lines of a page a real Obsidian reads as headings, and write the result
// as obsidian_headings.json, which test_md_outline.py reads.
//
//   node measure_headings.mjs <scratch dir> [out.json]
//
// Needs Obsidian, xvfb-run and node >= 22, see obsidian_harness.mjs for how Obsidian is
// started (in a profile of its own, so the one you normally use is not touched).
//
// The pages are read from obsidian_headings.json itself. To add one, add an entry with its
// `name` and `content` there and run this: it fills in `headings`. A page whose headings
// changed since they were stored is printed as `changed:`.
import fs from 'node:fs';
import path from 'node:path';
import { openObsidian } from '../../problem-router/linting-a-manual/obsidian_harness.mjs';

const work = path.resolve(process.argv[2] ?? '');
if (!process.argv[2]) { console.error('usage: node measure_headings.mjs <scratch dir> [out.json]'); process.exit(2); }
const stored = new URL('./obsidian_headings.json', import.meta.url).pathname;
const outFile = path.resolve(process.argv[3] ?? stored);

const data = JSON.parse(fs.readFileSync(stored, 'utf8'));
const pages = [...data.cases, ...data.gaps];
const files = Object.fromEntries(pages.map(c => [c.name + '.md', c.content]));
if (Object.keys(files).length !== pages.length) throw new Error('two pages have the same name');
const obsidian = await openObsidian({ work, port: 9363, files });

// runs inside Obsidian: the headings of one page
const measureOne = name => `(async name => {
  const file = app.vault.getAbstractFileByPath(name + '.md');
  for (let i = 0; i < 50 && !app.metadataCache.getFileCache(file); i++) await new Promise(r => setTimeout(r, 200));
  return (app.metadataCache.getFileCache(file).headings || [])
    .map(h => ((h.position.start.line + 1) + ': ' + '#'.repeat(h.level) + ' ' + h.heading).trimEnd());
})(${JSON.stringify(name)})`;

try {
  data.obsidian = (await obsidian.evalJs('(navigator.userAgent.match(/obsidian\\/([\\d.]+)/i) || [])[1]')).result?.result?.value;
  for (const page of pages) {
    const reply = await obsidian.evalJs(measureOne(page.name));
    const now = reply.result?.result?.value;
    if (!now) throw new Error(`measure failed on ${page.name}: ${JSON.stringify(reply).slice(0, 600)}`);
    if (page.headings && JSON.stringify(page.headings) !== JSON.stringify(now)) {
      console.warn(`changed: ${page.name}\n   before ${JSON.stringify(page.headings)}\n   now    ${JSON.stringify(now)}`);
    }
    page.headings = now;
  }
  // U+FEFF written out as it was, a raw byte order mark in the file is invisible
  fs.writeFileSync(outFile, (JSON.stringify(data, null, 1) + '\n').replace(/\ufeff/g, '\\ufeff'));
  console.log(`${pages.length} pages measured in Obsidian ${data.obsidian}, written to ${outFile}`);
} finally {
  obsidian.close();
}
process.exit(0);
