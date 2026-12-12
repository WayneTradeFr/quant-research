# USTEC : trois familles testées, trois familles rejetées

*Recherche menée le 12 décembre 2026. Statut : **fermé** — aucune des trois
familles n'a franchi les critères écrits avant les résultats, l'out-of-sample
2023-2026 n'a jamais été touché.*

Ce document publie des résultats négatifs à dessein. Un dépôt de recherche qui
ne montre que ses stratégies retenues donne une image fausse du processus :
l'essentiel du travail consiste à rejeter des idées proprement, vite, et pour
des raisons écrites à l'avance. Trois familles différentes sur le même actif
(USTEC, CFD Nasdaq 100 chez IC Markets) ont été testées le même jour, avec le
même protocole, et rejetées toutes les trois — chacune pour une raison
différente, et chacune instructive.

## Protocole commun

- **In-sample uniquement** : 2019-01-01 → 2022-12-31, ticks réels, compte démo
  IC Markets (EU), risque nominal 0,5 % d'equity par trade, lots plafonnés.
- **Seuil de rejet écrit avant les résultats** : espérance nette de coûts
  ≤ −0,05R par position en IS → famille rejetée, sans optimisation de secours.
- **Ablation direction aléatoire** quand le run 0 est positif : mêmes horaires,
  mêmes stops, mêmes sorties, direction tirée au hasard (5 seeds). La vraie
  stratégie doit battre la moyenne des seeds d'au moins 0,10R, sinon le signal
  n'apporte rien au-delà de la géométrie des stops et des horaires.
- **OOS protégé** : 2023-2026 réservé à un unique passage, seulement si les
  critères IS sont remplis (espérance ≥ +0,10R, PF ≥ 1,20, ≥ 100 trades,
  positif sans les 10 meilleurs). Aucune famille n'y est arrivée.
- Commission 0 dans le testeur (CFD indice) : le coût est le spread, déjà dans
  les prix d'exécution. Le swap, lui, est réel dès qu'une position passe la nuit.
- Heures serveur IC Markets (GMT+2, GMT+3 pendant le DST US) : l'ouverture du
  cash US tombe à 16h30 serveur toute l'année.

## 1. Mean reversion dip-buy (H1 puis M15) — rejetée au gate

**Hypothèse.** En tendance journalière haussière et volatilité calme, un écart
négatif marqué à la moyenne horaire (z-score ≤ −1,8 sur 24 barres) se résorbe :
acheter la baisse confirmée, long uniquement (la dérive positive de l'indice
rend le short mean reversion structurellement hostile).

**Règles testées.** Filtres : close D1 > SMA100 D1, ATR14/ATR120 ≤ 1,5.
Entrée buy stop au plus haut de la barre de signal, stop à 2×ATR14, pas de TP,
sortie au retour à la moyenne ou après 24 barres.

**Résultats IS 2019-2022.**

| Variante | Trades | PF | Espérance | Swap total |
|---|---|---|---|---|
| H1, code original | 292 | 0,764 | −0,0995R | −4 011 $ |
| M15, horizons traduits (moyenne 96 barres, ATR sur H1) | 317 | 0,757 | −0,0995R | −6 529 $ |

**Lecture.** Le swap coûte environ −0,05R par trade, mais il n'explique pas
tout : l'espérance « prix seul » reste ≈ −0,05R. Même gratuite à détenir, la
mécanique ne gagne pas. Les deux variantes tombent sous le seuil de −0,05R :
famille fermée sans optimisation. Leçon retenue pour la suite : sur CFD
indice, toute stratégie qui passe la nuit paie un loyer ; les deux familles
suivantes ont été conçues fermées avant la clôture, swap nul par construction.

## 2. Session range breakout (M15, deux fenêtres) — rejetée à l'ablation

**Hypothèse.** Le range formé pendant une session calme casse dans le sens du
flux de la session suivante : range asiatique cassé à l'ouverture européenne
(fenêtre A), ou range des 30 premières minutes du cash US cassé dans la
journée (fenêtre B). Un seul EA, fenêtre en paramètre, ordres stop aux bornes,
stop au côté opposé du range, sortie forcée le jour même.

**Résultats IS 2019-2022, run 0.**

| Fenêtre | Trades | PF | Espérance | Net | Sans les meilleurs |
|---|---|---|---|---|---|
| A — range asiatique | 674 | 1,097 | +0,029R | +5 187 $ | −3 733 $ sans les 10 meilleurs |
| B — ORB US (bornes recalibrées) | 828 | 1,068 | +0,019R | +8 328 $ | ≈ 0 sans les 5 meilleurs |

Détail qui compte pour B : les bornes de largeur initiales (0,3–2,0×ATR14 H1)
filtraient 64 % des jours — la borne haute était sous le ratio médian observé
(2,25). Elles ont été recalibrées sur les percentiles 5/95 du ratio mesuré en
IS, **sans regarder le PnL** (1,35–3,70), puis le vrai run 0 a été relancé.
Corriger un filtre qui rend le test non représentatif n'est pas optimiser ;
choisir la borne qui maximise le profit l'aurait été.

**Ablations décisives.** Direction aléatoire, tout le reste identique, 5 seeds :

- Fenêtre A : moyenne des seeds −2 060 $ (payoff −3,73 $/trade contre +7,70 $
  pour la vraie cassure), écart ≈ 0,04R — loin des 0,10R exigés.
- Fenêtre B : moyenne des seeds +2 110 $ (payoff +2,56 $ contre +10,06 $),
  écart ≈ 0,02R. Deux seeds aléatoires battent même la vraie stratégie en A.

**Lecture.** Les deux fenêtres affichent un PF > 1 et un net positif, et
pourtant le signal de cassure n'ajoute presque rien : l'essentiel du résultat
vient de la géométrie (stop large, sortie temps, horaires) et de la dérive de
l'indice sur 2019-2022, pas de la direction choisie. Sans l'ablation, ces deux
variantes auraient eu l'air « prometteuses » et auraient consommé l'OOS.
Famille fermée, aucune optimisation.

## 3. Last-30-minutes momentum (M15) — rejetée au gate

**Hypothèse.** Littérature intraday (Gao, Han, Li, Zhou) : le rendement de la
première demi-heure du cash US prédit celui de la dernière demi-heure, même
signe, via les rééquilibrages de fin de journée. Entrée à 22h30 serveur dans
le sens du signal du matin (seuil 0,25×ATR14 H1), sortie 22h55, stop
0,5×ATR14 H1, un trade par jour, zéro overnight.

**Résultats IS 2019-2022, run 0.** 836 positions, net −4 809 $, PF 0,903,
win rate 41,5 %, payoff 1,27, espérance **−0,062R** — sous le seuil de
−0,05R. Une seule année positive (2020, +0,059R, volatilité Covid) ; les deux
côtés négatifs (longs −0,077R, shorts −0,044R) ; sans les 10 meilleurs
trades, −0,102R.

**Lecture.** La mécanique qui tue : 38 % des trades sortent au stop à −1R,
pendant que les sorties temps rapportent +0,52R en moyenne. Un stop à
0,5×ATR H1 dans une fenêtre de 25 minutes se fait toucher trop souvent pour
que la continuation paie le spread de fin de session. S'ajoute un écart avec
la littérature : la version testée exclut le gap overnight, que l'article
source inclut dans le signal. L'effet documenté sur actions US ne se transpose
pas, sous cette forme, à un CFD indice. À noter aussi : le plafond de 5 lots a
lié sur tous les trades (risque réel moyen ≈ 0,13 % d'equity, pas 0,5 %) —
le R, calculé sur la distance réelle au stop, reste valide, mais le drawdown
en dollars est flatteur.

## Synthèse

| Famille | Espérance IS | Critère qui a tranché | OOS |
|---|---|---|---|
| MR dip-buy H1/M15 | −0,0995R | gate −0,05R | non touché |
| Session range breakout A/B | +0,029R / +0,019R | ablation < 0,10R | non touché |
| Last-30 momentum | −0,062R | gate −0,05R | non touché |

Trois leçons qui valent plus que les stratégies :

1. **Le coût de détention est un paramètre de stratégie.** Le swap a coûté
   ~0,05R/trade au mean reversion ; concevoir « fermé avant la clôture » a
   éliminé ce poste pour les familles suivantes.
2. **Un PF > 1 ne prouve pas un signal.** Le breakout gagnait de l'argent en
   IS ; l'ablation aléatoire a montré que le hasard directionnel, avec la même
   géométrie, faisait presque aussi bien. Sans ce test, on aurait optimisé du bruit.
3. **Les seuils écrits avant les résultats protègent des négociations après
   coup.** Le last-30 à −0,062R est « proche de zéro » ; c'est exactement le
   cas où l'on est tenté de retoucher un paramètre. Le gate a fermé la famille
   en une soirée de test.

## Limites de cette documentation

- Résultats IS uniquement, par construction : ils disent « pas d'edge démontré
  sur 2019-2022 avec ces mécaniques », pas « aucun edge n'existe sur USTEC ».
- Un seul broker, un seul flux de ticks, spread du testeur : les coûts réels
  en exécution live seraient probablement pires, jamais meilleurs.
- Les codes sources et fichiers `.set` de ces trois EA ne sont pas publiés
  dans ce dépôt à ce stade ; les paramètres déterminants sont décrits
  ci-dessus, mais la reproduction exacte demanderait les fichiers.
- L'espérance en R est calculée sur la distance réelle au stop de chaque
  position ; les montants en dollars dépendent du sizing (plafond de lots
  liant, voir famille 3) et ne sont pas comparables entre familles.
