const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1400, height: 1200 }, deviceScaleFactor: 2 });
  await p.goto('file:///C:/Users/LENOVO/AppData/Local/Temp/claude/E--Saad-cbdoo-pipeline/61a0d7a6-4865-48a7-a0b5-d935c7bb693b/scratchpad/wiring.html');
  await p.screenshot({ path: 'E:/Saad/cbdoo-pipeline/png/block2_balance_table_wiring.png', fullPage: true });
  await b.close();
})();
