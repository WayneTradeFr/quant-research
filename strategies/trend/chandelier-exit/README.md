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
