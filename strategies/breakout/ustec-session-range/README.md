# USTEC Session Range Breakout — USTEC M15

Stratégie de cassure de range de session sur CFD Nasdaq 100 (USTEC), un EA à deux fenêtres, codée en MQL5. **Statut : rejetée à l'ablation en in-sample, jamais testée en OOS.**

> **EN summary** — Session range breakout on USTEC M15, two windows (Asian range broken at the European open; US opening range broken intraday), in-sample 2019-2022 only. Both windows looked profitable (A: 674 trades, PF 1.097, +0.029R; B: 828 trades, PF 1.068, +0.019R) — but a random-direction ablation with identical timing, stops and exits came within **0.02–0.04R** of the real signal, far from the pre-registered 0.10R gap. The profit came from stop geometry and index drift, not from the breakout direction. **Rejected without optimisation; the 2023-2026 out-of-sample was never touched.**

## Idée

Le range formé pendant une session calme casse dans le sens du flux de la session suivante. Deux variantes du même EA, testées avec protocole et seuil identiques ; on garde celle qui survit, ou aucune. Position fermée dans la journée : aucun swap overnight (leçon du mean reversion USTEC).

## Logique (version testée)

- **Fenêtre A — range asiatique** : range de la nuit, ordres stop aux bornes armés pour le flux européen, sortie forcée avant l'ouverture du cash US.
- **Fenêtre B — ORB US** : range des 30 premières minutes du cash US (16h30-17h00 serveur), ordres stop aux bornes valables jusqu'à 19h00 serveur, sortie forcée 22h00 serveur.
- **Règles communes** : buffer aux bornes, filtre de largeur du range en multiple d'ATR14 H1, stop au côté opposé du range, pas de TP, un trade par jour, annulation du côté opposé dès remplissage.
- **Sizing** : risque 0,5 % d'equity, lots plafonnés, magic et commentaires distincts par fenêtre.
- Heures serveur IC Markets (GMT+2, GMT+3 pendant le DST US) : ouverture du cash US à 16h30 serveur toute l'année.

Code et fichier `.set` non publiés dans ce dépôt à ce stade ; paramètres déterminants ci-dessus.

## Protocole de test

- **IS du 2019-01-01 au 2022-12-31**, run 0 paramètres par défaut pour chaque fenêtre.
- **Seuil écrit avant les résultats** : espérance IS ≤ −0,05R → variante rejetée.
- **Ablation décisive** : direction aléatoire (5 seeds), mêmes horaires, stops et sorties. La vraie cassure doit battre la moyenne des seeds d'au moins 0,10R.
- OOS 2023-2026 réservé à un unique passage si critères IS remplis. Non atteint, OOS intact.
- Données : IC Markets (EU) Demo, USTEC M15, ticks réels, qualité d'historique 99 %. Dépôt initial 100 000 USD, levier 1:100. Commission 0 dans le testeur.

Détail de protocole pour B : les bornes de largeur initiales (0,3–2,0×ATR14 H1) filtraient 64 % des jours — la borne haute était sous le ratio médian observé (2,25). Elles ont été recalibrées sur les percentiles 5/95 du ratio mesuré en IS, **sans regarder le PnL** (1,35–3,70), puis le vrai run 0 relancé. Corriger un filtre qui rend le test non représentatif n'est pas optimiser ; choisir la borne qui maximise le profit l'aurait été.

## Résultats (IS 2019-2022, run 0)

| Métrique | A — range asiatique | B — ORB US (bornes recalibrées) |
|---|---|---|
| Positions | 674 | 828 |
| Profit net | +5 187 USD | +8 328 USD |
| Profit factor | 1,097 | 1,068 |
| Espérance par position | +0,029R | +0,019R |
| Positions gagnantes | 50,0 % | 47,1 % |
| Gain moyen / perte moyenne | 174 USD / −158 USD | 335 USD / −280 USD |
| Drawdown max | 3,8 % | 6,7 % |
| Concentration | −3 733 USD sans les 10 meilleurs | ≈ 0 sans les 5 meilleurs |

### Ablation direction aléatoire (5 seeds)

| | Vraie cassure | Moyenne des seeds | Écart |
|---|---|---|---|
| A | +7,70 USD/trade | −3,73 USD/trade (−2 060 USD net) | ≈ 0,04R |
| B | +10,06 USD/trade | +2,56 USD/trade (+2 110 USD net) | ≈ 0,02R |

Critère exigé : ≥ 0,10R. En fenêtre A, deux seeds aléatoires battent même la vraie stratégie en net.

### Par année (B, net)

![P&L annuel](annual_pnl.svg)

| Année | A : positions / net | B : positions / net |
|---|---|---|
| 2019 | 166 / +92 USD | 196 / +2 429 USD |
| 2020 | 149 / +654 USD | 198 / +1 255 USD |
| 2021 | 171 / +519 USD | 211 / +3 747 USD |
| 2022 | 188 / +3 922 USD | 223 / +897 USD |

## Coûts

- **Swap quasi nul par construction** (0 USD en A, −31 USD en B) : positions fermées le jour même.
- **Commission : 0 USD** dans le testeur. Spread : celui du broker, déjà dans les prix d'exécution — y compris aux bornes du range, là où les faux breakouts paient le spread deux fois.

## Verdict

**Rejetée à l'ablation**, malgré un PF > 1 et un net positif sur les deux fenêtres. L'essentiel du résultat vient de la géométrie (stop large, sortie temps, horaires) et de la dérive de l'indice sur 2019-2022, pas de la direction choisie par la cassure. Sans l'ablation, ces variantes auraient eu l'air « prometteuses » et auraient consommé l'OOS. Aucune optimisation.

## Limites (à lire avant toute conclusion)

1. **IS uniquement** : « pas d'edge de cassure démontré sur 2019-2022 », pas une preuve d'absence définitive.
2. **Concentration forte** : le net disparaît sans les 5-10 meilleurs trades, profil fragile même avant l'ablation.
3. **Un seul broker, un seul flux** ; le spread réel aux bornes en ouverture US serait probablement pire que le testeur.
4. Code et `.set` non publiés : reproduction exacte impossible depuis ce dépôt seul.
