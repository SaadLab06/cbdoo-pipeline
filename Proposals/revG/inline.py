"""Inline every img src="img/..." as a base64 data URI so the proposal is one shareable file."""
import base64, mimetypes, pathlib, re

here = pathlib.Path(__file__).parent
src = here / "CBDOO_revG_web.html"
out = here / "CBDOO_revG_web_standalone.html"

def sub(m):
    rel = m.group(1)
    p = here / rel
    mime = mimetypes.guess_type(p.name)[0] or "image/png"
    b64 = base64.b64encode(p.read_bytes()).decode()
    return f'src="data:{mime};base64,{b64}"'

html = src.read_text(encoding="utf-8")
html, n = re.subn(r'src="(img/[^"]+)"', sub, html)
out.write_text(html, encoding="utf-8")
print(f"inlined {n} images -> {out.name}  {out.stat().st_size/1024:.0f} KB")
