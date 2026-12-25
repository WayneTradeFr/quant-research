# ADX/DMI: close-only trend following, XAUUSD H1

An MQL5 trend-following EA based on the ADX/DMI system. I calculate all signals on the last closed bar and execute them at the open of the next bar. In this project I document my validation: IS optimization, OOS test, ablation of each risk filter, and a comparison of three risk levels per trade.

> **Summary** — I tested this close-only ADX/DMI trend follower on XAUUSD H1 over 2016-2026 (about 2,520 positions, 100k USD start, IC Markets demo, synthetic ticks). Profit factor 1.18-1.20 at 0.5% / 1% / 1.5% risk per trade, expectancy +0.14R per position, max balance drawdown 11% / 21% / 30%. Monthly Sharpe 0.99 / 1.13 / 1.08 vs 0.78 for buy-and-hold gold, correlation with gold about -0.1. **Out-of-sample (2023-2026) my return roughly halves, Sharpe falls to 0.66-0.88 and the alpha is not statistically significant (t about 1); in that window my strategy trails gold's rally (+22.9%/yr).** Ten positions make 45-59% of the profit. I then ran it in live demo from November 2026 and removed it on December 23, 2026 (41 clean trades, expectancy -0.066R; see the live demo outcome below).

> Research project. Backtest results plus the live demo outcome I document below; no real-money performance. This is not investment advice.

![Capital curves](docs/equity_curve.png)

## Logic

| Block | Rule |
|---|---|
| Long entry | ADX > 20, ADX rising over 2 consecutive closes, +DI > -DI + 5 |
| Short entry | Symmetric (-DI > +DI + 5) |
| Initial stop | 1.5 × ATR(14), no fixed take profit |
| Exit 1 | ADX < 15 (trend lost) |
| Exit 2 | DI cross against the position |
| Exit 3 (exhaustion) | Profit > 2.5 ATR and ADX falling over 3 closes: I close 30%, the rest follows a Chandelier (highest close over 10 bars - 2.5 ATR) |
| Break-even | I move the stop to entry (+10 points) when profit reaches 2R |
| Risk | 0.5% / 1% / 1.5% of equity per trade; I calculate size with the tick value (CFD and futures) |
| Risk filters | Risk ×0.5 when equity is more than 5% below its peak; no more entries after a 2% loss in the day |
| Session | Entries between 9:00 and 18:00 (broker server time) |

One position at a time. The stop is a pending order; I decide all other exits at a bar close and execute them at the next open.

Exact settings: [`ADX_DMI_XAUUSD_H1_risk0_5.set`](ADX_DMI_XAUUSD_H1_risk0_5.set), [`..._risk1.set`](ADX_DMI_XAUUSD_H1_risk1.set), [`..._risk1_5.set`](ADX_DMI_XAUUSD_H1_risk1_5.set) (only risk changes). Code: [`src/ADX_DMI_EA.mq5`](src/ADX_DMI_EA.mq5).

> The default values in my code are my research starting points, not my final settings: I use the `.set` files.

## My test protocol

- I state my historical protocol as follows: I optimized in **IS 2016-2022**, then I tested in **OOS 2023 - Oct. 2026** with frozen parameters, with no optimization on the OOS. The OOS is not fully blind (see limitations). I had not recorded the total number of configurations in that historical sweep.
- Full period: 2016-01-01 → 2026-10-29. IC Markets (EU) Demo, XAUUSD H1, 100,000 USD deposit, leverage 1:100, 87% history quality.
- Executions in the report only appear at seconds 0, 20 and 40: the **ticks are synthetic** (generated from M1 bars), not real ticks.

## Results: full period

Same parameters for the three runs, only risk per trade changes. I recalculated the "per position" statistics from the reports' transactions (MetaTrader counts each partial exit as a transaction).

| Metric | 0.5% risk | 1% risk | 1.5% risk |
|---|---|---|---|
| Net profit | +190,803 USD | +695,368 USD | +1,083,470 USD |
| Annualized return (compound) | 10.4% | 21.1% | 25.6% |
| Profit factor | 1.18 | 1.20 | 1.18 |
| Recovery factor | 5.33 | 5.32 | 4.54 |
| Sharpe (MT5, per transaction) | 1.59 | 1.82 | 1.60 |
| Monthly Sharpe (gold: 0.78) | 0.99 | 1.13 | 1.08 |
| Max drawdown (balance / equity) | 11.4% / 13.9% | 20.7% / 22.8% | 29.6% / 32.8% |
| Annualized return / balance drawdown | 0.91 | 1.02 | 0.87 |
| Positions | 2,524 | 2,523 | 2,517 |
| Winning positions | 33.7% | 33.7% | 33.7% |
| Average gain / average loss (per position) | 1,450 / −623 USD | 4,984 / −2,121 USD | 8,434 / −3,643 USD |
| Expectancy per position | +75.6 USD | +275.6 USD | +430.5 USD |
| Expectancy in R (initial risk) | +0.14R | +0.14R | +0.14R |
| Max consecutive losses | 22 positions | 22 positions | 22 positions |
| Average position duration | 12 h 14 | 12 h 14 | 12 h 14 |
| Max position size | 5.6 lots | 17.0 lots | 31.8 lots |

**My reading**
- Profit and drawdown rise with risk, but not exactly proportionally (risk reduction in drawdown, daily cap and lot rounding interact).
- **1% gives the best return/risk profile** on this data (highest Sharpe, best return per drawdown point). This is an observation on a backtest, not a general rule.
- Even at 0.5%, the equity drawdown (13.9%) exceeds the 10% limit typical of a prop firm: I would need about 0.3%.

### IS / OOS

Profit factor normalized by balance at entry, and annualized return calculated on monthly returns.

| | IS 2016-2022: PF / annualized return | OOS 2023-2026: PF / annualized return |
|---|---|---|
| 0.5% risk | 1.26 / 12.7% | 1.15 / 5.9% |
| 1% risk | 1.30 / 25.1% | 1.19 / 13.5% |
| 1.5% risk | 1.24 / 28.7% | 1.21 / 21.0% |

The OOS degrades (annualized return is roughly halved at 1%) but stays positive at every risk level.

### Annual return (% of start-of-year balance)

![Annual returns](docs/yearly_returns.png)

| Year | 0.5% | 1% | 1.5% |
|---|---|---|---|
| 2016 | +19.5% | +23.1% | +19.4% |
| 2017 | +11.3% | +29.3% | +34.0% |
| 2018 | +35.5% | +75.6% | +78.7% |
| 2019 | −0.1% | +4.0% | +8.8% |
| 2020 | +21.0% | +48.0% | +55.4% |
| 2021 | +10.6% | +21.1% | +32.0% |
| 2022 | −3.2% | −6.0% | −10.8% |
| 2023 | +2.8% | +6.0% | +8.8% |
| 2024 | +5.8% | +18.1% | +24.3% |
| 2025 | +8.1% | +23.6% | +37.2% |
| 2026 (to 29 Oct.) | +6.1% | +5.0% | +12.1% |

## Comparison with buy-and-hold gold

Monthly returns, February 2016 - October 2026 (see the [benchmark folder](../../../research/buy-and-hold-benchmark/README.md) for my method).

| | Return/yr | Volatility | Sharpe | Max drawdown (monthly) | Correlation with gold | Beta |
|---|---|---|---|---|---|---|
| Gold, buy-and-hold | 11.7% | 15.7% | 0.78 | 24.1% | 1.00 | 1.00 |
| ADX/DMI 0.5% | 10.2% | 10.4% | 0.99 | 10.3% | −0.12 | −0.08 |
| ADX/DMI 1% | 20.8% | 18.2% | 1.13 | 17.3% | −0.07 | −0.08 |
| ADX/DMI 1.5% | 25.9% | 24.1% | 1.08 | 25.9% | −0.05 | −0.08 |

- Over the full period, my strategy beats gold on Sharpe, with near-zero correlation. A half-gold, half-ADX/DMI at 1% mix gives 17.0%/yr, a 1.42 Sharpe and an 11.8% drawdown (gold alone: 11.7%, 0.78 and 24.1%).
- **By period, the picture is less favourable:**

| | IS 2016-2022: Sharpe / alpha (t-stat) | OOS 2023-2026: Sharpe / alpha (t-stat) | Gold in OOS |
|---|---|---|---|
| 0.5% risk | 1.15 / +14.1%/yr (3.5) | 0.66 / +4.8%/yr (0.9) | 22.9%/yr, Sharpe 1.18 |
| 1% risk | 1.31 / +26.2%/yr (3.8) | 0.80 / +10.7%/yr (1.1) | same |
| 1.5% risk | 1.19 / +30.8%/yr (3.4) | 0.88 / +16.9%/yr (1.3) | same |

Alpha is significant in IS (t-stat 3.4 to 3.8) but **not in OOS** (t-stat about 1): the OOS window counts only 46 months and gold rose strongly there (+22.9%/yr). Over 2023-2026, my strategy does worse than gold on return at every risk level.

## Exit-artefact check

On another strategy ([AMRM post-mortem](../../../research/amrm-postmortem/README.md)), an advantage came from asymmetric exits. Here, my check is clean: losses exit at exactly −1.00R (median, 10th and 50th percentiles) because the stop is a pending order, and I decide gains at the close and execute them at the next open (median gain +1.78R). I have no tick-by-tick market exit.

## Costs

- **Swap**: −14,088 / −46,477 / −70,540 USD, i.e. 6 to 7% of profit before swap.
- **Commission: 0 USD** in the test. With 3.5 USD per lot per side (Raw account), about 25,400 / 77,400 / 125,300 USD on 3,624 / 11,056 / 17,895 entry lots, i.e. 11 to 13% of net profit.
- Spread: the tester's spread (not measured separately).

## Gain concentration

| | 0.5% risk | 1% risk | 1.5% risk |
|---|---|---|---|
| 5 best positions / net profit | 25% | 28% | 35% |
| 10 best positions / net profit | 45% | 49% | 59% |
| Profit without the 10 best | +104,765 USD | +353,315 USD | +446,705 USD |
| Profit without the 20 best | +37,547 USD | +93,866 USD | +3,857 USD |

Less extreme than on my Donchian, but at 1.5% risk my profit rests almost entirely on 20 positions.

## What my validation showed

- **The risk filters add no alpha.** Disabling the drawdown risk reduction roughly doubles profit (IS +391k → +836k, OOS +68k → +135k) while balance drawdown rises by a factor of about 1.68 (15.5% → 26.1% in IS): it is equivalent to raising risk per trade, not a better strategy.
- **The session filter matters most.** Without it, profit factor and Sharpe fall sharply.
- **The ADX entry threshold is not stable.** The IS optimum (30) was an isolated peak that did not hold in OOS; I retained a low threshold (20) for the trade count.
- **I rejected the hour filters**: results change sign from one hour to another and from one period to another (noise).

Details in [`docs/validation.md`](docs/validation.md).

## Limitations

1. **Backtest on synthetic ticks**; commission at 0; significant swap. My live demo outcome is documented below.
2. **Non-blind OOS**: I inspected the 2023-2025 window during exploration. And in OOS, alpha against gold is not statistically significant (t-stat about 1).
3. **Historical configuration count not recorded**: for my original IS 2016-2022 optimization (grid, ablations, hour filters), I did not record the total swept, so overfitting risk is higher than the statistics alone suggest. For my deep retest of 24 December 2026, however, I declare **256 configurations** of plateau grid in IS 2018-2022, with no new OOS.
4. **Long flat phase**: balance stagnates from mid-2021 to end-2023, with maximum drawdown reached in early 2023. I should expect multi-year plateaus.
5. About one position in three wins; losing streaks reach 22 positions.
6. Returns concentrated in certain years (2018, 2020, 2025); 2022 is negative, 2019 and 2023 are weak.
7. **Position sizes**: up to 31.8 lots at 1.5% risk (more than 3,000 ounces), with no cap and no market-impact model.
8. One asset, one period. Gold almost quadrupled over the period.

## My next steps

- Re-run on real ticks (waiting on a powerful enough computer).
- Run the same parameters on another data feed, or on the MGC contract with real commissions.
- Stability test: shift each key parameter by one step.
- Cap position size.

I already ran the real-time demo trial and removed the EA on December 23, 2026 (see below), so it is no longer a next step.

## Files

```
src/ADX_DMI_EA.mq5                    EA (MetaTrader 5)
ADX_DMI_XAUUSD_H1_risk*.set           final settings, three risk levels
docs/validation.md                    methodology, ablation, lessons
docs/equity_curve.png                 balance and drawdown, three risk levels
docs/yearly_returns.png / .csv        annual returns
```


## Live demo outcome (December 2026)

I ran ADX_DMI in live demo from November 2026. On December 23, 2026, I recalculated the clean (non-intervened) live sample position by position: **41 clean trades, expectancy -0.066R**, with December alone worse. Against the pre-written pause criteria (minimum 30 clean trades, expectancy below 0R, profit factor below 1), I **removed the EA from demo on December 23, 2026**. I kept the code and backtests; I did not keep the demo slot.

The sample is small, so this is not proof that no parameter set could ever work. It is what a forward test is for: the live evidence did not support continuing to allocate demo risk, and my decision followed criteria I had written before the results. My same-day deep retest followed the declared protocol: I optimized only on IS 2018-2022, sweeping **256 configurations** in the plateau grid plus all-filter ablations, and I ran no new OOS pass because that window had already been inspected. Comparing default vs my set, I found a real in-sample mechanism (+0.112R plateau) but no basis for a demo return while the live sample is negative.

Related: [EMA pullback](../ema-pullback/README.md) was removed the same day for the same reason; the broader context is the [100 gold strategies rejection study](../../../research/gold-100-strategies-rejected/README.md).
