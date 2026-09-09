// Print B1-300 and screenshot every page, so the guide gets checked by eye
// rather than by "python exited 0". A layout bug in a document like this is
// invisible to the generator and obvious in a picture.
//   node shot_visual.mjs
import { chromium } from 'playwright';
import { pathToFileURL } from 'url';

const here = pathToFileURL(process.cwd()).href;
const browser = await chromium.launch();
const page = await browser.newPage({ deviceScaleFactor: 2 });
await page.goto(`${here}/B1-300_Visual_Guide.html`, { waitUntil: 'networkidle' });

const n = await page.locator('section.pg').count();
for (let i = 0; i < n; i++) {
  const out = `renders/visual_${String(i + 1).padStart(2, '0')}.png`;
  await page.locator('section.pg').nth(i).screenshot({ path: out });
}
await page.pdf({ path: 'B1-300_Visual_Guide.pdf', width: '297mm', height: '210mm',
                 printBackground: true });
await browser.close();
console.log(`${n} pages -> B1-300_Visual_Guide.pdf + renders/visual_NN.png`);
