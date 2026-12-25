# SuperTrend + pullback entry — XAUUSD M30

A trend-following strategy based on the SuperTrend (ATR), with a DEMA trend filter, a bounce entry after the flip, and pyramiding on pullbacks. I coded it in MQL5.

> **Summary** — I tested this SuperTrend trend follower on XAUUSD M30 with a DEMA(250) trend filter, pullback entry after the flip and pyramiding on pullbacks, over 2016-2026: 1,795 signals (2,793 positions incl. adds), profit factor 1.24, Sharpe 1.24, max balance drawdown 21%. My IS (2016-2021) and OOS (2022-2026) results are consistent (PF 1.30 vs 1.28, CAGR 9.4% vs 10.8%). **Main caveats: my returns are concentrated in 2020-2021 and 2023-2026 (flat 2016-2019), 10 signals make 72% of the profit, and pyramiding raises net profit by 40% but max drawdown by 80%: it behaves like leverage.**

## My idea

The SuperTrend follows a dynamic line based on ATR; a "flip" signals a trend change. Like any trend follower, I lose often (~32% winning signals) but capture a few large moves: average gain 889 USD against average loss 427 USD per position.

## Logic (tested version, v3.40)

- **Signal**: SuperTrend (ATR 25, multiplier 3.0, source = close) on **M30**. A flip closes my opposite position (stop-and-reverse).
- **Trend filter**: DEMA 250 (longs above, shorts below).
- **Pullback entry**: after a flip, I do not enter right away. I wait for a 0.5 × ATR bounce from the flip extreme, then an M5 resumption candle in the flip direction. Cancelled if price closes beyond the SuperTrend line, or after 12 M30 bars.
- **Stop**: the SuperTrend line itself, ratcheted up (never backwards). No take profit.
- **Sizing**: 0.5% of balance per trade, calculated on the distance to the stop. Since risk is in % of balance, **dollar gains grow mechanically with capital** (see returns in %).
- **Pyramiding on pullback**: up to 3 adds at 0.25% risk, only if the trade has already gained 2R, a 0.5 × ATR pullback has occurred, then a resumption candle, and the stop is at least at the entry point.
- **Available but disabled options**: ER/ADX filter, simple M5 entry, linear regression, re-entry, range pause, risk reduction in drawdown.

Exact inputs: [`SuperTrend_M30_tested.set`](SuperTrend_M30_tested.set). Code: [`SuperTrend_ER_EA_v3.mq5`](SuperTrend_ER_EA_v3.mq5).

> Note: some default inputs in my code (ER, ADX, regression length) differ from the tested `.set`; they have no effect since those filters are disabled.

## My test protocol

- I optimized in **IS 2016-2021** (end of 2021 included), validated in **OOS 2022-today**, then tested over the full period (2016-02-08 → 2026-10-23).
- Data: IC Markets (EU) Demo, XAUUSD, 87% history quality. Executions in the report only appear at seconds 0, 20, 40 and 59: the ticks are synthetic (generated from M1 bars), not real ticks. Initial deposit 100,000 USD, leverage 1:100.
- Hedging account type: each add is a separate position. The MT5 "number of trades" (2,793) counts positions; I count **1,795 signals** (initial entries), including 998 pyramid adds.

## Results

| Metric | Value |
|---|---|
| Final balance | 277,101 USD (net profit +177,101 USD) |
| Signals / positions | 1,795 / 2,793 |
| Profit factor (positions) | 1.24 (signals: 1.29) |
| Sharpe | 1.24 |
| Recovery factor | 4.26 |
| Winning positions | 37.27% (signals: 32.4%) |
| Average gain / average loss (positions) | 889 USD / −427 USD |
| Max drawdown (balance) | 37,864 USD (21.06%) |
| Max drawdown (equity) | 41,593 USD (22.71%) |
| Consecutive losses | up to 16; worst streak in USD: −11,257 USD (12 trades) |
| Average position duration | 15 h 21 |

### IS / OOS

I split at 1 January 2022, by signal closing date.

| Period | Signals | Net profit | Profit factor | Annualized return | Max drawdown (balance) |
|---|---|---|---|---|---|
| IS 2016-2021 | 935 | +69,487 USD | 1.30 | 9.4% | 16.9% |
| OOS 2022-2026 | 860 | +107,614 USD | 1.28 | 10.8% | 18.7% |

The profit factor and annualized return are close between IS and OOS, which is encouraging.

### Annual return

![Annual return](annual_returns.svg)

![Balance curve](equity.svg)

## Pyramiding: leverage, not an edge

Comparison of initial positions alone against the total (drawdown calculated on closed trades):

| | Net profit | Max drawdown | Net profit / drawdown |
|---|---|---|---|
| Initial positions alone (1,795) | +126,507 USD | 21,037 USD (14.1%) | 6.0 |
| With pyramiding (2,793 positions) | +177,101 USD | 37,864 USD (21.1%) | 4.7 |

My adds are individually profitable (998 positions, +50,594 USD, PF 1.33), but they raise profit by 40% and drawdown by 80%. The profit/drawdown ratio degrades: pyramiding acts like a rise in risk per trade, not an improvement of my edge. My reference for judging the strategy is therefore the version without pyramiding.

## Costs

- **Swap: −14,111 USD**, about 7% of profit before swap (191,212 USD).
- **Commission: 0 USD** in this test (commission-free account type); to be tested with realistic costs.
- Spread: the broker's spread in the MT5 tester.

## Limitations (read before drawing any conclusion)

1. **Uneven returns over time.** The years 2016 to 2019 are flat (balance of 98,219 USD at end-2019 from 100,000 USD at the start, with 2016 and 2018 negative). My gains come from 2020-2021 (+28.9% and +33.9%) and from 2023-2026. The IS/OOS closeness does not say how the strategy behaves in a trendless gold market.
2. **Gain concentration.** My 10 largest signals represent 72% of net profit. Without them: +48,873 USD. Without the 20 largest: −42,024 USD.
3. **Pyramiding = leverage** (see above): my results with pyramiding are not comparable to those of a constant-risk strategy.
4. **Compounding.** Risk is in % of balance: I compare years in %, not in dollars.
5. **One asset retained.** My tests on other markets were only conclusive on gold and, long only, on the Nasdaq; US500 and DXY lose.
6. **Optimization**: I adjusted ATR, multiplier, DEMA and pullback; I do not yet have a sensitivity map or a walk-forward.
7. **Synthetic ticks.** My exits mostly go through the pending stop placed on the SuperTrend line (ratcheted), so they are little exposed to the overshoot observed on other strategies. I have not, however, measured the effect of tick modelling on the pullback entry (M5 candles) and on the pyramid. See the [AMRM post-mortem](../../../research/amrm-postmortem/README.md) for an example where this kind of effect manufactured the advantage.

## My next steps

- Re-run the test **without pyramiding** (`InpUsePyramid=false`) and publish that report as my reference.
- Build a sensitivity map (ATR period, multiplier, DEMA period).
- Run a rolling walk-forward.
- Test with realistic commissions.
- Re-run on real ticks to confirm the results (waiting on a powerful enough computer).
- Run a "without the N best trades" test and a bootstrap of the trade sequence.
