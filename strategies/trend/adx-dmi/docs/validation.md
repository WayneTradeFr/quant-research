# My validation notes

## Protocol

1. **Reference** with the classic ADX/DMI rules (entry ADX > 25 rising, DI gap of 5, stop 1.5 ATR). Net +397,000 USD over 2016-2026, profit factor 1.11, drawdown of about 22%.
2. **Grid optimization** over 2016-2022 (ADX entry, ADX exit, stop multiple, Chandelier multiple), `OnTester` criterion: Sharpe × √(number of trades) / (1 + equity drawdown % / 10), with a minimum of 100 trades and a profit factor > 1.
3. **Forward test** over 2023 and after, parameters frozen.
4. **Plateau check**: I favour zones where neighbouring values give close scores, never an isolated peak.
5. **Ablation** of each risk filter, in IS and in OOS.

## Findings

### Parameter landscape
- Chandelier multiple: flat between 1.5 and 3.0 on both periods, so I set it to 2.5.
- Stop multiple: wider stops lower both profit and drawdown (a risk setting rather than a change of edge).
- ADX entry: IS peak at 30 (neighbours 28 and 32 much weaker) that did not survive the forward test, where 38-40 looked better. No stable plateau: I chose a low threshold (20) for volume, and I manage drawdown through risk per trade.

### Hour analysis
- Stops concentrate between 15:00 and 17:00 (server time, American session): positions I open in the morning get stopped by American volatility, while winners exit at night. Part of the effect is mechanical (selection effect) and does not prove that the American session causes the losses.
- Entries between 13:00 and 17:00 were profitable on both periods: blocking them would have removed profit without reducing drawdown. I did not retain hour filters.

### Ablation (risk filters disabled cumulatively)

| Test | IS profit / balance drawdown | OOS profit / balance drawdown |
|---|---|---|
| Base | +391k / 15.5% | +68k / 15.8% |
| Without risk reduction in drawdown | +836k / 26.1% | +135k / 26.5% |
| + without daily cap | +824k / 26.1% | +130k / 26.5% |
| + without volatility filter | +821k / 26.2% | +130k / 26.5% |
| + without break-even | +780k / 27.5% | +143k / 26.5% |
| + without session filter | +326k / 34.1% | +108k / 30.2% |

My reading: the volatility filter never triggered in OOS (identical result), break-even is neutral, the daily cap helps slightly, and the session filter is the only one that changes quality (profit factor and Sharpe) and not only the risk level. Disabling the drawdown risk reduction roughly doubles profit (IS +391k → +836k, OOS +68k → +135k) while balance drawdown rises by a factor of about 1.68 (15.5% → 26.1% in IS, 15.8% → 26.5% in OOS): it behaves like higher risk per trade, not like a better strategy.

> Note on the ablation profits: my IS and OOS figures above do not sum to the full-period profit in the README (+695,368 USD at 1% risk). The IS figure (+391k) matches the balance reached at end-2022 in the continuous run, while the OOS figure (+68k) is consistent with a run restarted from a fresh deposit rather than continuing from the IS balance. I have not verified or recorded the deposit used for these ablation runs, so I flag this instead of asserting it: do not add the IS and OOS ablation profits together.

### OOS degradation
Normalized by balance, annualized return is about 25% over 2016-2022 against about 13.5% since 2023 (profit factor 1.30 against 1.19). My expectations should rest on the OOS figures.

## My next steps
- Run the same parameters on another data feed or on the MGC contract with real commissions.
- Stability test: shift each key parameter by one step and check stability.

I already ran the real-time demo trial: I removed the EA from demo on December 23, 2026 (see the live demo outcome in the README), so it is no longer a next step.

## Note on risk levels
I obtained the optimization and ablation figures above at 1% risk per trade. My final README runs compare 0.5%, 1% and 1.5%: profit and drawdown rise with risk, profit factor stays between 1.18 and 1.20.
