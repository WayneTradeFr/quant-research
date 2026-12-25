# quant-research

Systematic trading research: strategies, backtested results, validation methodology and explicit limitations.

> Systematic trading research on XAUUSD, BTCUSD and USTEC (MQL5). Each strategy is published with tested parameters, in-sample/out-of-sample splits, cost breakdown and an explicit limitations section.

## Purpose of the project

I use this repository to document trading ideas rigorously:

- a clear market hypothesis before implementation;
- a separation between the optimization period and the validation period;
- results presented together with their limitations;
- trading costs and data quality examined;
- the tested settings published so that readers can assess them critically.

## My research principles

- Hypothesis first: every strategy starts from an explicit market logic.
- IS / OOS: I optimize only on the in-sample period declared in each article, then I run at most one out-of-sample pass with the parameters frozen, without re-optimization. I declare the number of configurations swept; when an old sweep was not recorded, I state that explicitly instead of inventing a total.
- Costs included: spread, swap and test conditions documented.
- Limitations accepted: concentration of gains, drawdown, dependence on the market regime.
- Transparency: results presented as they are, with their biases and frictions.

## Declared protocol and configurations

For my December 2026 studies, I optimized on **IS 2018-2022**, then I ran OOS only once, with the parameters frozen and **without optimization on OOS**, and only when the IS gate had been passed. Number of configurations swept: **2,057** for the 100 gold strategies (no OOS run, 0 survivors), **256** for the deep ADX_DMI retest (no new OOS, window already inspected), **256** for the deep EMA_PB retest (no OOS run), and **320** for the Chandelier BTC plateau grid followed by a single OOS pass over 2023-2026. The old ADX_DMI and Chandelier sweeps whose size I had not recorded remain flagged as unrecorded in their articles. Older articles use their own declared splits (for example IS 2016-2022 / OOS 2023-2026 in the buy-and-hold benchmark); the protocol is declared per article, not assumed to be identical across the repository.

## Published strategies

| Family | Strategy | Period / instrument | Status |
|---|---|---|---|
| Trend following | [Donchian TrendFollow (XAUUSD M30)](strategies/trend/donchian/README.md) | XAUUSD, M30 | Published |
| Trend following | [SuperTrend + pullback (XAUUSD M30)](strategies/trend/supertrend/README.md) | XAUUSD, M30 | Published |
| Trend following | [ADX/DMI close-only (XAUUSD H1)](strategies/trend/adx-dmi/README.md) | XAUUSD, H1 | Rejected / removed from demo (23 Dec. 2026) |
| Trend following | [Improved ADX/DMI: ER filter + 00:00-18:00 session (XAUUSD H1)](strategies/trend/adx-dmi/docs/er-session-ameliore.md) | XAUUSD, H1 | Removed from demo (inconclusive live results, 23 Dec. 2026) |
| Trend following | [EMA pullback EMA_PB (XAUUSD M30)](strategies/trend/ema-pullback/README.md) | XAUUSD, M30 | Rejected (clean live −0.047R, removed from demo on 23 Dec. 2026) |
| Trend following | [Chandelier Exit: close breakout, ER and EMA filters (BTCUSD H1)](strategies/trend/chandelier-exit/README.md) | BTCUSD, H1 | Published |
| Analysis | [AMRM: post-mortem of a false edge](research/amrm-postmortem/README.md) | XAUUSD, H1 | Published |
| Benchmark | [Comparison with gold buy-and-hold](research/buy-and-hold-benchmark/README.md) | XAUUSD / gold | Published |
| Mean reversion | [USTEC MR dip-buy (USTEC H1/M15)](strategies/mean-reversion/ustec-dip-buy/README.md) | USTEC, H1/M15 | Rejected (IS) |
| Breakout | [USTEC Session Range Breakout (USTEC M15)](strategies/breakout/ustec-session-range/README.md) | USTEC, M15 | Rejected (IS, ablation) |
| Momentum | [USTEC Last-30-Minutes Momentum (USTEC M15)](strategies/momentum/ustec-last30/README.md) | USTEC, M15 | Rejected (IS) |
| Trend following | [USTEC VWAP Pullback (USTEC M15)](strategies/trend/ustec-vwap-pullback/README.md) | USTEC, M15 | Rejected (OOS) |
| Analysis | [100 rejected gold strategies: frozen protocol, 0 survivors (XAUUSD M15/H1)](research/gold-100-strategies-rejected/README.md) | XAUUSD, M15/H1 | 0/100 passed the IS gate; 25 not cleanly testable as written |

## Repository structure

```text
quant-research/
├── README.md
├── strategies/
│   ├── trend/
│   │   ├── donchian/
│   │   │   ├── Donchian_TrendFollow_EA.mq5
│   │   │   ├── Donchian_TF_M30_tested.set
│   │   │   ├── README.md
│   │   │   ├── annual_pnl.svg
│   │   │   └── equity.svg
│   │   ├── supertrend/
│   │   │   ├── SuperTrend_ER_EA_v3.mq5
│   │   │   ├── SuperTrend_M30_tested.set
│   │   │   ├── README.md
│   │   │   ├── annual_returns.svg
│   │   │   └── equity.svg
│   │   ├── adx-dmi/
│   │   │   ├── src/ADX_DMI_EA.mq5
│   │   │   ├── ADX_DMI_XAUUSD_H1_risk0_5.set
│   │   │   ├── ADX_DMI_XAUUSD_H1_risk1.set
│   │   │   ├── ADX_DMI_XAUUSD_H1_risk1_5.set
│   │   │   ├── ADX_DMI_XAUUSD_H1_ER_session_risk1.set
│   │   │   ├── README.md
│   │   │   └── docs/
│   │   │       ├── validation.md
│   │   │       ├── er-session-ameliore.md
│   │   │       ├── equity_curve.png
│   │   │       ├── yearly_returns.png
│   │   │       └── yearly_returns.csv
│   │   ├── ema-pullback/
│   │   │   └── README.md
│   │   ├── chandelier-exit/
│   │   │   ├── src/Chandelier_Exit_EA_v2.mq5
│   │   │   ├── src/Chandelier_Exit_EA_v3.mq5
│   │   │   ├── Chandelier_Exit_v3_BTCUSD_H1_ER_EMA300.set
│   │   │   ├── Chandelier_Exit_BTCUSD_H1_ER.set
│   │   │   ├── Chandelier_Exit_BTCUSD_H1_noER.set
│   │   │   ├── README.md
│   │   │   └── docs/
│   │   │       ├── equity.svg
│   │   │       ├── annual_returns.svg
│   │   │       └── yearly_returns.csv
│   │   └── ustec-vwap-pullback/
│   │       ├── README.md
│   │       └── annual_pnl.svg
│   ├── mean-reversion/
│   │   └── ustec-dip-buy/
│   │       ├── README.md
│   │       └── annual_pnl.svg
│   ├── breakout/
│   │   └── ustec-session-range/
│   │       ├── README.md
│   │       └── annual_pnl.svg
│   └── momentum/
│       └── ustec-last30/
│           ├── README.md
│           └── annual_pnl.svg
└── research/
    ├── amrm-postmortem/
    │   ├── AMRM_Quant_Manhattan_V2_1.mq5
    │   ├── README.md
    │   ├── annual_returns_compare.svg
    │   ├── set_B_partial_target1R.set
    │   └── set_C_symmetric_SL1_TP1.set
    ├── buy-and-hold-benchmark/
    │   ├── README.md
    │   └── equity_comparison.svg
    └── gold-100-strategies-rejected/
        ├── README.md
        ├── protocol.md
        ├── results.csv
        ├── predicted_vs_realized.svg
        ├── plateau_scatter.svg
        └── scripts/
```

## How to read my results

- The results are backtests, not guarantees of future performance.
- My objective is not to “prove” a strategy, but to identify interesting ideas and their failings.
- The best results may be the product of data, exit rules or filters that do not hold up out of sample.
- My analyses include costs and limitations; always reread the README of the strategy concerned before drawing any conclusion from it.

## Author

I am Wayne, a student of systematic trading, with a particular interest in quantitative research on financial markets and robust validation methods.

My main tools: MQL5, Python, C++ (continuous learning).

## What to take away

I do not use this repository to sell a miracle signal. I document research ideas, their test conditions, and the limitations that affect them.
