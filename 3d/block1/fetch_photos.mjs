// Pull one reference photo per piece of bought-in kit, plus the still frame of
// the YouTube clip that shows it working, into photos/.  The visual guide
// (visual.py) embeds those files locally so the printed PDF still has its
// pictures when nobody is online.
//
//   node fetch_photos.mjs
//
// Every image keeps its source URL in photos/sources.json, and the guide
// prints that credit under the picture. These are manufacturer reference
// photos used to identify equipment in an internal engineering document —
// not artwork, and not redistributed as our own.
import { chromium } from 'playwright';
import { writeFileSync, mkdirSync, existsSync } from 'fs';

const OUT = 'photos';
mkdirSync(OUT, { recursive: true });

// --- product photos: page to open, and a hint of which <img> we want -------
const PAGES = [
  { key: 'applicator', url: 'https://dtm-print.eu/en/pages/pl400e.html',
    match: /pl400e/i },
  { key: 'printer',    url: 'https://www.zebra.com/us/en/products/printers/desktop/zd400-series/zd421.html',
    match: /zd42/i },
  { key: 'rail',       url: 'https://us.openbuilds.com/v-slot-nema-23-linear-actuator-belt-driven/',
    match: /actuator|v-slot/i },
  { key: 'control',    url: 'https://www.elecrow.com/6x-cnc-controller-for-fluidnc.html',
    match: /cnc|fluid|controller/i },
  { key: 'feeder',     url: 'https://byfeeder.net/friction-feeders/',
    match: /feeder/i },
  { key: 'opener',     url: 'https://www.piab.com/en-us/industries/packaging/bag-pouch-and-flexible-packaging-handling/bag-and-pouch-opening',
    match: /bag|pouch|cup/i },
  { key: 'conveyor',   url: 'https://davidharrisons.com/product/flat-belt-conveyor/',
    match: /conveyor|belt/i },
];

// --- video stills: these double as "what it looks like running" -----------
const VIDEOS = [
  { key: 'vid_printer',    id: 'QhG0JLHwCNQ' },
  { key: 'vid_applicator', id: 'gbzD8ukJocQ' },
  { key: 'vid_feeder',     id: 'VxuqFLK_SH4' },
  { key: 'vid_opener',     id: 'aCvOrxvN5kg' },
  { key: 'vid_rail',       id: 'tHn-gffborc' },
];

const browser = await chromium.launch();
const ctx = await browser.newContext({
  userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 ' +
             '(KHTML, like Gecko) Chrome/124.0 Safari/537.36',
  viewport: { width: 1400, height: 1000 },
});
const sources = {};

async function save(key, url, credit) {
  const r = await ctx.request.get(url);
  if (!r.ok()) { console.log(`  !! ${key}: HTTP ${r.status()}`); return false; }
  const buf = await r.body();
  if (buf.length < 4000) { console.log(`  !! ${key}: ${buf.length} B, too small`); return false; }
  const ext = url.split('?')[0].match(/\.(jpe?g|png|webp|avif)$/i)?.[1] ?? 'jpg';
  const f = `${OUT}/${key}.${ext.toLowerCase()}`;
  writeFileSync(f, buf);
  sources[key] = { file: f, image: url, credit };
  console.log(`  ok ${f}  ${(buf.length / 1024).toFixed(0)} kB`);
  return true;
}

for (const { key, url, match } of PAGES) {
  console.log(key, url);
  const page = await ctx.newPage();
  try {
    await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 45000 });
    await page.waitForTimeout(2500);
    // candidates: og:image first, then every rendered <img> big enough to be
    // the product shot, biggest first, name-matching ones promoted.
    const cands = await page.evaluate((m) => {
      const re = new RegExp(m, 'i');
      const abs = (u) => { try { return new URL(u, location.href).href; } catch { return null; } };
      const out = [];
      const og = document.querySelector('meta[property="og:image"]')?.content;
      if (og) out.push({ url: abs(og), score: 1e9 });
      for (const img of document.images) {
        const u = abs(img.currentSrc || img.src);
        if (!u || u.startsWith('data:') || /\.svg($|\?)/i.test(u)) continue;
        const a = img.naturalWidth * img.naturalHeight;
        if (a < 40000) continue;                       // < 200x200, it is chrome
        out.push({ url: u, score: a * (re.test(u) ? 4 : 1) });
      }
      return out.sort((x, y) => y.score - x.score).map((o) => o.url);
    }, match.source);

    let got = false;
    for (const c of cands.slice(0, 6)) { if (await save(key, c, url)) { got = true; break; } }
    if (!got) console.log(`  !! ${key}: no usable image among ${cands.length}`);
  } catch (e) {
    console.log(`  !! ${key}: ${e.message.split('\n')[0]}`);
  }
  await page.close();
}

for (const { key, id } of VIDEOS) {
  console.log(key, id);
  const watch = `https://www.youtube.com/watch?v=${id}`;
  for (const q of ['maxresdefault', 'sddefault', 'hqdefault']) {
    if (await save(key, `https://i.ytimg.com/vi/${id}/${q}.jpg`, watch)) break;
  }
}

writeFileSync(`${OUT}/sources.json`, JSON.stringify(sources, null, 2));
await browser.close();
console.log(`\n${Object.keys(sources).length} images -> ${OUT}/`);
