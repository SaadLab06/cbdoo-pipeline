// Screenshot every sheet of B1-200_Detail.html so the drawing can be checked
// by eye, not by "it generated without an error". Also prints the PDF.
//   node shot_detail.mjs
import { chromium } from 'playwright';
import { pathToFileURL } from 'url';

const here = pathToFileURL(process.cwd()).href;
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1700, height: 1250 },
                                     deviceScaleFactor: 2 });
await page.goto(`${here}/B1-200_Detail.html`, { waitUntil: 'networkidle' });
const n = await page.locator('svg.sheet').count();
for (let i = 0; i < n; i++) {
  const out = `renders/detail_${String(i + 1).padStart(2, '0')}.png`;
  await page.locator('svg.sheet').nth(i).screenshot({ path: out });
  console.log('wrote', out);
}
await page.pdf({ path: 'B1-200_Detail.pdf', width: '420mm', height: '297mm',
                 printBackground: true });
await browser.close();
console.log(`${n} sheets + B1-200_Detail.pdf`);
