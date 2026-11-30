"""Check the T16 revision 1 results page against the evidence. Shares NO code with rev1/analyse.py or rev1/report.py: every number, string, date and chart array on the
page is recomputed here from the raw evidence files (stats.csv, robustness.csv, regime_ledger.csv, daily_nav.csv, robust_nav.csv, decisions.csv, audit.json,
regression.json, verify_t16_rev1.json) and compared with what the page shows.

    python tests/T16/rev1/check_page.py [--run rev1] [--evidence DIR] [--page FILE] [--selftest]

Exit 0 only if checks were made and none failed. --selftest also tampers copies of the page (a number, a verdict, a date, a chart point, a rule id moved before the
rules table, a ledger string) and requires each copy to fail. The key grammar is in report.py's docstring; it is re-implemented here, not imported.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import tempfile
from pathlib import Path

import pandas as pd

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
T16 = HERE.parent
PRIMARY = 20.8
# T16_rev1.md 2.3, typed here from the frozen table (not imported)
PDEF = {"P1": ("cagr", "80-orig"), "P2": ("max_dd", "80-orig"), "P3": ("cagr", "80-half"), "P4": ("max_dd", "80-half"),
        "P5": ("cagr", "80-all"), "P6": ("max_dd", "80-all"), "P7": ("cagr", "hold_parent"), "P8": ("max_dd", "hold_parent")}
IDS_BEFORE_TABLE = re.compile(r"\b(80-par|80-orig|80-half|80-all|80-liq|80-idx|50-orig|50-half|50-liq|50-idx|50-all|hold_parent|W1|W2|R1|R2|R3|R4|P[1-8])\b")
SPAN_V = re.compile(r'<span class="v" data-k="([^"]*)" data-v="([^"]*)" data-t="([^"]*)" data-d="([^"]*)">([^<]*)</span>')
SPAN_S = re.compile(r'<span class="s" data-k="([^"]*)" data-s="([^"]*)">([^<]*)</span>')
SPAN_D = re.compile(r'<span class="dt" data-dates="([^"]*)">([^<]*)</span>')


class Ev:
    def __init__(self, evdir: Path):
        self.d = {}
        for w in ("w1", "w2"):
            p = evdir / w
            x = {"stats": pd.read_csv(p / "stats.csv"), "rob": pd.read_csv(p / "robustness.csv"), "led": pd.read_csv(p / "regime_ledger.csv"),
                 "nav": pd.read_csv(p / "daily_nav.csv"), "rnav": pd.read_csv(p / "robust_nav.csv"), "dec": pd.read_csv(p / "decisions.csv"),
                 "audit": json.loads((p / "audit.json").read_text(encoding="utf-8")), "reg": json.loads((p / "regression.json").read_text(encoding="utf-8"))}
            vf = p / "verify_t16_rev1.json"
            x["ver"] = json.loads(vf.read_text(encoding="utf-8")) if vf.exists() else {}
            self.d[w] = x

    def stat(self, w, var, cost, book, run, field):
        src = self.d[w]["stats"] if var == "headline" else self.d[w]["rob"]
        r = src[(src["variant"] == var) & (src["cost_bps"].astype(float) == float(cost)) & (src["book"] == book) & (src["run"] == run)]
        if len(r) != 1:
            raise KeyError(f"{w} {var} {cost} {book} {run}: {len(r)} rows")
        return float(r.iloc[0][field])

    def books(self, w):
        return sorted(self.d[w]["dec"]["book"].unique())

    def nb(self, w, var, cost, pid):
        st, comp = PDEF[pid]
        cv = "headline" if var.startswith("r4_") else var
        n = 0
        for b in self.books(w):
            dlt = self.stat(w, var, cost, b, "80-par", st) - self.stat(w, cv, cost, b, comp, st)
            n += (dlt > 0) if st == "cagr" else (dlt >= 0)
        return n

    def value(self, key: str):
        f = key.split("|")
        k = f[0]
        if k == "stat":
            return self.stat(f[1], f[2], f[3], f[4], f[5], f[6])
        if k == "diff":
            w, va, vb, cost, b, ra, rb, fld = f[1:]
            return self.stat(w, va, cost, b, ra, fld) - self.stat(w, vb, cost, b, rb, fld)
        if k == "nb":
            return self.nb(f[1], f[2], f[3], f[4])
        if k == "verdict":
            return "PASS" if self.nb(f[1], f[2], f[3], f[4]) >= 3 else "FAIL"
        if k == "npass":
            return sum(self.nb(f[1], f[2], f[3], p) >= 3 for p in PDEF)
        if k in ("led", "ledf"):
            w, b, level, no, col = f[1:]
            x = self.d[w]["led"]
            r = x[(x["book"] == b) & (x["level"] == level) & (x["spell_no"] == int(no))]
            if len(r) != 1:
                raise KeyError(key)
            v = r.iloc[0][col]
            return float(v) if k == "led" else (str(int(v)) if col == "weeks" else str(v))
        if k in ("ledsum", "ledpos"):
            w, b, level, col = f[1:]
            x = self.d[w]["led"]
            s = x[(x["book"] == b) & (x["level"] == level)][col]
            return float(s.sum()) if k == "ledsum" else int((s > 0).sum())
        if k == "aud":
            return float(self.d[f[1]]["audit"]["books"][f[2]][f[3]])
        if k == "td":
            return float(self.d[f[1]]["audit"]["books"][f[2]]["trades_due_per_rule"][f[3]])
        if k == "sess":
            return float(self.d[f[1]]["audit"]["books"][f[2]]["sessions_by_state"][f[3]])
        if k == "ex":
            w, exk, fld = f[1], "|".join(f[2:-1]), f[-1]
            v = self.d[w]["audit"]["v5"]["worked_examples"][exk][fld]
            return v
        if k == "nav":
            w, b, run, cost, which = f[1:]
            x = self.d[w]["nav"]
            s = x[(x["book"] == b) & (x["run"] == run) & (x["cost_bps"].astype(float) == float(cost))]["nav"]
            return float(s.iloc[0] if which == "first" else s.iloc[-1])
        if k == "gate":
            return str(self.d[f[1]]["audit"]["gates"][f[2]])
        if k == "ver":
            return float(self.d[f[1]]["ver"][f[2]])
        if k == "v5":
            return float(self.d[f[1]]["audit"]["v5"][f[2]])
        if k == "reg":
            return float(self.d[f[1]]["reg"]["a_nav_regression"][f[2]])
        if k == "prereg":
            return (T16 / "T16_rev1.md").read_text(encoding="utf-8").split("§1–§3 sha256:** `")[1].split("`")[0][:16]
        raise KeyError(f"unknown key kind {k}")

    def dates(self, w, b, window):
        if window == "full":
            x = self.d[w]["nav"]
            s = x[(x["book"] == b) & (x["run"] == "80-par") & (x["cost_bps"].astype(float) == PRIMARY)]["date"]
        else:
            x = self.d[w]["rnav"]
            s = x[(x["book"] == b) & (x["run"] == "80-par") & (x["variant"] == "r3")]["date"]
        return str(s.iloc[0]), str(s.iloc[-1])


def fmt(v: float, kind: str, d: int) -> str:
    return {"pct": f"{100 * v:.{d}f}%", "pp": f"{100 * v:+.{d}f}", "int": f"{v:,.0f}", "sgn": f"{v:+.{d}f}"}.get(kind, f"{v:.{d}f}")


def check(page: str, ev: Ev) -> tuple[int, list[str]]:
    n, bad = 0, []
    # 1. the rules-and-runs table is the first table, and no rule id or run label is visible before it
    i_tab = page.find("<table")
    n += 1
    if 'id="rules-runs"' not in page[i_tab:i_tab + 200]:
        bad.append("the first table is not the rules-and-runs table")
    head = re.sub(r"<script.*?</script>|<style.*?</style>", "", page[:i_tab], flags=re.S)
    vis = html.unescape(re.sub(r"<[^>]+>", " ", head))
    n += 1
    m = IDS_BEFORE_TABLE.search(vis)
    if m:
        bad.append(f"a rule id or run label is visible before the rules-and-runs table: {m.group(0)!r}")
    # 2. every number
    nv = 0
    for key, raw, kind, d, txt in SPAN_V.findall(page):
        key, txt = html.unescape(key), html.unescape(txt)
        n += 1
        nv += 1
        try:
            v = ev.value(key)
        except Exception as e:  # noqa: BLE001
            bad.append(f"{key}: cannot recompute ({e})")
            continue
        v = float(v)
        if abs(float(raw) - v) > 1e-9 * max(1.0, abs(v)) or txt != fmt(v, kind, int(d)):
            bad.append(f"{key}: page {txt!r} (raw {raw}) vs evidence {fmt(v, kind, int(d))!r} ({v!r})")
    # 3. every string
    ns = 0
    for key, s, txt in SPAN_S.findall(page):
        key, s, txt = html.unescape(key), html.unescape(s), html.unescape(txt)
        n += 1
        ns += 1
        try:
            v = str(ev.value(key))
        except Exception as e:  # noqa: BLE001
            bad.append(f"{key}: cannot recompute ({e})")
            continue
        if s != v or txt != v:
            bad.append(f"{key}: page {txt!r} vs evidence {v!r}")
    # 4. every date range
    nd = 0
    for spec, txt in SPAN_D.findall(page):
        w, b, window = spec.split("|")
        n += 1
        nd += 1
        a, z = ev.dates(w, b, window)
        if html.unescape(txt) != f"{a} → {z}":
            bad.append(f"dates {spec}: page {txt!r} vs evidence {a} → {z}")
    # 5. the chart arrays
    m = re.search(r"<script type='application/json' id='lines-data'>(.*?)</script>", page, re.S)
    nc = 0
    if not m:
        bad.append("no lines-data")
    else:
        data = json.loads(m.group(1))
        for key, dd in data.items():
            w, b = key.split("|")
            x = ev.d[w]["nav"]
            dec = ev.d[w]["dec"]
            dec = dec[dec["book"] == b]
            T = int(ev.d[w]["audit"]["books"][b]["sessions"])
            held = [None] * T
            di = dec["decision_idx"].tolist()
            for j in range(len(di)):
                a0 = 0 if j == 0 else di[j] + 1
                z0 = di[j + 1] if j + 1 < len(di) else T - 1
                for t in range(a0, z0 + 1):
                    held[t] = dec["regime"].iloc[j]
            idx = list(range(0, T, 5))
            if idx[-1] != T - 1:
                idx.append(T - 1)
            for s in dd["series"]:
                vv = x[(x["book"] == b) & (x["run"] == s["k"]) & (x["cost_bps"].astype(float) == PRIMARY)]
                nav, dts = vv["nav"].tolist(), vv["date"].astype(str).tolist()
                n += 1
                nc += 1
                if len(s["v"]) != len(idx) or any(abs(s["v"][q] - round(nav[i], 6)) > 1e-9 for q, i in enumerate(idx)):
                    bad.append(f"chart {key} {s['k']}: a point differs from daily_nav.csv")
                n += 1
                if dd["dates"] != [dts[i] for i in idx]:
                    bad.append(f"chart {key}: dates differ")
            n += 1
            if dd["state"] != [held[i] for i in idx]:
                bad.append(f"chart {key}: regime shading differs from decisions.csv")
    # 6. coverage: the sixteen headline verdicts and the gates are on the page
    n += 1
    hv = [k for k, _s, _t in SPAN_S.findall(page) if k.startswith("verdict|") and "|headline|20.8|" in k]
    if len(set(hv)) != 16:
        bad.append(f"expected 16 headline verdicts, found {len(set(hv))}")
    n += 1
    if not all(ev.d[w]["audit"]["gates"]["all"] for w in ("w1", "w2")):
        bad.append("an engine gate failed, yet a page exists")
    print(f"checked {nv} numbers, {ns} strings, {nd} date ranges, {nc} chart series")
    return n, bad


def selftest(page: str, ev: Ev) -> bool:
    """Each tampered copy must fail."""
    tamper = {}
    m = SPAN_V.search(page, page.find("diff|"))
    tamper["a number changed"] = page[:m.start(5)] + ("+9.99" if m.group(5) != "+9.99" else "+9.98") + page[m.end(5):]
    i = page.find('data-s="PASS">PASS</span>')
    tamper["a PASS made FAIL"] = page[:i] + 'data-s="FAIL">FAIL</span>' + page[i + len('data-s="PASS">PASS</span>'):] if i >= 0 else page.replace('data-s="FAIL">FAIL', 'data-s="PASS">PASS', 1)
    m = SPAN_D.search(page)
    tamper["a date changed"] = page[:m.start(2)] + "2014-09-02 → 2019-01-02" + page[m.end(2):]
    j = page.find('"v": [') + len('"v": [')
    k = page.find(",", j)
    tamper["a chart point changed"] = page[:j] + "9.999" + page[k:]
    h = page.find("<h2>1.")
    tamper["a rule id before the rules table"] = page[:h] + "<p>80-par</p>" + page[h:]
    m = re.search(r'data-k="ledf\|[^"]*\|entered_from" data-s="([^"]*)">([^<]*)<', page)
    tamper["a ledger string changed"] = page[:m.start(1)] + "XX" + page[m.end(1):m.start(2)] + "XX" + page[m.end(2):]
    ok = True
    for name, tp in tamper.items():
        _n, b = check(tp, ev)
        print(f"  self-test, {name}: {'caught' if b else 'NOT CAUGHT'} ({len(b)} failures)")
        ok &= bool(b)
    return ok


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="rev1")
    ap.add_argument("--evidence", default=None)
    ap.add_argument("--page", default=None)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    evdir = Path(a.evidence) if a.evidence else T16 / "evidence" / a.run
    pf = Path(a.page) if a.page else evdir / "report.html"
    page = pf.read_text(encoding="utf-8")
    ev = Ev(evdir)
    n, bad = check(page, ev)
    for b in bad[:40]:
        print("FAIL", b)
    print(f"{pf}: {n} checks, {len(bad)} failures")
    ok = n > 0 and not bad
    if a.selftest:
        st = selftest(page, ev)
        print("self-test:", "every tampered copy failed" if st else "A TAMPERED COPY PASSED")
        ok &= st
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
