# 100 Gold Strategies, One Frozen Protocol, Zero Survivors

*December 24, 2026. A pre-registered rejection study: I asked an AI for 100 intraday gold (XAUUSD) strategies targeting at least +0.15R net expectancy and 100 trades/year. I backtested and plateau-optimized every strategy under a protocol I froze before I saw any result. None survived.*

> **Verdict: 0/100 passed the gate. I ran no out-of-sample pass, by design.**

## Why this study exists

Asking a language model for “100 strategies at +0.15R” is easy; the model will produce a list. The interesting question is what happens when the list meets a frozen protocol: declared grids, plateau selection instead of peak picking, costs included, a gate written down before the first backtest, and no rescue afterwards.

Claude, to its credit, said upfront that 100 real strategies at +0.15R net on intraday gold do not exist, estimated 0 to 5 could plausibly reach that level, and labelled its own list: 10 `[PLAUSIBLE]`, 35 `[INCERTAIN]`, 55 `[REMPLISSAGE]` (filler). I tested all 100 anyway, labels ignored in selection. The labels turned out to carry almost no information.

## Protocol (frozen before results)

- **Data**: HistData XAUUSD M1 bid, 2018-2022 (in-sample only), resampled M15/H1 per spec. Timestamps converted to an IC Markets-style server clock (GMT+2/+3).
- **Costs**: 0.22 $/oz round trip (raw-spread assumption), 1% risk, results in net R.
- **Conventions**: signal on close, entry next open, SL/TP evaluated on close, hard catastrophe stop at 3×ATR, flat by 23:30 server, one position per strategy, one trade per day unless stated otherwise.
- **Per strategy**: (1) I ran the spec exactly as written; (2) declared grid over 2-3 mechanical parameters (9-27 configurations); (3) plateau choice = centre of the best neighbourhood, never an isolated peak; (4) ON/OFF ablation of the filters in the spec, counted in the configuration total.
- **Gate**: frequency ≥ 100 trades/year, plateau expectancy ≥ +0.10R, t ≥ 2.5, positive neighbours, no single year carrying the profit.
- **My IS/OOS declaration**: I optimized only on **IS 2018-2022**. I would have run at most one OOS pass on 2023-2026, with frozen parameters and **no optimization or retuning on OOS**, only for a plateau passing the IS gate. None passed, so I did not open OOS.
- **Cross-asset**: public documented data (Yahoo 1h) where clean and alignable; otherwise I declared the strategy not cleanly testable, with the reason. No silent proxies.

Configurations swept: **2,057 in total** (214 + 640 + 521 + 682 across four blocks). Spec run possible for **75/100**, plateau computed for **77/100**; 25 were not testable as written (intraday cross-asset data unavailable cleanly, tick volume identically zero in HistData making RVOL impossible, broker spread history absent). The plateau count exceeds the spec-run count because I could compute a plateau for 2 strategies whose spec as written was not runnable; those 2 remain in the “not testable as written” verdict for the spec itself.

## Results

![Predicted vs realized expectancy by label](predicted_vs_realized.svg)

Denominators, declared explicitly: the predicted mean E is over every strategy carrying the label (n = 10 / 35 / 55); the realized spec mean E is over the testable spec runs only, not over the full label. Of the 10 plausibles, 7 were testable as written. Overall, 75 of the 100 specs were runnable as written and 25 were not cleanly testable, so no realized mean in this table has 100, 55, 35 or 10 as its denominator.

| Label | n (list) | Predicted mean E (over n) | Realized spec mean E (testable spec runs only) |
|---|---:|---:|---:|
| PLAUSIBLE (1-10) | 10 | +0.06R | **-0.046R** |
| INCERTAIN (11-45) | 35 | +0.02R | **-0.035R** |
| REMPLISSAGE (46-100) | 55 | -0.022R | **-0.075R** |

The “plausible” strategies performed no better than the “uncertain” ones. Only 2 of the 7 testable plausibles were positive as written (noise-band momentum +0.034R, carried by 2020; multi-horizon trend +0.086R at t = 0.65). None of the four testable members of Claude’s own top 5 was tradable. Realized frequencies were often far below the announced trade counts: the conditions in several specs were quasi-incompatible.

Full per-strategy numbers: [results.csv](results.csv).

![Plateau frequency vs t-statistic](plateau_scatter.svg)

## The temptations, and why I rejected them

Four plateaus look exciting in isolation:

| # | Plateau E | t | Trades/year |
|---|---:|---:|---:|
| 34 | +0.62R | 2.29 | 11 |
| 48 | +0.21R | 1.84 | 39 |
| 42 | +0.15R | 1.91 | 51 |
| 33 | +0.13R | 1.56 | 42 |

With 77 optimized strategies, a maximum t of roughly 2.5 is expected by pure chance under the null. These results do not distinguish themselves from noise, and all four fail the frequency leg of the gate by a wide margin. Selecting them after the fact would be exactly the multiple-testing trap I wrote the protocol to prevent.

## Coherence with my own gold EAs

I ran two gold EAs in live demo, ADX_DMI and EMA_PB. Their clean live samples were inconclusive and I removed both on December 23, 2026 under criteria I had written in advance. That record belongs in their own articles, not here: [ADX/DMI](../../strategies/trend/adx-dmi/README.md) and [EMA pullback](../../strategies/trend/ema-pullback/README.md). The rejection above is coherent with that live experience, reached by an independent route.

## My decision

- **Do not lower the gate after the fact**, and do not open 2023-2026 to “have a look” at the best plateaus. The OOS window stays untouched.
- **Stop generating lists** of price-only M15/H1 gold rules. The same day, two further exercises confirmed the picture: a second 100-strategy list from another model (0 survivors, ≈2,786 configurations) and 70 previously untested mechanisms mined from older AI conversations (0 survivors, 1,465 configurations). In total across the three exercises: 270 ideas and 6,308 configurations (2,057 + 2,786 + 1,465), zero survivors.
- **Only legitimate remainder**: the untested cross-asset ideas (notably #2 COMEX open confirmed by the dollar, #7 gold lagging rates), to be tested only with real DXY/rates data, a frozen spec and no grid. Expectations are low.
- Otherwise, change terrain: H4/D1 horizon, multi-asset trend portfolio, or flow effects on indices, where my two demonstrated mechanisms actually live (BTC trend-following, Nasdaq open retest).

## Contrast

The same protocol machinery retains my BTC trend-following EA. That record also belongs in its own article: [Chandelier Exit (BTCUSD H1)](../../strategies/trend/chandelier-exit/README.md). Same gate, different terrain.

## Limitations

- HistData bid M1 is not a broker feed: no real tick spread, no swap, no slippage beyond the flat 0.22 $/oz cost assumption. This is a pre-screen strong enough to reject, not a validation strong enough to accept.
- Close-only SL/TP evaluation with a 3×ATR catastrophe stop is a modelling convention, not MT5 tick execution.
- Announcement calendars were approximated where an exact historical calendar was not cleanly available.
- 25 strategies could not be tested as written; their verdict is “not testable cleanly”, not “dead”.
- In-sample 2018-2022 includes the 2020 volatility regime, which carries several of the least-bad results.

## Reproducibility

- [protocol.md](protocol.md): the frozen protocol (English summary of the original).
- [results.csv](results.csv): all 100 strategies, predicted E, spec run, plateau, neighbours.
- [scripts/](scripts/): the four block backtest/optimization scripts as run. Raw HistData files are not redistributed; download XAUUSD M1 2018-2022 from HistData to rerun.

## Lesson

A frozen protocol that makes me **reject 100 strategies** demonstrates more competence than a backtest with Sharpe 3. The value of this study is not a strategy; it is the demonstrated refusal to lower the gate, peek at OOS, or promote noise because it ranked first.
