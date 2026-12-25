# Comparison with gold buy-and-hold

> **EN summary** — I benchmark my published strategies (Donchian, SuperTrend, ADX/DMI) against two buy-and-hold gold references over Feb 2016 – Oct 2026. (1) Gold without carry (unlevered, rebuilt from backtest prices): 11.7%/yr, Sharpe 0.78. (2) **A real MT5 buy-and-hold test on the same IC Markets CFD**: 0.91 lot bought in Jan 2016 and held to Oct 2026 made +79.5% (5.6%/yr, 4.7%/yr on the common window) because **swap cost 187k USD, 70% of the 267k gross gain**, with a 47.7% max equity drawdown (74.6% relative). Against the real CFD benchmark, Donchian, SuperTrend and ADX/DMI all do better. Against gold without carry, none of them beats it on return; on Sharpe, Donchian is slightly higher (0.82 vs 0.78), SuperTrend is equal (0.78), and ADX/DMI is higher over the full period (not out-of-sample). Their main value is diversification (correlation with gold between -0.12 and 0.31): a 50/50 mix of gold and SuperTrend keeps the return (11.3% vs 11.7%) at half the drawdown.

> **Status update (23 Dec. 2026)** — I removed both of my gold EAs, ADX_DMI and EMA_PB, from live demo on December 23, 2026, under criteria I had written in advance (their clean live samples were inconclusive; EMA_PB clean live −0.047R). This benchmark is a backtest comparison over Feb 2016 – Oct 2026; it does not overturn that live decision. Note also that the protocols differ across my articles: this benchmark uses IS 2016-2022 / OOS 2023-2026 for ADX/DMI, whereas my December 2026 studies declare IS 2018-2022 with a single frozen-parameter OOS pass only after the IS gate. Each article declares its own split.

## In short

- **My main reference: the real buy-and-hold of the XAUUSD CFD, tested in MT5** (0.91 lot bought on 18 Jan. 2016 and held until 29 Oct. 2026, same broker and same costs as the strategies): **+79.5% in 10.8 years, i.e. 5.6%/yr**, with **187,176 USD of swap (70% of the gross gain)** and an equity drawdown of **47.7%** (74.6% in relative terms).
- **My three published strategies do better than this buy-and-hold**: 9.9% to 20.8%/yr and 17% to 21% drawdown, versus 4.7%/yr and 72.5% drawdown (Feb. 2016 - Oct. 2026 window).
- **My secondary reference: gold on price alone** (without carry cost, like an ETF), at 11.7%/yr. Donchian and SuperTrend do not beat it on return; on Sharpe, Donchian is slightly higher (0.82 vs 0.78) and SuperTrend is equal (0.78). ADX/DMI beats it on Sharpe over the full period, but not out of sample (2023-2026).
- Their main value: **diversification** (correlation with gold from −0.12 to 0.31).

## Why I made this comparison

I judge a gold strategy against the simplest solution: buy gold and do nothing. Over the period, gold went from about 1,090 to 4,000 USD (×3.7). A strategy that earns less with more work adds nothing if it does not reduce risk or diversify.

There are two ways to “hold gold”: without carry cost (ETF or physical metal, negligible fees), or through the broker’s **CFD**, on which I pay swap every night. My published strategies trade this CFD and therefore pay this swap: their fair reference is the buy-and-hold of the **same CFD**, which I tested for real.

## My method

- Common period: **February 2016 - October 2026**, **monthly** returns (128 months).
- **Gold without carry**: an unlevered long position, which I rebuilt from the transaction prices in the backtests (about 23,000 points, at least 20 per month).
- **Gold CFD (real MT5 test)**: an EA that buys 0.91 lot of XAUUSD on 18 January 2016 at 1,090.43 (about 1× the capital of 100,000 USD) and holds it until 29 October 2026 (close at 4,021.19), on the same broker, the same data quality and the same swap as the strategies. The report contains only the opening and the closing: I rebuilt the monthly curve with the backtest prices and a swap accumulating linearly over time. Check: my reconstruction gives a relative drawdown of 73.2% against 74.63% in the report, and an equity low of 31,300 USD against 29,900 USD.
- Strategies: account balance at month-end (published Donchian M30, SuperTrend M30 and ADX/DMI H1; AMRM with SL = TP, see the [post-mortem](../amrm-postmortem/README.md)).
- Beta and alpha: I regressed each strategy’s monthly returns on gold’s monthly returns.

## Results

### The real buy-and-hold (CFD, MT5 test)

| | MT5 report |
|---|---|
| Period | 18 Jan. 2016 → 29 Oct. 2026 (10.8 years) |
| Position | Purchase of 0.91 lot XAUUSD at 1,090.43, close at 4,021.19 |
| Gross profit (price move) | +266,699 USD |
| **Swap** | **−187,176 USD (70% of gross profit)** |
| Net profit | +79,524 USD (+79.5%, i.e. 5.6%/yr) |
| Max equity drawdown | 160,360 USD (47.7%) |
| Max relative equity drawdown | 74.6% (87,937 USD) |
| Maximum loss from the initial deposit | 70,102 USD (equity of about 29,900 USD) |

The gold price multiplied by 3.7, but carry (swap) absorbs 70% of the gain. Equity falls below the 40,000 USD mark at the end of 2022: with a fixed lot size, real leverage rises as capital melts away, hence the very high volatility (36.6% per year).

| | Final capital (base 100, Feb. 2016) | Annualized return | Volatility | Sharpe | Max drawdown (monthly) | Correlation with gold without carry |
|---|---|---|---|---|---|---|
| Gold without carry | 324 | 11.7% | 15.7% | 0.78 | 24.1% | 1.00 |
| **Gold CFD (real buy-and-hold)** | **162** | **4.7%** | **36.6%** | **0.30** | **72.5%** | 0.92 |
| Donchian | 298 | 10.8% | 13.7% | 0.82 | 20.7% | 0.31 |
| SuperTrend | 273 | 9.9% | 13.1% | 0.78 | 18.8% | 0.06 |
| ADX/DMI, 1% risk | 749 | 20.8% | 18.2% | 1.13 | 17.3% | −0.07 |

(Over the report period, which starts in January 2016, the real buy-and-hold makes 5.6%/yr; 4.7% over the common February 2016 window.)

Swap as a share of profit before swap: **70%** for the CFD buy-and-hold, 22% for Donchian (with partial exit), 7% for SuperTrend, 6% for ADX/DMI. The strategies are in position only part of the time, so they pay far less carry.

### Strategies and gold without carry

| | Final capital (base 100) | Annualized return | Volatility | Sharpe | Max drawdown (monthly) | Correlation with gold |
|---|---|---|---|---|---|---|
| Gold without carry (price alone) | 324 | 11.7% | 15.7% | 0.78 | 24.1% | 1.00 |
| Donchian | 298 | 10.8% | 13.7% | 0.82 | 20.7% | 0.31 |
| SuperTrend | 273 | 9.9% | 13.1% | 0.78 | 18.8% | 0.06 |
| AMRM (SL = TP) | 124 | 2.1% | 10.9% | 0.24 | 37.8% | 0.02 |

| | Beta | Annualized alpha | Alpha t-stat |
|---|---|---|
| Donchian | 0.27 | +7.9% | 1.9 |
| SuperTrend | 0.05 | +9.7% | 2.3 |

### Annual return

| Year | Gold without carry | Gold CFD (rebuilt) | Donchian | SuperTrend | AMRM (SL = TP) |
|---|---|---|---|---|---|
| 2016 | -6.2% | −10.6% | +19.4% | -3.0% | +22.8% |
| 2017 | +12.8% | −4.3% | +27.0% | +5.0% | +18.6% |
| 2018 | -1.8% | −23.0% | +9.6% | -8.6% | -4.1% |
| 2019 | +18.8% | +7.2% | +15.8% | +5.6% | -9.7% |
| 2020 | +24.6% | +23.5% | +16.4% | +28.9% | +1.5% |
| 2021 | -3.5% | −26.8% | +3.9% | +33.9% | +9.0% |
| 2022 | -0.7% | −29.0% | +2.6% | -3.4% | -10.5% |
| 2023 | +13.4% | +12.1% | -14.0% | +17.8% | -10.8% |
| 2024 | +26.5% | +62.5% | +4.5% | +8.4% | -5.4% |
| 2025 | +65.5% | +167.2% | +20.0% | +12.5% | +9.7% |
| 2026 (through Oct.) | -7.3% | −18.5% | +15.0% | +17.9% | +10.4% |

![Normalized capital](equity_comparison.svg)

### Mixes with gold (price alone)

| Portfolio | Annualized return | Sharpe | Max drawdown (monthly) |
|---|---|---|---|
| 100% gold without carry | 11.7% | 0.78 | 24.1% |
| 50% gold + 50% Donchian | 11.6% | 0.99 | 11.2% |
| 50% gold + 50% SuperTrend | 11.3% | 1.07 | 11.6% |
| Donchian + SuperTrend (50/50) | 10.7% | 1.03 | 16.5% |
| One third each: gold, Donchian, SuperTrend | 11.3% | 1.16 | 10.3% |

## Addition: ADX/DMI (three risk levels)

Same method, same period (Feb. 2016 - Oct. 2026). Details in the [strategy README](../../strategies/trend/adx-dmi/README.md).

| | Final capital (base 100) | Annualized return | Volatility | Sharpe | Max drawdown (monthly) | Correlation with gold | Beta |
|---|---|---|---|---|---|---|---|
| Gold without carry (price alone) | 324 | 11.7% | 15.7% | 0.78 | 24.1% | 1.00 | 1.00 |
| ADX/DMI, 0.5% risk | 283 | 10.2% | 10.4% | 0.99 | 10.3% | −0.12 | −0.08 |
| ADX/DMI, 1% risk | 749 | 20.8% | 18.2% | 1.13 | 17.3% | −0.07 | −0.08 |
| ADX/DMI, 1.5% risk | 1,166 | 25.9% | 24.1% | 1.08 | 25.9% | −0.05 | −0.08 |

Correlation of ADX/DMI (1%) with Donchian: 0.23; with SuperTrend: 0.31. Half-gold, half-ADX/DMI at 1% mix: 17.0%/yr, Sharpe 1.42, drawdown 11.8%.

| ADX/DMI | Period | Sharpe | Annualized alpha (t-stat) |
|---|---|---|---|
| 0.5% | IS 2016-2022 / OOS 2023-2026 | 1.15 / 0.66 | +14.1% (3.5) / +4.8% (0.9) |
| 1% | IS 2016-2022 / OOS 2023-2026 | 1.31 / 0.80 | +26.2% (3.8) / +10.7% (1.1) |
| 1.5% | IS 2016-2022 / OOS 2023-2026 | 1.19 / 0.88 | +30.8% (3.4) / +16.9% (1.3) |

Over 2023-2026, gold makes +22.9%/yr with a Sharpe of 1.18: ADX/DMI does worse on return and on Sharpe, and its alpha there is no longer statistically significant.

## My reading

- **Against the real CFD buy-and-hold, all my published strategies do better**: 4.7%/yr and a 72.5% drawdown for the real buy-and-hold, against 9.9% to 20.8%/yr and 17% to 21% drawdown. A large part of the gap comes from the swap they do not pay by holding gold permanently.
- **Against gold without carry, Donchian and SuperTrend do not beat gold on return** (10.8% and 9.9% against 11.7%). On Sharpe, Donchian is slightly higher (0.82 against 0.78) and SuperTrend is equal (0.78 against 0.78). In 2025, a +65.5% year for gold, they make +20.0% and +12.5%.
- **Their value is diversification**: correlation of 0.31 and 0.06 with gold. Mixed in equal parts with gold, they keep almost the same return with about half the drawdown.
- **ADX/DMI is the only one to beat gold clearly on Sharpe over the full period** (0.99 to 1.13 against 0.78), with a slightly negative correlation. This advantage comes mainly from IS; out of sample (2023-2026), it is behind gold. I nevertheless removed ADX_DMI (and EMA_PB) from live demo on December 23, 2026: the clean live sample, not this backtest, decided.
- **AMRM adds nothing**: return of 2.1%, Sharpe of 0.24 and drawdown of 37.8%, consistent with my post-mortem.
- Correlation between Donchian and SuperTrend: 0.21.

## Limitations

1. **Fragile alpha.** The t-stats of 1.9 and 2.3 are marginal over 128 months, and I optimized the parameters over the period: the real alpha is probably lower.
2. **Approximate data.** I rebuilt gold from transaction prices and sampled it monthly: its drawdown is underestimated. For the strategies, the balance counts only closed trades, without unrealized gains or losses.
3. **Costs.** The strategies contain only the tester’s spread and swap (commission at 0). I assume gold without carry is fee-free, which advantages it (an ETF costs about 0.4% per year); gold CFD includes swap.
4. **Tester swap rates.** MetaTrader applies the broker’s current swap rates to the whole history, whereas rates were low until 2021. The CFD buy-and-hold is therefore probably penalized more than in reality in the early years; the strategies, which pay less swap, are penalized less.
5. **Rebuilt CFD buy-and-hold curve.** The MT5 report gives only the opening and the closing: the curve and its monthly statistics are approximations (a gap on the order of 2 points on the relative drawdown).
6. **One asset, one period.** Gold almost quadrupled over the period, which favors buy-and-hold.
7. Synthetic ticks for the backtests (see the strategy READMEs).

## My next steps

- Redo the comparison with historical swap rates, or on real ticks, and with clean daily price data (real gold drawdown).
- Test the mix with weights optimized in walk-forward, not on the full sample.
- Add commission costs to the strategies.
