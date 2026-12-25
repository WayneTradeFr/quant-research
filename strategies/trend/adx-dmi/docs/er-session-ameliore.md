# Improved ADX_DMI — ER filter and 0:00-18:00 session

Variant from my December 2026 tests: Kaufman Efficiency Ratio filter (period 14, threshold 0.20) and server session 0:00-18:00, generalized break-even 0.7R, exhaustion Chandelier 5 closes / 1.75 ATR, 1% risk. Status: **superseded — rejected/removed**. I removed ADX_DMI from demo on December 23, 2026 (41 clean trades, expectancy -0.066R; see the live demo outcome in the README), so this variant is no longer a demo candidate and no clean forward demo sample will decide it. I keep this page as a record of the test. I chose the parameters on an IS plateau while also looking at the forward period for homogeneity, so the OOS took part in selection.


Four runs over the same 2018-01-01 to 2026-12-18 period, same parameters except two switches: ER 0.20 on/off and server session 0:00-18:00 on/off. Careful: "without filter" means session disabled, so entries at all hours, not my old 9:00-18:00 session. I declare honestly how I selected these parameters: I optimized ER and session separately on IS 2018-2022 (144 configurations for ER, 126 configurations for the session), and I chose the plateau while also looking at the forward period for homogeneity. The OOS therefore took part in selection; it is not an untouched validation window for this variant.

I recalculated results per position, R on initial risk, swap included, commission 0 (spread-only).

| Run | IS n | IS PF | IS exp. | IS sum R | OOS n | OOS PF | OOS exp. | OOS sum R |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 without ER, without session | 2,024 | 1.110 | +0.053R | +106.6R | 1,553 | 1.150 | +0.070R | +108.8R |
| A ER alone | 1,629 | 1.111 | +0.063R | +102.5R | 1,257 | 1.190 | +0.093R | +117.4R |
| B 0:00-18:00 session alone | 1,748 | 1.145 | +0.067R | +116.7R | 1,368 | 1.087 | +0.067R | +91.4R |
| C ER + session | 1,411 | 1.125 | +0.073R | +103.3R | 1,090 | 1.285 | +0.110R | +119.6R |

## Effects

- ER without session: IS expectancy +0.010R but sum -4.1R; OOS expectancy +0.023R, sum +8.6R.
- ER with session: IS expectancy +0.006R, sum -13.4R; OOS expectancy +0.043R, sum +28.2R.
- Session without ER: IS +10.2R; OOS -17.4R.
- Session with ER: IS +0.8R; OOS +2.2R.
- Interaction: IS -9.3R, OOS +19.6R. The sign changes between IS and OOS: the interaction is not stable, the combined version's pretty OOS figure may partly be regime luck, especially since 2026 carries the OOS.

## My verdict

- **ER: a real but modest effect.** It improves expectancy per position in IS and OOS, in both configurations, by cutting about 20% of trades. It does not pass my frozen criterion of +0.03R expectancy in IS and OOS in the alone configuration (+0.010R / +0.023R), but it is consistent. It was a candidate to keep in demo at unchanged risk, not to increase; that candidacy is superseded by the December 23, 2026 removal.
- **0:00-18:00 session alone: rejected.** Positive in IS, negative in OOS without ER. With ER it is neutral in sum R and improves expectancy by cutting evening/night trades. No demonstrated edge of its own.
- **Combined: best OOS profile** (PF 1.285, +0.110R) but unstable interaction and 25.65% equity DD. I treated it as the candidate version, not as proof; it is now superseded like the rest of this variant.

## Limitations

I optimized ER (144 configurations) and session (126 configurations) separately on IS 2018-2022 and chose the plateau while looking at the forward period, so the OOS took part in selection and the 2024-2026 window was looked at. Strong concentration (without my 10 best positions, the combined version's IS falls to +17.7R), no comparison with my old 9:00-18:00 session, 0.7R break-even and 5/1.75 Chandelier common to all four runs and therefore not evaluated here.

## Charts

![Cumulative R by variant](equity_r_er_session.svg)

![Yearly sum of R, ER + session](yearly_r_er_session.svg)

![Expectancy by variant, IS vs OOS](expectancy_er_session.svg)
