# Parent OUT Decision

What to do with the parent when the three-index switch sells it (T01–T15 combined, data to 2026-10-30).

Published artifact: https://claude.ai/artifact/LEFoCWcRo9Pfac4mR1Qid2

## Files

| Path | What it is |
|---|---|
| `parent_out_decision.html` | The page. Same content as the published artifact. |
| `page_template.html` | Page source with `/*DATA*/` and `/*GAPDATA*/` placeholders. Edit this, not the built page. |
| `screenshot.png` | Full-page screenshot from 2026-11-25. |
| `build/build_data.py` | Reads T14/T15 headline evidence, approved GOLDBEES and LBES files → `data/data.json` (regime returns, series, bands, stats). |
| `build/gap.py` | Reads T15 `daily_nav.csv` and `regime_ledger.csv` → `data/gap.json` (proposed-vs-today gap by spell, period, top-spell removal). |
| `build/pack.py` | `data.json` + `spells.json` → `data/data.js` (`const D=...`). |
| `build/assemble.py` | Injects `data.js` and `gapdata.js` into the template → `parent_out_decision.html`. |
| `data/spells.json` | Per-spell OUT-SELL returns, from T15 `regime_ledger.csv` (spell level). |
| `data/gapdata.js` | `const G=...`, a compacted form of `gap.json`. |

## Rebuild

From the repo root:

```
python reports/parent_out_decision/build/build_data.py
python reports/parent_out_decision/build/gap.py
python reports/parent_out_decision/build/pack.py
python reports/parent_out_decision/build/assemble.py
```

`assemble.py` alone reproduces the published page byte for byte from the stored `data/` files.

## Gaps

- No script is kept for `spells.json` or for `gap.json` → `gapdata.js`. Both were made ad hoc in the original session. Regenerating them means rewriting those two steps; the stored files are what the page uses.
- `build_data.py` and `gap.py` read evidence by absolute path under `C:/Users/manur/Repos/wm-AA/AA/`.
