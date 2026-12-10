"""Inject data/data.js and data/gapdata.js into page_template.html -> parent_out_decision.html."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
s = (ROOT / "page_template.html").read_text(encoding="utf8")
s = s.replace("/*DATA*/", (ROOT / "data" / "data.js").read_text()).replace("/*GAPDATA*/", (ROOT / "data" / "gapdata.js").read_text())
(ROOT / "parent_out_decision.html").write_text(s, encoding="utf8")
print("wrote", ROOT / "parent_out_decision.html", len(s))
