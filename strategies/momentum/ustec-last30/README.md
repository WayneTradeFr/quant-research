# USTEC Last-30-Minutes Momentum — USTEC M15

My last-half-hour momentum strategy on the Nasdaq 100 CFD (USTEC), coded in MQL5. **Status: rejected in-sample, never tested out-of-sample.**

> **Summary** — Last-30-minutes momentum on USTEC M15 (first-half-hour return sign predicts the last half hour, after Gao, Han, Li, Zhou), in-sample 2019-2022 only. Run 0: 836 positions, PF 0.903, expectancy **−0.062R per position**, below my pre-registered −0.05R rejection gate. 38% of trades exit at the −1R stop while time exits average +0.52R: a 0.5×ATR stop inside a 25-minute window is hit too often for the continuation to pay the closing spread. **I rejected it without optimisation or ablation; the 2023-2026 out-of-sample was never touched.**

## Idea

Intraday literature (Gao, Han, Li, Zhou): the return of the first half hour of the US cash session predicts that of the last half hour, with the same sign — end-of-day rebalancing and index flows executing near the close in the direction of the day's move. Neither mean reversion nor a level breakout: a time-conditional momentum, closed before the close.

## Logic (tested version)

- **Signal**: return of the M15 bars opening at 16:30 and 16:45 server time (US cash open), normalised by H1 ATR14; I only trade if |signal| > 0.25×H1 ATR14.
- **Entry**: 22:30 server time, at market, in the direction of the signal. One trade per day.
- **Exit**: 22:55 server time at market, or stop at 0.5×H1 ATR14. No TP.
- **Sizing**: nominal 0.5% equity risk, lots capped at 5 (a binding cap on every run-0 trade, see Limitations).
- **Filters**: no trading on US holidays and half sessions.
- IC Markets server times (GMT+2, GMT+3 during US DST): US cash open at 16:30 server time all year.

I have not published the code or the `.set` file in this repository at this stage; the determining parameters are above.

## Test protocol

- **IS from 2019-01-01 to 2022-12-31**, run 0 with default parameters.
- **Rejection threshold written before the results**: IS expectancy ≤ −0.05R → family rejected, with no ablation or rescue optimisation.
- OOS 2023-2026 reserved for a single pass if the IS criteria were met (expectancy ≥ +0.10R, PF ≥ 1.20, ≥ 100 trades, positive without the 10 best). Not reached, OOS intact.
- Data: IC Markets (EU) Demo, USTEC M15, real ticks, 99% history quality. Initial deposit 100,000 USD, 1:100 leverage. Commission 0 in the tester; zero swap expected by construction.

## Results (IS 2019-2022, run 0)

| Metric | Value |
|---|---|
| Positions | 836 (444 longs, 392 shorts) |
| Net profit | −4,809 USD |
| Profit factor | 0.903 |
| Expectancy per position | −0.062R |
| Winning positions | 41.5% (payoff 1.27; break-even ≈ 44%) |
| Average win / average loss | 129 USD / −102 USD |
| Max drawdown (balance) | 7,635 USD (7.46%) |
| Stop exits | 319 (38%) at −1R; time exits +0.52R on average |
| Without the 10 best | expectancy −0.102R |

### By year

![Annual P&L](annual_pnl.svg)

| Year | Positions | Net profit | Expectancy |
|---|---|---|---|
| 2019 | 214 | −1,510 USD | −0.135R |
| 2020 | 202 | +3,251 USD | +0.059R |
| 2021 | 214 | −4,589 USD | −0.127R |
| 2022 | 206 | −1,962 USD | −0.035R |

Both sides lose: longs −0.077R, shorts −0.044R. Only 2020 is positive, carried by Covid volatility.

## Costs

- **Swap: 0 USD**, as expected (25-minute holding window, zero overnight).
- **Commission: 0 USD** in the tester. The real cost is the end-of-session spread, already in the execution prices, and it weighs heavily relative to a 25-minute move.

## Verdict

**Rejected at my pre-written gate** (−0.062R < −0.05R). The result is close to zero, and that is exactly the case where I would be tempted to tweak a parameter: the threshold written before the results closed the family in one evening of testing. Notable gap versus the literature: my tested version excludes the overnight gap, which the source paper includes in the signal — the effect documented on US equities does not transpose, in this form, to an index CFD.

## Limitations (read before drawing any conclusion)

1. **IS only**: "no edge demonstrated over 2019-2022 with this mechanic", not a refutation of the effect on the underlying equity market.
2. **Binding lot cap**: 5.0-lot volume on every trade, average real risk ≈ 128 USD (~0.13% of equity, not 0.5%). The R, computed on the real stop distance, stays valid; the dollar drawdown is flattering (sum ≈ −51R over the period).
3. **One broker, one feed**; the real closing spread would probably be worse than in the tester.
4. Code and `.set` not published: exact reproduction is impossible from this repository alone.
