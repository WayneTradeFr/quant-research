# USTEC VWAP Pullback — USTEC M15

Pullback vers le VWAP de session dans une tendance intraday, sur CFD Nasdaq 100 (USTEC), codé en MQL5. **Statut : rejetée après validation hors échantillon.**

> **EN summary** — Session-VWAP pullback continuation on USTEC M15, with built-in ablations (random direction, no VWAP slope, simple session mean, simplified combination). In-sample 2018-2022 was positive in every directional mode (+0.034R to +0.043R per position, ~200-250 trades/year), the first USTEC family here to clear its IS gates. A 5-mode optimisation with forward validation then collapsed out of sample: median OOS expectancy −0.016R to −0.024R in every mode, zero positive OOS passes for the three main modes, IS→OOS correlation −0.32, and random direction did as well as the signal. **Rejected: the IS edge was a 2020-2022 regime edge and does not survive the next regime.**

## Idée

Dans une tendance intraday établie, le VWAP de session ancré à l'ouverture du cash US agit comme prix moyen d'exécution des participants. Un repli qui approche le VWAP sans le perdre, puis repart dans le sens de la tendance, signalerait que les acheteurs (resp. vendeurs) défendent ce niveau. Mécanisme distinct des trois familles USTEC déjà rejetées dans ce dépôt : dip-buy z-score, session range breakout, last-30 momentum.

## Logique (version testée)

- **VWAP de session** ancré à 16h30 serveur (ouverture cash US 9h30 ET, serveur IC Markets GMT+2/+3), prix typique pondéré par tick volume, barres M15 clôturées. Décisions sur barre clôturée, entrée à l'ouverture suivante.
- **Tendance** : prix du bon côté du VWAP et pente du VWAP sur 4 barres dans le même sens.
- **Repli tenu** : la barre précédente approche le VWAP à 0,25×ATR14(M15) près sans clôturer de l'autre côté ; **reprise** : clôture au-delà de l'extrême de la barre de repli, dans le sens.
- **Bornes** : pas d'entrée si le prix est à plus de 1,5×ATR du VWAP ; entrées 17h30-21h15 serveur, max 2/jour, cooldown 4 barres, une position à la fois.
- **Sorties** : stop au-delà de l'extrême du repli, distance bornée [0,8 ; 2,0]×ATR14(M15), TP 1,6R, SL et TP en ordres en attente, flat forcé 22h55 serveur, jamais overnight en intention.
- **Sizing** : risque nominal 0,5 % d'equity, plafond 5 lots (plafond liant sur 94-95 % des trades, voir Limites).
- **Ablations intégrées** (`InpMode`) : 0 = complet ; 1 = direction aléatoire seedée ; 2 = sans filtre de pente ; 3 = moyenne simple des prix typiques au lieu du VWAP pondéré volume ; 4 = combinaison simplifiée (sans pente + moyenne simple), ajoutée après les ablations 2 et 3.

Code et fichier `.set` non publiés dans ce dépôt à ce stade ; paramètres déterminants ci-dessus.

## Protocole de test

- **IS 2018-01-01 → 2022-12-31**, run 0 paramètres par défaut, puis ablations. Gates écrits avant les résultats : rejet si espérance IS ≤ −0,05R, < 400 trades, ou espérance sans les 10 meilleurs ≤ −0,05R ; écart ≥ 0,10R exigé contre la direction aléatoire.
- **Optimisation** des 3 paramètres prévus (tolérance de repli 0,15-0,40 ATR, borne de distance 1,0-2,5 ATR, TP 1,0-2,4R) sur les 5 modes, 156 passes génétiques, avec **forward OOS** (période totale 2018.01.01-2026.12.01). Critères OOS pré-écrits : espérance ≥ +0,10R, PF ≥ 1,20, ≥ 100 trades, positif sans les 10 meilleurs.
- Données : IC Markets (EU) Demo, USTEC M15, ticks réels, qualité d'historique 99 %. Dépôt initial 100 000 USD, levier 1:100, compte spread seul (commission 0).

## Résultats IS (2018-2022, défauts)

| Mode | Positions | Profit net | PF | DD max | Espérance |
|---|---|---|---|---|---|
| 0 complet | 1 010 | +15 333 USD | 1,141 | 5,65 % | +0,0339R |
| 1 direction aléatoire (5 seeds, moy.) | ~1 000 | −2 250 USD | ~0,98 | — | −0,0213R |
| 2 sans pente | 1 208 | +25 545 USD | 1,188 | 8,38 % | +0,0427R |
| 3 moyenne simple | 1 077 | +19 045 USD | 1,169 | 5,67 % | +0,0420R |
| 4 simplifié (2+3) | 1 267 | +23 524 USD | 1,166 | 8,63 % | +0,0351R |

Lecture IS : gates de fréquence (~200-250 trades/an) et d'espérance passés, sans les 10 meilleurs encore positif. Mais l'écart contre la direction aléatoire (+0,055R) reste sous les 0,10R exigés, les écarts entre modes (~0,008R) sont très inférieurs à l'erreur standard (~0,035R), et le mode 4 échoue à son critère pré-écrit (≥ +0,05R). Surtout, concentration temporelle extrême : 2022 fournit 72-89 % de la somme des R, 2018-2019 est négatif.

### Par année (mode 2, le meilleur en IS)

![P&L annuel](annual_pnl.svg)

| Année | Positions | Profit net | Espérance |
|---|---|---|---|
| 2018 | 240 | −1 621 USD | −0,021R |
| 2019 | 235 | −1 955 USD | −0,103R |
| 2020 | 251 | +8 506 USD | +0,064R |
| 2021 | 236 | +4 632 USD | +0,117R |
| 2022 | 246 | +15 984 USD | +0,151R |

Longs et shorts positifs en IS (mode 2 : +0,052R / +0,030R) : pas un simple drift long. Sorties : ~48 % au stop (−1R), ~27 % au TP (+1,6R), ~25 % en sortie temps (+0,33R en moyenne).

## Résultats OOS (forward, optimisation 5 modes)

Aucun mode n'est rentable hors échantillon. Médianes des 156 passes : mode 0 −0,024R, mode 2 −0,018R, mode 3 −0,017R, mode 4 −0,016R, direction aléatoire −0,016R. Zéro passe positive en OOS pour les modes 0, 2 et 3 ; 3 passes sur 156 positives en IS et en OOS, dont 2 en direction aléatoire. Corrélation IS→OOS : −0,32. Les meilleures configurations IS s'effondrent : mode 0 +0,107R → −0,059R, mode 3 +0,098R → −0,062R, mode 2 +0,073R → −0,012R (PF OOS 0,990). L'optimisation IS pousse la borne de distance petite et le TP grand, exactement ce qui meurt en OOS ; les configurations les moins mauvaises dehors ont une borne large et un TP ~2,0R, sans devenir positives.

## Coûts

- **Spread** : 1,02 pt en moyenne aux entrées, coût moyen **0,032-0,034R par trade**, déjà dans les prix d'exécution — environ 45 % de l'edge brut IS. En années calmes (stop médian ~20 pts en 2019 contre ~75 pts en 2022), le même spread pèse 3 à 4 fois plus en R.
- **Commission** : 0 USD (compte spread seul).
- **Swap** : −102 USD (mode 0) / −40 USD (mode 2) au lieu de 0 : 3 trades entrés un 31 décembre, marché fermé avant l'heure de flat, tenus par-dessus le Nouvel An. Bug documenté, correctif identifié, sans effet sur le verdict.

## Verdict

**Rejetée.** Première famille USTEC positive en IS dans ce dépôt, et c'est précisément ce qui la rend instructive : un IS propre, des ablations, une fréquence confortable et des gates passés ne suffisent pas quand l'edge est un edge de régime (2020-2022 : volatilité et persistance intraday). Hors échantillon, le signal fait aussi bien que le hasard. Pas de forward test, pas de sélection de configuration sur l'OOS, pas de variante de secours.

## Limites (à lire avant toute conclusion)

1. **Plafond de lots liant** : 5 lots sur 94-95 % des trades, risque réel moyen ~0,21 % d'equity au lieu de 0,5 %. Le R (distance réelle au stop) reste valide ; profits et drawdowns en dollars sont sous-dimensionnés d'un facteur ~2,3 par rapport au risque visé. Le PF en R du mode 2 est de 1,09, contre 1,19 en dollars.
2. **Tick volume CFD** : le VWAP pondéré utilise un proxy de volume ; l'ablation mode 3 montre que la pondération n'apportait rien en IS.
3. **Optimisation génétique** : 156 passes échantillonnées, pas la grille complète ; les pics IS sont donc encore plus suspects que des maxima de grille exhaustive.
4. **Un seul broker, un seul flux** ; spread réel possiblement pire que le testeur, ce qui aggraverait un edge déjà négatif en OOS.
5. Code et `.set` non publiés : reproduction exacte impossible depuis ce dépôt seul.
