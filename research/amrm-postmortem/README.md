# AMRM: post-mortem of a false edge

> **EN summary** — An XAUUSD H1 trend-pullback EA looked profitable in backtest (PF 1.15, +1.95M USD from 100k). Auditing it showed the edge came from three things: management bugs, then an **asymmetric exit** (winners closed at market after the +1R level was crossed, losers closed by a resting stop). Winners exited at +1.19R on average while losers exited at -1.002R on average. Replacing both exits with resting SL = TP = 1 ATR orders collapsed the result to **PF 1.016, +27.5k USD, 39% drawdown** (expectancy +0.011R per trade, below realistic spread and commission). Lesson: the backtest engine can manufacture an edge that live trading will not deliver.

## Context

I tested an MQL5 EA on XAUUSD, with signals on H1: a trend filter (ADX, moving-average crossover), a pullback towards the Bollinger middle band, and a stop at 1 ATR. Test period: 2016-2026, deposit of 100,000 USD, IC Markets (EU) Demo, risk of 0.5% of the balance per trade.

My first backtest produced unrealistic results (on the order of a billion from 100,000 USD). Here is how my diagnosis unfolded.

## Step 1: position-management bugs (version V1.3)

Rereading my code revealed five problems:

1. The partial exit at +1R repeated on every tick: the position was almost entirely closed at +1R, which amounted to an SL of -1R and a TP of +1R.
2. Risk (1R) was recalculated from the current stop: after the first trailing step, trade management stopped.
3. Re-entry took place intra-bar, immediately after an exit.
4. Position management was switched off outside the session or when a risk limit was reached.
5. Position size was not capped, with compounding over 10 years.

I corrected these points in [`AMRM_Quant_Manhattan_V2_1.mq5`](AMRM_Quant_Manhattan_V2_1.mq5).

## Step 2: the “corrected” edge

| Setting | Net profit | Profit factor | Drawdown (balance) |
|---|---|---|---|
| A. Partial at 1R, remainder closed at 1.5R (via `Trail_ATR_Mult=0`) | +1,112,090 USD | 1.15 | 11.5% |
| B. Partial at 1R, remainder also closed at 1R (`Target2R=1`) | +1,950,255 USD | 1.15 | 12.6% |
| C. SL = TP = 1 ATR, resting orders, no partial | +27,544 USD | 1.016 | 39.0% |

Tightening the target (A to B) increased profit while drawdown also increased, from 11.5% to 12.6%. The profit increase from a tighter target should have alerted me.

## Step 3: my diagnosis

In test B, I expressed every position in multiples of R (the initial risk):

- Losses: exits at **-1.002R** on average (median -1.000R). The stop is a resting order, executed at its level.
- Wins: exits at **+1.19R** on average (median +1.08R, 90th percentile +1.48R). The EA closes at market on the first tick beyond +1R. In the reports, all executions fall on seconds 0, 20, 40 and 59: the ticks are synthetic, generated from M1 bars, and the price “jumps over” the level.
- Expectancy: **+0.111R** per position. With wins capped at +1.0R, it falls to **+0.011R**.

## Step 4: the symmetric test (setting C)

I placed the SL and TP as resting orders, both at 1 ATR, with no partial exit. Both sides therefore execute at their exact level.

- Average wins: +0.993R, median +1.000R. Average losses: -1.002R.
- Measured expectancy: **+0.0112R**, exactly the value predicted by capping (+0.0111R).
- Win rate: 50.8%. Average win 615 USD, average loss -625 USD.
- PF 1.016, Sharpe 0.39, drawdown 39.0%.

![Annual return](annual_returns_compare.svg)

| Year | Market exit (B) | Symmetric orders (C) |
|---|---|---|
| 2016 | +184.2% | +22.8% |
| 2017 | +88.2% | +18.6% |
| 2018 | +18.9% | -4.1% |
| 2019 | +8.4% | -9.7% |
| 2020 | +20.3% | +1.5% |
| 2021 | +34.2% | +9.0% |
| 2022 | +3.4% | -10.5% |
| 2023 | +3.9% | -10.8% |
| 2024 | +10.8% | -5.4% |
| 2025 | +24.1% | +9.7% |
| 2026 | +24.7% | +10.4% |

## Costs: what is still missing

In test C, before swap: +45,809 USD. After swap (-18,265 USD): +27,544 USD. I still have to subtract, over 9,803 entry lots:

- Commission (3.5 USD per lot per side): about 68,600 USD.
- Spread: about 98,000 USD at 0.10 USD, 196,000 USD at 0.20 USD.

The positive expectancy is therefore smaller than the execution costs: after costs, the strategy loses money.

## Conclusion

- **No demonstrated edge** for this strategy on XAUUSD H1 with these rules.
- A backtest can manufacture an edge when entries and exits do not execute symmetrically. A simple check I use: compare the distribution of wins and losses in multiples of R.
- Synthetic ticks amplify this effect for exits monitored tick by tick.
- Robustness test to redo before believing a result: real ticks, full costs, symmetric exits.

## Files

- [`AMRM_Quant_Manhattan_V2_1.mq5`](AMRM_Quant_Manhattan_V2_1.mq5): my corrected code.
- [`set_B_partial_target1R.set`](set_B_partial_target1R.set): setting B above (partial + target at 1R).
- [`set_C_symmetric_SL1_TP1.set`](set_C_symmetric_SL1_TP1.set): setting C above (SL = TP = 1 ATR).

I tested setting A with version V2 of the code (`Trail_ATR_Mult=0`), which predates the V2.1 published here.
