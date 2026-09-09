// Screenshots CBDOO_revG_web.html section by section for visual verification.
// Full-page shots are too tall to read; each <section> is captured on its own.
import { chromium } from 'playwright';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

(async () => {
  const file = 'file:///' + path.resolve(__dirname, 'CBDOO_revG_web.html').replace(/\\/g, '/');
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1240, height: 1100 } });
  await page.goto(file, { waitUntil: 'networkidle' });

  await page.locator('header.titleblock').screenshot({ path: 'img/web_shot_00_header.png' });

  const secs = await page.locator('.sheet > section').all();
  for (let i = 0; i < secs.length; i++) {
    const n = String(i + 1).padStart(2, '0');
    await secs[i].screenshot({ path: `img/web_shot_${n}.png` });
  }
  console.log('sections:', secs.length);

  // each station card on its own, they are the tall ones
  const blocks = await page.locator('article.block').all();
  for (let i = 0; i < blocks.length; i++) {
    await blocks[i].screenshot({ path: `img/web_shot_st${i + 1}.png` });
  }
  console.log('stations:', blocks.length);

  await browser.close();
})();
