"""A console snippet that feeds the bench one fake camera frame holding an order's bag QRs, for
testing the camera check over AnyDesk (nobody at the bench to hold the bags).
    python scripts/fake_camera_frame.py 460900 "SNOW WHITE:4" "AMNESIA HAZE:10" ...
One "name:weight" per bag, in the tablet's order (a line x2 = give it twice). Writes
scripts/fake_camera_snippet.js: paste it in the bench window's console (F12)."""
import base64, io, sys
from pathlib import Path

import segno
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "software"))
from cbdoo.qrcam import CODE, code_produit  # noqa: E402

commande, sacs = sys.argv[1].upper(), [a.rsplit(":", 1) for a in sys.argv[2:]]
textes = [f"{commande}-{i}/{len(sacs)}-{code_produit(nom, poids)}" for i, (nom, poids) in enumerate(sacs, 1)]
assert all(CODE.match(t) for t in textes), textes
tuiles = []
for t in textes:
    b = io.BytesIO()
    segno.make(t, error="q", micro=False).save(b, kind="png", scale=6, border=4)
    tuiles.append(Image.open(io.BytesIO(b.getvalue())).convert("L"))
cadre = Image.new("L", (sum(t.width for t in tuiles) + 20 * len(tuiles), max(t.height for t in tuiles) + 20), 255)
x = 10
for t in tuiles:
    cadre.paste(t, (x, 10)); x += t.width + 20
b = io.BytesIO(); cadre.save(b, "PNG")
png = base64.b64encode(b.getvalue()).decode()
js = f"""(async () => {{  // fake camera: {', '.join(textes)}
  const img = new Image(); img.src = "data:image/png;base64,{png}"; await img.decode();
  const c = document.createElement("canvas"); c.width = img.width; c.height = img.height;
  const g = c.getContext("2d"); g.drawImage(img, 0, 0);
  const d = g.getImageData(0, 0, c.width, c.height).data, gr = new Uint8Array(c.width * c.height);
  for (let i = 0, j = 0; j < gr.length; i += 4, j++) gr[j] = (d[i] * 77 + d[i + 1] * 150 + d[i + 2] * 29) >> 8;
  for (let k = 0; k < 16; k++) {{   // 4 s of frames: past the 2 s the bench waits before it asks
    const r = await fetch(`/poste/qr?w=${{c.width}}&h=${{c.height}}`, {{method: "POST", body: gr}});
    console.log(k, (await r.json()).bilan);
    await new Promise(s => setTimeout(s, 250));
  }}
}})();
"""
out = Path(__file__).resolve().parent / "fake_camera_snippet.js"
out.write_text(js, encoding="utf-8")
print(textes, out, len(js), "chars")
