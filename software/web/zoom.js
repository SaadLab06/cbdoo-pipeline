// The photo viewer every screen shares: the packer's tablet, the bench laptop, Catherine's PC or
// phone (Saad, 2026-09-26: "much easier to zoom, on the PC, the phone and the tablet").
//
// zoomPhoto(url, hd) opens it full screen on the light copy at once and swaps in the original
// once it has arrived, without moving the view. Zoom always goes where the finger or the pointer
// is, and a drag moves the photo:
//   mouse: wheel or double-click · finger: pinch or double-tap · anyone: the big + / − / Ajuster
// Closing: ✕, Échap, or the phone's back button (an entry of our own in the history).
// zoomPhoto.garder(url): a page that redraws names the photo that is current; the viewer closes
// when it shows another one (a new pedal shot, Catherine's next parcel).
"use strict";
window.zoomPhoto = (() => {
  const MAX = 8, PAS = 1.8, HAUT = 64, BAS = 92;     // zoom limit, button step, the two bars (px)
  let voile, img, info, base = null, session = 0, pousse = false;
  let plein = null;   // the original on its way (2026-11-03): dropped on closing, never decoded for nothing
  let s = 1, x = 0, y = 0;                          // zoom and the photo's top-left corner
  const doigts = new Map();                         // pointerId -> its last position
  let pince = null, geste = null, dernierTap = null;

  const CSS = `
    .zp { position:fixed; inset:0; z-index:1000; background:#0b0f17; overflow:hidden; cursor:zoom-in;
          touch-action:none; overscroll-behavior:contain; user-select:none; -webkit-user-select:none;
          font-family:system-ui, sans-serif; }
    .zp[hidden] { display:none; }
    .zp.zp-zoome { cursor:grab; }
    .zp-img { position:absolute; left:0; top:0; transform-origin:0 0; max-width:none; max-height:none;
              -webkit-user-drag:none; }
    .zp-img.zp-anim { transition:transform .2s ease-out; }
    .zp-haut { position:absolute; top:0; left:0; right:0; height:${HAUT}px; display:flex; align-items:center;
               justify-content:space-between; gap:12px; padding:0 10px 0 18px; background:rgba(11,15,23,.75); }
    .zp-info { color:#d1d5db; font-size:15px; }
    .zp-fermer { flex:none; height:48px; padding:0 20px; border:0; border-radius:12px; background:#fff;
                 color:#111827; font:700 20px system-ui, sans-serif; cursor:pointer; }
    .zp-bas { position:absolute; left:0; right:0; bottom:28px; display:flex; justify-content:center; gap:14px; }
    .zp-bas button { min-width:68px; height:56px; padding:0 18px; border:0; border-radius:14px;
                     background:rgba(255,255,255,.93); color:#111827; font:800 30px system-ui, sans-serif;
                     cursor:pointer; box-shadow:0 2px 10px rgba(0,0,0,.35); }
    .zp-bas button[data-z="ajuster"] { font-size:20px; }
    .zp-aide { position:absolute; left:0; right:0; bottom:6px; text-align:center; color:#9ca3af;
               font-size:13px; pointer-events:none; }`;

  function el(tag, cls, text, attrs) {
    const n = document.createElement(tag);
    n.className = cls;
    if (text) n.textContent = text;
    for (const k in attrs || {}) n.setAttribute(k, attrs[k]);
    return n;
  }

  function construire() {
    if (voile) return;
    const st = document.createElement("style");
    st.textContent = CSS;
    document.head.append(st);
    voile = el("div", "zp", "", {role: "dialog", "aria-label": "Photo du colis en grand"});
    voile.hidden = true;
    img = el("img", "zp-img", "", {alt: "photo du colis", draggable: "false"});
    info = el("span", "zp-info");
    const haut = el("div", "zp-haut"), bas = el("div", "zp-bas");
    haut.append(info, el("button", "zp-fermer", "✕ Fermer", {type: "button"}));
    bas.append(el("button", "", "−", {type: "button", "data-z": "moins", "aria-label": "Zoom arrière"}),
               el("button", "", "Ajuster", {type: "button", "data-z": "ajuster"}),
               el("button", "", "+", {type: "button", "data-z": "plus", "aria-label": "Zoom avant"}));
    voile.append(img, haut, bas, el("div", "zp-aide", matchMedia("(pointer: coarse)").matches
      ? "Écartez deux doigts ou touchez deux fois pour zoomer · glissez pour déplacer"
      : "Molette ou double-clic pour zoomer · glissez pour déplacer"));
    document.body.append(voile);

    voile.addEventListener("click", e => {
      e.stopPropagation();                          // the page's own click handler never sees it
      const b = e.target.closest("button");
      if (!b) return;
      if (b.classList.contains("zp-fermer")) return fermer();
      const cx = voile.clientWidth / 2, cy = HAUT + (voile.clientHeight - HAUT - BAS) / 2;
      if (b.dataset.z === "plus") zoomA(PAS, cx, cy, true);
      else if (b.dataset.z === "moins") zoomA(1 / PAS, cx, cy, true);
      else ajuster(true);
    });
    voile.addEventListener("wheel", e => {         // a laptop trackpad's pinch arrives here too
      e.preventDefault();
      const d = e.deltaY * (e.deltaMode === 1 ? 30 : e.deltaMode === 2 ? 300 : 1);
      zoomA(Math.exp(-d * 0.0015), e.clientX, e.clientY, false);
    }, {passive: false});

    // Pointer events: one code path for mouse, finger and pen.
    voile.addEventListener("pointerdown", e => {
      if (e.target.closest("button")) return;
      e.preventDefault();
      try { voile.setPointerCapture(e.pointerId); } catch (_) { /* that pointer is already gone */ }
      doigts.set(e.pointerId, {x: e.clientX, y: e.clientY});
      img.classList.remove("zp-anim");
      if (doigts.size === 1) geste = {x: e.clientX, y: e.clientY, t: e.timeStamp, bouge: false};
      else { if (geste) geste.bouge = true; pince = mesure(); }   // a second finger is never a tap
    });
    voile.addEventListener("pointermove", e => {
      const p = doigts.get(e.pointerId);
      if (!p) return;
      const dx = e.clientX - p.x, dy = e.clientY - p.y;
      p.x = e.clientX;
      p.y = e.clientY;
      if (geste && Math.hypot(e.clientX - geste.x, e.clientY - geste.y) > 10) geste.bouge = true;
      if (doigts.size >= 2) {                       // pinch: follow the fingers' middle, scale by their gap
        const m = mesure();
        x += m.x - pince.x;
        y += m.y - pince.y;
        zoomA(m.d / pince.d, m.x, m.y, false);
        pince = m;
      } else if (s > 1) {
        x += dx;
        y += dy;
        borner();
        appliquer(false);
      }
    });
    const lacher = e => {
      if (!doigts.delete(e.pointerId)) return;
      pince = doigts.size >= 2 ? mesure() : null;
      if (doigts.size || !geste) return;
      const tap = e.type === "pointerup" && !geste.bouge && e.timeStamp - geste.t < 400;
      geste = null;
      if (!tap) return;
      if (dernierTap && e.timeStamp - dernierTap.t < 350
          && Math.hypot(e.clientX - dernierTap.x, e.clientY - dernierTap.y) < 40) {
        if (s > 1.05) ajuster(true);                // the double tap: in where it landed, or back out
        else zoomA(3, e.clientX, e.clientY, true);
        dernierTap = null;
      } else dernierTap = {t: e.timeStamp, x: e.clientX, y: e.clientY};
    };
    voile.addEventListener("pointerup", lacher);
    voile.addEventListener("pointercancel", lacher);

    addEventListener("keydown", e => {
      if (voile.hidden) return;
      const cx = voile.clientWidth / 2, cy = voile.clientHeight / 2;
      if (e.key === "Escape") fermer();
      else if (e.key === "+" || e.key === "=") zoomA(PAS, cx, cy, true);
      else if (e.key === "-") zoomA(1 / PAS, cx, cy, true);
      else return;
      e.preventDefault();
    });
    addEventListener("resize", () => { if (!voile.hidden && img.naturalWidth) ajuster(false); });
    addEventListener("popstate", () => { pousse = false; cacher(); });
  }

  function mesure() {
    const [a, b] = doigts.values();
    return {x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, d: Math.hypot(a.x - b.x, a.y - b.y) || 1};
  }

  // The whole photo between the two bars, centred.
  function ajuster(anime) {
    const W = voile.clientWidth, H = voile.clientHeight - HAUT - BAS;
    const r = img.naturalWidth / img.naturalHeight || 16 / 9;
    const bw = Math.min(W, H * r);
    img.style.width = bw + "px";
    img.style.height = bw / r + "px";
    img.style.visibility = "visible";
    s = 1;
    borner();
    appliquer(anime);
  }

  // Smaller than the screen: centred. Bigger: its edges stop at the bars, never past them.
  function borner() {
    const W = voile.clientWidth, H = voile.clientHeight;
    const w = img.offsetWidth * s, h = img.offsetHeight * s, bande = H - HAUT - BAS;
    x = w <= W ? (W - w) / 2 : Math.min(0, Math.max(W - w, x));
    y = h <= bande ? HAUT + (bande - h) / 2 : Math.min(HAUT, Math.max(H - BAS - h, y));
  }

  function zoomA(f, cx, cy, anime) {               // (cx, cy) stays put on the photo
    const ns = Math.min(MAX, Math.max(1, s * f)), k = ns / s;
    x = cx - (cx - x) * k;
    y = cy - (cy - y) * k;
    s = ns;
    borner();
    appliquer(anime);
  }

  function appliquer(anime) {
    img.classList.toggle("zp-anim", !!anime);
    img.style.transform = `translate(${x}px, ${y}px) scale(${s})`;
    voile.classList.toggle("zp-zoome", s > 1.01);
  }

  // `secours`: the photo to fall back on when the original fails, opened on the bench card's small copy
  // (2026-11-03): its light copy, still sharp enough to read a label
  function ouvrir(url, hd, secours) {
    if (!url) return;
    construire();
    const n = ++session;
    let cadre = false;
    base = url;
    info.textContent = "";
    img.style.visibility = "hidden";               // until it is fitted, never at its natural size
    img.onload = () => { if (n === session && !cadre) { cadre = true; ajuster(false); } };
    img.removeAttribute("src");                    // the same photo opened again must load again
    img.src = url;
    voile.hidden = false;
    if (!pousse) { history.pushState({zoomPhoto: 1}, ""); pousse = true; }
    lacherPlein();                                 // another photo opened while the last one's original loaded
    if (hd && hd !== url) {                        // the original, swapped in once it has arrived
      info.textContent = "Chargement de la pleine qualité…";
      const h = plein = new Image();
      // decode() first, so the sharp photo replaces the copy with no blank frame; but Chrome only
      // decodes for a page on screen and it never settles while hidden, hence the 1.5 s way out
      h.onload = () => {
        if (n !== session) return;                 // closed meanwhile: a 4K original is 33 MB decoded, on a tablet
        Promise.race([h.decode().catch(() => {}), new Promise(r => setTimeout(r, 1500))])
          .then(() => { if (n === session) { img.src = hd; info.textContent = "Pleine qualité"; } });
      };
      h.onerror = () => {
        if (n !== session) return;
        info.textContent = "";
        if (secours && secours !== url) img.src = secours;   // same frame: the view does not move
      };
      h.src = hd;
    }
  }

  // up to 12 MB of Wi-Fi a tablet kept downloading for a viewer already closed
  function lacherPlein() {
    if (!plein) return;
    plein.onload = plein.onerror = null;
    plein.removeAttribute("src");
    plein = null;
  }

  function fermer() {
    if (pousse) { pousse = false; history.back(); }   // popstate hides it
    else cacher();
  }

  function cacher() {
    if (!voile || voile.hidden) return;
    session++;
    base = null;
    voile.hidden = true;
    img.removeAttribute("src");                    // a 4K photo is 33 MB decoded, on a tablet
    lacherPlein();
    doigts.clear();
    pince = geste = dernierTap = null;
  }

  // one url, or the list of the photos on screen (parcel and shipping label, 2026-10-04)
  ouvrir.garder = url => { if (base && ![].concat(url).includes(base)) fermer(); };
  return ouvrir;
})();
