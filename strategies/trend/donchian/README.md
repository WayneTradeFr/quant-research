# Donchian TrendFollow — XAUUSD M30

A Donchian-channel breakout trend-following strategy (inspired by the Turtles) that I coded in MQL5.

> **Summary** — I tested this Donchian-channel breakout trend follower on XAUUSD M30 over 2016-2026 (2,569 positions). MT5 profit factor 1.19, Sharpe 0.92, max drawdown 22-24%. My IS (2018-2022) and OOS (2023-2026) results are consistent (PF 1.22 vs 1.21 per position). **Key limitations: my net profit is concentrated in ~10 positions (typical fat-tail trend following), swap costs total -56k USD, and my result depends on the 1R partial exit: without it, max drawdown rises to 48% and Sharpe falls to 0.42. I backtested on synthetic ticks; a real-tick re-test is pending.**

## My idea

Trending markets produce a few very large moves. I accept many small losses (45% winning positions, 11% without the partial exit) to capture those moves: average gain 806 USD against average loss 521 USD per position.

## Logic (tested version)

- **Entry**: I enter on a close outside the 10-bar Donchian channel (fast entry).
- **Exit**: I exit on a close outside the 110-bar channel (slow exit), plus an ATR(14) × 1.0 stop loss as a safety net.
- **Active filter**: channel compression (the 20-bar channel width below the 50th percentile of its last 200 values).
- **Sizing**: base risk of 500 USD per trade (0.5% of my initial capital), modulated by a vol-target (factor bounded between 0.4 and 1.25), so my effective risk per trade is not fixed.
- **Management**: 50% partial exit at 1R, time stop (40 bars, I close if progress is < 0.5R), re-entry rules after a loss, daily risk limits.
- **Available but disabled options**: 3-channel ensemble, slope t-stat, Efficiency Ratio, volatility regime, session, spread, news, HTF EMA, breakeven, trailing.

Exact inputs: [`Donchian_TF_M30_tested.set`](Donchian_TF_M30_tested.set). Code: [`Donchian_TrendFollow_EA.mq5`](Donchian_TrendFollow_EA.mq5).

> Note: the default timeframe value in my code is M15; I ran the test on **M30** (see the `.set`).

## My test protocol

- I optimized in **IS from 2018-01-01 to 2022-12-31**, validated in **OOS from 2023-01-01 to October 2026**, then tested over **2016 - Oct. 2026**.
- Data: IC Markets (EU) Demo, XAUUSD, 87% history quality. Executions in the report only appear at seconds 0, 20, 40 and 59: the ticks are synthetic (generated from M1 bars), not real ticks. Initial deposit 100,000 USD, leverage 1:100.

## Results (2016-01-19 → 2026-10-23)

| Metric | Value |
|---|---|
| Positions (entries) | 2,569 (longs 1,335, shorts 1,234) |
| Closing transactions (partials included) | 3,844 |
| Net profit | +196,646 USD |
| Profit factor | 1.19 (MT5, per transaction); 1.27 per position |
| Sharpe | 0.92 |
| Expectancy per position | +76.5 USD |
| Winning positions | 45.0% |
| Average gain / average loss (per position) | 806 USD / −521 USD |
| Max drawdown (balance) | 56,464 USD (22.43%) |
| Max drawdown (equity) | 61,997 USD (24.10%) |
| Recovery factor | 3.17 |
| Max consecutive losses | 11 positions |
| Average position duration | 18 h 08 |

MetaTrader statistics count each partial exit as a transaction: I recalculated the "per position" figures above from the report's transactions.

### IS / OOS

I split by position closing date.

| Period | Positions | Net profit | Profit factor (per position) |
|---|---|---|---|
| 2016-2017 (outside optimization) | 256 | +51,288 USD | 1.72 |
| IS 2018-2022 | 1,337 | +87,669 USD | 1.22 |
| OOS 2023 - Oct. 2026 | 976 | +57,689 USD | 1.21 |

### By year

![Annual P&L](annual_pnl.svg)

![Balance curve](equity.svg)

## Sensitivity: without the partial exit

Same strategy with `InpUsePartialExit=false` (2016 - Oct. 2026 period, same data):

| | With partial exit (tested version) | Without partial exit |
|---|---|---|
| Net profit | +196,646 USD | +158,810 USD |
| Profit before swap | 253,122 USD | 246,983 USD |
| Swap | −56,476 USD | −88,173 USD |
| Profit factor (per position) | 1.27 | 1.12 |
| Sharpe | 0.92 | 0.42 |
| Max drawdown (balance / equity) | 22.4% / 24.1% | 48.1% / 52.2% |
| Positions | 2,569 | 2,714 |
| Winning positions | 45.0% | 11.2% |
| Average gain / average loss | 806 / −521 USD | 5,002 / −565 USD |
| Max consecutive losses | 11 | 48 (−27,467 USD) |
| 5 largest trades / net profit | 63% | 127% |
| PF IS 2018-2022 / OOS 2023-2026 | 1.22 / 1.21 | 1.10 / 1.09 |
| Year 2023 | −33,342 USD | −75,963 USD |

Removing the partial exit changes profit before swap little (247,000 against 253,000 USD), but doubles the drawdown and halves the Sharpe. The partial exit mainly acts as a risk reducer. Part of its apparent benefit also comes from exit overshoot with synthetic ticks (see limitation 7): my result with real ticks likely sits between the two columns.

## Costs

- **Swap: −56,476 USD** over the period, about 22% of profit before swap (253,122 USD).
- **Commission: 0 USD** in this test (commission-free account type). A commission account would reduce my result; to be tested.
- Spread: the broker's spread in the MT5 tester.

## Limitations (read before drawing any conclusion)

1. **Gain concentration.** My 10 largest positions represent 100.6% of net profit. Without them: −1,255 USD. Without the 20 largest: −115,697 USD. The largest alone weighs 16.5% of the total (January 2020). This is the expected profile of fat-tail trend following, but my edge rests on the frequency of these events. Without the partial exit, it is even clearer: my 5 largest trades make 127% of the profit.
2. **Year 2023: −33,342 USD**, the first year of my OOS period.
3. **Dependence on gold.** 2025 and 2026 (+42,966 USD and +38,786 USD) coincide with a strong uptrend; a trendless regime would degrade my results.
4. **One asset, one backtest.** I have not yet tested other instruments or run a full walk-forward.
5. **Parameter optimization**: the IS/OOS closeness is encouraging, but it does not replace a sensitivity study.
6. **Significant swap**: profitability depends on the broker's financing terms.
7. **Partial-exit overshoot.** My partial exits at +1R are closed at market on the first tick beyond the level. With synthetic ticks, they exit on average at +1.20R (median +1.11R) instead of +1.00R: this overshoot represents about 72,700 USD, i.e. 37% of net profit. My test without the partial exit (section above) gives +158,810 USD but with a 48% drawdown. See the [AMRM post-mortem](../../../research/amrm-postmortem/README.md) for the same effect on another strategy.

## My next steps

- Run a "without the N best trades" test and a bootstrap of the trade sequence.
- Build a sensitivity heatmap of the key parameters (entry/exit periods).
- Run a rolling walk-forward.
- Test with realistic commissions.
- Re-run on real ticks, with and without the partial exit (waiting on a powerful enough computer).
- Apply it to other instruments.
