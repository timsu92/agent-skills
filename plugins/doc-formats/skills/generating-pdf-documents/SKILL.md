---
name: generating-pdf-documents
description: Use when generating PDF documents programmatically — choosing between Playwright, WeasyPrint, reportlab/fpdf2, or pandoc; handling Chinese/CJK fonts; controlling page breaks; embedding images; or debugging layout issues like backgrounds disappearing, content clipping, or visual misalignment.
---

# Generating PDF Documents

## Overview
HTML→PDF via headless Chromium (Playwright) gives the best CSS fidelity for complex layouts. Choose other tools only when Chromium is unavailable or the project is Python-only.

## Tool Selection

| Tool | Best For | Requires | Skip When |
|------|----------|----------|-----------|
| **Playwright** | Complex layouts, already Node.js project | Node.js + Chromium | No browser available |
| **WeasyPrint** | HTML→PDF in Python | Python, libcairo, libpango | System libs unavailable |
| **fpdf2 / reportlab** | Pure-Python, no system deps | Python only | Need HTML/CSS input |
| **pandoc** | Text-heavy, simple structure | LaTeX | Need precise visual layout |
| **wkhtmltopdf** | ❌ Deprecated — avoid | — | Always (use Playwright) |

**Python packages:** Always `uv run python` + `uv add`. Never install system or user Python packages. Avoid using `pip` or `uv pip`.

## Playwright: Minimal Setup

```js
const path = require('path');
const { chromium } = require(path.join(__dirname, '../frontend/node_modules/playwright-core'));

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  // waitUntil: 'networkidle' ensures images/fonts finish loading
  await page.goto(`file://${path.join(__dirname, 'report.html')}`, { waitUntil: 'networkidle' });
  await page.pdf({
    path: 'output.pdf',
    format: 'A4',
    printBackground: true,   // required — Chromium strips backgrounds by default
    margin: { top: '0', right: '0', bottom: '0', left: '0' },
  });
  await browser.close();
})();
```

## HTML Page Layout

```css
.page {
  width: 210mm;        /* match PDF page width */
  min-height: 297mm;   /* min- allows overflow; plain height clips content */
  padding: 20mm 22mm;  /* symmetric L/R padding avoids visual offset */
  page-break-after: always;
}
.page:last-child { page-break-after: auto; }
```

## Background Colors — Two-Step Fix

Chromium strips backgrounds in print mode. Both steps are required:

```css
/* Step 1: CSS */
@media print {
  body { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
}
```
```js
// Step 2: Playwright option
await page.pdf({ printBackground: true });
```

Missing either step causes table headers, callout boxes, and colored elements to go white.

## Page Breaks

```css
.card, .screenshot-wrap, figure { break-inside: avoid; } /* don't split across pages */
.section-start { break-before: page; }                   /* force new page */
```

## Chinese / CJK Fonts

Headless Linux servers lack CJK fonts by default. Solutions in order of preference:

1. Install system fonts: `apt install fonts-noto-cjk`
2. `@font-face` pointing to local `.ttf`/`.otf` files
3. CSS fallback stack (relies on whatever is installed):
   ```css
   font-family: "Noto Sans TC", "Microsoft JhengHei", "PingFang TC", sans-serif;
   ```

## Image Embedding

With `file://` URLs, relative paths resolve from the HTML file's location:
```html
<img src="./screenshot.png">  <!-- OK: relative to HTML file -->
```

For server-based generation (no filesystem access), use base64:
```js
const b64 = fs.readFileSync('image.png').toString('base64');
// use in HTML as: <img src="data:image/png;base64,${b64}">
```

## Visual Alignment Pitfall

`align-items: center` centers the **box boundary**, not the **visual weight**. A `<table>` with a narrow label column and wide value column appears shifted right even when geometrically centered.

```
     ← 340px table ─────────────────────────────────→
  [  標題  ][ _________________________________________]
        ↑ geometric center      ↑ visual center of text
```

**Fix:** Replace tables with flex rows so label+value move together as a unit:

```css
.meta-rows  { display: flex; flex-direction: column; gap: 14px; }
.meta-row   { display: flex; align-items: baseline; gap: 10px; }
.meta-label { width: 36px; text-align: right; font-weight: 600; }
.meta-value { width: 180px; border-bottom: 1.5px solid #ccc; }
```

## Common Mistakes

| Mistake | Symptom | Fix |
|---------|---------|-----|
| `height: 297mm` on page | Content clips at page boundary | Use `min-height` |
| Missing `printBackground: true` | All colors/backgrounds disappear | Add Playwright option + CSS rule |
| CSS padding + Playwright margin both set | Margins compound, too much whitespace | Pick one; prefer CSS padding (more predictable) |
| `position: absolute` footer, no `position: relative` ancestor | Footer positions from viewport, not page | Add `position: relative` to `.page` |
| Python packages installed globally | Environment pollution, version conflicts | `uv venv` + `uv add` only |
