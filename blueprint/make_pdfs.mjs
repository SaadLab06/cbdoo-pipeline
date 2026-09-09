// Print every generated blueprint HTML to a PDF in blueprint/pdf/.
//
// The HTML is the deliverable's source of truth: it is self-contained (every
// image and the GA sheet are inlined as data URIs) and carries its own @page
// rules, so this driver does nothing but open it and press print.
//
//   node blueprint/make_pdfs.mjs           # all five
//   node blueprint/make_pdfs.mjs B2 B3     # just those
//
// Regenerate the HTML first:
//   cd 3d/blockN && python drawing.py && python guide.py
//   cd blueprint && python master.py
import { chromium } from 'playwright';
import { mkdirSync, existsSync, statSync } from 'fs';
import { pathToFileURL } from 'url';
import { resolve, dirname } from 'path';
import { fileURLToPath } from 'url';

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, '..');
const OUT = resolve(HERE, 'pdf');

const JOBS = [
  { id: '00', src: 'blueprint/CBDOO_Line_Master.html',        pdf: 'CBDOO_00_Line_Master.pdf' },
  { id: 'B1', src: '3d/block1/B1-100_Blueprint.html',          pdf: 'CBDOO_B1_Labelling.pdf' },
  { id: 'B2', src: '3d/block2/B2-200_Blueprint.html',          pdf: 'CBDOO_B2_Filling.pdf' },
  { id: 'B3', src: '3d/block3/B3-300_Blueprint.html',          pdf: 'CBDOO_B3_DoubleCheck_Sealing.pdf' },
  { id: 'B4', src: '3d/block4/B4-400_Blueprint.html',          pdf: 'CBDOO_B4_Sorting_Shipping.pdf' },
];

const want = process.argv.slice(2);
const jobs = want.length ? JOBS.filter(j => want.includes(j.id)) : JOBS;

mkdirSync(OUT, { recursive: true });
const browser = await chromium.launch();
let failed = 0;

for (const j of jobs) {
  const src = resolve(ROOT, j.src);
  if (!existsSync(src)) { console.error(`MISSING  ${j.src}`); failed++; continue; }
  const page = await browser.newPage();
  await page.goto(pathToFileURL(src).href, { waitUntil: 'networkidle' });
  await page.waitForTimeout(500);
  const out = resolve(OUT, j.pdf);
  await page.pdf({ path: out, printBackground: true, preferCSSPageSize: true });
  // count pages straight out of the file — a PDF that silently came out as one
  // blank sheet looks identical to a good one from here
  const pages = (await page.evaluate(() => document.querySelectorAll('.page').length)) || 0;
  const kb = Math.round(statSync(out).size / 1024);
  console.log(`${j.id}  ${j.pdf}  ${pages} sections  ${kb} KB`);
  await page.close();
}

await browser.close();
process.exit(failed ? 1 : 0);
