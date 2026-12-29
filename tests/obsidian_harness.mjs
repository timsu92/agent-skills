// Starts a real Obsidian under Xvfb in a profile of its own and gives back a way to
// run JavaScript inside it. Shared by measure_anchors.mjs and measure_inline_code.mjs in
// problem-router/linting-a-manual/ and measure_headings.mjs in
// doc-formats/reading-obsidian-markdown/.
//
// Needs Obsidian, xvfb-run and node >= 22 (global WebSocket and fetch). Every run makes a
// new folder obsidian-XXXXXX in the scratch dir and leaves it there, and nothing in the
// scratch dir is deleted or overwritten. Obsidian gets a fresh --user-data-dir with a
// throwaway vault, both in that folder, so the Obsidian you normally use is not touched.
// Set OBSIDIAN_BIN when it is not /snap/bin/obsidian.
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';

export const sleep = ms => new Promise(r => setTimeout(r, ms));

/**
 * @param work   scratch dir, made when missing. It may be any folder the user names, so never delete in it
 * @param port   remote debugging port
 * @param files  { 'a.md': 'content', ... } written into the vault
 * @returns { evalJs(expression) -> the Runtime.evaluate reply, close() }
 */
export async function openObsidian({ work, port, files }) {
  const bin = process.env.OBSIDIAN_BIN ?? '/snap/bin/obsidian';
  fs.mkdirSync(work, { recursive: true });
  const run = fs.mkdtempSync(path.join(work, 'obsidian-'));
  const ud = path.join(run, 'ud');
  const vault = path.join(run, 'vault');
  fs.mkdirSync(path.join(vault, '.obsidian'), { recursive: true });
  fs.mkdirSync(ud, { recursive: true });
  fs.writeFileSync(path.join(vault, '.obsidian', 'app.json'), '{}');
  fs.writeFileSync(path.join(ud, 'obsidian.json'),
    JSON.stringify({ vaults: { ffff6161aaaa6161: { path: vault, ts: 1, open: true } } }));
  for (const [n, c] of Object.entries(files)) fs.writeFileSync(path.join(vault, n), c);

  const log = fs.openSync(path.join(run, 'obsidian.log'), 'w');
  const proc = spawn('xvfb-run', ['-a', bin, `--user-data-dir=${ud}`, `--remote-debugging-port=${port}`, '--no-sandbox'],
    { detached: true, stdio: ['ignore', log, log] });
  const close = () => { try { process.kill(-proc.pid, 'SIGTERM'); } catch {} };

  try {
    let page;
    for (let i = 0; i < 120 && !page; i++) {
      try {
        const list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
        page = list.find(p => p.type === 'page' && p.url.startsWith('app://obsidian.md'));
      } catch {}
      if (!page) await sleep(500);
    }
    if (!page) throw new Error(`Obsidian did not expose a page, see ${path.join(run, 'obsidian.log')}`);

    const ws = new WebSocket(page.webSocketDebuggerUrl);
    await new Promise(r => (ws.onopen = r));
    let id = 0; const pend = new Map();
    ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); } };
    const evalJs = expression => new Promise(r => {
      const i = ++id; pend.set(i, r);
      ws.send(JSON.stringify({ id: i, method: 'Runtime.evaluate', params: { expression, awaitPromise: true, returnByValue: true } }));
    });

    const first = Object.keys(files).find(n => n.endsWith('.md'));
    for (let i = 0; i < 120; i++) {
      const r = await evalJs(`!!(window.app && app.vault && app.vault.getAbstractFileByPath(${JSON.stringify(first)}))`);
      if (r.result?.result?.value) break;
      await sleep(500);
    }
    return { evalJs, close: () => { ws.close(); close(); } };
  } catch (e) {
    close();
    throw e;
  }
}
