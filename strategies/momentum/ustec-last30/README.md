# USTEC Last-30-Minutes Momentum — USTEC M15

Stratégie de momentum de dernière demi-heure sur CFD Nasdaq 100 (USTEC), codée en MQL5. **Statut : rejetée en in-sample, jamais testée en OOS.**

> **EN summary** — Last-30-minutes momentum on USTEC M15 (first-half-hour return sign predicts the last half hour, after Gao, Han, Li, Zhou), in-sample 2019-2022 only. Run 0: 836 positions, PF 0.903, expectancy **−0.062R per position**, below the pre-registered −0.05R rejection gate. 38% of trades exit at the −1R stop while time exits average +0.52R: a 0.5×ATR stop inside a 25-minute window is hit too often for the continuation to pay the closing spread. **Rejected without optimisation or ablation; the 2023-2026 out-of-sample was never touched.**

## Idée

Littérature intraday (Gao, Han, Li, Zhou) : le rendement de la première demi-heure du cash US prédit celui de la dernière demi-heure, même signe — rééquilibrages de fin de journée et flux indiciels exécutant près de la clôture dans le sens du mouvement du jour. Ni retour à la moyenne, ni cassure de niveau : un momentum conditionnel à l'heure, fermé avant la clôture.

## Logique (version testée)

- **Signal** : rendement des barres M15 ouvrant à 16h30 et 16h45 serveur (ouverture cash US), normalisé par l'ATR14 H1 ; trade seulement si |signal| > 0,25×ATR14 H1.
- **Entrée** : 22h30 serveur, au marché, dans le sens du signal. Un trade par jour.
- **Sortie** : 22h55 serveur au marché, ou stop à 0,5×ATR14 H1. Pas de TP.
- **Sizing** : risque nominal 0,5 % d'equity, lots plafonnés à 5 (plafond liant sur tous les trades du run 0, voir Limites).
- **Filtres** : pas de trade les jours fériés et demi-séances US.
- Heures serveur IC Markets (GMT+2, GMT+3 pendant le DST US) : ouverture du cash US à 16h30 serveur toute l'année.

Code et fichier `.set` non publiés dans ce dépôt à ce stade ; paramètres déterminants ci-dessus.

## Protocole de test

- **IS du 2019-01-01 au 2022-12-31**, run 0 paramètres par défaut.
- **Seuil de rejet écrit avant les résultats** : espérance IS ≤ −0,05R → famille rejetée, sans ablation ni optimisation de secours.
- OOS 2023-2026 réservé à un unique passage si critères IS remplis (espérance ≥ +0,10R, PF ≥ 1,20, ≥ 100 trades, positif sans les 10 meilleurs). Non atteint, OOS intact.
- Données : IC Markets (EU) Demo, USTEC M15, ticks réels, qualité d'historique 99 %. Dépôt initial 100 000 USD, levier 1:100. Commission 0 dans le testeur ; swap nul attendu par construction.

## Résultats (IS 2019-2022, run 0)

| Métrique | Valeur |
|---|---|
| Positions | 836 (longs 444, shorts 392) |
| Profit net | −4 809 USD |
| Profit factor | 0,903 |
| Espérance par position | −0,062R |
| Positions gagnantes | 41,5 % (payoff 1,27 ; équilibre ≈ 44 %) |
| Gain moyen / perte moyenne | 129 USD / −102 USD |
| Drawdown max (solde) | 7 635 USD (7,46 %) |
| Sorties au stop | 319 (38 %) à −1R ; sorties temps +0,52R en moyenne |
| Sans les 10 meilleurs | espérance −0,102R |

### Par année

![P&L annuel](annual_pnl.svg)

| Année | Positions | Profit net | Espérance |
|---|---|---|---|
| 2019 | 214 | −1 510 USD | −0,135R |
| 2020 | 202 | +3 251 USD | +0,059R |
| 2021 | 214 | −4 589 USD | −0,127R |
| 2022 | 206 | −1 962 USD | −0,035R |

Les deux côtés perdent : longs −0,077R, shorts −0,044R. Seule 2020 est positive, portée par la volatilité Covid.

## Coûts

- **Swap : 0 USD**, comme attendu (fenêtre de détention de 25 minutes, zéro overnight).
- **Commission : 0 USD** dans le testeur. Le coût réel est le spread de fin de session, déjà dans les prix d'exécution, et il pèse lourd en proportion d'un mouvement de 25 minutes.

## Verdict

**Rejetée au gate pré-écrit** (−0,062R < −0,05R). Le résultat est proche de zéro, et c'est exactement le cas où l'on est tenté de retoucher un paramètre : le seuil écrit avant les résultats a fermé la famille en une soirée de test. Écart notable avec la littérature : la version testée exclut le gap overnight, que l'article source inclut dans le signal — l'effet documenté sur actions US ne se transpose pas, sous cette forme, à un CFD indice.

## Limites (à lire avant toute conclusion)

1. **IS uniquement** : « pas d'edge démontré sur 2019-2022 avec cette mécanique », pas une réfutation de l'effet sur le marché actions sous-jacent.
2. **Plafond de lots liant** : volume de 5,0 lots sur tous les trades, risque réel moyen ≈ 128 USD (~0,13 % d'equity, pas 0,5 %). Le R, calculé sur la distance réelle au stop, reste valide ; le drawdown en dollars est flatteur (somme ≈ −51R sur la période).
3. **Un seul broker, un seul flux** ; le spread de clôture réel serait probablement pire que le testeur.
4. Code et `.set` non publiés : reproduction exacte impossible depuis ce dépôt seul.
