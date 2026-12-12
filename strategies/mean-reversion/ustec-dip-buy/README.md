# USTEC MR dip-buy — USTEC H1 (variante M15)

Stratégie de retour à la moyenne long-only sur CFD Nasdaq 100 (USTEC), codée en MQL5. **Statut : rejetée en in-sample, jamais testée en OOS.**

> **EN summary** — Long-only mean-reversion dip-buy on USTEC (Nasdaq 100 CFD), H1 with an M15 horizon-translated variant, in-sample 2019-2022 only. Both variants lost money after costs: expectancy **−0.0995R per position** (H1: 292 trades, PF 0.764; M15: 317 trades, PF 0.757), below the pre-registered −0.05R rejection gate. Overnight swap cost ≈ −0.05R/trade, but price-only expectancy is still ≈ −0.05R: the mechanic does not pay even before financing. **Rejected without optimisation; the 2023-2026 out-of-sample was never touched.**

## Idée

En tendance journalière haussière et volatilité calme, un écart négatif marqué à la moyenne horaire se résorbe : acheter la baisse confirmée plutôt que prédire un creux. Long uniquement — la dérive positive de l'indice rend le short mean reversion structurellement hostile.

## Logique (version testée)

- **Filtres** : close D1 > SMA(100) D1 ; ATR(14)/ATR(120) ≤ 1,5 (régime de volatilité calme).
- **Signal** : z-score (close − SMA24)/écart-type24 ≤ −1,8, décision sur barre clôturée.
- **Entrée** : buy stop au plus haut de la barre de signal, valable 1 barre.
- **Sortie** : retour à la SMA24, ou sortie temps après 24 barres, ou stop à 2,0×ATR(14). Pas de TP.
- **Sizing** : risque 0,5 % d'equity, lots plafonnés à 5, risque combiné symbole ≤ 1,5 %. Une seule position.
- **Variante M15** : mêmes horizons traduits (moyenne 96 barres, stop/sizing sur ATR H1, filtre de session, plafond de gap), pas une optimisation.

Code et fichier `.set` non publiés dans ce dépôt à ce stade ; paramètres déterminants ci-dessus.

## Protocole de test

- **IS du 2019-01-01 au 2022-12-31**, run 0 paramètres par défaut, aucune optimisation avant le run 0.
- **Seuil de rejet écrit avant les résultats** : espérance IS ≤ −0,05R → famille rejetée.
- OOS 2023-2026 réservé à un unique passage si critères IS remplis (espérance ≥ +0,10R, PF ≥ 1,20, ≥ 100 trades, positif sans les 10 meilleurs). Non atteint, OOS intact.
- Données : IC Markets (EU) Demo, USTEC, ticks réels, qualité d'historique 99 %. Dépôt initial 100 000 USD, levier 1:100. Commission 0 dans le testeur (CFD indice) ; swap réel.

## Résultats (IS 2019-2022)

| Métrique | H1 (run 0) | M15 (horizons traduits) |
|---|---|---|
| Positions | 292 (longs uniquement) | 317 (longs uniquement) |
| Profit net | −10 705 USD | −13 123 USD |
| Profit factor | 0,764 | 0,757 |
| Espérance par position | −0,0995R | −0,0995R |
| Positions gagnantes | 50,7 % | 48,9 % |
| Gain moyen / perte moyenne | 234 USD / −315 USD | 264 USD / −333 USD |
| Swap total | −4 011 USD | −6 529 USD |

### Par année (H1, net de swap)

![P&L annuel](annual_pnl.svg)

| Année | Positions | Profit net |
|---|---|---|
| 2019 | 98 | −2 275 USD |
| 2020 | 71 | +2 715 USD |
| 2021 | 103 | −7 738 USD |
| 2022 | 20 | −3 407 USD |

## Coûts

- **Swap : −4 011 USD (H1) et −6 529 USD (M15)**, soit environ −0,05R par trade : sur CFD indice, passer la nuit se paie, et la sortie temps à 24 barres garantit de le payer souvent.
- **Commission : 0 USD** dans le testeur. Spread : celui du broker, déjà dans les prix d'exécution.
- Le swap n'explique pas tout : l'espérance « prix seul » reste ≈ −0,05R. Même gratuite à détenir, la mécanique ne gagne pas.

## Verdict

**Rejetée au gate pré-écrit** (−0,0995R < −0,05R sur les deux variantes), sans optimisation de secours et sans toucher à l'OOS. Leçon retenue pour les familles suivantes : concevoir les stratégies USTEC fermées avant la clôture, swap nul par construction.

## Limites (à lire avant toute conclusion)

1. **IS uniquement** : le résultat dit « pas d'edge démontré sur 2019-2022 avec cette mécanique », pas « aucun mean reversion ne marche sur USTEC ».
2. **Échantillon 2022 tronqué** : seulement 20-22 trades cette année-là, le filtre de tendance D1 éteint la stratégie en marché baissier — c'est voulu, mais l'année la plus hostile au dip-buy est sous-représentée.
3. **Un seul broker, un seul flux** ; coûts réels d'exécution probablement pires que le testeur.
4. Code et `.set` non publiés : reproduction exacte impossible depuis ce dépôt seul.
