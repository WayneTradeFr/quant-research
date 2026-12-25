# USTEC VWAP Pullback — USTEC M15

I coded this MQL5 pullback toward the session VWAP in an intraday trend, on the Nasdaq 100 CFD (USTEC). **Status: rejected after out-of-sample validation.**

> **Summary** — I tested a session-VWAP pullback continuation on USTEC M15, with built-in ablations (random direction, no VWAP slope, simple session mean, simplified combination). In-sample 2018-2022 was positive in every directional mode (+0.034R to +0.043R per position, ~200-253 trades/year depending on mode): the first USTEC family here to clear my IS frequency and expectancy gates — but not every gate I wrote, since the gap against random direction (+0.055R) stayed below the ≥ 0.10R I required and the simplified mode failed its ≥ +0.05R criterion. A 5-mode optimisation with forward validation then collapsed out of sample: median OOS expectancy −0.016R to −0.024R in every mode, zero positive OOS passes for the three main modes, IS→OOS correlation −0.32, and random direction did as well as the signal. **Rejected: the IS edge was a 2020-2022 regime edge and does not survive the next regime.**

## Idea

In an established intraday trend, the session VWAP anchored at the US cash open acts as the participants' average execution price. A pullback that approaches the VWAP without losing it, then sets off again in the direction of the trend, would signal that buyers (resp. sellers) are defending that level. A mechanism distinct from the three USTEC families I have already rejected in this repository: dip-buy z-score, session range breakout, last-30 momentum.

## Logic (version I tested)

- **Session VWAP** anchored at 16:30 server time (US cash open 9:30 ET, IC Markets server GMT+2/+3), typical price weighted by tick volume, closed M15 bars. I decide on a closed bar and enter at the next open.
- **Trend**: price on the right side of the VWAP and VWAP slope over 4 bars in the same direction.
- **Held pullback**: the previous bar approaches the VWAP to within 0.25×ATR14(M15) without closing on the other side; **resumption**: close beyond the extreme of the pullback bar, in the trend direction.
- **Bounds**: no entry if price is more than 1.5×ATR from the VWAP; entries 17:30-21:15 server time, max 2/day, 4-bar cooldown, one position at a time.
- **Exits**: stop beyond the pullback extreme, distance bounded to [0.8 ; 2.0]×ATR14(M15), TP 1.6R, SL and TP as pending orders, forced flat at 22:55 server time, never overnight by intention.
- **Sizing**: nominal risk 0.5% of equity, 5-lot cap (cap binding on 94-95% of trades, see Limits).
- **Built-in ablations** (`InpMode`): 0 = full; 1 = seeded random direction; 2 = no slope filter; 3 = simple mean of typical prices instead of the volume-weighted VWAP; 4 = simplified combination (no slope + simple mean), added after ablations 2 and 3.

Code and `.set` file not published in this repository at this stage; the determining parameters are above.

## Test protocol

- **IS 2018-01-01 → 2022-12-31**, run 0 with default parameters, then ablations. Gates I wrote before the results: rejection if IS expectancy ≤ −0.05R, < 400 trades, or expectancy without the 10 best ≤ −0.05R; a gap of ≥ 0.10R required against random direction.
- **Optimisation** of the 3 planned parameters (pullback tolerance 0.15-0.40 ATR, distance bound 1.0-2.5 ATR, TP 1.0-2.4R) across the 5 modes, 156 genetic passes, with **forward OOS** (total period 2018.01.01-2026.12.01; the exact forward split date is not recorded in my notes for this article). Declared ambiguity: my notes record "156 genetic passes" without stating whether that is the total across the 5 modes or the count per mode, so I report the pass counts as recorded and do not build any rate on a denominator I cannot verify. My pre-written OOS criteria: expectancy ≥ +0.10R, PF ≥ 1.20, ≥ 100 trades, positive without the 10 best.
- Data: IC Markets (EU) Demo, USTEC M15, real ticks, 99% history quality. Initial deposit 100,000 USD, 1:100 leverage, spread-only account (commission 0).

## IS results (2018-2022, defaults)

| Mode | Positions | Net profit | PF | Max DD | Expectancy |
|---|---|---|---|---|---|
| 0 full | 1,010 | +15,333 USD | 1.141 | 5.65% | +0.0339R |
| 1 random direction (5 seeds, avg.) | ~1,000 | −2,250 USD | ~0.98 | — | −0.0213R |
| 2 no slope | 1,208 | +25,545 USD | 1.188 | 8.38% | +0.0427R |
| 3 simple mean | 1,077 | +19,045 USD | 1.169 | 5.67% | +0.0420R |
| 4 simplified (2+3) | 1,267 | +23,524 USD | 1.166 | 8.63% | +0.0351R |

My IS reading: frequency gates (~200-253 trades/year depending on mode, mode 4 the highest at ~253/year) and expectancy gates passed, still positive without the 10 best. But the gap against random direction (+0.055R) stays below the 0.10R I required, the gaps between modes (~0.008R) are far below the standard error (~0.035R), and mode 4 fails its pre-written criterion (≥ +0.05R). Above all, extreme temporal concentration: 2022 provides 72-89% of the sum of R, 2018-2019 is negative.

### By year (mode 2, the best in IS)

![Annual P&L](annual_pnl.svg)

| Year | Positions | Net profit | Expectancy |
|---|---|---|---|
| 2018 | 240 | −1,621 USD | −0.021R |
| 2019 | 235 | −1,955 USD | −0.103R |
| 2020 | 251 | +8,506 USD | +0.064R |
| 2021 | 236 | +4,632 USD | +0.117R |
| 2022 | 246 | +15,984 USD | +0.151R |

Longs and shorts positive in IS (mode 2: +0.052R / +0.030R): not a simple long drift. Exits: ~48% at the stop (−1R), ~27% at the TP (+1.6R), ~25% on time exit (+0.33R on average).

## OOS results (forward, 5-mode optimisation)

No mode is profitable out of sample. Medians of the 156 recorded passes (see the declared ambiguity on that count in my protocol above): mode 0 −0.024R, mode 2 −0.018R, mode 3 −0.017R, mode 4 −0.016R, random direction −0.016R. Zero positive OOS passes for modes 0, 2 and 3; 3 passes out of 156 recorded as positive in IS and in OOS, 2 of them in random direction. IS→OOS correlation: −0.32. The best IS configurations collapse: mode 0 +0.107R → −0.059R, mode 3 +0.098R → −0.062R, mode 2 +0.073R → −0.012R (OOS PF 0.990). IS optimisation pushes the distance bound small and the TP large, exactly what dies in OOS; the least-bad configurations out of sample have a wide bound and a TP of ~2.0R, without becoming positive.

## Costs

- **Spread**: 1.02 pt on average at entries, average cost **0.032-0.034R per trade**, already in the execution prices — about 45% of the gross IS edge. In quiet years (median stop ~20 pts in 2019 vs ~75 pts in 2022), the same spread weighs 3 to 4 times more in R.
- **Commission**: 0 USD (spread-only account).
- **Swap**: −102 USD (mode 0) / −40 USD (mode 2) instead of 0: 3 trades entered on a December 31, market closed before the flat time, held over the New Year. A documented bug, fix identified, with no effect on the verdict.

## Verdict

**Rejected.** The first USTEC family positive in IS in this repository, and that is precisely what makes it instructive: a clean IS, ablations, a comfortable frequency and frequency/expectancy gates passed — though not my random-direction gap gate — are not enough when the edge is a regime edge (2020-2022: intraday volatility and persistence). Out of sample, my signal does as well as chance. No forward test, no configuration selection on the OOS, no rescue variant.

## Limits (read before any conclusion)

1. **Binding lot cap**: 5 lots on 94-95% of trades, average real risk ~0.21% of equity instead of 0.5%. R (real distance to the stop) stays valid; dollar profits and drawdowns are undersized by a factor of ~2.3 relative to the targeted risk. Mode 2's PF in R is 1.09, against 1.19 in dollars.
2. **CFD tick volume**: the weighted VWAP uses a volume proxy; the mode 3 ablation shows the weighting added nothing in IS.
3. **Genetic optimisation**: 156 sampled passes as recorded (total vs per-mode ambiguity declared in my protocol), not the full grid; the IS peaks are therefore even more suspect than exhaustive-grid maxima.
4. **One broker, one feed**; real spread possibly worse than the tester's, which would worsen an edge that is already negative in OOS.
5. Code and `.set` not published: exact reproduction impossible from this repository alone.
