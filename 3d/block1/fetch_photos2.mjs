// Second pass. The first pass got three duds: the OpenBuilds product shot came
// back a blank white JPEG, the conveyor was a rusty second-hand unit off a
// dealer's yard, and the Piab clip has no thumbnail worth printing. Fixes those
// and merges into photos/sources.json.
//   node fetch_photos2.mjs
import { chromium } from 'playwright';
import { writeFileSync, readFileSync } from 'fs';

const OUT = 'photos';
const sources = JSON.parse(readFileSync(`${OUT}/sources.json`, 'utf8'));

const browser = await chromium.launch();
const ctx = await browser.newContext({
  userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 ' +
             '(KHTML, like Gecko) Chrome/124.0 Safari/537.36',
  viewport: { width: 1400, height: 1000 },
});

async function save(key, url, credit) {
  const r = await ctx.request.get(url);
  if (!r.ok()) { console.log(`  !! ${key}: HTTP ${r.status()}`); return false; }
  const buf = await r.body();
  if (buf.length < 12000) { console.log(`  !! ${key}: ${buf.length} B`); return false; }
  const ext = url.split('?')[0].match(/\.(jpe?g|png|webp)$/i)?.[1] ?? 'jpg';
  const f = `${OUT}/${key}.${ext.toLowerCase()}`;
  writeFileSync(f, buf);
  sources[key] = { file: f, image: url, credit };
  console.log(`  ok ${f}  ${(buf.length / 1024).toFixed(0)} kB`);
  return true;
}

// --- conveyor: want a clean modern PU slider-bed unit, not a scrapyard photo
for (const url of ['https://www.focusmachinery.com/product/food-grade-pu-flat-belt-conveyor-supplier.html',
                   'https://www.bifaconveyor.com/product/flat-belt-conveyor/']) {
  console.log('conveyor', url);
  const page = await ctx.newPage();
  try {
    await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 45000 });
    await page.waitForTimeout(2500);
    const cands = await page.evaluate(() => {
      const abs = (u) => { try { return new URL(u, location.href).href; } catch { return null; } };
      const out = [];
      for (const img of document.images) {
        const u = abs(img.currentSrc || img.src);
        if (!u || u.startsWith('data:') || /\.svg($|\?)/i.test(u)) continue;
        const a = img.naturalWidth * img.naturalHeight;
        if (a < 90000) continue;
        out.push({ u, score: a * (/conveyor|belt|flat|pu/i.test(u) ? 3 : 1) });
      }
      return out.sort((x, y) => y.score - x.score).map((o) => o.u);
    });
    let got = false;
    for (const c of cands.slice(0, 4)) if (await save('conveyor', c, url)) { got = true; break; }
    await page.close();
    if (got) break;
  } catch (e) { console.log(`  !! ${e.message.split('\n')[0]}`); await page.close(); }
}

// --- rail: the OpenBuilds still off their own demo clip is the clearest shot
//     of a 40x40 V-slot + NEMA23 + GT2 that exists, so use it for both slots.
console.log('rail');
await save('rail', 'https://i.ytimg.com/vi/tHn-gffborc/maxresdefault.jpg',
           'https://www.youtube.com/watch?v=tHn-gffborc');

// --- bag opener clip: aCvOrxvN5kg has no printable thumbnail. Try the others.
for (const id of ['2yVUbetv_sM', 'QepEOkc6tOM', 'j-QFvtYlx2g']) {
  console.log('vid_opener', id);
  if (await save('vid_opener', `https://i.ytimg.com/vi/${id}/maxresdefault.jpg`,
                 `https://www.youtube.com/watch?v=${id}`)) break;
}

writeFileSync(`${OUT}/sources.json`, JSON.stringify(sources, null, 2));
await browser.close();
console.log('done');
