# USTEC Session Range Breakout — USTEC M15

My session range breakout strategy on the Nasdaq 100 CFD (USTEC), one EA with two windows, coded in MQL5. **Status: rejected at the ablation stage in-sample, never tested out-of-sample.**

> **Summary** — Session range breakout on USTEC M15, two windows (Asian range broken at the European open; US opening range broken intraday), in-sample 2019-2022 only. Both windows looked profitable (A: 674 trades, PF 1.097, +0.029R; B: 828 trades, PF 1.068, +0.019R) — but a random-direction ablation with identical timing, stops and exits came within **0.02–0.04R** of the real signal, far from my pre-registered 0.10R gap. The profit came from stop geometry and index drift, not from the breakout direction. **I rejected it without optimisation; the 2023-2026 out-of-sample was never touched.**

## Idea

My hypothesis: the range formed during a quiet session breaks in the direction of the next session's flow. Two variants of the same EA, tested with an identical protocol and threshold; I keep whichever survives, or neither. Positions closed within the day: no overnight swap (my lesson from USTEC mean reversion).

## Logic (tested version)

- **Window A — Asian range**: overnight range, stop orders at the bounds armed for the European flow, forced exit before the US cash open.
- **Window B — US ORB**: range of the first 30 minutes of the US cash session (16:30-17:00 server time), stop orders at the bounds valid until 19:00 server time, forced exit at 22:00 server time.
- **Common rules**: buffer at the bounds, range-width filter as a multiple of H1 ATR14, stop on the opposite side of the range, no TP, one trade per day, opposite side cancelled as soon as one side fills.
- **Sizing**: 0.5% equity risk, capped lots, distinct magic numbers and comments per window.
- IC Markets server times (GMT+2, GMT+3 during US DST): US cash open at 16:30 server time all year.

I have not published the code or the `.set` file in this repository at this stage; the determining parameters are above.

## Test protocol

- **IS from 2019-01-01 to 2022-12-31**, run 0 with default parameters for each window.
- **Threshold written before the results**: IS expectancy ≤ −0.05R → variant rejected.
- **Decisive ablation**: random direction (5 seeds), same times, stops and exits. The real breakout must beat the seed average by at least 0.10R.
- OOS 2023-2026 reserved for a single pass if the IS criteria were met. Not reached, OOS intact.
- Data: IC Markets (EU) Demo, USTEC M15, real ticks, 99% history quality. Initial deposit 100,000 USD, 1:100 leverage. Commission 0 in the tester.

Protocol detail for B: the initial width bounds (0.3–2.0×H1 ATR14) filtered out 64% of days — the upper bound was below the observed median ratio (2.25). I recalibrated them on the 5th/95th percentiles of the ratio measured in-sample, **without looking at the PnL** (1.35–3.70), then reran the real run 0. Correcting a filter that makes the test unrepresentative is not optimising; choosing the bound that maximises profit would have been.

## Results (IS 2019-2022, run 0)

| Metric | A — Asian range | B — US ORB (recalibrated bounds) |
|---|---|---|
| Positions | 674 | 828 |
| Net profit | +5,187 USD | +8,328 USD |
| Profit factor | 1.097 | 1.068 |
| Expectancy per position | +0.029R | +0.019R |
| Winning positions | 50.0% | 47.1% |
| Average win / average loss | 174 USD / −158 USD | 335 USD / −280 USD |
| Max drawdown | 3.8% | 6.7% |
| Concentration | −3,733 USD without the 10 best | ≈ 0 without the 5 best |

### Random-direction ablation (5 seeds)

| | Real breakout | Seed average | Gap |
|---|---|---|---|
| A | +7.70 USD/trade | −3.73 USD/trade (−2,060 USD net) | ≈ 0.04R |
| B | +10.06 USD/trade | +2.56 USD/trade (+2,110 USD net) | ≈ 0.02R |

Required criterion: ≥ 0.10R. In window A, two random seeds even beat my real strategy in net terms.

### By year (B, net)

![Annual P&L](annual_pnl.svg)

| Year | A: positions / net | B: positions / net |
|---|---|---|
| 2019 | 166 / +92 USD | 196 / +2,429 USD |
| 2020 | 149 / +654 USD | 198 / +1,255 USD |
| 2021 | 171 / +519 USD | 211 / +3,747 USD |
| 2022 | 188 / +3,922 USD | 223 / +897 USD |

## Costs

- **Swap near zero by construction** (0 USD in A, −31 USD in B): positions closed the same day.
- **Commission: 0 USD** in the tester. Spread: the broker's, already in the execution prices — including at the range bounds, where false breakouts pay the spread twice.

## Verdict

**Rejected at the ablation stage**, despite a PF > 1 and a positive net on both windows. Most of the result comes from the geometry (wide stop, time exit, session times) and from the index's drift over 2019-2022, not from the direction chosen by the breakout. Without the ablation, these variants would have looked "promising" and would have consumed the OOS. No optimisation.

## Limitations (read before drawing any conclusion)

1. **IS only**: "no breakout edge demonstrated over 2019-2022", not proof of a definitive absence.
2. **Strong concentration**: the net disappears without the 5-10 best trades, a fragile profile even before the ablation.
3. **One broker, one feed**; the real spread at the bounds at the US open would probably be worse than in the tester.
4. Code and `.set` not published: exact reproduction is impossible from this repository alone.
