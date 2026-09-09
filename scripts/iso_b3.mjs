// Isometric drawings for the Block 3 check-weigh bench.
// Writes b3_iso_install.svg (exploded, dimensioned) and b3_iso_done.svg (finished bench).
// Units are mm. Run: node iso_b3.mjs
import { writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const SVG_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../svg');

const C = Math.cos(Math.PI / 6), S = Math.sin(Math.PI / 6);
const sx = (x, y) => (x - y) * C;
const sy = (x, y, z) => (x + y) * S - z;
const P = (x, y, z) => `${sx(x, y).toFixed(1)},${sy(x, y, z).toFixed(1)}`;

// x = along the bench, left to right.  y = depth, 0 at the back, growing toward the operator.
// z = height off the floor.  Visible faces: top, the x+w face (screen right), the y+d face (screen left).
function box(x, y, z, w, d, h, k = '') {
  return [
    `<polygon class="ft${k}" points="${P(x,y,z+h)} ${P(x+w,y,z+h)} ${P(x+w,y+d,z+h)} ${P(x,y+d,z+h)}"/>`,
    `<polygon class="fr${k}" points="${P(x+w,y,z+h)} ${P(x+w,y,z)} ${P(x+w,y+d,z)} ${P(x+w,y+d,z+h)}"/>`,
    `<polygon class="fl${k}" points="${P(x,y+d,z+h)} ${P(x,y+d,z)} ${P(x+w,y+d,z)} ${P(x+w,y+d,z+h)}"/>`,
  ].join('');
}
const flat = (x, y, z, w, d, k) =>
  `<polygon class="${k}" points="${P(x,y,z)} ${P(x+w,y,z)} ${P(x+w,y+d,z)} ${P(x,y+d,z)}"/>`;
const line = (a, c, k = 'ln') =>
  `<line class="${k}" x1="${sx(a[0],a[1]).toFixed(1)}" y1="${sy(...a).toFixed(1)}" x2="${sx(c[0],c[1]).toFixed(1)}" y2="${sy(...c).toFixed(1)}"/>`;
const txt = (x, y, s, k = 'tn') => `<text class="${k}" x="${x.toFixed(1)}" y="${y.toFixed(1)}">${s}</text>`;

// Label parked at a clear screen position, with a leader back to the part.
function tag(lx, ly, target, s, anchor = 'start') {
  const [tx, ty] = target;
  const dx = anchor === 'end' ? -24 : 24;
  return `<line class="lead" x1="${lx}" y1="${ly}" x2="${tx.toFixed(1)}" y2="${ty.toFixed(1)}"/>`
       + `<circle class="dot" cx="${tx.toFixed(1)}" cy="${ty.toFixed(1)}" r="11"/>`
       + `<text class="tl" style="text-anchor:${anchor}" x="${lx + dx}" y="${ly + 16}">${s}</text>`;
}
function balloon(lx, ly, target, n) {
  const [tx, ty] = target;
  return `<line class="lead" x1="${lx}" y1="${ly}" x2="${tx.toFixed(1)}" y2="${ty.toFixed(1)}"/>`
       + `<circle class="dot" cx="${tx.toFixed(1)}" cy="${ty.toFixed(1)}" r="11"/>`
       + `<circle class="bal" cx="${lx}" cy="${ly}" r="52"/>`
       + `<text class="bn" x="${lx}" y="${ly + 19}">${n}</text>`;
}
// Vertical dimension at a fixed screen x.
function dimV(px, z0, z1, label, anchor = 'end') {
  const a = -z0, c = -z1, m = (a + c) / 2;
  return `<line class="dim" x1="${px}" y1="${a}" x2="${px}" y2="${c}"/>`
       + `<line class="dim" x1="${px-18}" y1="${a}" x2="${px+18}" y2="${a}"/>`
       + `<line class="dim" x1="${px-18}" y1="${c}" x2="${px+18}" y2="${c}"/>`
       + `<text class="td" style="text-anchor:${anchor}" x="${anchor === 'end' ? px - 28 : px + 28}" y="${m + 15}">${label}</text>`;
}
// Dimension running along the bench axis, offset by `off` screen units (negative = up/behind).
function dimX(x0, x1, y, z, label, off) {
  const a = [sx(x0, y), sy(x0, y, z) + off], c = [sx(x1, y), sy(x1, y, z) + off];
  const m = [(a[0] + c[0]) / 2, (a[1] + c[1]) / 2];
  return `<line class="dim" x1="${a[0].toFixed(1)}" y1="${a[1].toFixed(1)}" x2="${c[0].toFixed(1)}" y2="${c[1].toFixed(1)}"/>`
       + `<line class="dim" x1="${sx(x0,y).toFixed(1)}" y1="${sy(x0,y,z).toFixed(1)}" x2="${a[0].toFixed(1)}" y2="${a[1].toFixed(1)}"/>`
       + `<line class="dim" x1="${sx(x1,y).toFixed(1)}" y1="${sy(x1,y,z).toFixed(1)}" x2="${c[0].toFixed(1)}" y2="${c[1].toFixed(1)}"/>`
       + `<text class="tc" x="${m[0].toFixed(1)}" y="${(m[1] - 22).toFixed(1)}">${label}</text>`;
}

// ---------------------------------------------------------------- geometry, mm
const TW = 1600, TD = 700, TH = 900, TT = 40, LEG = 70;
const POST   = { x: 480,  y: 60,  w: 70,  d: 70,  h: 430 };
const ARM    = { x: 480,  y: 130, w: 70,  d: 260, h: 60  };
const HEAD   = { x: 465,  y: 340, w: 100, d: 80,  h: 70  };
const PLATE  = { x: 430,  y: 330, w: 190, d: 190 };
const SCALE  = { x: 780,  y: 280, w: 250, d: 280, h: 95  };
const PAN    = { x: 805,  y: 305, w: 200, d: 230, h: 14  };
const LPOLE  = { x: 880,  y: 80,  w: 60,  d: 60,  h: 300 };
const LAMP   = { x: 860,  y: 60,  w: 100, d: 100, h: 210 };
const TRAY_I = { x: 40,   y: 300, w: 320, d: 340, h: 80  };
const TRAY_O = { x: 1210, y: 340, w: 340, d: 300, h: 80  };
const EBOX   = { x: 1120, y: 60,  w: 280, d: 180, h: 130 };
const BIN    = { x: 660,  y: 940, w: 380, d: 340, h: 380 };

const b = (o, z, k) => box(o.x, o.y, z, o.w, o.d, o.h, k);
const table = () =>
  [[0,0],[TW-LEG,0],[0,TD-LEG],[TW-LEG,TD-LEG]]
    .sort((a, c) => (a[0]+a[1]) - (c[0]+c[1]))
    .map(([lx, ly]) => box(lx, ly, 0, LEG, LEG, TH - TT, ' leg')).join('')
  + box(0, 0, TH - TT, TW, TD, TT);

// Screen point on a part's upper near corner, for leaders to point at.
const grab = (o, z) => [sx(o.x + o.w, o.y), sy(o.x + o.w, o.y, z + (o.h || 0))];
const scanner = z => b(POST, z) + b(ARM, z + POST.h - ARM.h) + b(HEAD, z + POST.h - ARM.h - HEAD.h);
// Three stacked segments so it reads as a stack light, not a pillar.
const SEG     = { x: LAMP.x, y: LAMP.y, w: LAMP.w, d: LAMP.d, h: 66 };
const lamp    = z => b(LPOLE, z) + [0, 1, 2].map(i => b(SEG, z + LPOLE.h + i * 70)).join('');
const scale   = z => b(SCALE, z) + b(PAN, z + SCALE.h);

// Screen columns the labels park in. Keep these tight: they set the viewBox width,
// and every extra unit shrinks the whole drawing on the printed page.
const LCOL = -980, RCOL = 1520;

// ---------------------------------------------------------------- A: install
function install() {
  const LO = 620, HI = 1180;                       // two lift levels so nothing overlaps
  const drop = (o, z) => line([o.x + o.w/2, o.y + o.d/2, z], [o.x + o.w/2, o.y + o.d/2, TH], 'drop');
  const g = [table(), flat(PLATE.x, PLATE.y, TH, PLATE.w, PLATE.d, 'fm')];

  for (const o of [POST, SCALE, LPOLE, EBOX])
    g.push(flat(o.x, o.y, TH, o.w, o.d, 'seat'));

  g.push(drop(LPOLE, TH + HI), lamp(TH + HI));
  g.push(drop(POST, TH + HI), scanner(TH + HI));
  g.push(drop(EBOX, TH + LO), b(EBOX, TH + LO));
  g.push(drop(SCALE, TH + LO), scale(TH + LO));

  g.push(dimV(sx(0, TD) - 190, 0, TH, '900 floor to bench top'));

  g.push(balloon(LCOL + 120, sy(HEAD.x, HEAD.y + HEAD.d, TH + HI + POST.h) + 60, grab(HEAD, TH + HI + POST.h - ARM.h - HEAD.h), 2));
  g.push(balloon(RCOL - 180, sy(LAMP.x, LAMP.y, TH + HI + LPOLE.h + LAMP.h) + 40, grab(LAMP, TH + HI + LPOLE.h), 4));
  g.push(balloon(LCOL + 340, sy(SCALE.x, SCALE.y, TH + LO + SCALE.h) - 120, [sx(SCALE.x, SCALE.y + SCALE.d), sy(SCALE.x, SCALE.y + SCALE.d, TH + LO + SCALE.h)], 3));
  g.push(balloon(RCOL - 120, sy(EBOX.x, EBOX.y, TH + LO + EBOX.h) - 40, grab(EBOX, TH + LO), 5));
  g.push(balloon(LCOL + 220, sy(0, TD, TH) + 260, [sx(140, TD), sy(140, TD, TH - TT / 2)], 1));
  g.push(balloon(LCOL + 620, sy(PLATE.x, PLATE.y + PLATE.d, TH) + 480, [sx(PLATE.x, PLATE.y + PLATE.d / 2), sy(PLATE.x, PLATE.y + PLATE.d / 2, TH)], 6));
  return g.join('');
}

// ---------------------------------------------------------------- B: installed
function done() {
  const g = [table(), flat(PLATE.x, PLATE.y, TH, PLATE.w, PLATE.d, 'fm')];
  g.push(b(TRAY_I, TH));            // drawn far to near
  g.push(scanner(TH));
  g.push(lamp(TH));
  g.push(scale(TH));
  g.push(b(EBOX, TH));
  g.push(b(TRAY_O, TH));
  g.push(b(BIN, 0));

  const hop = (a, c, n, rise = 150) => {
    const p0 = [sx(a[0], a[1]), sy(...a) - 130], p1 = [sx(c[0], c[1]), sy(...c) - 130];
    const m = [(p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2 - rise];
    return `<path class="path" d="M ${p0[0].toFixed(1)} ${p0[1].toFixed(1)} Q ${m[0].toFixed(1)} ${m[1].toFixed(1)} ${p1[0].toFixed(1)} ${p1[1].toFixed(1)}" marker-end="url(#tip)"/>`
         + txt(m[0], m[1] - 18, n, 'tc');
  };
  const mid = (o, z = TH) => [o.x + o.w / 2, o.y + o.d / 2, z + (o.h || 0)];
  g.push(hop(mid(TRAY_I), [PLATE.x + PLATE.w / 2, PLATE.y + PLATE.d / 2, TH], '1  scan', 110));
  g.push(hop([PLATE.x + PLATE.w / 2, PLATE.y + PLATE.d / 2, TH], mid(SCALE), '2  weigh', 110));
  g.push(hop(mid(SCALE), mid(TRAY_O), '3  green, seal it', 420));

  g.push(tag(LCOL, -1560, grab(HEAD, TH + POST.h - ARM.h - HEAD.h), 'SCANNER on a post,', 'start'));
  g.push(txt(LCOL + 24, -1490, 'looking down at the read plate', 'tl'));
  g.push(tag(LCOL, -560, grab(TRAY_I, TH), 'IN TRAY, filled bags', 'start'));
  g.push(tag(LCOL + 300, 620, [sx(BIN.x, BIN.y + BIN.d), sy(BIN.x, BIN.y + BIN.d, BIN.h)], 'REJECT BIN, red bags', 'end'));
  g.push(tag(RCOL, -1620, grab(LAMP, TH + LPOLE.h), 'LAMP, green or red', 'end'));
  g.push(tag(RCOL, -1180, [sx(SCALE.x + SCALE.w, SCALE.y + SCALE.d), sy(SCALE.x + SCALE.w, SCALE.y + SCALE.d, TH + SCALE.h)], 'CHECK SCALE', 'end'));
  g.push(tag(RCOL, -760, grab(EBOX, TH), 'HUB, RELAY, 24 V PSU', 'end'));
  g.push(tag(RCOL, -300, grab(TRAY_O, TH), 'OUT TRAY, to the sealer', 'end'));

  g.push(dimV(sx(0, TD) - 190, 0, TH, '900'));
  g.push(dimV(sx(HEAD.x, HEAD.y + HEAD.d) - 420, TH, TH + POST.h - ARM.h - HEAD.h, '250 read gap'));
  return g.join('');
}

const CSS = `
  .ft { fill:#fff; stroke:#000; stroke-width:5; stroke-linejoin:round; }
  .fr { fill:#d8d8d8; stroke:#000; stroke-width:5; stroke-linejoin:round; }
  .fl { fill:#efefef; stroke:#000; stroke-width:5; stroke-linejoin:round; }
  .ft.leg,.fr.leg,.fl.leg { stroke-width:4; }
  .fm { fill:none; stroke:#000; stroke-width:4; stroke-dasharray:24 15; }
  .seat { fill:none; stroke:#777; stroke-width:4; stroke-dasharray:26 16; }
  .drop { stroke:#777; stroke-width:4; stroke-dasharray:15 13; }
  .ln { stroke:#000; stroke-width:5; }
  .dim, .lead { stroke:#000; stroke-width:3.5; }
  .dot { fill:#000; }
  .bal { fill:#fff; stroke:#000; stroke-width:5; }
  .path { fill:none; stroke:#000; stroke-width:7; }
  .bn { font:700 56px Inter,Arial,sans-serif; fill:#000; text-anchor:middle; }
  .tn, .tl, .td { font:400 46px Inter,Arial,sans-serif; fill:#000; }
  .tc { font:400 46px Inter,Arial,sans-serif; fill:#000; text-anchor:middle; }
`;

function wrap(body, pad = 120) {
  const pairs = [];
  for (const m of body.matchAll(/(?:points|d)="([^"]+)"/g)) {
    const n = m[1].split(/[\s,]+/).filter(s => /^-?[\d.]+$/.test(s)).map(Number);
    for (let i = 0; i < n.length; i += 2) pairs.push([n[i], n[i + 1]]);
  }
  for (const m of body.matchAll(/x1="(-?[\d.]+)" y1="(-?[\d.]+)" x2="(-?[\d.]+)" y2="(-?[\d.]+)"/g))
    pairs.push([+m[1], +m[2]], [+m[3], +m[4]]);
  for (const m of body.matchAll(/cx="(-?[\d.]+)" cy="(-?[\d.]+)"/g)) pairs.push([+m[1], +m[2]]);
  for (const m of body.matchAll(/<text[^>]*?x="(-?[\d.]+)" y="(-?[\d.]+)"/g))
    pairs.push([+m[1] - 430, +m[2] - 50], [+m[1] + 430, +m[2] + 25]);
  const xs = pairs.map(p => p[0]), ys = pairs.map(p => p[1]);
  const x0 = Math.min(...xs) - pad, y0 = Math.min(...ys) - pad;
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${x0.toFixed(0)} ${y0.toFixed(0)} ${(Math.max(...xs)-Math.min(...xs)+pad*2).toFixed(0)} ${(Math.max(...ys)-Math.min(...ys)+pad*2).toFixed(0)}">
<style>${CSS}</style>
<defs><marker id="tip" viewBox="0 0 12 12" refX="10" refY="6" markerWidth="5" markerHeight="5" orient="auto"><path d="M 0 0 L 12 6 L 0 12 z" fill="#000"/></marker></defs>
${body}
</svg>`;
}

writeFileSync(path.join(SVG_DIR, 'b3_iso_install.svg'), wrap(install()));
writeFileSync(path.join(SVG_DIR, 'b3_iso_done.svg'), wrap(done()));
console.log('wrote svg/b3_iso_install.svg and svg/b3_iso_done.svg');
