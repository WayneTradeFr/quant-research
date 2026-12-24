# 100 Gold Strategies, One Frozen Protocol, Zero Survivors

*December 24, 2026. A pre-registered rejection study: an AI was asked for 100 intraday gold (XAUUSD) strategies targeting at least +0.15R net expectancy and 100 trades/year. Every strategy was backtested and plateau-optimized under a protocol frozen before any result was seen. None survived.*

> **Verdict: 0/100 passed the gate. No out-of-sample pass was run, by design.**

## Why this study exists

Asking a language model for "100 strategies at +0.15R" is easy; the model will produce a list. The interesting question is what happens when the list meets a frozen protocol: declared grids, plateau selection instead of peak picking, costs included, a gate written down before the first backtest, and no rescue afterwards.

Claude, to its credit, said upfront that 100 real strategies at +0.15R net on intraday gold do not exist, estimated 0 to 5 could plausibly reach that level, and labelled its own list: 10 `[PLAUSIBLE]`, 35 `[INCERTAIN]`, 55 `[REMPLISSAGE]` (filler). We tested all 100 anyway, labels ignored in selection. The labels turned out to carry almost no information.

## Protocol (frozen before results)

- **Data**: HistData XAUUSD M1 bid, 2018-2022 (in-sample only), resampled M15/H1 per spec. Timestamps converted to an IC Markets-style server clock (GMT+2/+3).
- **Costs**: 0.22 $/oz round trip (raw-spread assumption), 1% risk, results in net R.
- **Conventions**: signal on close, entry next open, SL/TP evaluated on close, hard catastrophe stop at 3×ATR, flat by 23:30 server, one position per strategy.
- **Per strategy**: (1) run the spec exactly as written; (2) declared grid over 2-3 mechanical parameters (9-27 configurations); (3) plateau choice = centre of the best neighbourhood, never an isolated peak; (4) ON/OFF ablation of the filters in the spec, counted in the configuration total.
- **Gate**: frequency ≥ 100 trades/year, plateau expectancy ≥ +0.10R, t ≥ 2.5, positive neighbours, no single year carrying the profit.
- **Out-of-sample**: a single 2023-2026 pass only for plateaus passing the gate, identical criteria, no retuning after OOS.
- **Cross-asset**: public documented data where clean and alignable; otherwise the strategy is declared not cleanly testable, with the reason. No silent proxies.

Total: **≈2,057 configurations** (214 + 640 + 521 + 682 across four blocks). Spec run possible for **75/100**, plateau computed for **77/100**; 25 were not testable as written (intraday cross-asset data unavailable cleanly, tick volume identically zero in HistData making RVOL impossible, broker spread history absent).

## Results

![Predicted vs realized expectancy by label](predicted_vs_realized.svg)

| Label | n | Predicted mean E | Realized spec mean E |
|---|---:|---:|---:|
| PLAUSIBLE (1-10) | 10 | +0.06R | **-0.046R** |
| INCERTAIN (11-45) | 35 | +0.02R | **-0.035R** |
| REMPLISSAGE (46-100) | 55 | -0.022R | **-0.075R** |

The "plausible" strategies performed no better than the "uncertain" ones. Only 2 of the 7 testable plausibles were positive as written (noise-band momentum +0.034R, carried by 2020; multi-horizon trend +0.086R at t = 0.65). None of the four testable members of Claude's own top 5 was tradable. Realized frequencies were often far below the announced trade counts: the conditions in several specs were quasi-incompatible.

Full per-strategy numbers: [results.csv](results.csv).

![Plateau frequency vs t-statistic](plateau_scatter.svg)

## The temptations, and why they were rejected

Four plateaus look exciting in isolation:

| # | Plateau E | t | Trades/year |
|---|---:|---:|---:|
| 34 | +0.62R | 2.29 | 11 |
| 48 | +0.21R | 1.84 | 39 |
| 42 | +0.15R | 1.91 | 51 |
| 33 | +0.13R | 1.56 | 42 |

With 77 optimized strategies, a maximum t of roughly 2.5 is expected by pure chance under the null. These results do not distinguish themselves from noise, and all four fail the frequency leg of the gate by a wide margin. Selecting them after the fact would be exactly the multiple-testing trap the protocol was written to prevent.

## This does not contradict our own gold EAs: they were live, and we removed them

A fair objection: this desk itself ran two gold expert advisors in live demo. If intraday gold rules do not pay their costs, why were they running, and what happened?

They were running because their backtests, at the time, justified a forward test, and forward demo is exactly where a backtest claim goes to be checked. The check failed:

- **ADX_DMI (XAUUSD H1)** and **EMA_PB (XAUUSD)** ran on demo from November 2026. On December 23, 2026, the clean (non-intervened) live samples were recalculated position by position: ADX_DMI **41 clean trades, expectancy -0.066R**; EMA_PB **29 clean trades, expectancy -0.047R, profit factor 0.89**. December alone was worse for both.
- Against the pre-written pause criteria (minimum 30 clean trades, expectancy below 0R, PF below 1), both were **removed from demo on December 23, 2026**. The code and backtests were kept; the demo slot was not.
- Samples are small (41 and 29 clean trades), so this is not proof that no parameter set could ever work. It is, however, exactly what a forward test is for: the live evidence did not support continuing to allocate demo risk, and the decision followed criteria written before the results, not the emotion of a bad month.

So the 100-strategy rejection above is **coherent with our own live experience, not a contradiction of it**. The backtest gate and the live triage reached the same conclusion by two independent routes: public intraday gold rules, ours included, have not demonstrated an edge after costs. Publishing only the rejection of other people's strategies while hiding our own removed EAs would be dishonest; this section exists so the record is complete.

## Desk decision

- **Do not lower the gate after the fact**, and do not open 2023-2026 to "have a look" at the best plateaus. The OOS window stays untouched.
- **Stop generating lists** of price-only M15/H1 gold rules. The same day, two further exercises confirmed the picture: a second 100-strategy list from another model (0 survivors, ≈2,786 configurations) and 70 previously untested mechanisms mined from older AI conversations (0 survivors, 1,465 configurations). Roughly 200 ideas and 4,800 configurations, zero survivors.
- **Only legitimate remainder**: the untested cross-asset ideas (notably #2 COMEX open confirmed by the dollar, #7 gold lagging rates), to be tested only with real DXY/rates data, a frozen spec and no grid. Expectations are low.
- Otherwise, change terrain: H4/D1 horizon, multi-asset trend portfolio, or flow effects on indices, where the desk's two demonstrated mechanisms actually live (BTC trend-following, Nasdaq open retest).

## Contrast: the same protocol retains Chandelier Exit on BTC

This is not an anti-strategy bias. The same frozen-protocol machinery, applied the same day to the desk's BTC trend-following EA (Chandelier Exit, BTC H1), retained it:

- **Python replication, IS 2018-2022** (Binance BTCUSDT 1h, 5 bps round-trip spread): default parameters +0.023R (351 trades/year); the desk's own parameter set **+0.050R** (413/year, PF 1.17, positive 5/5 years). A declared 320-configuration grid was **320/320 positive** (median +0.064R); the chosen plateau (period 6, multiplier 2.75, ER 0.30, BE 1.0R) reached **+0.120R** IS.
- **Single OOS pass 2023-2026**, criteria written before loading the data: plateau **+0.100R** (321/year, PF 1.34, t 2.48), desk set **+0.092R** (427/year, PF 1.32, t 2.70), four positive years each, long and short both positive. Criteria 4/4. The IS→OOS decay (-17%) is consistent with selection inflation, not fabrication.
- **Broker-feed check (MT5, 2026 only)**: on the desk's own IC Markets feed the ranking flipped — desk set net **$71,406**, PF **1.488**, equity DD 11.97%, vs plateau $44,752, PF 1.408, DD 14.98%. Decision: keep the desk set on demo; do not replace a winning forward setting for a +0.008R OOS gap measured on a different feed.
- **Live demo**: combined Chandelier BTC **26 trades, ≈ +0.39R expectancy**, the only demonstrated live edge on the desk — with the honest caveats: small sample, and two trades (+5.27R, +4.28R) carry much of the net. On December 24, 2026, a Chandelier BTC trade closed at **+632.06 USD** on its positive trailing stop after floating around +1,300 USD at peak: the trailing mechanism doing exactly what it is designed to do, giving back part of the move in exchange for staying in trends.

Same gate, same plateau discipline, same refusal to peek: gold intraday rules are rejected 0/100, BTC trend-following is retained. The difference is the terrain — BTC volatility and retail flow versus one of the most arbitraged instruments on earth — not the leniency of the test.

## Limitations

- HistData bid M1 is not a broker feed: no real tick spread, no swap, no slippage beyond the flat 0.22 $/oz cost assumption. This is a pre-screen strong enough to reject, not a validation strong enough to accept.
- Close-only SL/TP evaluation with a 3×ATR catastrophe stop is a modelling convention, not MT5 tick execution.
- Announcement calendars were approximated where an exact historical calendar was not cleanly available.
- 25 strategies could not be tested as written; their verdict is "not testable cleanly", not "dead".
- In-sample 2018-2022 includes the 2020 volatility regime, which carries several of the least-bad results.

## Reproducibility

- [protocol.md](protocol.md): the frozen protocol (English summary of the original).
- [results.csv](results.csv): all 100 strategies, predicted E, spec run, plateau, neighbours.
- [scripts/](scripts/): the four block backtest/optimization scripts as run. Raw HistData files are not redistributed; download XAUUSD M1 2018-2022 from HistData to rerun.

## Lesson

A frozen protocol that makes you **reject 100 strategies** demonstrates more competence than a backtest with Sharpe 3. The value of this study is not a strategy; it is the demonstrated refusal to lower the gate, peek at OOS, or promote noise because it ranked first.
