# The two holding rules (default settings)

Both rules are the same weekly three-index switch plus the MAUc1 gold signal. They differ only in what the book holds in the **OUT-SELL** weeks. Defaults below are the ones used in T08, T14, T16 and T16 rev1.

## 1. The regime, read every Friday

| Step | Definition |
|---|---|
| Three-index switch | **IN** when the weekly supertrend SIGN of Nifty 100, Midcap 100 and Smallcap 100 are **all BUY**. Any one SELL makes the switch **OUT**. |
| Gold signal | Weekly MAUc1 supertrend SIGN (period weekly, multiplier 2, vendored production ST.py). |
| Regime | **IN** = switch IN. **OUT-SELL** = switch OUT and gold SELL. **OUT-BUY** = switch OUT and gold BUY. |

## 2. What the book holds

| Regime | Rule 1 (`80-orig`) | Rule 2 (`80-par`) |
|---|---|---|
| **IN** | 100% equity (the parent's basket) | 100% equity (the parent's basket) |
| **OUT-SELL** | 20% GOLDBEES + 80% liquid ETF | 100% equity (the parent's basket) |
| **OUT-BUY** | 80% GOLDBEES + 20% liquid ETF | 80% GOLDBEES + 20% liquid ETF |

- **Rule 1** is the original three-index switch with the gold-timed sleeve (T08). Gold is held mostly when gold is BUY, cash mostly when gold is SELL.
- **Rule 2** keeps the equity through OUT-SELL and steps aside into gold only in OUT-BUY (T16 rev1). IN and OUT-SELL are therefore the same holding, so a move between them trades nothing.
- Equity signal file: **Rule 2's 1/0** is `equity_signal_weekly.csv` / `equity_signal_daily.csv` (1 = IN or OUT-SELL, 0 = OUT-BUY). **Rule 1's 1/0** is 1 only in IN; derive it with `regime == "IN"`.

## 3. Defaults that apply to both

| Setting | Default |
|---|---|
| Decision | Friday close, latest SIGN of each of the four signals as of that day |
| Fill | Next session at the average of open, high, low and close (OHLC4) |
| Trade only on change | The target is compared with last Friday's; a trade happens only if it differs (for Rule 2 also when the parent rebalances) |
| Gold leg | GOLDBEES |
| Liquid leg | The LBES liquid-ETF level (LIQUIDCASE in robustness run R2) |
| Cost | 20.8 bps round trip (cost per trade = traded value x 20.8 / 2 / 10,000); also tested at 0 and 50 bps |
| Equity leg | The parent's own published basket at its listed weights, price return, no dividends |
| Drift | Weights drift between rebalances. Rule 2's equity is traded only on regime changes into or out of OUT-BUY and when the parent rebalances |
| Data window | 2014-09-01 to 2026-11-20 (approved data only) |

## 4. Where each is defined and tested

- Rule 1: `tests/T08` (80/20 sleeve), `tests/T11` Part B (2014-19), `tests/T14` to `T16` as the comparator `80-orig`.
- Rule 2: `tests/T16/T16_rev1.md` (frozen design) and `tests/T16/evidence/rev1/`. Descriptive only: no null, findings provisional.
- Signal builder: `analysis/equity_signal.py` (Rule 2's 1/0 from the stored T16 rev1 decisions).
