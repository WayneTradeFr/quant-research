# Chandelier Exit : breakout de clôtures, filtre ER et filtre de tendance EMA, BTCUSD H1

EA MQL5 de suivi de tendance construit autour du Chandelier Exit de Chuck LeBeau. L'entrée est un breakout sur les plus hauts / plus bas des clôtures, dans le sens d'une EMA longue et quand le marché est directionnel (Efficiency Ratio). Le stop initial et le stop suiveur sont le Chandelier (plus haut des clôtures - k × ATR), recalculé à chaque clôture. Le projet documente l'optimisation IS, le test OOS, l'effet des deux filtres et les limites du résultat.

> **EN summary** — Close-based breakout with a Chandelier (ATR) trailing stop on BTCUSD H1, filtered by an Efficiency Ratio and a 300-period EMA trend filter (longs above, shorts below). Tested 2018-Nov 2026 (2,769 positions, 100k USD start, IC Markets demo, synthetic ticks). IS 2018-2022, then OOS 2023-Nov 2026 with frozen parameters; three versions are compared run by run (no filter, ER only, ER + EMA). **Full period: profit factor 1.25, expectancy +0.14R per position (t = 4.4), max balance drawdown 16.3% (equity 18.2%), monthly Sharpe 1.68, correlation with BTC about 0.** **Out-of-sample, ER + EMA beats the other two on expectancy (+0.105R vs +0.075R and +0.052R), drawdown (16.8% vs 20.5% and 29.8%) and annual return (37.7% vs 33.9% and 25.2%)**, and the short side survives (+0.08R vs about 0 without the trend filter). The edge per position still falls out-of-sample (+0.180R to +0.105R, t = 2.3). **The profit is concentrated: the 20 best positions make 90% of the net profit (without them +107k USD), and in the OOS run one position makes 34% of the profit.** Position size is capped at 10 lots on 40% of the positions of the full run. The MT5 buy-and-hold run on the same data returns +335k USD with swap disabled, and about -42k USD once the broker's long swap is applied. Backtest only, no live track record.

> Projet de recherche. Résultats de backtest uniquement, aucune performance réelle. Ceci n'est pas un conseil en investissement.

![Solde et drawdown](docs/equity.svg)

## Logique

Point de départ : le Chandelier Exit original (22 barres, 3 ATR) est conçu pour le daily. La version intraday est partie de 10 clôtures et 2,5 ATR en H1. Sur BTCUSD, l'optimisation IS retient **4 clôtures et 2,25 ATR**, avec un seuil ER minimum de 0,25 (version v2). La version v3 ajoute un **filtre de tendance EMA 300**.

| Bloc | Règle |
|---|---|
| Entrée longue | Close[1] > plus haut des 4 clôtures précédentes (barres 2 à 5), ER(10) ≥ 0,25 et Close[1] > EMA(300) |
| Entrée courte | Symétrique : Close[1] < plus bas des 4 clôtures précédentes, ER(10) ≥ 0,25 et Close[1] < EMA(300) |
| Stop initial | Chandelier = plus haut des 4 dernières clôtures − 2,25 × ATR(14) (symétrique en short) |
| Stop suiveur | Chandelier recalculé à chaque clôture ; le stop ne fait que se resserrer |
| Break-even | Stop ramené à l'entrée + spread quand le gain atteint +0,7R (mesuré sur le plus haut / plus bas de la barre clôturée) |
| Sortie sur clôture | Clôture sous le Chandelier (long) ou au-dessus (short) : fermeture à l'ouverture suivante. En pratique le stop est touché avant dans 99,9 % des cas (voir plus bas) |
| Risque | 1 % de l'equity par trade, lots calculés avec `OrderCalcProfit` jusqu'au stop, plafonnés au volume max du symbole |
| Désactivés | Filtre ADX, sorties d'invalidation (niveau cassé, ER, DI, ADX), time stop, give-back, limite de perte journalière |

L'EMA 300 en H1 représente environ 12,5 jours de cotation (BTC cote 24 h / 24). Une seule position à la fois, long et short autorisés. Le signal est calculé sur la dernière barre clôturée, l'ordre est passé à l'ouverture de la barre suivante.

Réglages exacts : [`Chandelier_Exit_v3_BTCUSD_H1_ER_EMA300.set`](Chandelier_Exit_v3_BTCUSD_H1_ER_EMA300.set) (v3, réglage retenu). Les fichiers `Chandelier_Exit_BTCUSD_H1_ER.set` et `_noER.set` reproduisent la v2 (sans filtre de tendance). Code : [`src/Chandelier_Exit_EA_v3.mq5`](src/Chandelier_Exit_EA_v3.mq5) (v3) et [`src/Chandelier_Exit_EA_v2.mq5`](src/Chandelier_Exit_EA_v2.mq5) (v2).

> Les valeurs par défaut du code (10 clôtures, 2,5 ATR, filtre ADX actif, sorties d'invalidation) sont les points de départ de la recherche, pas les réglages finaux : utilise les fichiers `.set`.

## Protocole de test

- **Étape 1 (v2)** : j’ai optimisé le nombre de clôtures, le multiplicateur ATR du stop et le seuil ER minimum uniquement en **IS 2018-2022**, ce qui donne 4 clôtures, 2,25 ATR et ER ≥ 0,25. Je n’avais pas consigné le nombre de configurations de cette grille historique.
- **Étape 2 (v3)** : j’ai optimisé le filtre de tendance uniquement en **IS 2018-2022** (voir ci-dessous) : filtre ER actif ou non × période de l’EMA de 50 à 500 par pas de 50, soit **20 configurations**. Critère : profit factor. Je les ai ensuite rejouées en OOS 2023 - nov. 2026 sans optimisation sur l’OOS, en déclarant que cette consultation limite le caractère aveugle du forward. Choix retenu : **ER actif, EMA 300**.
- Les autres réglages (break-even à 0,7R, ADX et sorties d'invalidation désactivés, ATR(14), ER(10)) sont fixes.
- **Six runs séparés pour l'IS / OOS** (base sans filtre, v2 avec ER, v3 avec ER et EMA 300), tous avec un dépôt de 100 000 USD : **IS** (2018-2022) et **OOS** (2023 - nov. 2026, repart de 100 000 USD, indépendant de l'IS). Plus un **run complet** de la v3 (2018 - nov. 2026, le solde compose sur toute la période), utilisé pour les statistiques globales.
- IC Markets (EU) Demo (build 6230), BTCUSD H1, levier 1:100, qualité d'historique 88 %, 70 228 barres, 16,55 millions de ticks sur la période complète. 99,9 % des sorties au stop tombent à des secondes multiples de 20 : les **ticks sont synthétiques** (générés depuis des barres M1).
- Les statistiques « par position » (R, espérance, concentration) sont recalculées à partir des transactions des rapports. Le profit factor « normalisé » divise chaque résultat par le solde à l'entrée, pour que les positions récentes (solde plus gros) ne dominent pas. Rendement annualisé et Sharpe sont calculés sur les rendements mensuels du solde.

## Choix du filtre de tendance

Profit factor MT5 des 20 passes (réglages de l'étape 1 inchangés). Le test d'un filtre de tendance a été fait d'abord a posteriori sur les positions de la v2, puis par un vrai backtest.

| Période EMA | IS avec ER | IS sans ER | OOS avec ER | OOS sans ER |
|---|---|---|---|---|
| 50 | 1,23 | 1,18 | 1,18 | 1,13 |
| 100 | 1,27 | 1,21 | 1,22 | 1,19 |
| 150 | 1,27 | 1,20 | 1,25 | 1,21 |
| 200 | 1,28 | 1,20 | 1,25 | 1,19 |
| 250 | 1,26 | 1,22 | 1,25 | 1,21 |
| **300** | **1,30** | 1,25 | **1,29** | 1,22 |
| 350 | 1,29 | 1,23 | 1,27 | 1,20 |
| 400 | 1,27 | 1,23 | 1,27 | 1,24 |
| 450 | 1,29 | 1,25 | 1,26 | 1,22 |
| 500 | 1,26 | 1,23 | 1,25 | 1,20 |

- **Le filtre ER fait mieux dans les 20 comparaisons** (10 périodes, IS et OOS) : il reste utile avec le filtre de tendance.
- **Il y a un plateau** : de 100 à 500, le profit factor IS avec ER reste entre 1,26 et 1,30. Seule l'EMA 50 est nettement plus faible. Le choix de la période compte donc peu ; 300 est le meilleur point en IS, et aussi en OOS (1,29), ce qui ne doit pas être lu comme une confirmation indépendante.
- Les 20 passes ont un profit factor supérieur à 1,12 en OOS, y compris la pire (EMA 50, sans ER).

## Résultats : période complète

Même dépôt, mêmes données ; la v2 est la même stratégie sans filtre de tendance.

| Métrique | v3 : ER + EMA 300 (retenu) | v2 : ER seul |
|---|---|---|
| Profit net | +1 109 184 USD | +895 745 USD |
| Rendement annualisé (composé, mensuel) | 32,3 % | 29,4 % |
| Profit factor (MT5) | 1,25 | 1,18 |
| Profit factor normalisé par le solde à l'entrée | 1,32 | 1,22 |
| Facteur de récupération | 7,83 | 8,03 |
| Sharpe (MT5, par transaction) | 1,53 | 1,06 |
| Sharpe mensuel | 1,68 | 1,46 |
| Drawdown max du solde (relatif) | 16,3 % | 21,9 % |
| Drawdown max de l'equity (relatif) | 18,2 % | 23,3 % |
| Positions | 2 769 (environ 310 par an) | 3 656 (environ 410 par an) |
| Positions gagnantes | 48,6 % | 48,5 % |
| Longues / courtes gagnantes | 44,6 % / 52,8 % | 44,5 % / 52,5 % |
| Gain moyen / perte moyenne (par position) | +1,02R / −0,69R | +0,97R / −0,71R |
| Espérance par position | +0,140R (+401 USD) | +0,104R (+245 USD) |
| t-stat de l'espérance en R | 4,43 | 3,96 |
| Pertes consécutives max | 8 positions | 8 positions |
| Plus longue période sous le sommet du solde | 171 jours | 571 jours |
| Durée d'une position (médiane / 90e centile) | 12,0 h / 37,0 h | 11,9 h / 37,5 h |
| Taille max d'une position | 10,0 lots (40 % des positions au plafond) | 10,0 lots (32,5 % au plafond) |

**Lecture**
- Le filtre retire 887 positions (24 % des entrées) : le profit net monte (+24 %) alors qu'il y a moins de trades. L'espérance par position passe de +0,104R à +0,140R, et le drawdown du solde de 21,9 % à 16,3 %.
- La plus longue période sous le sommet passe de 571 jours (juin 2022 - janvier 2024) à 171 jours (février - août 2021). Le drawdown le plus profond de la v3 va de février à mai 2021.
- Le facteur de récupération n'améliore pas (7,83 contre 8,03) : le profit net a augmenté, mais le drawdown n'a pas diminué dans la même proportion.

### IS / OOS : trois versions comparées

Six runs séparés, tous avec un dépôt de 100 000 USD et les mêmes réglages (4 clôtures, 2,25 ATR, ER ≥ 0,25 quand il est actif, break-even à 0,7R). Seuls les filtres changent : **base** (aucun filtre), **v2** (+ ER) et **v3** (+ ER et EMA 300). Chaque run repart de 100 000 USD : les profits nets IS et OOS ne s'additionnent pas. Drawdown mesuré à l'intérieur de chaque run.

| | Base IS | Base OOS | v2 IS | v2 OOS | v3 IS | v3 OOS |
|---|---|---|---|---|---|---|
| Positions | 2 123 | 2 126 | 1 835 | 1 777 | 1 383 | 1 354 |
| Positions gagnantes | 50,4 % | 48,2 % | 49,3 % | 48,0 % | 49,7 % | 47,5 % |
| Profit factor (MT5) | 1,19 | 1,13 | 1,16 | 1,20 | 1,30 | 1,29 |
| Profit factor normalisé | 1,26 | 1,14 | 1,25 | 1,21 | 1,41 | 1,30 |
| Espérance par position (t-stat) | +0,127R (3,7) | +0,052R (1,6) | +0,136R (3,6) | +0,075R (2,1) | +0,180R (4,1) | +0,105R (2,3) |
| Rendement annualisé | 36,0 % | 25,2 % | 28,7 % | 33,9 % | 36,3 % | 37,7 % |
| Sharpe mensuel | 1,82 | 0,96 | 1,42 | 1,40 | 1,98 | 1,34 |
| Drawdown max du solde (relatif) | 20,0 % | 29,8 % | 21,2 % | 20,5 % | 16,3 % | 16,8 % |
| Drawdown max de l'equity (relatif) | 22,4 % | 32,0 % | 23,3 % | 22,7 % | 18,2 % | 18,5 % |
| Profit net (USD) | +365 475 | +141 151 | +252 432 | +213 846 | +370 904 | +250 350 |
| Longues : espérance | +0,132R | +0,090R | +0,160R | +0,126R | +0,206R | +0,125R |
| Courtes : espérance | +0,121R | +0,013R | +0,113R | +0,022R | +0,157R | +0,080R |
| Profit sans les 10 meilleures positions | +80 345 | −22 596 | +15 552 | +26 170 | +119 736 | +32 212 |
| Alpha contre BTC, par an (t-stat) | +32,4 % (4,0) | +24,3 % (1,8) | +27,8 % (3,3) | +29,0 % (2,5) | +32,1 % (4,4) | +31,5 % (2,4) |

**Lecture**
- **En OOS, la v3 est la meilleure version sur presque tous les critères** : espérance +0,105R (contre +0,075R et +0,052R), profit factor normalisé 1,30 (contre 1,21 et 1,14), drawdown du solde 16,8 % (contre 20,5 % et 29,8 %), rendement 37,7 % (contre 33,9 % et 25,2 %). Seul le Sharpe mensuel est un peu plus bas que celui de la v2 (1,34 contre 1,40).
- **Sans aucun filtre, l'OOS est faible** : espérance +0,052R (t = 1,6, non significative), drawdown de 29,8 % et un côté court à +0,013R. C'est la version de départ qui se dégrade en OOS.
- **Le filtre ER seul n'est pas convaincant en IS** : le profit factor passe de 1,19 à 1,16 et le rendement de 36,0 % à 28,7 %. Il aide en OOS (25,2 % à 33,9 %, drawdown 29,8 % à 20,5 %). Les deux filtres sont complémentaires : à EMA 300, l'ER fait passer le profit factor IS de 1,25 à 1,30 (voir la grille).
- **Chaque filtre retire des positions** (OOS : 2 126, 1 777, 1 354), donc la significativité baisse même quand l'espérance monte.
- **L'avantage par position diminue en OOS pour les trois versions** : v3 +0,180R puis +0,105R. Il reste significatif (t = 2,3), mais l'edge OOS est modeste.
- Le run complet de la v3 coupé en IS / OOS par date d'entrée donne des résultats proches (OOS : profit factor normalisé 1,24, espérance +0,099R, 1 386 positions), mais le rendement annualisé OOS y est plus bas (27,2 %) : le solde grossit et le plafond de 10 lots, atteint par 40 % des positions, bride le risque. Les runs séparés servent donc à comparer les versions entre elles, le run complet aux statistiques globales.

### Rendement annuel (% du solde de début d'année)

![Rendements annuels](docs/annual_returns.svg)

| Année | v3 : ER + EMA 300 | v2 : ER seul | v2 sans ER | BTC achat-conservation |
|---|---|---|---|---|
| 2018 | +61,9 % | +53,0 % | +38,7 % | −72,2 % |
| 2019 | +39,8 % | +60,3 % | +58,5 % | +90,5 % |
| 2020 | +56,3 % | +35,3 % | +57,7 % | +304,8 % |
| 2021 | +8,8 % | +6,7 % | +32,8 % | +60,0 % |
| 2022 | +22,4 % | −0,4 % | +1,1 % | −64,2 % |
| 2023 | +7,4 % | +19,5 % | −7,3 % | +156,9 % |
| 2024 | +35,0 % | +24,4 % | +28,9 % | +120,5 % |
| 2025 | +26,0 % | +24,1 % | +2,1 % | −6,5 % |
| 2026 (jusqu'au 27 nov.) | +40,5 % | +53,1 % | +70,9 % | −31,8 % |

La v3 est positive chacune des 9 années, la plus faible étant 2023 (+7,4 %). Le gain le plus net face à la v2 est 2022 (+22,4 % contre −0,4 %), une année de marché baissier où le filtre de tendance retire les longues à contre-tendance. 2026 pèse 31 % du profit net de la v3 (348 759 USD sur 1 109 184).

## Comparaison avec l'achat-conservation de BTC

**Référence MT5.** Run d'achat-conservation sur les mêmes données (BTCUSD H1, 100 000 USD, 2018-01-02 → 2026-11-27) : 7,25 BTC achetés à 13 500 USD (levier de 0,98 au départ), position fixe jamais renforcée, vendue en fin de test à 59 770 USD. Ce run a été lancé avec le swap désactivé.

| | v3 : ER + EMA 300 | v2 : ER seul | BTC achat-conservation (rapport MT5) |
|---|---|---|---|
| Profit net | +1 109 184 USD | +895 745 USD | +335 460 USD (+335 %) |
| Solde final | 1 209 184 USD | 995 745 USD | 435 460 USD (57 620 USD après swap théorique) |
| Rendement annualisé | 32,3 % | 29,4 % | 18,0 % (−6,0 % après swap théorique) |
| Drawdown max de l'equity (relatif) | 18,2 % | 23,3 % | 80,3 % (56,3 % en montant, 516 706 USD) |
| Swap | −94 996 USD | −101 951 USD | 0 USD (swap désactivé) ; −377 840 USD en théorique |
| Profit net après swap | +1 109 184 USD | +895 745 USD | −42 380 USD (théorique) |

- Les deux ne sont pas comparables en taille : la stratégie risque 1 % de l'equity à chaque trade et compose ; l'achat-conservation garde une position fixe. Le point utile est le drawdown : BTC perd jusqu'à 80 % de l'equity, la stratégie 18 %.
- **Le B&H du rapport ne paie pas de swap.** Avec le swap du symbole (−20 % par an du prix courant pour les longues, 5 nuits par semaine, voir « Coûts »), tenir 7,25 BTC pendant 8,9 ans coûterait environ 377 840 USD : le profit de +335 460 USD deviendrait **−42 380 USD** (solde final 57 620 USD, environ −6,0 % par an). Calcul théorique, non un run MT5.

**Statistiques mensuelles.** Elles sont calculées sur les clôtures M1 de BTCUSD (même courtier), au dernier prix de chaque mois, avec la base d'achat du rapport (13 500 USD) et sans swap. Le rendement annualisé (18,2 %) est cohérent avec celui du rapport MT5 (18,0 %). Le drawdown du prix mesuré sur les clôtures M1 atteint 81,6 %, proche des 80,3 % du rapport.

| | Rendement/an | Volatilité | Sharpe | Drawdown max (mensuel) | Corrélation avec BTC | Bêta |
|---|---|---|---|---|---|---|
| BTC, achat-conservation | 18,2 % | 70,3 % | 0,57 | 74,7 % | 1,00 | 1,00 |
| Chandelier v3 | 32,3 % | 17,7 % | 1,68 | 14,8 % | 0,08 | 0,02 |
| Chandelier v2 (ER seul) | 29,4 % | 19,1 % | 1,46 | 16,7 % | −0,02 | −0,01 |

Alpha contre BTC (régression des rendements mensuels, runs séparés) :

| | IS 2018-2022 : alpha (t-stat) | OOS 2023-2026 : alpha (t-stat) | BTC en IS / OOS (rendement/an, Sharpe) |
|---|---|---|---|
| Base | +32,4 %/an (4,0) | +24,3 %/an (1,8) | 4,1 %, 0,44 / 38,8 %, 0,87 |
| v2 (ER seul) | +27,8 %/an (3,3) | +29,0 %/an (2,5) | idem |
| v3 (ER + EMA 300) | +32,1 %/an (4,4) | +31,5 %/an (2,4) | idem |

- La stratégie est quasiment décorrélée de BTC (bêta proche de 0) : elle gagne à la baisse comme à la hausse (+61,9 % en 2018 quand BTC perd 72 %).
- **L'alpha contre BTC reste significatif en OOS pour la v2 et la v3 (t ≈ 2,4 à 2,5)**, mais pas sans filtre (t ≈ 1,8).
- En OOS, la v3 fait mieux que BTC en Sharpe (1,34 contre 0,87) et du même ordre en rendement annualisé (37,7 % contre 38,8 %), avec une volatilité plus faible.
- Un test de mélange BTC + stratégie n'a pas été fait.

## Contrôle de l'artefact de sortie

- **99,9 % des positions (2 767 sur 2 769) se terminent sur le stop du courtier** ; les deux autres sont une sortie au marché sur signal de clôture et la fermeture de fin de test. La règle « clôture sous le Chandelier » n'est presque jamais exécutée : le stop, resserré à chaque clôture et ramené au break-even, est touché en cours de barre avant. En pratique le système est un breakout filtré avec stop suiveur ATR plus break-even.
- Les pertes ne sortent donc pas à −1R pile : médiane −0,78R, et seulement 17,4 % des positions sortent à −1R (±0,1). 23,4 % des positions sortent à ±0,1R (break-even).
- Les gains sont rares et grands : 7,4 % des positions dépassent +2R, 1,7 % dépassent +5R.
- Les remplissages au stop du testeur sont idéalisés : pas de glissement ni de gap. En réel, les stops serrés (distance médiane à l'entrée : 1,7 % du prix, 10e centile : 0,8 %) subiraient du glissement, surtout le week-end et lors d'annonces (17 % des entrées ont lieu le samedi ou le dimanche).

## Coûts

- **Swap** : −94 996 USD, soit 7,9 % du profit avant swap (−101 951 USD, 10,2 % pour la v2). Il est supporté uniquement par les positions longues ; il est nul sur les courtes. Il est de −22 145 USD pour les positions entrées en IS et de −72 852 USD pour celles entrées en OOS, parce que le solde et les positions grossissent. Cause : la spécification du symbole fixe un swap de −20 % par an du prix courant pour les longues et 0 pour les courtes. Le testeur le facture sur 5 nuits par semaine (lundi à vendredi) alors que BTC cote 7 jours sur 7 (vérifié sur les longues de la v2 : 154 471 USD en 7 nuits, 101 951 USD facturés).
- **Commission : 0 USD** dans le test. À vérifier selon le type de compte avant toute conclusion.
- Spread : celui du testeur (non mesuré séparément).

## Concentration des gains

| | v3 (période complète) | v2 (période complète) |
|---|---|---|
| Meilleure position / profit net | 11,4 % | 13,6 % |
| 5 meilleures positions / profit net | 35,0 % | 36,7 % |
| 10 meilleures positions / profit net | 57,1 % | 58,8 % |
| 20 meilleures positions / profit net | 90,4 % | 98,9 % |
| Profit sans les 10 meilleures | +475 699 USD | +369 268 USD |
| Profit sans les 20 meilleures | +106 562 USD | +9 944 USD |

- La meilleure position est une longue de 10 lots ouverte le 19 août 2026 à 64 351 USD et fermée le 21 août à 77 100 USD : +126 698 USD, soit **+36,3R**, parce que le stop initial était très serré par rapport au mouvement. C'est la seule position au-dessus de +20R.
- **Dans le run OOS séparé, la concentration est bien plus forte** : cette même position (6,77 lots dans ce run, +85 774 USD) fait 34 % du profit OOS, les 10 meilleures 87 %. Sans les 10 meilleures, il reste +32 212 USD ; sans les 20, −75 728 USD. Sans la seule meilleure, l'OOS fait +164 575 USD.
- En IS, la concentration est aussi élevée : les 10 meilleures font 68 % du profit, et sans les 20 meilleures le résultat est négatif (−33 228 USD).
- Une partie de la concentration vient du compounding : en rendement par position (profit / solde à l'entrée), les 10 meilleures représentent 36 % du total en période complète, contre 82 % dans le run OOS séparé (petit solde, donc pas de compounding pour amortir la meilleure position).
- Le profil est celui d'un suiveur de tendance : beaucoup de petites pertes et de petits gains, quelques très gros gains. **Le filtre de tendance a rendu le résultat un peu moins dépendant des 20 meilleures positions, mais pas indépendant d'elles.**

## Ce que la validation a montré

- **Les filtres améliorent l'OOS pas à pas** : de la base à la v3, l'espérance OOS passe de +0,052R à +0,075R puis +0,105R, et le drawdown du solde de 29,8 % à 20,5 % puis 16,8 %. Sur la période complète, le filtre de tendance réduit le drawdown de 21,9 % à 16,3 % et la plus longue période sous l'eau de 571 à 171 jours.
- **Le côté court survit en OOS avec le filtre de tendance** : +0,013R (base), +0,022R (v2), +0,080R (v3). C'est le principal gain structurel du filtre EMA.
- **Le filtre ER seul n'aide pas en IS, mais il aide avec l'EMA** : l'ER fait mieux dans les 20 comparaisons de la grille, donc les deux filtres se complètent.
- **L'avantage par position baisse en OOS** : +0,180R en IS, +0,105R en OOS (t ≈ 4,1 puis 2,3). Il reste significatif, mais l'edge OOS est plus faible.
- **Le réglage retenu est loin des valeurs classiques** : 4 clôtures en H1 (contre 22 à l'origine et 10 au départ de la recherche). C'est un breakout sur quelques heures, filtré par une tendance de 12 jours.

## Limites

1. **Backtest uniquement**, sur ticks synthétiques ; stops remplis sans glissement ; commission à 0 ; swap significatif sur les longues, avec le taux actuel (−20 %/an) appliqué à toute la période 2018-2026 (les taux historiques peuvent différer).
2. **Optimisation partielle consignée** : la grille de l'étape 2 (20 passes) est publiée ici, mais celle de l'étape 1 (nombre de clôtures, multiplicateur ATR, seuil ER) ne l'est pas, et ces trois paramètres ont été optimisés **sans** filtre de tendance. Le critère de la grille de l'étape 2 est le profit factor, qui ne tient pas compte du drawdown. Les réglages du break-even ne sont pas non plus détaillés.
3. **OOS à relire avec prudence** : l'EMA 300 est aussi le meilleur profit factor forward des 20 passes, et les 20 passes ont été consultées avant de fixer le réglage. Le plateau de la grille limite ce risque, mais le test OOS n'est pas parfaitement vierge.
4. **Concentration extrême** : en OOS, une seule position fait 34 % du profit et sans les 20 meilleures le résultat est négatif. En période complète, les 20 meilleures font 90 % du profit net, et 2026 en fait 31 %.
5. **Taille de position plafonnée à 10 lots** : 40 % des positions sont au plafond, donc le risque réel est inférieur à 0,9 % pour 35 % des positions (5e centile : 0,33 %). Le rendement n'est pas celui d'un risque fixe de 1 %. Aucun modèle d'impact de marché : 10 BTC représentent environ 600 000 USD de notionnel.
6. **Drawdown encore élevé** : 16,3 % du solde et 18,2 % de l'equity, 8 pertes consécutives. Pour tenir sous une limite de 10 % de drawdown (propfirm), il faudrait un risque de l'ordre de 0,5 % par trade (extrapolation linéaire, non testée).
7. Plus d'une position sur deux est perdante (51,4 %), et l'espérance par position est faible : le moindre coût supplémentaire (commission, glissement) l'entame vite.
8. Le filtre de tendance ajoute un paramètre et retire 24 % des positions de la période complète (24 % en OOS par rapport à la v2) : l'échantillon baisse, et la significativité en OOS reste modeste (t = 2,3).
9. Un seul actif, une seule période. BTC passe de 13 000 à 60 000 USD avec des chutes de 70 % : le résultat dépend d'un régime de très forte volatilité.

## Prochaines étapes

- Test de stabilité avec le filtre EMA 300 actif : décaler chaque paramètre (nombre de clôtures, multiplicateur ATR, seuil ER) d'un pas, puisqu'ils ont été optimisés avant le filtre.
- Relancer en ticks réels et avec les commissions réelles du compte.
- Ajouter un modèle de glissement sur les stops et un plafond de taille explicite.
- Même structure sur un autre actif (ETHUSD, XAUUSD / MGC) pour tester la généralisation.
- Essai en temps réel sur compte démo.

## Fichiers

```
src/Chandelier_Exit_EA_v3.mq5                  EA v3 (ER + filtre de tendance EMA)
src/Chandelier_Exit_EA_v2.mq5                  EA v2 (sans filtre de tendance)
Chandelier_Exit_v3_BTCUSD_H1_ER_EMA300.set     réglages retenus (v3)
Chandelier_Exit_BTCUSD_H1_ER.set               v2 avec filtre ER
Chandelier_Exit_BTCUSD_H1_noER.set             v2 sans filtre ER
docs/equity.svg                                solde (échelle log) et drawdown, v3 et v2
docs/annual_returns.svg / .csv                 rendements annuels
```

## December 2026 update: plateau, OOS and live demo

The same frozen-protocol machinery used to reject 100 intraday gold strategies ([study](../../../research/gold-100-strategies-rejected/README.md)) I applied to this EA on December 24, 2026:

- **My declared December protocol**: I optimized only on **IS 2018-2022**, sweeping **320 configurations** in the plateau grid. I then ran a single OOS pass on 2023-2026 with frozen parameters and **no optimization on OOS**.
- **Python replication, IS 2018-2022** (Binance BTCUSDT 1h, 5 bps round-trip spread): default parameters +0.023R (351 trades/year); my own parameter set **+0.050R** (413/year, PF 1.17, positive 5/5 years). The declared 320-configuration grid was **320/320 positive** (median +0.064R); the chosen plateau (period 6, multiplier 2.75, ER 0.30, BE 1.0R) reached **+0.120R** IS.
- **Single OOS pass 2023-2026**, criteria written before loading the data: plateau **+0.100R** (321/year, PF 1.34, t 2.48), my set **+0.092R** (427/year, PF 1.32, t 2.70), four positive years each, long and short both positive. The IS-to-OOS decay (-17%) is consistent with selection inflation, not fabrication.
- **Broker-feed check (MT5, 2026 only)**: on my own IC Markets feed the ranking flipped: my set net **$71,406**, PF **1.488**, equity DD 11.97%, vs plateau $44,752, PF 1.408, DD 14.98%. My decision: keep my set on demo; I do not replace a winning forward setting for a +0.008R OOS gap measured on a different feed.
- **Live demo**: combined Chandelier BTC **26 trades, approximately +0.39R expectancy**, the only demonstrated live edge in my demo, with honest caveats: small sample, and two trades (+5.27R, +4.28R) carry much of the net. On December 24, 2026, a trade closed at **+632.06 USD** on its positive trailing stop after floating around +1,300 USD at peak: the trailing mechanism giving back part of the move in exchange for staying in trends.

Same gate, same plateau discipline: intraday gold rules rejected 0/100, BTC trend-following retained. The difference is the terrain, not the leniency of the test.
