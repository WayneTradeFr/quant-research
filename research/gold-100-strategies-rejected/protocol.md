# Frozen protocol — 100 gold strategies (Claude list), backtest + plateau optimization

I wrote this before seeing the results, December 24, 2026. My instruction to myself: test and optimize every strategy, regardless of its `[PLAUSIBLE]` / `[INCERTAIN]` / `[REMPLISSAGE]` label. The model’s opinion filters nothing. This file is the English summary of my original frozen protocol; the realized configuration count noted under “Multiple testing” was added after the runs, everything else was written before them.

## Data and conventions

- IS 2018-2022, HistData XAUUSD M1 bid resampled M15/H1 per spec. HistData timestamps GMT-5 without DST, converted to UTC then to an IC Markets-style server clock (Europe/Berlin, GMT+2/+3).
- Conventions from the list: signal on close, entry next open, SL/TP evaluated on close, hard catastrophe stop 3×ATR, flat 23:30 server, one position per strategy, one trade per day unless stated otherwise.
- Costs 0.22 $/oz round trip (raw-spread assumption), 1% risk, results in net R.
- Cross-asset: documented public data (Yahoo 1h) where clean and alignable; otherwise I declare the strategy not cleanly testable, with the reason. No silent proxies.
- Announcement calendar: declared approximation where the exact historical calendar is not cleanly available.

## Per strategy

1. I run the spec exactly as written.
2. Declared grid over 2-3 mechanical parameters (thresholds, hours, stop, target), 9-27 configurations, count declared.
3. Plateau choice: centre of neighbourhood, maximum mean of neighbours, never an isolated peak.
4. ON/OFF ablation of the filters present in the spec, counted in the configuration total.

## Gate

Frequency ≥ 100 trades/year, plateau expectancy ≥ +0.10R, t ≥ 2.5, positive neighbours, no single year carrying the bulk of profit. Single OOS 2023-2026 pass only for plateaus passing the gate, identical pre-written criteria, no retuning after OOS.

## Multiple testing

100 strategies × grids: on the order of 1,000-2,700 configurations (2,057 realized, added after the runs). Under the null, the best plateau mechanically shows a high expectancy (the model itself estimated the best of 100 edgeless strategies at ≈ +0.15R over 500 trades). An isolated survivor is not a demonstrated edge; neighbour/year/OOS coherence is required.

## Comparison

Predicted E (central estimate and interval) vs realized spec run and plateau, by label. Denominators: predicted means over every strategy carrying the label; realized spec means over the testable spec runs only (75 of 100 specs runnable as written, 25 not cleanly testable; plateau computed for 77, including 2 whose spec as written was not runnable).
