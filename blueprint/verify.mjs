// Open every blueprint HTML and screenshot its first page, so a blank or
// clipped deliverable cannot pass as a good one.
//
//   node blueprint/verify.mjs
import { chromium } from 'playwright';
import { mkdirSync, readFileSync, statSync, existsSync } from 'fs';
import { pathToFileURL } from 'url';
import { resolve, dirname } from 'path';
import { fileURLToPath } from 'url';

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, '..');
const SHOTS = resolve(HERE, 'verify');
mkdirSync(SHOTS, { recursive: true });

const JOBS = [
  ['00', 'blueprint/CBDOO_Line_Master.html',       'pdf/CBDOO_00_Line_Master.pdf'],
  ['B1', '3d/block1/B1-100_Blueprint.html',        'pdf/CBDOO_B1_Labelling.pdf'],
  ['B2', '3d/block2/B2-200_Blueprint.html',        'pdf/CBDOO_B2_Filling.pdf'],
  ['B3', '3d/block3/B3-300_Blueprint.html',        'pdf/CBDOO_B3_DoubleCheck_Sealing.pdf'],
  ['B4', '3d/block4/B4-400_Blueprint.html',        'pdf/CBDOO_B4_Sorting_Shipping.pdf'],
];

const browser = await chromium.launch();
let bad = 0;

for (const [id, html, pdf] of JOBS) {
  const src = resolve(ROOT, html);
  const out = resolve(HERE, pdf);
  const page = await browser.newPage({ viewport: { width: 1123, height: 794 },
                                       deviceScaleFactor: 1.4 });
  await page.goto(pathToFileURL(src).href, { waitUntil: 'networkidle' });
  await page.waitForTimeout(400);

  // is section 1 actually populated, and does anything overflow the page width?
  const probe = await page.evaluate(() => {
    const s = document.querySelector('.page');
    const r = s.getBoundingClientRect();
    const imgs = [...document.images];
    return {
      sections: document.querySelectorAll('.page').length,
      firstH: Math.round(r.height),
      text: s.innerText.trim().length,
      imgs: imgs.length,
      broken: imgs.filter(i => !i.complete || i.naturalWidth === 0).length,
      overflowX: document.documentElement.scrollWidth > window.innerWidth + 2,
    };
  });

  await page.screenshot({ path: resolve(SHOTS, `${id}_page1.png`),
                          clip: { x: 0, y: 0, width: 1123, height: 794 } });
  await page.close();

  // page count straight out of the PDF: a one-page "PDF" looks fine from here
  const pdfOk = existsSync(out);
  const pages = pdfOk
    ? (readFileSync(out, 'latin1').match(/\/Type\s*\/Page[^s]/g) || []).length
    : 0;
  const kb = pdfOk ? Math.round(statSync(out).size / 1024) : 0;

  const fail = [];
  if (!pdfOk) fail.push('PDF MISSING');
  if (pages < 2) fail.push(`only ${pages} PDF pages`);
  if (probe.text < 400) fail.push(`section 1 nearly empty (${probe.text} chars)`);
  if (probe.firstH < 300) fail.push(`section 1 collapsed (${probe.firstH}px)`);
  if (probe.broken) fail.push(`${probe.broken} broken images`);
  if (probe.overflowX) fail.push('page scrolls horizontally');
  if (fail.length) bad++;

  console.log(
    `${id}  ${pages.toString().padStart(2)} pages  ${kb.toString().padStart(4)} KB  ` +
    `${probe.sections} sections  ${probe.imgs} images  ` +
    (fail.length ? `FAIL: ${fail.join('; ')}` : 'ok'));
}

await browser.close();
console.log(bad ? `\n${bad} deliverable(s) failed` : '\nall 5 deliverables verified');
process.exit(bad ? 1 : 0);
