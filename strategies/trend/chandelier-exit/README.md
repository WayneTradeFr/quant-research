# Chandelier Exit: close-based breakout, ER filter and EMA trend filter, BTCUSD H1

I built this trend-following MQL5 expert advisor around Chuck LeBeau's Chandelier Exit. My entry is a breakout of the highest / lowest closes, in the direction of a long EMA and when the market is directional (Efficiency Ratio). My initial stop and my trailing stop are the Chandelier (highest close − k × ATR), recalculated at every close. In this project I document the IS optimisation, the OOS test, the effect of the two filters and the limits of the result.

> **Summary** — I run a close-based breakout with a Chandelier (ATR) trailing stop on BTCUSD H1, filtered by an Efficiency Ratio and a 300-period EMA trend filter (longs above, shorts below). I tested 2018-Nov 2026 (2,769 positions, 100k USD start, IC Markets demo, synthetic ticks). IS 2018-2022, then OOS 2023-Nov 2026 with frozen parameters; I compare three versions run by run (no filter, ER only, ER + EMA). **Full period: profit factor 1.25, expectancy +0.14R per position (t = 4.4), max balance drawdown 16.3% (equity 18.2%), monthly Sharpe 1.68, correlation with BTC about 0.** **Out-of-sample, ER + EMA beats the other two on expectancy (+0.105R vs +0.075R and +0.052R), drawdown (16.8% vs 20.5% and 29.8%) and annual return (37.7% vs 33.9% and 25.2%)**, and the short side survives (+0.08R vs about 0 without the trend filter). The edge per position still falls out-of-sample (+0.180R to +0.105R, t = 2.3). **The profit is concentrated: the 20 best positions make 90% of the net profit (without them +107k USD), and in the OOS run one position makes 34% of the profit.** Position size is capped at 10 lots on 40% of the positions of the full run. The MT5 buy-and-hold run on the same data returns +335k USD with swap disabled, and about -42k USD once the broker's long swap is applied. Since December 2026 I also run it on a live demo — 26 combined trades at approximately +0.39R expectancy (see my December 2026 update below) — but I still have no real-money track record.

> Research project. Backtest and demo results only, no real-money performance. This is not investment advice.

![Balance and drawdown](docs/equity.svg)

## Logic

My starting point: the original Chandelier Exit (22 bars, 3 ATR) is designed for the daily timeframe. My intraday version started from 10 closes and 2.5 ATR on H1. On BTCUSD, my IS optimisation retains **4 closes and 2.25 ATR**, with a minimum ER threshold of 0.25 (version v2). Version v3 adds an **EMA 300 trend filter**.

| Block | Rule |
|---|---|
| Long entry | Close[1] > highest of the 4 previous closes (bars 2 to 5), ER(10) ≥ 0.25 and Close[1] > EMA(300) |
| Short entry | Symmetric: Close[1] < lowest of the 4 previous closes, ER(10) ≥ 0.25 and Close[1] < EMA(300) |
| Initial stop | Chandelier = highest of the last 4 closes − 2.25 × ATR(14) (symmetric for shorts) |
| Trailing stop | Chandelier recalculated at every close; the stop only ever tightens |
| Break-even | Stop moved to entry + spread when the gain reaches +0.7R (measured on the high / low of the closed bar) |
| Exit on close | Close below the Chandelier (long) or above it (short): I close at the next open. In practice the stop is hit first in 99.9% of cases (see below) |
| Risk | 1% of equity per trade, lots calculated with `OrderCalcProfit` down to the stop, capped at the symbol's max volume |
| Disabled | ADX filter, invalidation exits (broken level, ER, DI, ADX), time stop, give-back, daily loss limit |

The EMA 300 on H1 represents about 12.5 trading days (BTC trades 24 hours a day). One position at a time, long and short allowed. I calculate the signal on the last closed bar and place the order at the open of the next bar.

Exact settings: [`Chandelier_Exit_v3_BTCUSD_H1_ER_EMA300.set`](Chandelier_Exit_v3_BTCUSD_H1_ER_EMA300.set) (v3, my retained setting). The files `Chandelier_Exit_BTCUSD_H1_ER.set` and `_noER.set` reproduce v2 (without the trend filter). Code: [`src/Chandelier_Exit_EA_v3.mq5`](src/Chandelier_Exit_EA_v3.mq5) (v3) and [`src/Chandelier_Exit_EA_v2.mq5`](src/Chandelier_Exit_EA_v2.mq5) (v2).

> The code defaults (10 closes, 2.5 ATR, ADX filter active, invalidation exits) are my research starting points, not my final settings: I use the `.set` files.

## Test protocol

- **Step 1 (v2)**: I optimised the number of closes, the ATR multiplier of the stop and the minimum ER threshold only on **IS 2018-2022**, which gives 4 closes, 2.25 ATR and ER ≥ 0.25. I had not recorded the number of configurations in that historical grid.
- **Step 2 (v3)**: I optimised the trend filter only on **IS 2018-2022** (see below): ER filter on or off × EMA period from 50 to 500 in steps of 50, i.e. **20 configurations**. Criterion: profit factor. I then replayed them on OOS 2023 - Nov. 2026 with no optimisation on the OOS, declaring that this consultation limits how blind the forward test is. My retained choice: **ER on, EMA 300**.
- The other settings (break-even at 0.7R, ADX and invalidation exits disabled, ATR(14), ER(10)) are fixed.
- **Six separate runs for IS / OOS** (base with no filter, v2 with ER, v3 with ER and EMA 300), all with a 100,000 USD deposit: **IS** (2018-2022) and **OOS** (2023 - Nov. 2026, restarting from 100,000 USD, independent of the IS). Plus one **full run** of v3 (2018 - Nov. 2026, the balance compounds over the whole period), which I use for the global statistics. For the full-period and annual comparisons I also use full-period v2 runs (ER only, and without ER for the annual table) on the same deposit and data; those are comparison runs, not part of the six IS/OOS runs.
- IC Markets (EU) Demo (build 6230), BTCUSD H1, 1:100 leverage, 88% history quality, 70,228 bars, 16.55 million ticks over the full period. 99.9% of stop exits fall on seconds that are multiples of 20: the **ticks are synthetic** (generated from M1 bars).
- I recalculate the "per position" statistics (R, expectancy, concentration) from the deals in the reports. The "normalised" profit factor divides each result by the balance at entry, so that recent positions (bigger balance) do not dominate. I calculate annualised return and Sharpe on the monthly balance returns.

## Choosing the trend filter

MT5 profit factor of the 20 passes (step 1 settings unchanged). I first tested a trend filter a posteriori on the v2 positions, then with a real backtest.

| EMA period | IS with ER | IS without ER | OOS with ER | OOS without ER |
|---|---|---|---|---|
| 50 | 1.23 | 1.18 | 1.18 | 1.13 |
| 100 | 1.27 | 1.21 | 1.22 | 1.19 |
| 150 | 1.27 | 1.20 | 1.25 | 1.21 |
| 200 | 1.28 | 1.20 | 1.25 | 1.19 |
| 250 | 1.26 | 1.22 | 1.25 | 1.21 |
| **300** | **1.30** | 1.25 | **1.29** | 1.22 |
| 350 | 1.29 | 1.23 | 1.27 | 1.20 |
| 400 | 1.27 | 1.23 | 1.27 | 1.24 |
| 450 | 1.29 | 1.25 | 1.26 | 1.22 |
| 500 | 1.26 | 1.23 | 1.25 | 1.20 |

- **The ER filter does better in all 20 comparisons** (10 periods, IS and OOS): it stays useful alongside the trend filter.
- **There is a plateau**: from 100 to 500, the IS profit factor with ER stays between 1.26 and 1.30. Only the EMA 50 is clearly weaker. The choice of period therefore matters little; 300 is the best point in IS, and also in OOS (1.29), which must not be read as independent confirmation.
- All 20 passes have a profit factor above 1.12 in OOS, including the worst one (EMA 50, without ER).

## Results: full period

Same deposit, same data; v2 is the same strategy without the trend filter.

| Metric | v3: ER + EMA 300 (retained) | v2: ER only |
|---|---|---|
| Net profit | +1,109,184 USD | +895,745 USD |
| Annualised return (compounded, monthly) | 32.3% | 29.4% |
| Profit factor (MT5) | 1.25 | 1.18 |
| Profit factor normalised by balance at entry | 1.32 | 1.22 |
| Recovery factor | 7.83 | 8.03 |
| Sharpe (MT5, per deal) | 1.53 | 1.06 |
| Monthly Sharpe | 1.68 | 1.46 |
| Max balance drawdown (relative) | 16.3% | 21.9% |
| Max equity drawdown (relative) | 18.2% | 23.3% |
| Positions | 2,769 (about 310 per year) | 3,656 (about 410 per year) |
| Winning positions | 48.6% | 48.5% |
| Winning longs / shorts | 44.6% / 52.8% | 44.5% / 52.5% |
| Average win / average loss (per position) | +1.02R / −0.69R | +0.97R / −0.71R |
| Expectancy per position | +0.140R (+401 USD) | +0.104R (+245 USD) |
| t-stat of expectancy in R | 4.43 | 3.96 |
| Max consecutive losses | 8 positions | 8 positions |
| Longest period below the balance peak | 171 days | 571 days |
| Position duration (median / 90th percentile) | 12.0 h / 37.0 h | 11.9 h / 37.5 h |
| Max position size | 10.0 lots (40% of positions at the cap) | 10.0 lots (32.5% at the cap) |

**How I read it**
- The filter removes 887 positions (24% of entries): net profit rises (+24%) even though there are fewer trades. Expectancy per position goes from +0.104R to +0.140R, and balance drawdown from 21.9% to 16.3%.
- The longest period below the peak goes from 571 days (June 2022 - January 2024) to 171 days (February - August 2021). The deepest v3 drawdown runs from February to May 2021.
- The recovery factor does not improve (7.83 vs 8.03): net profit increased, but drawdown did not fall in the same proportion.

### IS / OOS: three versions compared

Six separate runs, all with a 100,000 USD deposit and the same settings (4 closes, 2.25 ATR, ER ≥ 0.25 when active, break-even at 0.7R). Only the filters change: **base** (no filter), **v2** (+ ER) and **v3** (+ ER and EMA 300). Each run restarts from 100,000 USD: IS and OOS net profits do not add up, and neither do the position counts — the separate v3 runs total 1,383 + 1,354 = 2,737 positions against 2,769 in the full run (the full run split by entry date has 1,386 OOS positions, 32 more than the separate OOS run, which restarts cold in 2023). I use the full run for full-period statistics and the separate runs only to compare versions. Drawdown measured inside each run.

| | Base IS | Base OOS | v2 IS | v2 OOS | v3 IS | v3 OOS |
|---|---|---|---|---|---|---|
| Positions | 2,123 | 2,126 | 1,835 | 1,777 | 1,383 | 1,354 |
| Winning positions | 50.4% | 48.2% | 49.3% | 48.0% | 49.7% | 47.5% |
| Profit factor (MT5) | 1.19 | 1.13 | 1.16 | 1.20 | 1.30 | 1.29 |
| Normalised profit factor | 1.26 | 1.14 | 1.25 | 1.21 | 1.41 | 1.30 |
| Expectancy per position (t-stat) | +0.127R (3.7) | +0.052R (1.6) | +0.136R (3.6) | +0.075R (2.1) | +0.180R (4.1) | +0.105R (2.3) |
| Annualised return | 36.0% | 25.2% | 28.7% | 33.9% | 36.3% | 37.7% |
| Monthly Sharpe | 1.82 | 0.96 | 1.42 | 1.40 | 1.98 | 1.34 |
| Max balance drawdown (relative) | 20.0% | 29.8% | 21.2% | 20.5% | 16.3% | 16.8% |
| Max equity drawdown (relative) | 22.4% | 32.0% | 23.3% | 22.7% | 18.2% | 18.5% |
| Net profit (USD) | +365,475 | +141,151 | +252,432 | +213,846 | +370,904 | +250,350 |
| Longs: expectancy | +0.132R | +0.090R | +0.160R | +0.126R | +0.206R | +0.125R |
| Shorts: expectancy | +0.121R | +0.013R | +0.113R | +0.022R | +0.157R | +0.080R |
| Profit without the 10 best positions | +80,345 | −22,596 | +15,552 | +26,170 | +119,736 | +32,212 |
| Alpha vs BTC, per year (t-stat) | +32.4% (4.0) | +24.3% (1.8) | +27.8% (3.3) | +29.0% (2.5) | +32.1% (4.4) | +31.5% (2.4) |

**How I read it**
- **In OOS, v3 is the best version on almost every criterion**: expectancy +0.105R (vs +0.075R and +0.052R), normalised profit factor 1.30 (vs 1.21 and 1.14), balance drawdown 16.8% (vs 20.5% and 29.8%), return 37.7% (vs 33.9% and 25.2%). Only the monthly Sharpe is a little lower than v2's (1.34 vs 1.40).
- **With no filter at all, the OOS is weak**: expectancy +0.052R (t = 1.6, not significant), 29.8% drawdown and a short side at +0.013R. The starting version is the one that degrades in OOS.
- **The ER filter alone is not convincing in IS**: the profit factor goes from 1.19 to 1.16 and the return from 36.0% to 28.7%. It helps in OOS (25.2% to 33.9%, drawdown 29.8% to 20.5%). The two filters are complementary: at EMA 300, ER takes the IS profit factor from 1.25 to 1.30 (see the grid).
- **Each filter removes positions** (OOS: 2,126, 1,777, 1,354), so significance falls even when expectancy rises.
- **The per-position edge falls in OOS for all three versions**: v3 +0.180R then +0.105R. It stays significant (t = 2.3), but the OOS edge is modest.
- The full v3 run split into IS / OOS by entry date gives close results (OOS: normalised profit factor 1.24, expectancy +0.099R, 1,386 positions), but the OOS annualised return is lower there (27.2%): the balance grows and the 10-lot cap, hit by 40% of positions, constrains risk. The separate runs therefore serve to compare the versions with each other, the full run for the global statistics.

### Annual return (% of start-of-year balance)

![Annual returns](docs/annual_returns.svg)

| Year | v3: ER + EMA 300 | v2: ER only | v2 without ER | BTC buy-and-hold |
|---|---|---|---|---|
| 2018 | +61.9% | +53.0% | +38.7% | −72.2% |
| 2019 | +39.8% | +60.3% | +58.5% | +90.5% |
| 2020 | +56.3% | +35.3% | +57.7% | +304.8% |
| 2021 | +8.8% | +6.7% | +32.8% | +60.0% |
| 2022 | +22.4% | −0.4% | +1.1% | −64.2% |
| 2023 | +7.4% | +19.5% | −7.3% | +156.9% |
| 2024 | +35.0% | +24.4% | +28.9% | +120.5% |
| 2025 | +26.0% | +24.1% | +2.1% | −6.5% |
| 2026 (partial, to Nov. 27) | +40.5% | +53.1% | +70.9% | −31.8% |

v3 is positive in each of the 9 years, the weakest being 2023 (+7.4%), with 2026 a partial year (to Nov. 27). The clearest gain over v2 is 2022 (+22.4% vs −0.4%), a bear-market year where the trend filter removes counter-trend longs. Partial-year 2026 accounts for 31% of v3's net profit (348,759 USD out of 1,109,184).

## Comparison with BTC buy-and-hold

**MT5 reference.** Buy-and-hold run on the same data (BTCUSD H1, 100,000 USD, 2018-01-02 → 2026-11-27): 7.25 BTC bought at 13,500 USD (0.98 leverage at the start), a fixed position never increased, sold at the end of the test at 59,770 USD. I launched this run with swap disabled.

| | v3: ER + EMA 300 | v2: ER only | BTC buy-and-hold (MT5 report) |
|---|---|---|---|
| Net profit | +1,109,184 USD | +895,745 USD | +335,460 USD (+335%) |
| Final balance | 1,209,184 USD | 995,745 USD | 435,460 USD (57,620 USD after theoretical swap) |
| Annualised return | 32.3% | 29.4% | 18.0% (−6.0% after theoretical swap) |
| Max equity drawdown (relative) | 18.2% | 23.3% | 80.3% (56.3% in amount, 516,706 USD) |
| Swap | −94,996 USD | −101,951 USD | 0 USD (swap disabled); −377,840 USD theoretical |
| Net profit after swap | +1,109,184 USD | +895,745 USD | −42,380 USD (theoretical) |

- The two are not comparable in size: my strategy risks 1% of equity on every trade and compounds; buy-and-hold keeps a fixed position. The useful point is the drawdown: BTC loses up to 80% of equity, my strategy 18%.
- **The buy-and-hold in the report pays no swap.** With the symbol's swap (−20% per year of the current price for longs, 5 nights per week, see "Costs"), holding 7.25 BTC for 8.9 years would cost about 377,840 USD: the +335,460 USD profit would become **−42,380 USD** (final balance 57,620 USD, about −6.0% per year). A theoretical calculation, not an MT5 run.

**Monthly statistics.** I calculate them on the M1 closes of BTCUSD (same broker), at the last price of each month, with the report's purchase base (13,500 USD) and without swap. The annualised return (18.2%) is consistent with the MT5 report's (18.0%). The price drawdown measured on M1 closes reaches 81.6%, close to the report's 80.3%.

| | Return/year | Volatility | Sharpe | Max drawdown (monthly) | Correlation with BTC | Beta |
|---|---|---|---|---|---|---|
| BTC, buy-and-hold | 18.2% | 70.3% | 0.57 | 74.7% | 1.00 | 1.00 |
| Chandelier v3 | 32.3% | 17.7% | 1.68 | 14.8% | 0.08 | 0.02 |
| Chandelier v2 (ER only) | 29.4% | 19.1% | 1.46 | 16.7% | −0.02 | −0.01 |

Alpha vs BTC (regression of monthly returns, separate runs):

| | IS 2018-2022: alpha (t-stat) | OOS 2023-2026: alpha (t-stat) | BTC in IS / OOS (return/year, Sharpe) |
|---|---|---|---|
| Base | +32.4%/year (4.0) | +24.3%/year (1.8) | 4.1%, 0.44 / 38.8%, 0.87 |
| v2 (ER only) | +27.8%/year (3.3) | +29.0%/year (2.5) | same |
| v3 (ER + EMA 300) | +32.1%/year (4.4) | +31.5%/year (2.4) | same |

- My strategy is almost uncorrelated with BTC (beta close to 0): it gains in down moves as well as up moves (+61.9% in 2018 when BTC loses 72%).
- **Alpha vs BTC stays significant in OOS for v2 and v3 (t ≈ 2.4 to 2.5)**, but not with no filter (t ≈ 1.8).
- In OOS, v3 does better than BTC on Sharpe (1.34 vs 0.87) and is of the same order on annualised return (37.7% vs 38.8%), with lower volatility.
- I have not run a BTC + strategy blend test.

## Checking the exit artefact

- **99.9% of positions (2,767 out of 2,769) end on the broker stop**; the other two are a market exit on a close signal and the end-of-test close. The "close below the Chandelier" rule is almost never executed: the stop, tightened at every close and moved to break-even, is hit intrabar first. In practice my system is a filtered breakout with an ATR trailing stop plus break-even.
- Losses therefore do not exit at exactly −1R: median −0.78R, and only 17.4% of positions exit at −1R (±0.1). 23.4% of positions exit at ±0.1R (break-even).
- Wins are rare and large: 7.4% of positions exceed +2R, 1.7% exceed +5R.
- The tester's stop fills are idealised: no slippage and no gaps. Live, the tight stops (median distance at entry: 1.7% of price, 10th percentile: 0.8%) would suffer slippage, especially at weekends and on news releases (17% of entries happen on Saturday or Sunday).

## Costs

- **Swap**: −94,996 USD, i.e. 7.9% of profit before swap (−101,951 USD, 10.2% for v2). It is borne only by long positions; it is zero on shorts. It is −22,145 USD for positions entered in IS and −72,852 USD for those entered in OOS, because the balance and the positions grow. Cause: the symbol specification sets a swap of −20% per year of the current price for longs and 0 for shorts. The tester charges it on 5 nights per week (Monday to Friday) even though BTC trades 7 days a week (checked on the v2 longs: 154,471 USD over 7 nights, 101,951 USD charged).
- **Commission: 0 USD** in the test. To be checked against the account type before any conclusion.
- Spread: the tester's (not measured separately).

## Concentration of gains

| | v3 (full period) | v2 (full period) |
|---|---|---|
| Best position / net profit | 11.4% | 13.6% |
| 5 best positions / net profit | 35.0% | 36.7% |
| 10 best positions / net profit | 57.1% | 58.8% |
| 20 best positions / net profit | 90.4% | 98.9% |
| Profit without the 10 best | +475,699 USD | +369,268 USD |
| Profit without the 20 best | +106,562 USD | +9,944 USD |

- The best position is a 10-lot long opened on August 19, 2026 at 64,351 USD and closed on August 21 at 77,100 USD: +126,698 USD, i.e. **+36.3R**, because the initial stop was very tight relative to the move. It is the only position above +20R.
- **In the separate OOS run, concentration is much stronger**: that same position (6.77 lots in that run, +85,774 USD) makes 34% of the OOS profit, the 10 best 87%. Without the 10 best, +32,212 USD remains; without the 20 best, −75,728 USD. Without the single best, the OOS makes +164,575 USD.
- In IS, concentration is also high: the 10 best make 68% of the profit, and without the 20 best the result is negative (−33,228 USD).
- Part of the concentration comes from compounding: in return per position (profit / balance at entry), the 10 best represent 36% of the total over the full period, against 82% in the separate OOS run (small balance, so no compounding to cushion the best position).
- The profile is that of a trend follower: many small losses and small gains, a few very large gains. **The trend filter made the result a little less dependent on the 20 best positions, but not independent of them.**

## What the validation showed

- **The filters improve the OOS step by step**: from base to v3, OOS expectancy goes from +0.052R to +0.075R then +0.105R, and balance drawdown from 29.8% to 20.5% then 16.8%. Over the full period, the trend filter reduces drawdown from 21.9% to 16.3% and the longest underwater period from 571 to 171 days.
- **The short side survives in OOS with the trend filter**: +0.013R (base), +0.022R (v2), +0.080R (v3). That is the main structural gain of the EMA filter.
- **The ER filter alone does not help in IS, but it helps with the EMA**: ER does better in all 20 grid comparisons, so the two filters complement each other.
- **The per-position edge falls in OOS**: +0.180R in IS, +0.105R in OOS (t ≈ 4.1 then 2.3). It stays significant, but the OOS edge is weaker.
- **My retained setting is far from the classic values**: 4 closes on H1 (against 22 originally and 10 at the start of my research). It is a breakout over a few hours, filtered by a 12-day trend.

## Limits

1. **Backtest only for the statistics above**, on synthetic ticks; stops filled with no slippage; commission at 0; significant swap on longs, with the current rate (−20%/year) applied to the whole 2018-2026 period (historical rates may differ). My live demo sample (26 trades, December 2026 update) is separate and small.
2. **Partially recorded optimisation**: I publish the step 2 grid (20 passes) here, but not the step 1 grid (number of closes, ATR multiplier, ER threshold), and I optimised those three parameters **without** the trend filter. The step 2 grid criterion is the profit factor, which ignores drawdown. The break-even settings are not detailed either.
3. **Read the OOS with care**: EMA 300 is also the best forward profit factor of the 20 passes, and I consulted the 20 passes before fixing the setting. The grid plateau limits this risk, but the OOS test is not perfectly virgin.
4. **Extreme concentration**: in OOS, a single position makes 34% of the profit and without the 20 best the result is negative. Over the full period, the 20 best make 90% of net profit, and partial-year 2026 makes 31% of it.
5. **Position size capped at 10 lots**: 40% of positions are at the cap, so real risk is below 0.9% for 35% of positions (5th percentile: 0.33%). The return is not that of a fixed 1% risk. No market-impact model: 10 BTC represent about 600,000 USD of notional.
6. **Drawdown still high**: 16.3% of balance and 18.2% of equity, 8 consecutive losses. To stay under a 10% drawdown limit (prop firm), I would need risk of the order of 0.5% per trade (linear extrapolation, not tested).
7. More than one position in two loses (51.4%), and expectancy per position is small: the slightest extra cost (commission, slippage) eats into it fast.
8. The trend filter adds a parameter and removes 24% of full-period positions (24% in OOS relative to v2): the sample falls, and OOS significance stays modest (t = 2.3).
9. One asset, one period. BTC goes from 13,000 to 60,000 USD with 70% falls: the result depends on a very-high-volatility regime.

## Next steps

- Stability test with the EMA 300 filter active: shift each parameter (number of closes, ATR multiplier, ER threshold) by one step, since I optimised them before the filter.
- Rerun on real ticks and with the account's real commissions.
- Add a slippage model on stops and an explicit size cap.
- Same structure on another asset (ETHUSD, XAUUSD / MGC) to test generalisation.
- Keep the live demo running with my retained set and judge it on the clean (non-intervened) sample as it grows, against criteria written before the results — the demo is already running (see my December 2026 update), it is no longer a step to start.

## Files

```
src/Chandelier_Exit_EA_v3.mq5                  EA v3 (ER + EMA trend filter)
src/Chandelier_Exit_EA_v2.mq5                  EA v2 (without trend filter)
Chandelier_Exit_v3_BTCUSD_H1_ER_EMA300.set     my retained settings (v3)
Chandelier_Exit_BTCUSD_H1_ER.set               v2 with ER filter
Chandelier_Exit_BTCUSD_H1_noER.set             v2 without ER filter
docs/equity.svg                                balance (log scale) and drawdown, v3 and v2
docs/annual_returns.svg / .csv                 annual returns
```

## December 2026 update: plateau, OOS and live demo

The same frozen-protocol machinery used to reject 100 intraday gold strategies ([study](../../../research/gold-100-strategies-rejected/README.md)) I applied to this EA on December 24, 2026:

- **My declared December protocol**: I optimized only on **IS 2018-2022**, sweeping **320 configurations** in the plateau grid. I then ran a single OOS pass on 2023-2026 (2026 partial) with frozen parameters and **no optimization on OOS**.
- **Python replication, IS 2018-2022** (Binance BTCUSDT 1h, 5 bps round-trip spread): default parameters +0.023R (351 trades/year); my own parameter set **+0.050R** (413/year, PF 1.17, positive 5/5 years). The declared 320-configuration grid was **320/320 positive** (median +0.064R); the chosen plateau (period 6, multiplier 2.75, ER 0.30, BE 1.0R) reached **+0.120R** IS. These Python levels are not directly comparable with the MT5 levels above (+0.180R IS for v3): different feed (Binance BTCUSDT vs my IC Markets BTCUSD), different cost model (5 bps round trip vs tester spread/swap/zero commission) and a replication rather than the EA itself — I read the two routes as agreeing on sign and ranking, not on the expectancy level.
- **Single OOS pass 2023-2026**, criteria written before loading the data: plateau **+0.100R** (321/year, PF 1.34, t 2.48), my set **+0.092R** (427/year, PF 1.32, t 2.70), four positive calendar years each (2026 partial), long and short both positive. The IS-to-OOS decay (-17%) is consistent with selection inflation, not fabrication.
- **Broker-feed check (MT5, 2026 only, partial year)**: on my own IC Markets feed the ranking flipped: my set net **$71,406**, PF **1.488**, equity DD 11.97%, vs plateau $44,752, PF 1.408, DD 14.98%. My decision: keep my set on demo; I do not replace a winning forward setting for a +0.008R OOS gap measured on a different feed.
- **Live demo**: combined Chandelier BTC **26 trades, approximately +0.39R expectancy**, the only demonstrated live edge in my demo, with honest caveats: small sample, and two trades (+5.27R, +4.28R) carry much of the net. On December 24, 2026, a trade closed at **+632.06 USD** on its positive trailing stop after floating around +1,300 USD at peak: the trailing mechanism giving back part of the move in exchange for staying in trends.

Same gate, same plateau discipline: intraday gold rules rejected 0/100, BTC trend-following retained. The difference is the terrain, not the leniency of the test.

## December 29, 2026 update: linear-regression filter (P40 and C) and HMM regime filter, BTC only

On December 29, 2026, after a Christmas-range whipsaw sequence on my demo (9 closed BTC trades since December 24, 2 winners, -1,404.33 USD, about -2.81R), I asked a narrower question than "find a new strategy": can a filter cut this EA's false breakouts without killing the frequency that carries its sum of R? I tested two answers on **BTC only** — a linear-regression entry filter and a hidden Markov model (HMM) regime filter. I do not extend either conclusion to Nasdaq or gold here; those are separate per-asset tests.

**Baseline for everything below.** Unless I say otherwise, the baseline is my current weekdays-only demo set, not the v3 EMA300 set documented above: breakout period 4 closes, Chandelier multiplier 2.25, ATR14, ER10 >= 0.25, EMA350, break-even at +0.7R, ADX < 14 exit and 15-bar time stop enabled, no new entries on Saturday/Sunday (open positions still managed over the weekend), 1% risk. Keeping the two baselines distinct matters: the levels below are not comparable with the v3 levels above, only with the same-baseline ablation next to them.

### Linear regression: mechanism

At each H1 signal bar, I fit a linear regression on the last P closes, the window ending at the signal bar, and I enter at the next open, so there is no look-ahead. In the retained "price vs regression" mode, a long entry additionally requires the signal close to sit at least k x ATR14 **above** the regression line's end value; a short requires it at least k x ATR14 **below**. In plain terms, the breakout must already be detached from the recent trend line in the trade direction, not just beyond the last few closes. Exits are unchanged.

### Step 1 — proxy screen, 68 arms

I declared four families before results, periods P in {20, 50, 100, 200} H1: **A** slope normalised by ATR, **B** fit quality R-squared, **C** price vs regression line, **D** a fixed slope + R-squared combination — **68 arms plus baseline**. Data: Binance BTCUSDT 1h spot (proxy, not my IC Markets feed), 5 bps round-trip spread, zero commission, swap excluded. I selected per family on IS 2018-2022 only (frequency >= 150/year, plateau by neighbour-mean sum of R per year), then ran one frozen OOS pass 2023-2026 (2026 partial) per retained family, with no retuning. My declared "pays" bar: IS expectancy at least baseline +0.01R with sum/year at least 90% of baseline, and OOS expectancy at least baseline with sum at least 90% of baseline.

Proxy baseline: IS 311 trades/year, +0.080R, sum +124.9R, DD 15.0R; OOS 323/year, +0.123R, sum +158.3R, DD 15.9R.

| Retained family (proxy) | IS /yr | IS exp. | IS sum | IS DD | OOS /yr | OOS exp. | OOS sum | OOS DD | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| A slope P20, s >= 0 | 241 | +0.137R | +165.3R | 15.9R | 253 | +0.117R | +117.7R | 23.1R | fails OOS |
| B R-squared P100 >= 0.2 | 226 | +0.107R | +120.7R | 10.3R | 229 | +0.168R | +152.6R | 13.9R | passes |
| C price vs line P50 >= 0.5 ATR | 239 | +0.136R | +162.5R | 17.0R | 255 | +0.142R | +143.6R | 14.9R | passes, narrowly |
| D combined P50 | 154 | +0.100R | +77.2R | 16.4R | 159 | +0.190R | +119.9R | 13.5R | fails IS sum |

The cleanest signal was family C coherence: **16/16 arms beat the baseline in both expectancy and sum IS**, across every period and threshold. Family B was coherent only at P100. Slope alone (A) collapsed OOS, and the stacked combination (D) halved frequency. Honest reading on the proxy: **the regression filter paid in quality — expectancy and drawdown — not in sum**; neither passing family beat the baseline OOS sum (+152.6R and +143.6R vs +158.3R). On my sum-of-R-first criterion, that alone did not justify replacing the demo set. It justified a frozen control on my own broker feed, candidate C first (P50, 0.5 ATR), B second.

### Step 2 — my MT5 feed: genetic plateau P40/0.25 vs candidate C P50/0.5

I then ran a genetic optimisation of the regression inputs in MT5 on my IC Markets feed: **243 passes, 166 effective mechanisms** after removing inert-parameter duplicates. I chose the plateau centre on **IS only**, by neighbour-median profit with profit-factor, drawdown and trade-count guardrails. The centre is **P40, threshold 0.25 ATR** — not the IS profit peak P30/0.25, whose neighbours were weaker. Candidate C (P50/0.5) was absent from those passes, so I ran it separately, frozen, on the same feed and split. That gives me two documented versions to compare head-to-head:

- **P40/0.25** — plateau centre from my MT5 genetic optimisation, IS-selected.
- **C P50/0.5** — proxy-selected candidate, stronger filter, documented as the quality/drawdown variant.

MT5 protocol, read from the export headers: Chandelier Exit, BTCUSD H1, IC Markets (EU) Ltd, 50,000 USD deposit, 1:100 leverage, 88% history quality on the long exports, zero commission. Inputs identical IS vs OOS within each version; the only P40-vs-C differences are the regression period (40 vs 50) and threshold (0.25 vs 0.5 ATR). Deals split cleanly at January 1, 2023: IS entries 2018-2022, OOS entries 2023 to December 25, 2026. I recomputed R per position as net price + swap + commission divided by initial risk (|entry - initial stop| x volume).

| Segment | Version | Trades | /yr | Exp. R | Sum R | Win rate | Payoff | DD R | Ex-top10 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| IS 2018-2022 | **P40/0.25** | 1,185 | 238 | **+0.236R** | **+279.4R** | 53.3% | 1.55 | 15.6R | +154.0R |
| IS 2018-2022 | C P50/0.5 | 1,105 | 222 | +0.231R | +255.5R | **54.4%** | 1.48 | **13.3R** | +137.5R |
| IS 2018-2022 | Baseline, no regression | 1,415 | 284 | +0.191R | +269.6R | 50.5% | 1.57 | 15.8R | +140.9R |
| OOS 2023-2026 | **P40/0.25** | 1,048 | 263 | **+0.147R** | **+154.2R** | 49.8% | **1.45** | 19.4R | **+45.0R** |
| OOS 2023-2026 | C P50/0.5 | 993 | 250 | +0.144R | +143.3R | **49.9%** | 1.43 | **17.7R** | +34.0R |
| OOS 2023-2026 | Baseline, no regression | 1,251 | 315 | +0.118R | +147.7R | 48.9% | 1.41 | **16.8R** | +30.2R |

![Linear-regression versions vs baseline: cumulative R and drawdown](docs/linreg_cumulative_r.svg)

![Linear-regression versions vs baseline: annual net R](docs/linreg_annual_r.svg)

On my own feed the ranking is stronger than on the proxy: **P40/0.25 beats the baseline in expectancy and in sum of R, IS and OOS**, despite about 16% fewer trades. C filters harder: better drawdown and IS win rate, but its OOS sum (+143.3R) falls below both P40 (+154.2R) and the baseline (+147.7R). On my sum-first criterion, P40 is the main candidate and C stays the documented secondary, quality-first variant. The price of P40 is a more violent OOS path: DD 19.4R vs 16.8R baseline.

Year detail I keep in view: OOS sum by year for P40 is 2023 +52.6R, 2024 +51.6R, **2025 +0.5R (nearly flat, vs +13.6R baseline)**, 2026 +49.6R; for C, 2025 is -2.3R. There is a regime where this filter costs me. Longs and shorts both stay positive in expectancy OOS for both versions. Costs: zero commission, swap is a drag, not the source — OOS price +164.1R vs swap -9.9R for P40; price +152.7R vs swap -9.5R for C.

**2026 alone (partial year, entries to December 25)** reverses the P40/C order without adding information, because it is the same 2026 subset of the OOS exports above: C 240 trades, +0.221R, sum +53.1R, win rate 53.3%, DD 10.1R; P40 254 trades, +0.195R, sum +49.6R, win rate 51.2%, DD 10.1R; baseline 303 trades, +0.176R, sum +53.2R, DD 12.6R. August 2026 alone carries 54-60% of each variant's annual sum and the ex-top10 is negative for all three: 2026 proves nothing on its own, and switching to C on this already-inspected window would be selecting on the window I just looked at.

**My decision, December 29, 2026: I installed P40/0.25 on my demo, replacing the previous version.** This supersedes my December 24 "keep my set" decision above, on the strength of the same-feed IS + OOS sum advantage, not on the proxy. I judge it on a clean forward sample: 30 clean positions, sum of R and drawdown against criteria written before the results, no retuning of P40 or C on the inspected OOS. C remains documented, not installed.

### HMM regime filter: tested, hard filter rejected

The other candidate answer to the Christmas range was a regime model: only take entries when a hidden Markov model says "trend". I tested it as a hard entry filter on the same weekdays-only baseline, proxy data as in Step 1 (Binance BTCUSDT 1h, 5 bps, swap excluded).

Protocol declared before results: Gaussian HMM, 3 states, on 4h bars; features known at the 4h close (standardised 24h drift, ER10 on 4h closes, log ATR14/price); **expanding annual refit** — the model for year Y is trained only on bars strictly before January 1 of Y; **filtered** probabilities only (forward pass, no smoothing), using the last completed 4h bar before the H1 signal bar, so no leakage. The "trend" state is the one with the highest training-mean ER. Entry allowed if P(trend) >= threshold, declared grid {0.4, 0.5, 0.6, 0.7, 0.8} plus OFF as ablation; selection on IS among thresholds keeping >= 150 trades/year, by neighbour-mean sum of R per year; OOS 2023-2026 frozen. Same "pays" bar as the regression test.

The HMM does find a trend state (mean ER 0.57-0.65 vs 0.18-0.26 for the range state), and the entries it lets through have better IS expectancy (+0.120R to +0.141R vs +0.080R baseline). But that state is rare, and frequency collapses:

| P(trend) threshold (proxy) | IS /yr | IS exp. | IS sum | OOS /yr | OOS exp. | OOS sum | OOS DD |
|---|---:|---:|---:|---:|---:|---:|---:|
| OFF (baseline) | 311 | +0.080R | **+124.9R** | 323 | +0.123R | **+158.3R** | 15.9R |
| 0.4 | 84 | +0.120R | +50.3R | 93 | +0.130R | +48.1R | **10.9R** |
| 0.5 | 83 | +0.120R | +49.5R | 90 | +0.116R | +41.3R | 11.5R |
| 0.6 | 80 | +0.133R | +52.9R | 86 | +0.107R | +36.8R | 10.5R |
| 0.7 | 74 | +0.141R | +52.3R | 84 | +0.075R | +25.1R | 14.8R |
| 0.8 | 71 | +0.132R | +46.6R | 80 | +0.056R | +17.8R | 21.5R |

![HMM hard filter: trades per year and sum of R by threshold](docs/hmm_frequency_sum_r.svg)

No threshold reaches my declared 150 trades/year floor, so IS selection retains nothing; ex-top10 turns negative at every threshold, and tightening the threshold degrades OOS expectancy monotonically (+0.130R at 0.4 down to +0.056R at 0.8) — the signature of a filter selecting the past. The diagnostic explains why: **81% of baseline entries have P(trend) < 0.3, and they win** (+0.077R IS, +0.129R OOS). My breakout + ER >= 0.25 + EMA350 stack is already a regime filter; the slower 4h HMM arrives after it and mostly blocks profitable trades. On the Christmas window itself (descriptive, 3 proxy entries), the HMM would have blocked all three, including the December 24 winner.

**Verdict: I reject the HMM as a hard entry filter; it does not go on the demo.** Two legitimate follow-ups remain untested and would need their own declared protocol: reduced size instead of blocking when P(trend) is low (judged on drawdown/Calmar, not expectancy), and the HMM as a regime tag in my live tracking, without touching entries.

### Limits of this update

1. **The OOS is not virgin.** 2023-2026 had already been inspected in earlier Chandelier work, and the genetic forward window was looked at before the frozen C control. P40 was selected on IS, but I read all OOS figures here as robustness checks, not independent validation. The clean forward sample from the December 29 demo installation is the deciding test.
2. **Multiple testing is declared, not hidden**: 68 regression arms on the proxy, 243 genetic passes (166 effective mechanisms) on MT5, 5 HMM thresholds plus ablation. The defences are plateau/neighbour selection, family coherence (16/16 for price-vs-line IS), and same-feed frozen controls — not a claim that selection inflation is zero.
3. **Proxy and MT5 levels differ** (feed, cost model, swap treatment, weekdays-only baseline vs the v3 EMA300 baseline above). I compare each variant only against its same-route baseline.
4. **Drawdown and concentration remain the cost**: P40 OOS DD 19.4R, top-10 positions are 71% of its OOS sum (ex-top10 still +45.0R), 2025 nearly flat. A better expectancy did not make this a smooth equity curve.
5. BTC only, H1 only, one broker feed for the deciding numbers, 88% history quality on the long MT5 exports. Nothing here transfers automatically to another asset or timeframe.
