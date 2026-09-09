// Renders <basename>.html -> .pdf (+ page-1 PNG for a quick eyeball).
// Usage: node render_summary.mjs [basename]   default: B1_B2_Procurement_Summary
import { chromium } from 'playwright';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const BASE = process.argv[2] ?? 'B1_B2_Procurement_Summary';
const HTML = path.resolve(ROOT, 'html', `${BASE}.html`);
const PDF  = path.resolve(ROOT, 'pdf', `${BASE}.pdf`);
const PNG  = path.resolve(ROOT, 'png', `${BASE}_p1.png`);

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1240, height: 1754 } });
await page.goto('file:///' + HTML.replace(/\\/g, '/'), { waitUntil: 'load' });

await page.pdf({
  path: PDF,
  format: 'A4',
  printBackground: true,
  margin: { top: '11mm', bottom: '11mm', left: '12mm', right: '12mm' },
});
await page.screenshot({ path: PNG, fullPage: false });

// Sanity signal only. Zero is legitimate when the content is meant to flow.
const breaks = await page.locator('.page-break').count();
console.log(`page-break markers: ${breaks}`);
console.log(`PDF: ${PDF}`);
console.log(`PNG: ${PNG}`);

await browser.close();
