const { chromium } = require('playwright');
const DIR = 'E:/Saad/cbdoo-pipeline/Proposals/revG';

(async () => {
  const b = await chromium.launch();
  const p = await b.newPage();
  await p.goto(`file:///${DIR}/CBDOO_revG_proposal.html`, { waitUntil: 'networkidle' });
  await p.waitForTimeout(800);
  await p.pdf({ path: `${DIR}/CBDOO_revG_proposal.pdf`,
                width: '297mm', height: '210mm', printBackground: true,
                margin: { top: 0, right: 0, bottom: 0, left: 0 } });
  // page-by-page PNGs, so the proposal can also be sent as images
  await p.setViewportSize({ width: 1400, height: 990 });
  const n = await p.locator('.pg').count();
  for (let i = 0; i < n; i++) {
    await p.locator('.pg').nth(i).screenshot({ path: `${DIR}/img/page_${i}.png` });
  }
  console.log('pdf + ' + n + ' page images written');
  await b.close();
})();
