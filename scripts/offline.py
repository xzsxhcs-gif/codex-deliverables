"""Build a portable, offline HTML from exactly the same simulator sources."""

import base64
import sys
from pathlib import Path

src = Path(__file__).resolve().parents[1] / "simulator"
html = (src / "index.html").read_text(encoding="utf8")
css = (src / "style.css").read_text(encoding="utf8")
js = (src / "app.js").read_text(encoding="utf8")
wasm = base64.b64encode((src / "pet.wasm").read_bytes()).decode()
html = html.replace('<link rel="stylesheet" href="style.css" />', f"<style>{css}</style>")
html = html.replace(
    '<script src="app.js"></script>',
    f"<script>window.CLAWD_WASM='{wasm}';\n{js}</script>",
)
Path(sys.argv[1]).write_text(html, encoding="utf8")
