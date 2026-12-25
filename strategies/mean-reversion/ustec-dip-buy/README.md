# USTEC MR dip-buy — USTEC H1 (M15 variant)

My long-only mean-reversion strategy on the Nasdaq 100 CFD (USTEC), coded in MQL5. **Status: rejected in-sample, never tested out-of-sample.**

> **Summary** — Long-only mean-reversion dip-buy on USTEC (Nasdaq 100 CFD), H1 with an M15 horizon-translated variant, in-sample 2019-2022 only. Both variants lost money after costs: expectancy **−0.0995R per position** (H1: 292 trades, PF 0.764; M15: 317 trades, PF 0.757), below my pre-registered −0.05R rejection gate. Overnight swap cost ≈ −0.05R/trade, but price-only expectancy is still ≈ −0.05R: the mechanic does not pay even before financing. **I rejected it without optimisation; the 2023-2026 out-of-sample was never touched.**

## Idea

My hypothesis: in a daily uptrend with calm volatility, a marked negative deviation from the hourly mean reverts — I buy the confirmed dip rather than try to predict a bottom. Long only: the index's positive drift makes short mean reversion structurally hostile.

## Logic (tested version)

- **Filters**: D1 close > D1 SMA(100); ATR(14)/ATR(120) ≤ 1.5 (calm volatility regime).
- **Signal**: z-score (close − SMA24)/standard deviation24 ≤ −1.8, decided on a closed bar.
- **Entry**: buy stop at the signal bar's high, valid for 1 bar.
- **Exit**: return to the SMA24, or time exit after 24 bars, or stop at 2.0×ATR(14). No TP.
- **Sizing**: 0.5% equity risk, lots capped at 5, combined symbol risk ≤ 1.5%. One position only.
- **M15 variant**: the same horizons translated (96-bar mean, stop/sizing on H1 ATR, session filter, gap cap) — not an optimisation.

I have not published the code or the `.set` file in this repository at this stage; the determining parameters are above.

## Test protocol

- **IS from 2019-01-01 to 2022-12-31**, run 0 with default parameters, no optimisation before run 0.
- **Rejection threshold written before the results**: IS expectancy ≤ −0.05R → family rejected.
- OOS 2023-2026 reserved for a single pass if the IS criteria were met (expectancy ≥ +0.10R, PF ≥ 1.20, ≥ 100 trades, positive without the 10 best). Not reached, OOS intact.
- Data: IC Markets (EU) Demo, USTEC, real ticks, 99% history quality. Initial deposit 100,000 USD, 1:100 leverage. Commission 0 in the tester (index CFD); real swap.

## Results (IS 2019-2022)

| Metric | H1 (run 0) | M15 (translated horizons) |
|---|---|---|
| Positions | 292 (longs only) | 317 (longs only) |
| Net profit | −10,705 USD | −13,123 USD |
| Profit factor | 0.764 | 0.757 |
| Expectancy per position | −0.0995R | −0.0995R |
| Winning positions | 50.7% | 48.9% |
| Average win / average loss | 234 USD / −315 USD | 264 USD / −333 USD |
| Total swap | −4,011 USD | −6,529 USD |

### By year (H1, net of swap)

![Annual P&L](annual_pnl.svg)

| Year | Positions | Net profit |
|---|---|---|
| 2019 | 98 | −2,275 USD |
| 2020 | 71 | +2,715 USD |
| 2021 | 103 | −7,738 USD |
| 2022 | 20 | −3,407 USD |

## Costs

- **Swap: −4,011 USD (H1) and −6,529 USD (M15)**, i.e. about −0.05R per trade: on an index CFD, holding overnight costs money, and my 24-bar time exit guarantees paying it often.
- **Commission: 0 USD** in the tester. Spread: the broker's, already in the execution prices.
- Swap does not explain everything: the "price only" expectancy stays ≈ −0.05R. Even free to hold, the mechanic does not make money.

## Verdict

**Rejected at my pre-written gate** (−0.0995R < −0.05R on both variants), with no rescue optimisation and without touching the OOS. The lesson I kept for the following families: design USTEC strategies that close before the close, with zero swap by construction.

## Limitations (read before drawing any conclusion)

1. **IS only**: the result says "no edge demonstrated over 2019-2022 with this mechanic", not "no mean reversion works on USTEC".
2. **Truncated 2022 sample**: only 20-22 trades that year; my D1 trend filter switches the strategy off in a bear market — that is intended, but the year most hostile to dip-buying is under-represented.
3. **One broker, one feed**; real execution costs are probably worse than in the tester.
4. Code and `.set` not published: exact reproduction is impossible from this repository alone.
