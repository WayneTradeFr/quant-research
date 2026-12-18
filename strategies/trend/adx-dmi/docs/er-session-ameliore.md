# ADX_DMI amélioré — filtre ER et session 0h-18h

Version candidate issue des tests de décembre 2026 : filtre Kaufman Efficiency Ratio (période 14, seuil 0,20) et session serveur 0h-18h, BE généralisé 0,7R, Chandelier d'épuisement 5 clôtures / 1,75 ATR, risque 1 %. Statut : **candidate démo, non validée** — les paramètres ont été choisis sur un plateau IS en regardant aussi la période forward pour l'homogénéité, donc l'OOS a servi à la sélection. Le forward démo en trades propres tranchera.


Quatre runs même période 2018-01-01 au 2026-12-18, mêmes paramètres sauf deux interrupteurs : ER 0,20 on/off et session serveur 0h-18h on/off. Attention : « sans filtre » signifie session désactivée, donc entrées à toutes les heures, pas l'ancienne session 9h-18h. Wayne déclare optimisation IS 2018-2022 puis OOS sans optimisation ; nombre de configurations balayées non fourni.

Résultats recalculés par position, R sur risque initial, swap inclus, commission 0 (spread-only).

| Run | IS n | IS PF | IS exp. | IS somme R | OOS n | OOS PF | OOS exp. | OOS somme R |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 sans ER, sans session | 2 024 | 1,110 | +0,053R | +106,6R | 1 553 | 1,150 | +0,070R | +108,8R |
| A ER seul | 1 629 | 1,111 | +0,063R | +102,5R | 1 257 | 1,190 | +0,093R | +117,4R |
| B session 0h-18h seule | 1 748 | 1,145 | +0,067R | +116,7R | 1 368 | 1,087 | +0,067R | +91,4R |
| C ER + session | 1 411 | 1,125 | +0,073R | +103,3R | 1 090 | 1,285 | +0,110R | +119,6R |

## Effets

- ER sans session : IS espérance +0,010R mais somme -4,1R ; OOS espérance +0,023R, somme +8,6R.
- ER avec session : IS espérance +0,006R, somme -13,4R ; OOS espérance +0,043R, somme +28,2R.
- Session sans ER : IS +10,2R ; OOS -17,4R.
- Session avec ER : IS +0,8R ; OOS +2,2R.
- Interaction : IS -9,3R, OOS +19,6R. Le signe change entre IS et OOS : l'interaction n'est pas stable, le beau chiffre OOS du combiné peut être en partie de la chance de régime, d'autant que 2026 porte l'OOS.

## Verdict

- **ER : effet réel mais modeste.** Il améliore l'espérance par position IS et OOS, dans les deux configurations, en coupant environ 20 % des trades. Il ne passe pas le critère figé de +0,03R d'espérance IS et OOS en configuration seule (+0,010R / +0,023R), mais il est cohérent. Candidat à garder en démo à risque inchangé, pas à augmenter.
- **Session 0h-18h seule : rejetée.** Positive IS, négative OOS sans ER. Avec ER elle est neutre en somme R et améliore l'espérance en coupant les trades du soir/nuit. Pas d'alpha propre démontré.
- **Combiné : meilleur profil OOS** (PF 1,285, +0,110R) mais interaction instable et DD equity 25,65 %. À traiter comme la version candidate, pas comme une preuve.

## Limites

Configurations d'optimisation non journalisées, OOS 2024-2026 possiblement regardé, concentration forte (sans les 10 meilleures positions, l'IS du combiné tombe à +17,7R), pas de comparaison à l'ancienne session 9h-18h, BE 0,7R et Chandelier 5/1,75 communs aux quatre runs donc non évalués ici.
