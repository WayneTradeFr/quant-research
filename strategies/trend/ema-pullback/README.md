# EMA Pullback (EMA_PB): trend pullback on XAUUSD M30 — rejected

I built and ran this MQL5 expert advisor on gold: it enters on a pullback
toward a fast EMA in the direction of the trend, gated by a hidden Markov
regime filter and a higher-timeframe SuperTrend. Long and short are two sides
of one EA, not two strategies.

> **My verdict up front** — I removed EMA_PB from my live demo on
> December 23, 2026: my clean (non-intervened) live sample was 29 trades at
> **−0.047R expectancy, profit factor 0.89**. My deep retest the next day
> agreed: in-sample 2018–2022 expectancy **+0.003R** (176 trades/year,
> t = 0.05), sign dependent on the cost assumption, negative over
> 2021–2022, 34.9% modelled equity drawdown for essentially nothing. The
> best plateau from my declared 256-configuration grid reached only
> **+0.019R** (t = 0.51) at a grid corner, with the recent subperiod still
> negative. No demonstrated edge, no demo return. **Status: rejected.**

> Research project. Backtest and demo results only, no real-money track
> record. This is not investment advice.

![MT5 month-end balance, IS 2018–2022](docs/mt5_balance_monthly.svg)

![MT5 monthly balance return](docs/mt5_monthly_returns.svg)

![MT5 balance drawdown, IS 2018–2022](docs/mt5_drawdown_monthly.svg)

Month-by-month numbers behind the MT5 charts:
[`docs/mt5_monthly_results.csv`](docs/mt5_monthly_results.csv) (60 months,
positions, net USD, sum R, expectancy, balance, drawdown). My Python
replication month-by-month:
[`docs/monthly_results.csv`](docs/monthly_results.csv). Full ablation table:
[`docs/ablation_results.csv`](docs/ablation_results.csv).

## The mechanism I was betting on

Trend continuation after a shallow retracement: in an established trend,
price pulls back toward its fast mean (EMA21) as short-term traders take
profit, then resumes. I enter when the pullback stalls and turns back in the
trend direction, expecting the resumption to pay more than the stop costs.
The regime filters (HMM, SuperTrend H4) were supposed to keep me out of
ranges, where pullback entries get chopped. That was the hypothesis; the
ablation below shows the filters cut trades without adding alpha.

## My specification (code v1.92, my "Prime" set)

| Block | Rule |
|---|---|
| Timeframe | M30 signal, H4 SuperTrend; one position at a time |
| Trend structure | Long: closes above EMA21 above EMA55 (short: symmetric) |
| Pullback trigger | Distance to EMA21 shrinking over 2 closes after starting ≥ 1.5×ATR away; intrabar entry |
| Regime filters | 3-state Gaussian HMM, P(directional regime) ≥ 0.8; SuperTrend H4 (ATR10, ×3) aligned with the trade |
| Stop | 2×ATR(14) M30, broker stop |
| Exits | EMA21 cross on M30 close; break-even at +2R (offset +0.1R) |
| Risk | 1% of balance per position, volatility adjustment, 2% daily loss cap |
| Disabled in my set | Trailing, two-stage partial, EMA55 slope filter, ADX filter, time filter, weekly cap, equity-DD reduction |

**Inventory finding:** my "Prime" set (saved 2026-11-08) is parameter-for-
parameter identical to the code defaults. There was no distinct
parameterisation of mine to defend — default and my set are the same arm,
which I verified numerically.

## My MT5 backtest with my set (primary evidence)

Before any Python replication, here is my own MetaTrader 5 tester export:
IC Markets EU demo, XAUUSD, chart H1 with `TF=30` (M30 signal),
2018-01-01 to 2022-12-31, 100,000 USD deposit, 1:100 leverage, 99% history
quality, 7,060,381 ticks. I recalculated every metric position by position
from my exported deals (2,142 deals, partial exits grouped once), with
R = net profit including swap divided by the initial risk money of the
position.

**Provenance and one declared difference:** this export is my EA-Manager
shadow run (`EMA_Pullback_RM`, run `rmshadow_ema_m1_20261221_a`, manager in
shadow mode so it did not alter orders). Its inputs match my Prime set
except break-even trigger 0.7R / offset 0.2R in the export versus 2.0R /
0.1R in the Prime set file, and an explicit `EntryMode=1`. I therefore
label it "my MT5 export", not "exact Prime set", and I keep the Python
replication of the Prime set below as the second, independent route.

| Metric (MT5, IS 2018–2022) | My export |
|---|---:|
| Positions | 1,071 (214/year) |
| Net profit | +21,601.64 USD |
| Profit factor | 1.036 |
| Win rate | 45.2% (484/1,071) |
| Expectancy | **+0.030R** (sum +31.7R, t = 0.63) |
| Max balance drawdown | 31.39% (53,006.76 USD) |
| Max equity drawdown | 34.28% (60,345.20 USD) |
| Sharpe (tester) | 0.338 |
| Largest winner / loser | +16,779.10 / −1,688.68 USD |

The largest winner alone is +13.48R; without it expectancy falls to
+0.017R, and my top 10 positions sum to 5.7× the total net profit. Swap is
included in these numbers (commission was zero on my spread-only account).

### MT5 year by year (per position, recalculated)

| Year | Positions | Net (USD) | Expectancy | Sum |
|---|---:|---:|---:|---:|
| 2018 | 218 | +1,591 | +0.016R | +3.6R |
| 2019 | 212 | +9,212 | +0.053R | +11.2R |
| 2020 | 198 | +44,702 | +0.191R | +37.8R |
| 2021 | 215 | −10,144 | −0.021R | −4.4R |
| 2022 | 228 | −23,760 | −0.072R | −16.4R |

Long: 576 positions, +0.035R. Short: 495 positions, +0.024R. Same story as
the replication: 2020 carries the sample, 2021–2022 give it back, and
+0.030R at t = 0.63 is far below my +0.10R / t ≥ 2.5 gate. My MT5 export
and my Python replication disagree on level (+0.030R vs +0.003R, 214 vs
176 trades/year — broker ticks, swap, and the break-even difference above)
and agree on the verdict. I read the win-rate gap the same way (45.2% in my
MT5 export vs 31.9% in my Python replication): it is part of that same
declared route difference — broker ticks, swap, break-even trigger and my
intrabar-entry approximation — not independent evidence for or against the
EA, and my verdict rests on expectancy, where both routes agree it is
essentially zero.


## My protocol

- I optimize only on the declared in-sample window, then run at most one
  out-of-sample pass with frozen parameters and **no optimization on OOS**.
- For this study: **IS 2018–2022**, declared grid of **256 configurations**
  (4 parameters × 4 values), plateau chosen by centre-plus-neighbours score,
  never an isolated peak. I did **not** open a new OOS: the 2023+ window and
  the live demo had already been inspected, so it could not act as a virgin
  judge.
- Data: HistData XAUUSD M1 bid 2018–2022 resampled to M30/H4, server time
  approximated as Europe/Athens. Costs: 0.22 $/oz round trip (Raw Spread
  assumption), sensitivity at 0.11 and 0.33 $/oz. Swap absent, declared.
- Python replication of my MQL5 code v1.92, read in full: HMM and SuperTrend
  frozen on closed bars, intrabar entry approximated on M1 closes, EMA21
  exit on close, break-even, intrabar stop. Approximations are declared in
  the limitations; this is a rejection-grade pre-screen, not an acceptance-
  grade validation.

## Python replication, in-sample: my Prime set

![Python month-end equity, IS 2018–2022](docs/equity_monthly.svg)

![Python monthly equity return](docs/monthly_returns.svg)

![Python worst intra-month drawdown](docs/drawdown_monthly.svg)

| Metric | My set (= defaults) | Plateau candidate |
|---|---:|---:|
| Trades | 882 (176/year) | 890 (178/year) |
| Win rate / payoff | 31.9% / 2.15 | 35.3% / 1.93 |
| Expectancy, net | **+0.003R** | **+0.019R** |
| Sum | +2.5R | +16.5R |
| Profit factor | 1.01 | 1.05 |
| Max equity drawdown | 34.9% | 24.7% |
| t-statistic | 0.05 | 0.51 |

Expectancy is statistically zero. The sign depends on my cost assumption:
+0.026R at 0.11 $/oz, **−0.021R at 0.33 $/oz**. The top 10 trades sum to
36× the total — with a near-zero total, that is extreme concentration, not
an edge. Exits: 594 EMA21 exits, 288 stops.

### Year by year (expectancy, R/trade)

| Year | My set | Plateau candidate |
|---|---:|---:|
| 2018 | −0.072R | −0.056R |
| 2019 | +0.041R | +0.061R |
| 2020 | +0.132R | +0.102R |
| 2021 | −0.042R | +0.002R |
| 2022 | −0.039R | −0.011R |
| 2018–2020 | +0.031R | +0.034R |
| 2021–2022 | **−0.040R** | **−0.005R** |

Only 2020 carries anything; the recent subperiod is negative for both arms.
That is degradation, not stability.

### Long vs short

In-sample, my long side made +0.045R (479 trades, PF 1.09) and my short side
lost −0.048R (403 trades, PF 0.91). In my 2026 live demo it was the reverse:
the short side was strong, the long side weak. Regime inversion or sample
noise on both sides — either way, neither side is demonstrated, and I do not
get to keep the side that happened to win in the window I am looking at.

## Ablation: every filter and switch, one at a time

Baseline: 176 trades/year, +0.003R, +2.5R, DD 34.9%, t = 0.05. Full table in
[`docs/ablation_results.csv`](docs/ablation_results.csv).

| Change from my set | Trades/year | Expectancy | Δ expectancy | DD | t |
|---|---:|---:|---:|---:|---:|
| HMM filter OFF | 214 | +0.006R | +0.003R | 35.0% | 0.13 |
| SuperTrend entry filter OFF | 243 | +0.017R | +0.014R | 32.5% | 0.37 |
| MinStartDist OFF | 200 | +0.013R | +0.010R | 31.8% | 0.26 |
| Break-even OFF | 176 | +0.004R | +0.001R | 34.9% | 0.08 |
| Daily cap OFF | 177 | +0.003R | 0.000R | 34.9% | 0.06 |
| Volatility adjustment OFF | 176 | +0.003R | 0.000R | 34.9% | 0.05 |
| Long only | 96 | +0.045R | +0.042R | 24.3% | 0.60 |
| Short only | 81 | −0.048R | −0.050R | 35.6% | −0.61 |
| EMA55 slope filter ON | 104 | +0.016R | +0.013R | 25.6% | 0.22 |
| Trailing ON | 185 | +0.017R | +0.014R | 32.6% | 0.34 |
| Close entry instead of intrabar | 153 | +0.023R | +0.020R | 34.7% | 0.39 |
| PullbackBars = 3 | 119 | +0.026R | +0.023R | 26.5% | 0.39 |
| Two-stage partial ON | 187 | −0.009R | −0.012R | 28.5% | −0.22 |
| Night time filter ON | 156 | −0.005R | −0.008R | 32.9% | −0.09 |
| ADX ≥ 20 filter ON | 149 | −0.045R | **−0.047R** | 40.0% | −0.78 |
| MinStopDist 8 $ ON | 50 | −0.089R | **−0.091R** | 32.3% | −1.10 |

What I read from my own ablation:

- **The sophistication does not pay.** Removing the HMM, the SuperTrend
  entry filter or MinStartDist improves both expectancy and frequency. My
  three "smart" filters cut trades without demonstrated alpha of their own.
- **No arm passes my gate** (+0.10R, t ≥ 2.5). The best t outside artefacts
  is 0.60 (long only — contradicted by my live sample).
- **EMA21-exit OFF is an artefact, not an edge:** 61 trades, one long opened
  in 2019 held to the end of 2022, t = 0.69. Without the EMA21 exit only the
  stop and break-even remain; it is not operable.
- Activations to avoid: ADX ≥ 20, MinStopDist 8 $, two-stage partial, night
  filter. The SuperTrend exit never triggers before the EMA21 exit.
- The least-bad leads (PullbackBars 3, close entry, trailing, EMA55 slope)
  all sit below the gate. Combining them would be a new hypothesis to gate
  from scratch, not a rescue of this EA.

### The risk bug I found in my own code

My equity-drawdown switch was labelled "reduced risk", but
`EqDD_RiskMult = 1.5` **increases** risk as equity falls: switching it on
deepened modelled drawdown from 34.9% to 47.7% for +0.000R. It was disabled
in my live set, so it did not hurt my demo; I am documenting it so I never
enable it as written.

## Plateau optimisation: 256 declared configurations

Grid: MinStartDist 0.5/1.0/1.5/2.0 × stop 1.5/2.0/2.5/3.0×ATR ×
HMM_MinProb 0.50/0.65/0.80/0.90 × break-even 1.0/1.5/2.0/3.0R. Everything
else frozen at my set. **158/256 configurations positive, median +0.004R,
maximum +0.032R.** Marginals are flat and non-monotone — noise, not a
surface with a summit.

My plateau choice by centre-plus-neighbours score: MinStartDist 0.5, stop
3.0×ATR, HMM_MinProb 0.9, break-even 1.0R — **all four parameters at a grid
edge**, which weakens the word "plateau". Neighbours average +0.012R,
minimum +0.008R: all positive, all weak. The plateau mostly improves
drawdown (a wider stop makes R bigger and relative costs smaller); it does
not demonstrate an edge: t = 0.51 after selecting on 256 configurations,
recent subperiod negative. I keep the candidate set labelled NOT VALIDATED
for traceability, not as a recommendation.

## Live demo: why I removed it

I ran EMA_PB in live demo from November 2026, alongside my other gold EA.
On December 23, 2026 I recalculated the clean (non-intervened) sample
position by position: **29 clean trades, expectancy −0.047R, profit factor
0.89**, December alone −0.203R over 17 trades. Against my pre-written pause
criteria, I **removed the EA from demo that day**. I kept the code and the
backtests; I did not keep the demo slot. The deep retest above, run the next
day under a frozen protocol, is coherent with that removal — two independent
routes, same answer.

## My verdict

EMA_PB has no demonstrated in-sample edge in my replication: zero expectancy
at my set, degradation over 2021–2022, the losing side flipping between
backtest and live, 34.9% drawdown for nothing, a weak grid-corner plateau at
t = 0.51, and a negative clean live sample. It is the weakest of the three
EAs I put through this process in December 2026. A clean next step would be
a genuinely new hypothesis (for example PullbackBars 3 with close entry,
gated in Python before any code), never a stack of rescues on this EA, and
no demo return without a clean forward sample.

## Limitations I accept

- Small live sample (29 clean trades): my removal is a risk-allocation
  decision under pre-written criteria, not proof that no variant could ever
  work.
- HistData bid data, flat cost assumption, no swap, intrabar entry
  approximated on minute closes, HMM refit calendar approximated, margin and
  lot caps not modelled. Strong enough to reject, not strong enough to
  accept.
- The 2023+ window was already inspected historically and through live demo,
  so I ran no new OOS pass and claim none.

## Related

- [ADX/DMI](../adx-dmi/README.md): my other gold EA, removed the same day.
- [100 gold strategies rejection study](../../../research/gold-100-strategies-rejected/README.md):
  the broader intraday-gold context.
- [Chandelier Exit (BTCUSD H1)](../chandelier-exit/README.md): the mechanism
  the same protocol retains.
