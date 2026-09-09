const { chromium } = require('playwright');

(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1340, height: 1200 }, deviceScaleFactor: 2 });
  await p.goto('file:///E:/Saad/cbdoo-pipeline/Proposals/warehouse_options/warehouse_options.html');
  await p.waitForTimeout(600);

  const names = { p1: '1_the_room', p2: '2_the_problem', p3: '3_option_A',
                  p4: '4_option_B', p5: '5_option_C', p6: '6_option_D', p7: '7_what_i_need' };
  for (const [id, name] of Object.entries(names)) {
    await p.locator('#' + id).screenshot({ path: `E:/Saad/cbdoo-pipeline/Proposals/warehouse_options/img/${name}.png` });
    console.log('ok', name);
  }
  await p.screenshot({ path: 'E:/Saad/cbdoo-pipeline/Proposals/warehouse_options/img/0_full_sheet.png', fullPage: true });
  await b.close();
})();
