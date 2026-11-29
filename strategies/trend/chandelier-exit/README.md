# Chandelier Exit : breakout de clôtures et stop suiveur ATR, BTCUSD H1

EA MQL5 de suivi de tendance construit autour du Chandelier Exit de Chuck LeBeau. L'entrée est un breakout sur les plus hauts / plus bas des clôtures, le stop initial et le stop suiveur sont le Chandelier (plus haut des clôtures - k × ATR), recalculé à chaque clôture. Le projet documente l'optimisation IS, le test OOS, l'effet du filtre Efficiency Ratio (ER) et les limites du résultat.

> **EN summary** — Close-based breakout with a Chandelier (ATR) trailing stop on BTCUSD H1, tested 2018-2026 (3,656 positions, 100k USD start, IC Markets demo, synthetic ticks). Parameters optimised on IS 2018-2022 (4 closes, 2.25 ATR, ER ≥ 0.25), then frozen for OOS 2023-Nov 2026. Profit factor 1.18, expectancy +0.10R per position, max balance drawdown 21.9%, monthly Sharpe 1.46 vs about 0.57 for BTC buy-and-hold (monthly, from M1 data), correlation with BTC about 0. The MT5 buy-and-hold run on the same data returns +335k USD (about 18%/yr) with a 56% equity drawdown, but that report charges no swap: with the broker's long swap (-20%/yr of the price) the same position would end at about -42k USD. **Out-of-sample the expectancy halves (+0.136R to +0.071R, t about 2.0), but the monthly Sharpe holds (1.49) and the alpha vs BTC stays significant (t about 2.8).** The profit is extremely concentrated: **the 20 best positions make 99% of the net profit; without them the result is +9.9k USD.** Position size is capped at 10 lots on 32% of the positions. Backtest only, no live track record.

> Projet de recherche. Résultats de backtest uniquement, aucune performance réelle. Ceci n'est pas un conseil en investissement.

![Solde et drawdown](docs/equity.svg)

## Logique

Point de départ : le Chandelier Exit original (22 barres, 3 ATR) est conçu pour le daily. La version intraday est partie de 10 clôtures et 2,5 ATR en H1. Sur BTCUSD, l'optimisation IS retient **4 clôtures et 2,25 ATR**, avec un seuil ER minimum de 0,25.

| Bloc | Règle |
|---|---|
| Entrée longue | Close[1] > plus haut des 4 clôtures précédentes (barres 2 à 5) et ER(10) ≥ 0,25 |
| Entrée courte | Symétrique : Close[1] < plus bas des 4 clôtures précédentes |
| Stop initial | Chandelier = plus haut des 4 dernières clôtures − 2,25 × ATR(14) (symétrique en short) |
| Stop suiveur | Chandelier recalculé à chaque clôture ; le stop ne fait que se resserrer |
| Break-even | Stop ramené à l'entrée + spread quand le gain atteint +0,7R (mesuré sur le plus haut / plus bas de la barre clôturée) |
| Sortie sur clôture | Clôture sous le Chandelier (long) ou au-dessus (short) : fermeture à l'ouverture suivante. En pratique le stop est touché avant dans 99,9 % des cas (voir plus bas) |
| Risque | 1 % de l'equity par trade, lots calculés avec `OrderCalcProfit` jusqu'au stop, plafonnés au volume max du symbole |
| Désactivés | Filtre ADX, sorties d'invalidation (niveau cassé, ER, DI, ADX), time stop, give-back, limite de perte journalière |

Une seule position à la fois, long et short autorisés. Le signal est calculé sur la dernière barre clôturée, l'ordre est passé à l'ouverture de la barre suivante.

Réglages exacts : [`Chandelier_Exit_BTCUSD_H1_ER.set`](Chandelier_Exit_BTCUSD_H1_ER.set) (avec filtre ER, réglage retenu) et [`Chandelier_Exit_BTCUSD_H1_noER.set`](Chandelier_Exit_BTCUSD_H1_noER.set) (seul `UseERFilter` change). Code : [`src/Chandelier_Exit_EA_v2.mq5`](src/Chandelier_Exit_EA_v2.mq5).

> Les valeurs par défaut du code (10 clôtures, 2,5 ATR, filtres ADX et ER actifs, sorties d'invalidation) sont les points de départ de la recherche, pas les réglages finaux : utilise les fichiers `.set`.

## Protocole de test

- Paramètres optimisés en **IS 2018-2022** : nombre de clôtures (`ChandelierPeriod`), multiplicateur ATR du stop (`ATR_Mult`) et seuil ER minimum (`ER_EntryMin`). Test en **OOS 2023 - nov. 2026** avec les paramètres figés.
- Les autres réglages (break-even à 0,7R, ADX et sorties d'invalidation désactivés, ATR(14), ER(10)) sont fixes.
- Période complète : 2018-01-01 → 2026-11-28. IC Markets (EU) Demo (build 6230), BTCUSD H1, dépôt 100 000 USD, levier 1:100, qualité d'historique 88 %, 70 228 barres, 16,55 millions de ticks.
- 99,9 % des sorties au stop tombent à des secondes multiples de 20 (0, 20, 40) : les **ticks sont synthétiques** (générés depuis des barres M1), pas des ticks réels.
- Une position compte dans l'IS ou l'OOS selon sa date d'entrée. Les rendements mensuels sont calculés sur le solde (positions clôturées). Les statistiques « par position » sont recalculées à partir des transactions des rapports.

## Résultats : période complète

Mêmes paramètres pour les deux runs, seul le filtre ER change.

| Métrique | Avec filtre ER (retenu) | Sans filtre ER |
|---|---|---|
| Profit net | +895 745 USD | +871 006 USD |
| Rendement annualisé (composé, mensuel) | 29,4 % | 29,0 % |
| Profit factor (MT5) | 1,18 | 1,14 |
| Profit factor normalisé par le solde à l'entrée | 1,22 | 1,19 |
| Facteur de récupération | 8,03 | 4,95 |
| Sharpe (MT5, par transaction) | 1,06 | 0,90 |
| Sharpe mensuel | 1,46 | 1,35 |
| Drawdown max du solde (relatif) | 21,9 % | 25,6 % |
| Drawdown max de l'equity (relatif) | 23,3 % | 27,0 % |
| Positions | 3 656 | 4 291 |
| Positions gagnantes | 48,5 % | 49,2 % |
| Longues / courtes gagnantes | 44,5 % / 52,5 % | 45,2 % / 53,3 % |
| Gain moyen / perte moyenne (par position) | +0,97R / −0,71R | +0,92R / −0,72R |
| Espérance par position | +0,104R (+245 USD) | +0,088R (+203 USD) |
| t-stat de l'espérance en R | 3,96 | 3,73 |
| Pertes consécutives max | 8 positions | 11 positions |
| Plus longue période sous le sommet du solde | 571 jours | 489 jours |
| Durée d'une position (médiane / 90e centile) | 11,9 h / 37,5 h | 11,9 h / 37,5 h |
| Taille max d'une position | 10,0 lots (32,5 % des positions au plafond) | 10,0 lots (33 % des positions au plafond) |

**Lecture**
- Les deux versions gagnent à peu près autant en profit net. Le filtre ER retire 635 positions (15 % des entrées) et améliore surtout le drawdown (21,9 % contre 25,6 %) et le facteur de récupération (8,0 contre 4,9), pas le rendement.
- L'espérance par position est faible (+0,10R) : le résultat vient d'un grand nombre de positions (environ 400 par an) et de quelques très gros gains, pas d'un avantage élevé par trade.
- Le drawdown du solde le plus profond va du sommet de juin 2022 au creux de janvier 2023, et le solde ne retrouve son sommet qu'en janvier 2024.

### IS / OOS

Profit factor normalisé par le solde à l'entrée ; rendement annualisé et Sharpe calculés sur les rendements mensuels (60 mois en IS, 47 mois en OOS) ; drawdown mesuré à l'intérieur de chaque fenêtre.

| | ER : IS 2018-2022 | ER : OOS 2023-2026 | Sans ER : IS | Sans ER : OOS |
|---|---|---|---|---|
| Positions | 1 836 | 1 820 | 2 123 | 2 168 |
| Positions gagnantes | 49,3 % | 47,7 % | 50,3 % | 48,2 % |
| Profit factor normalisé | 1,25 | 1,20 | 1,26 | 1,13 |
| Espérance par position (t-stat) | +0,136R (3,6) | +0,071R (2,0) | +0,126R (3,7) | +0,051R (1,5) |
| Rendement annualisé | 28,7 % | 30,4 % | 36,0 % | 20,7 % |
| Sharpe mensuel | 1,42 | 1,49 | 1,82 | 0,91 |
| Drawdown max du solde | 21,2 % | 16,4 % | 20,0 % | 25,6 % |
| Profit net (USD, non comparable : le solde grossit) | +251 927 | +643 818 | +364 892 | +506 114 |

Par côté (avec filtre ER) :

| | IS 2018-2022 : PF normalisé / espérance | OOS 2023-2026 : PF normalisé / espérance |
|---|---|---|
| Longues | 1,22 / +0,160R | 1,34 / +0,124R |
| Courtes | 1,28 / +0,113R | 1,06 / +0,018R |

L'espérance par position est à peu près divisée par deux en OOS (+0,136R à +0,071R) et sa significativité tombe à la limite (t ≈ 2,0). Le rendement annualisé reste stable parce que le nombre de positions par an augmente (environ 470 par an en OOS contre 370 en IS) et que 2026 est une très bonne année. **En OOS, le côté court ne contribue presque plus** (+0,018R) : le profit vient des longues, pendant un marché haussier.

### Rendement annuel (% du solde de début d'année)

![Rendements annuels](docs/annual_returns.svg)

| Année | Avec ER | Sans ER | BTC achat-conservation (données M1) |
|---|---|---|---|
| 2018 | +53,0 % | +38,7 % | −72,2 % |
| 2019 | +60,3 % | +58,5 % | +90,5 % |
| 2020 | +35,3 % | +57,7 % | +304,8 % |
| 2021 | +6,7 % | +32,8 % | +60,0 % |
| 2022 | −0,4 % | +1,1 % | −64,2 % |
| 2023 | +19,5 % | −7,3 % | +156,9 % |
| 2024 | +24,4 % | +28,9 % | +120,5 % |
| 2025 | +24,1 % | +2,1 % | −6,5 % |
| 2026 (jusqu'au 27 nov.) | +53,1 % | +70,9 % | −31,8 % |

2026 pèse à lui seul 38,6 % du profit net de la version avec ER (345 475 USD sur 895 745), dont 121 986 USD pour une seule position (voir la concentration).

## Comparaison avec l'achat-conservation de BTC

**Référence MT5.** Run d'achat-conservation sur les mêmes données (BTCUSD H1, 100 000 USD, 2018-01-02 → 2026-11-27) : 7,25 BTC achetés à 13 500 USD (levier de 0,98 au départ), position fixe jamais renforcée, vendue en fin de test à 59 770 USD.

| | Stratégie avec ER | Stratégie sans ER | BTC achat-conservation (rapport MT5) |
|---|---|---|---|
| Profit net | +895 745 USD | +871 006 USD | +335 460 USD (+335 %) |
| Solde final | 995 745 USD | 971 006 USD | 435 460 USD (57 620 USD après swap théorique) |
| Rendement annualisé | 29,4 % | 29,0 % | 18,0 % (−6,0 % après swap théorique) |
| Drawdown max de l'equity (relatif) | 23,3 % | 27,0 % | 80,3 % (56,3 % en montant, 516 706 USD) |
| Swap | −101 951 USD | −126 216 USD | 0 USD dans le rapport ; −377 840 USD en théorique |
| Profit net après swap | +895 745 USD | +871 006 USD | −42 380 USD (théorique) |

- Les deux ne sont pas comparables en taille : la stratégie risque 1 % de l'equity à chaque trade et compose ; l'achat-conservation garde une position fixe. Le point utile est le drawdown : BTC perd jusqu'à 80 % de l'equity, la stratégie 23 %.
- **Le rapport d'achat-conservation ne facture aucun swap**, alors que le même testeur en facture aux longues de la stratégie (cause non identifiée). Avec le swap du symbole (−20 % par an du prix courant pour les longues, 5 nuits par semaine, voir « Coûts »), tenir 7,25 BTC pendant 8,9 ans coûterait environ 377 840 USD : le profit de +335 460 USD deviendrait **−42 380 USD** (solde final 57 620 USD, environ −6,0 % par an). Le B&H du rapport est donc très avantageux pour BTC ; c'est un calcul théorique, non un run MT5.

**Statistiques mensuelles.** Elles sont calculées sur les clôtures M1 de BTCUSD (même courtier), au dernier prix de chaque mois, avec la base d'achat du rapport (13 500 USD) et sans swap. Le rendement annualisé (18,2 %) est cohérent avec celui du rapport MT5 (18,0 %). Le drawdown du prix mesuré sur les clôtures M1 atteint 81,6 %, proche des 80,3 % du rapport.

| | Rendement/an | Volatilité | Sharpe | Drawdown max (mensuel) | Corrélation avec BTC | Bêta |
|---|---|---|---|---|---|---|
| BTC, achat-conservation | 18,2 % | 70,3 % | 0,57 | 74,7 % | 1,00 | 1,00 |
| Chandelier avec ER | 29,4 % | 19,1 % | 1,46 | 16,7 % | −0,02 | −0,01 |
| Chandelier sans ER | 29,0 % | 20,6 % | 1,35 | 16,5 % | 0,02 | 0,01 |

Par période :

| | IS 2018-2022 : Sharpe / alpha (t-stat) | OOS 2023-2026 : Sharpe / alpha (t-stat) | BTC en IS / OOS (rendement/an, Sharpe) |
|---|---|---|---|
| Avec ER | 1,42 / +27,8 %/an (3,3) | 1,49 / +27,1 %/an (2,8) | 4,1 %, 0,44 / 38,8 %, 0,87 |
| Sans ER | 1,82 / +32,3 %/an (4,0) | 0,91 / +21,5 %/an (1,8) | idem |

- La stratégie est quasiment décorrélée de BTC (bêta proche de 0) : elle gagne à la baisse comme à la hausse (+53 % en 2018 quand BTC perd 71 %).
- **En OOS, l'alpha contre BTC reste significatif avec le filtre ER (t ≈ 2,8) mais à peine sans (t ≈ 1,8).** En rendement brut, la stratégie fait moins bien que BTC sur 2023-2026 (30,4 % contre 38,8 % par an), avec une volatilité bien plus faible.
- Un test de mélange BTC + stratégie n'a pas été fait.

## Contrôle de l'artefact de sortie

- **99,9 % des positions (3 653 sur 3 656) se terminent sur le stop du courtier** ; les trois autres sont deux sorties au marché sur signal de clôture (juillet 2018 et juillet 2019) et la fermeture de fin de test. La règle « clôture sous le Chandelier » n'est presque jamais exécutée : le stop, resserré à chaque clôture et ramené au break-even, est touché en cours de barre avant. En pratique le système est un breakout avec stop suiveur ATR plus break-even.
- Les pertes ne sortent donc pas à −1R pile : médiane −0,81R, et seulement 19,7 % des positions sortent à −1R (±0,1). 24 % des positions sortent à ±0,1R (break-even).
- Les gains sont rares et grands : 7,0 % des positions dépassent +2R, 1,7 % dépassent +5R, le 95e centile est à +2,5R.
- Les remplissages au stop du testeur sont idéalisés : pas de glissement ni de gap. En réel, les stops serrés (distance médiane à l'entrée : 1,7 % du prix, 10e centile : 0,8 %) subiraient du glissement, surtout le week-end et lors d'annonces (19 % des entrées ont lieu le samedi ou le dimanche).

## Coûts

- **Swap** : −101 951 USD avec ER, −126 216 USD sans ER, soit 10 % et 13 % du profit avant swap. Il est supporté uniquement par les positions longues ; il est nul sur les courtes dans ce test. En OOS : −76 216 USD (avec ER), soit 75 % du swap total, parce que le solde et les positions grossissent. Cause : la spécification du symbole fixe un swap de −20 % par an du prix courant pour les longues et 0 pour les courtes. Le testeur le facture sur 5 nuits par semaine (lundi à vendredi) alors que BTC cote 7 jours sur 7 : sur les 1 826 longues, 7 nuits donneraient 154 471 USD, le rapport en facture 101 951 USD, et l'écart correspond exactement aux nuits de samedi et dimanche.
- **Commission : 0 USD** dans le test. À vérifier selon le type de compte avant toute conclusion.
- Spread : celui du testeur (non mesuré séparément).

## Concentration des gains

| | Avec ER | Sans ER |
|---|---|---|
| Meilleure position / profit net | 13,6 % | 14,0 % |
| 5 meilleures positions / profit net | 36,7 % | 43,9 % |
| 10 meilleures positions / profit net | 58,8 % | 68,1 % |
| 20 meilleures positions / profit net | 98,9 % | 109,0 % |
| Profit sans les 10 meilleures | +369 268 USD | +277 880 USD |
| Profit sans les 20 meilleures | +9 944 USD | −77 998 USD |

- La meilleure position est une longue de 10 lots ouverte le 19 août 2026 à 64 823 USD et fermée le 21 août à 77 100 USD : +121 986 USD, soit +29,4R, parce que le stop initial était très serré par rapport au mouvement. Deux positions dépassent +20R.
- Une partie de la concentration vient du compounding : les gains récents sont réalisés sur un solde 10 fois plus gros. En rendement par position (profit / solde à l'entrée), les 10 meilleures représentent 39,5 % (avec ER) et 43,5 % (sans ER) du total.
- Le profil est celui d'un suiveur de tendance : beaucoup de petites pertes et de petits gains, quelques très gros gains. Les 20 meilleures positions sur 3 656 suffisent à produire le résultat.

## Ce que la validation a montré

- **Le filtre ER stabilise plus qu'il ne rapporte.** En IS, la version sans filtre est légèrement meilleure (36,0 % par an, Sharpe 1,82 contre 28,7 % et 1,42). En OOS, la version avec filtre est meilleure (Sharpe 1,49 contre 0,91, drawdown 16,4 % contre 25,6 %). L'écart OOS vient surtout de deux années : 2023 (+19,5 % contre −7,3 %) et 2025 (+24,1 % contre +2,1 %). Deux années ne suffisent pas pour conclure que le filtre aide durablement.
- **L'avantage par position est faible et diminue en OOS** : +0,136R en IS (t ≈ 3,6) puis +0,071R en OOS (t ≈ 2,0).
- **Le côté court s'efface en OOS** (profit factor normalisé 1,28 en IS, 1,06 en OOS), sur un BTC qui a monté de 38,8 % par an en moyenne.
- **Le réglage retenu est loin des valeurs classiques** : 4 clôtures en H1 (contre 22 à l'origine et 10 au départ de la recherche). C'est un breakout sur quelques heures, pas un suivi de tendance lent.

## Limites

1. **Backtest uniquement**, sur ticks synthétiques ; stops remplis sans glissement ; commission à 0 ; swap significatif sur les longues, avec le taux actuel (−20 %/an) appliqué à toute la période 2018-2026 (les taux historiques peuvent différer).
2. **Nombre de configurations testées non consigné** : la grille d'optimisation (nombre de clôtures, multiplicateur ATR, seuil ER), le critère d'optimisation et les réglages du break-even ne sont pas publiés. Le risque de sur-ajustement est plus élevé que ce que les statistiques seules suggèrent.
3. **OOS à relire avec prudence** : les deux runs (avec et sans ER) ont été comparés sur toute la période, donc le choix de garder le filtre n'est pas indépendant de la fenêtre OOS.
4. **Concentration extrême** : les 20 meilleures positions font 99 % du profit net, 2026 fait 39 % du profit, une seule position fait 14 %. Sans les 20 meilleures, le résultat est proche de zéro.
5. **Taille de position plafonnée à 10 lots** : 32,5 % des positions sont au plafond (39 % en IS, 26 % en OOS), donc le risque réel est inférieur à 0,9 % pour 28 % des positions (5e centile : 0,35 %). Le rendement n'est pas celui d'un risque fixe de 1 %. Aucun modèle d'impact de marché : 10 BTC représentent environ 600 000 USD de notionnel.
6. **Drawdown élevé** : 21,9 % du solde et 23,3 % de l'equity, 571 jours sous le sommet, 8 pertes consécutives. Pour tenir sous une limite de 10 % de drawdown (propfirm), il faudrait un risque de l'ordre de 0,4 % par trade (extrapolation linéaire, non testée).
7. Plus d'une position sur deux est perdante (51,5 %), et l'espérance par position est faible : le moindre coût supplémentaire (commission, glissement) l'entame vite.
8. Un seul actif, une seule période. BTC passe de 13 000 à 60 000 USD avec des chutes de 70 % : le résultat dépend d'un régime de très forte volatilité.

## Prochaines étapes

- Publier la grille d'optimisation (nombre de clôtures × multiplicateur ATR × seuil ER) et faire un test de stabilité : décaler chaque paramètre d'un pas.
- Relancer en ticks réels et avec les commissions réelles du compte.
- Ajouter un modèle de glissement sur les stops et un plafond de taille explicite.
- Mêmes paramètres sur un autre actif (ETHUSD, XAUUSD / MGC) pour tester la généralisation.
- Essai en temps réel sur compte démo.

## Fichiers

```
src/Chandelier_Exit_EA_v2.mq5          EA (MetaTrader 5)
Chandelier_Exit_BTCUSD_H1_ER.set       réglages retenus, avec filtre ER
Chandelier_Exit_BTCUSD_H1_noER.set     mêmes réglages sans filtre ER
docs/equity.svg                        solde (échelle log) et drawdown, avec / sans ER
docs/annual_returns.svg / .csv         rendements annuels
```
