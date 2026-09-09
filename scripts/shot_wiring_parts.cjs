const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch();
  for (const n of ['1', '2']) {
    const p = await b.newPage({ viewport: { width: 1400, height: 100 }, deviceScaleFactor: 2 });
    await p.goto(`file:///E:/Saad/cbdoo-pipeline/html/block2_wiring_part${n}.html`);
    await p.screenshot({ path: `E:/Saad/cbdoo-pipeline/png/block2_wiring_part${n}.png`, fullPage: true });
    await p.close();
  }
  await b.close();
})();
