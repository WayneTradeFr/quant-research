# EMA Pullback (EMA_PB, XAUUSD)

Trend-pullback expert advisor on gold: entries on pullbacks to a fast EMA in the direction of a higher-timeframe trend, with regime and volatility filters. Long and short are two sides of one EA, not two strategies; the long side was historically the weak one.

## Status: removed from live demo, December 23, 2026

I ran EMA_PB in live demo from November 2026. On December 23, 2026, I recalculated the clean (non-intervened) live sample position by position: **29 clean trades, expectancy -0.047R, profit factor 0.89**, with December alone worse (-0.203R over 17 trades). Against the pre-written pause criteria, I **removed the EA from demo on December 23, 2026**. I kept the code and backtests; I did not keep the demo slot.

## December 24, 2026 deep retest

I declare the protocol explicitly: I optimized only on **IS 2018-2022**, sweeping **256 configurations** in the declared plateau grid, with all-filter ablation and 0.22 $/oz costs. I ran **no OOS pass and no optimization on OOS**, because the IS result did not justify opening the forward window. Comparing default vs my set, I found:

- My "Prime" set is identical to the code defaults; there was no distinct parameterisation of mine.
- In-sample expectancy **+0.003R** over 176 trades/year (t 0.05), sign dependent on the cost assumption, negative in the 2021-2022 subperiod.
- Best plateau only **+0.019R** (t 0.51), recent subperiod still negative.
- A risk bug was found: an equity-drawdown multiplier above 1 increased risk as equity fell, deepening drawdown from 34.9% to 47.7%.

My verdict: no demonstrated edge, no demo return. My December 23 removal is coherent with the backtest evidence.

## Limitations

- Small live sample (29 clean trades): removal is a risk-allocation decision under pre-written criteria, not proof that no variant could ever work.
- HistData-based replication, flat cost assumption; a pre-screen strong enough to reject, not a validation strong enough to accept.

## Related

- [ADX/DMI](../adx-dmi/README.md): the other gold EA removed the same day.
- [100 gold strategies rejection study](../../../research/gold-100-strategies-rejected/README.md): the broader intraday-gold context.
- [Chandelier Exit (BTCUSD H1)](../chandelier-exit/README.md): the mechanism the same protocol retains.
