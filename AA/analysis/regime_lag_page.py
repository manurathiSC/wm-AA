"""Build analysis/evidence/regime_lag/regime_lag.html from regime_lag.py's evidence.
Every number on the page comes from summary.json at build time; only the wording is typed.

    python analysis/regime_lag.py && python analysis/regime_lag_page.py
"""
import json
import math
from pathlib import Path

AA = Path(__file__).resolve().parents[1]
EV = AA / "analysis" / "evidence" / "regime_lag"


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, list):
        return [clean(v) for v in o]
    if isinstance(o, float):
        return None if not math.isfinite(o) else round(o, 5)
    return o


def main():
    S = json.loads((EV / "summary.json").read_text())
    an = json.loads((AA / "analysis" / "evidence" / "outsell_anatomy" / "summary.json").read_text())
    S["anatomy_regime_weeks"] = an["t16"]["regime_weeks"]
    tpl = (EV / "page_template.html").read_text(encoding="utf-8")
    html = tpl.replace("/*DATA*/null", json.dumps(clean(S), separators=(",", ":"), allow_nan=False))
    out = EV / "regime_lag.html"
    out.write_text(html, encoding="utf-8")
    print(f"wrote {out} ({len(html):,} bytes)")


if __name__ == "__main__":
    main()
