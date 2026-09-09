// Renders this block's GA sheet and blueprint to PNG for a quick eyeball.
//   node shot.mjs
import { chromium } from 'playwright';
import { readdirSync } from 'fs';
import { pathToFileURL } from 'url';

const dir = process.cwd().replace(/\\/g, '/');
const here = pathToFileURL(process.cwd()).href;
const ga = readdirSync('.').find(f => f.endsWith('_GA.svg'));
const bp = readdirSync('.').find(f => f.endsWith('_Blueprint.html'));

const jobs = [
  ga && { url: `${here}/${ga}`, out: 'sheet_preview.png', w: 1680, h: 1188, full: false },
  bp && { url: `${here}/${bp}`, out: 'guide_preview.png', w: 1100, h: 1500, full: false },
].filter(Boolean);

const browser = await chromium.launch();
for (const j of jobs) {
  const page = await browser.newPage({ viewport: { width: j.w, height: j.h },
                                       deviceScaleFactor: 1.4 });
  await page.goto(j.url, { waitUntil: 'networkidle' });
  await page.waitForTimeout(700);
  await page.screenshot({ path: j.out, fullPage: j.full });
  console.log('wrote', dir + '/' + j.out);
  await page.close();
}
await browser.close();
