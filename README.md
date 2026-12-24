# quant-research

Recherche systématique en trading : stratégies, résultats backtestés, méthodologie de validation et limites explicites.

> Systematic trading research on XAUUSD and BTCUSD (MQL5). Each strategy is published with tested parameters, in-sample/out-of-sample splits, cost breakdown and an explicit limitations section.

## Objectif du projet

Ce dépôt vise à documenter des idées de trading de façon rigoureuse :

- hypothèse de marché claire avant l'implémentation ;
- séparation en période d'optimisation et de validation ;
- résultats accompagnés de leurs limites ;
- coût du trading et qualité des données étudiés ;
- publication des réglages testés pour permettre une lecture critique.

## Principes de recherche

- Hypothèse d'abord : chaque stratégie part d'une logique de marché explicite.
- IS / OOS : j’optimise uniquement sur la période in-sample déclarée dans chaque article, puis je lance au plus un passage out-of-sample avec les paramètres figés, sans réoptimisation. Je déclare le nombre de configurations balayées ; quand un ancien balayage n’a pas été consigné, je l’écris explicitement au lieu d’inventer un total.
- Coûts inclus : spread, swap et conditions de test documentées.
- Limites assumées : concentration des gains, drawdown, dépendance au régime de marché.
- Transparence : résultats présentés tels quels, avec leurs biais et leurs frictions.

## Protocole et configurations déclarées

Pour mes études de décembre 2026, j’ai optimisé en **IS 2018-2022**, puis je n’ai lancé l’OOS qu’une seule fois, avec les paramètres figés et **sans optimisation sur l’OOS**, uniquement lorsque le gate IS était passé. Nombre de configurations balayées : **environ 2 057** pour les 100 stratégies or (aucun OOS lancé, 0 survivant), **256** pour le retest profond ADX_DMI (aucun nouvel OOS, fenêtre déjà inspectée), **256** pour le retest profond EMA_PB (aucun OOS lancé), et **320** pour la grille plateau Chandelier BTC suivie d’un passage OOS unique 2023-2026. Les anciens balayages ADX_DMI et Chandelier dont je n’avais pas consigné la taille restent signalés comme non consignés dans leurs articles.

## Stratégies publiées

| Famille | Stratégie | Période / instrument | Statut |
|---|---|---|---|
| Trend following | [Donchian TrendFollow (XAUUSD M30)](strategies/trend/donchian/README.md) | XAUUSD, M30 | Publié |
| Trend following | [SuperTrend + pullback (XAUUSD M30)](strategies/trend/supertrend/README.md) | XAUUSD, M30 | Publié |
| Trend following | [ADX/DMI close-only (XAUUSD H1)](strategies/trend/adx-dmi/README.md) | XAUUSD, H1 | Publié |
| Trend following | [ADX/DMI amélioré : filtre ER + session 0h-18h (XAUUSD H1)](strategies/trend/adx-dmi/docs/er-session-ameliore.md) | XAUUSD, H1 | Retiré de la démo (live non concluant, 23 déc. 2026) |
| Trend following | [EMA pullback EMA_PB (XAUUSD M30)](strategies/trend/ema-pullback/README.md) | XAUUSD, M30 | Rejeté (live clean −0,047R, retiré de la démo le 23 déc. 2026) |
| Trend following | [Chandelier Exit : breakout de clôtures, filtres ER et EMA (BTCUSD H1)](strategies/trend/chandelier-exit/README.md) | BTCUSD, H1 | Publié |
| Analyse | [AMRM : post-mortem d'un faux avantage](research/amrm-postmortem/README.md) | XAUUSD, H1 | Publié |
| Benchmark | [Comparaison avec l'achat-conservation de l'or](research/buy-and-hold-benchmark/README.md) | XAUUSD / or | Publié |
| Mean reversion | [USTEC MR dip-buy (USTEC H1/M15)](strategies/mean-reversion/ustec-dip-buy/README.md) | USTEC, H1/M15 | Rejeté (IS) |
| Breakout | [USTEC Session Range Breakout (USTEC M15)](strategies/breakout/ustec-session-range/README.md) | USTEC, M15 | Rejeté (IS, ablation) |
| Momentum | [USTEC Last-30-Minutes Momentum (USTEC M15)](strategies/momentum/ustec-last30/README.md) | USTEC, M15 | Rejeté (IS) |
| Trend following | [USTEC VWAP Pullback (USTEC M15)](strategies/trend/ustec-vwap-pullback/README.md) | USTEC, M15 | Rejeté (OOS) |
| Analyse | [100 stratégies or rejetées : protocole figé, 0 survivant (XAUUSD M15/H1)](research/gold-100-strategies-rejected/README.md) | XAUUSD, M15/H1 | Rejeté (IS, 0/100) |

## Structure du dépôt

```text
quant-research/
├── README.md
├── strategies/
│   ├── trend/
│       ├── donchian/
│       │   ├── Donchian_TrendFollow_EA.mq5
│       │   ├── Donchian_TF_M30_tested.set
│       │   ├── README.md
│       │   ├── annual_pnl.svg
│       │   └── equity.svg
│       ├── supertrend/
│       │   ├── SuperTrend_ER_EA_v3.mq5
│       │   ├── SuperTrend_M30_tested.set
│       │   ├── README.md
│       │   ├── annual_returns.svg
│       │   └── equity.svg
│       ├── adx-dmi/
│       │   ├── src/ADX_DMI_EA.mq5
│       │   ├── ADX_DMI_XAUUSD_H1_risk0_5.set
│       │   ├── ADX_DMI_XAUUSD_H1_risk1.set
│       │   ├── ADX_DMI_XAUUSD_H1_risk1_5.set
│       │   ├── ADX_DMI_XAUUSD_H1_ER_session_risk1.set
│       │   ├── README.md
│       │   └── docs/
│       │       ├── validation.md
│       │       ├── er-session-ameliore.md
│       │       ├── equity_curve.png
│       │       ├── yearly_returns.png
│       │       └── yearly_returns.csv
│       ├── chandelier-exit/
│           ├── src/Chandelier_Exit_EA_v2.mq5
│           ├── src/Chandelier_Exit_EA_v3.mq5
│           ├── Chandelier_Exit_v3_BTCUSD_H1_ER_EMA300.set
│           ├── Chandelier_Exit_BTCUSD_H1_ER.set
│           ├── Chandelier_Exit_BTCUSD_H1_noER.set
│           ├── README.md
│           └── docs/
│               ├── equity.svg
│               ├── annual_returns.svg
│               └── yearly_returns.csv
│       └── ustec-vwap-pullback/
│           ├── README.md
│           └── annual_pnl.svg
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

## Comment lire les résultats

- Les résultats sont des backtests, pas des garanties de performance futures.
- L'objectif n'est pas de "prouver" une stratégie, mais d'identifier des idées intéressantes et leurs failings.
- Les meilleurs résultats peuvent être le produit de données, règles de sortie ou filtres qui ne se maintiennent pas hors échantillon.
- Les analyses incluent des coûts et des limites ; il faut toujours relire le README de la stratégie concernée avant d'en conclure quoi que ce soit.

## Auteur

Je suis Wayne, étudiant en trading systématique, avec un intérêt particulier pour la recherche quantitative sur les marchés financiers et les méthodes de validation robustes.

Outils principaux : MQL5, Python, C++ (apprentissage continu).

## À retenir

Ce dépôt ne cherche pas à vendre un signal miracle. Il documente des idées de recherche, leurs conditions de test, et les limites qui les affectent.
