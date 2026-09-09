// Renders the generated SVG sheet and HTML guide to PNG for review.
//   node shot.mjs
import { chromium } from 'playwright';

const HERE = 'file:///E:/Saad/cbdoo-pipeline/3d/sample';
const jobs = [
  { url: `${HERE}/CV-100_GA.svg`,             out: 'sheet_preview.png',  w: 1680, h: 1188, full: false },
  { url: `${HERE}/CV-100_BuildGuide.html`,    out: 'guide_preview.png',  w: 1100, h: 1400, full: true  },
];

const browser = await chromium.launch();
for (const j of jobs) {
  const page = await browser.newPage({ viewport: { width: j.w, height: j.h },
                                       deviceScaleFactor: 1.4 });
  await page.goto(j.url, { waitUntil: 'networkidle' });
  await page.waitForTimeout(700);
  await page.screenshot({ path: j.out, fullPage: j.full });
  console.log('wrote', j.out);
  await page.close();
}
await browser.close();
