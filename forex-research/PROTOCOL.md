# Protocole de recherche — EUR/USD

Ce document est écrit et versionné **avant** le premier backtest. Les règles,
les paramètres de base et les seuils ci-dessous ne sont plus modifiés ensuite.
Toute modification ultérieure doit être une nouvelle version datée, et compte
comme une nouvelle hypothèse testée.

Résultat accepté d'avance : « aucune stratégie ne passe ».

## 1. Données

| Jeu | Période | Usage |
|---|---|---|
| Développement (in-sample) | 2009-01-01 → 2016-12-31 | Tous les tests, la robustesse, la sélection |
| Validation finale (out-of-sample) | 2017-01-01 → 2018-12-31, plus mars → septembre 2026 | Une seule exécution, sur une seule stratégie |

- Bougies M1 EUR/USD (prix bid), source HistData via `vdtdg/EURUSD-market-data`
  (2000–2018) et échantillon `getdata-finance` (2026).
- Horodatage source : heure locale de New York (vérifié : ouverture hebdomadaire
  à 17:00 toute l'année, pic de volatilité à 08:30 été comme hiver). Converti en
  UTC, puis en heure de Londres pour la stratégie C (changements d'heure inclus).
- **Limite connue** : aucune donnée entre 2019 et février 2026. Une stratégie
  validée ici resterait à confirmer sur cette période.
- Les données de validation ne sont ni chargées ni regardées tant qu'une
  stratégie n'a pas été sélectionnée.

## 2. Modèle d'exécution et de frais

- Capital simulé : 1 000 €. Risque : 0,5 % du capital courant par trade
  (taille = risque / distance au stop ; lots fractionnaires).
- Spread : 0,4 pip ; 1,5 pip pendant le rollover (16:00–18:00 New York).
- Commission : 0,7 pip aller-retour.
- Slippage : 0,2 pip sur chaque ordre stop ou au marché (entrée et stop loss) ;
  aucun sur le take profit (ordre limite).
- Achats exécutés à l'ask (bid + spread), ventes au bid. Un stop de position
  courte se déclenche sur l'ask.
- Si le stop et l'objectif sont touchés dans la même bougie M1 : le stop est
  retenu. En cas de gap au-delà du stop : sortie à l'ouverture.
- Sensibilité rapportée avec des frais ×1,5 et ×2.

## 3. Stratégie C — London Session Breakout (prioritaire)

Heures en heure de Londres. Jours : lundi à vendredi.

1. Range asiatique : plus haut et plus bas (bid) entre 00:00 et 08:00.
   Jour ignoré si le range fait moins de 10 pips ou si plus de 20 % des
   bougies M1 manquent.
2. Ordres placés à 08:00 : achat stop à (haut + 1 pip), vente stop à
   (bas − 1 pip). Valables jusqu'à 12:00.
3. Seul le premier déclenchement compte : un trade maximum par jour, pas de
   retournement. Si les deux se déclenchent dans la même bougie M1, pas de trade.
4. Stop loss : côté opposé du range (bas − 1 pip pour un achat, haut + 1 pip
   pour une vente).
5. Take profit : 1R.
6. Sortie au marché à 16:00 si ni stop ni objectif touché.

Grille de robustesse (24 variantes, base incluse) : fin du range {07:00, 08:00}
× stop {côté opposé, milieu du range} × objectif {1R, 1,5R, 2R} × sortie
horaire {16:00, 20:00}.

## 4. Stratégie A — Trend Following + pullback

Bougies H1 (UTC) construites à partir du M1.

Achat (vente : conditions miroir) :

1. Clôture au-dessus de l'EMA 200 et EMA 50 au-dessus de l'EMA 200.
2. Pullback : le plus bas de la bougie touche ou passe sous l'EMA 50.
3. Confirmation : la même bougie clôture au-dessus de l'EMA 50 et au-dessus de
   son ouverture.
4. Entrée au marché à l'ouverture de la bougie H1 suivante (ignorée si un trou
   de cotation la sépare du signal, par exemple le week-end).
5. Stop loss : plus bas des 10 dernières bougies H1 (signal inclus) − 1 pip.
   Trade ignoré si la distance au stop est inférieure à 8 pips.
6. Take profit : 2R. Pas de sortie horaire.
7. Une seule position à la fois.

Pas de RSI, pas de H4, pas de M15.

Grille de robustesse (81 variantes, base incluse) : EMA rapide {40, 50, 60}
× EMA lente {150, 200, 250} × recul du stop {5, 10, 20} × objectif {1,5R, 2R, 3R}.

## 5. Comparaison aux entrées aléatoires

- C : mêmes jours éligibles, minute d'entrée aléatoire entre 08:00 et 12:00,
  sens aléatoire, entrée au marché, même distance de stop que la stratégie ce
  jour-là, même objectif en R, même sortie horaire, mêmes frais.
- A : bougie H1 aléatoire, sens aléatoire, distance de stop tirée parmi celles
  de la stratégie, même objectif en R, mêmes frais.
- On tire 10 000 échantillons de même taille que la stratégie dans ce réservoir.
  p = part des échantillons aléatoires dont le R moyen égale ou dépasse celui
  de la stratégie.

## 6. Critères (tous requis, sur la configuration de base, in-sample)

| Critère | Seuil |
|---|---|
| Nombre de trades | ≥ 300 |
| Espérance nette | R moyen > 0 après frais |
| Profit factor | > 1,2 |
| Drawdown maximal | < 10 % |
| Robustesse | ≥ 70 % des variantes de la grille avec R moyen net > 0 |
| Entrées aléatoires | p < 0,05 |

La grille sert uniquement à mesurer la robustesse : on ne remplace pas la
configuration de base par la meilleure variante.

## 7. Sélection et validation finale

- Aucune stratégie ne passe : arrêt. Les données de validation restent intactes.
- Une seule passe : elle est sélectionnée.
- Les deux passent : celle dont la statistique t du R moyen est la plus élevée.
- La stratégie sélectionnée est exécutée **une seule fois** sur les données de
  validation, avec la configuration de base. Elle est validée si le R moyen net
  est > 0 et le profit factor > 1,0 ; sinon elle est rejetée, sans second essai.

---

# Version 2 — 13 décembre 2026 : stratégie D (effet horaire)

Ajout écrit et versionné **avant** tout test de cette stratégie. Les sections 1,
2, 5 (principe), 6 et 7 de la version 1 s'appliquent sans changement. Les
stratégies A et C restent rejetées et ne sont pas retestées.

C'est la troisième hypothèse testée sur les mêmes données de développement :
le risque de faux positif augmente d'autant, d'où le maintien du test contre
le hasard et de la validation finale unique.

## Origine

Règle publiée, reprise telle quelle sans ajustement : vendre EUR/USD pendant la
journée de bureau européenne, l'acheter pendant la journée américaine
(QuantRocket, « Exploiting Business Day Patterns in FX Markets », d'après
Breedon et Ranaldo, 2013). Les heures viennent de la publication, pas de nos
données.

## Règles (heure de New York, lundi à vendredi)

1. 03:00 : vente au marché. 11:00 : clôture de la vente.
2. 11:00 : achat au marché. 16:00 : clôture de l'achat.
3. Chaque jambe est un trade distinct, avec ses propres frais.
4. Stop loss de protection sur chaque jambe : 1 × l'amplitude journalière
   moyenne (haut − bas) des 14 jours ouvrés précédents. Pas de take profit.
5. Taille : 0,5 % du capital risqué à la distance du stop.
6. Jambe ignorée si aucune cotation n'existe dans les 5 minutes suivant
   l'heure d'entrée ou de sortie.

## Grille de robustesse (81 variantes, base incluse)

Heure de vente {02:00, 03:00, 04:00} × heure de bascule {10:00, 11:00, 12:00}
× heure de sortie {15:00, 16:00, 17:00} × stop {0,5 ; 1 ; 2} × amplitude.

## Témoin aléatoire

Mêmes jambes, mêmes heures, mêmes stops et mêmes frais, mais sens tiré à pile
ou face pour chaque jambe.

---

# Version 3 — 13 décembre 2026 : validation finale de la stratégie D

Écrit et versionné **avant** l'exécution.

**Écart assumé au protocole.** La stratégie D a été rejetée in-sample sur un
seul critère (profit factor 1,085 pour un seuil de 1,2). La validation finale
est lancée quand même, sur décision explicite, parce que les cinq autres
critères sont remplis. Le seuil a donc été abaissé après avoir vu le résultat :
la conclusion doit être lue avec cette réserve.

- Stratégie : D, configuration de base, sans aucun changement de règle, de
  frais ni de paramètre.
- Données : 2017-01-01 → 2018-12-31, et l'échantillon de mars à septembre 2026
  (source différente, nature bid ou mid non documentée).
- Une seule exécution. Les données de validation sont ensuite considérées
  comme consommées pour toute stratégie future.
- Verdict, sur l'ensemble des trades des deux périodes : validée si le R moyen
  net est > 0 et le profit factor > 1,0 ; rejetée sinon, sans second essai.
- Rapportés à titre d'information : résultats par période, par année, par
  jambe, et sensibilité aux frais.

---

# Version 4 — 13 décembre 2026 : autres paires

Écrit et versionné **avant** tout test sur ces paires.

## Données

- Nouvelle source : bougies M1 MetaTrader 5 (courtier Axi), 2007–2025, issues
  du dépôt public `lxloby/15-minute-quick-win-strategy`, avec le spread
  enregistré à chaque bougie.
- Paires disponibles hors EUR/USD : **EUR/JPY, GBP/JPY, CHF/JPY**. Ce sont les
  seules pour lesquelles un historique long est accessible ; aucune paire
  majeure en dollar (GBP/USD, USD/JPY…) n'a pu être obtenue.
- Horloge du courtier corrigée après mesure (heure de Berlin jusqu'au
  2014-11-22, heure d'Athènes jusqu'à fin 2019, puis New York + 7 h) et vérifiée
  contre l'historique EUR/USD déjà utilisé (écart médian ≤ 0,7 pip).
- Développement : 2009-01-01 → 2016-12-31. Validation finale : 2017-01-01 →
  2025-12-31, jamais chargée avant la sélection.
- EUR/USD 2019–2025 existe aussi dans cette source et reste en réserve, non
  utilisé.

## Frais

Spread réel enregistré à chaque bougie, sans commission (compte à spread), plus
0,2 pip de slippage sur les ordres stop et au marché. 1 pip = 0,01 pour les
paires en yen. Le reste de la section 2 est inchangé.

## Stratégies (configurations de base inchangées)

- **A. Trend Following** et **C. London Breakout** : règles des sections 3 et 4,
  sans aucun changement.
- **D-JPY. Effet horaire**, transposé selon le même principe publié (une devise
  se déprécie pendant ses propres heures de bureau) :
  1. Achat à 00:00 UTC (09:00 à Tokyo), clôturé à 03:00 New York.
  2. Vente à 03:00 New York, clôturée à 11:00 New York.
  3. Stop, taille et règle de cotation manquante : comme la stratégie D.
  Grille (81 variantes) : heure d'achat {23:00, 00:00, 01:00 UTC} × bascule
  {02:00, 03:00, 04:00} × sortie {10:00, 11:00, 12:00} × stop {0,5 ; 1 ; 2}.

## Tests multiples

Neuf tests (3 stratégies × 3 paires). Les critères de la section 6
s'appliquent, avec un seuil corrigé pour le test contre le hasard :
p < 0,05 / 9 = 0,0056.

## Sélection et validation

Au plus une combinaison (stratégie, paire) est sélectionnée : parmi celles qui
remplissent tous les critères, celle dont la statistique t est la plus élevée.
Elle est exécutée une seule fois sur 2017–2025, configuration de base ;
validée si R moyen net > 0 et profit factor > 1,0. Si aucune ne passe : arrêt,
sans validation.

---

# Version 5 — 13 décembre 2026 : validation finale de C sur EUR/JPY

Écrit et versionné **avant** l'exécution.

**Écart assumé au protocole**, sur décision explicite : London Breakout sur
EUR/JPY a été rejetée in-sample sur un seul critère (profit factor 1,183 pour
un seuil de 1,2). C'est aussi la seule des neuf combinaisons testées à
ressortir, ce qui augmente le risque de faux positif.

- Stratégie C, configuration de base, frais de la version 4, aucun changement.
- Données : EUR/JPY, 2017-01-01 → 2025-12-31. Une seule exécution.
- Les données de validation de GBP/JPY et CHF/JPY ne sont pas chargées.
- Verdict : validée si le R moyen net est > 0 et le profit factor > 1,0 ;
  rejetée sinon, sans second essai.
- Rapportés à titre d'information : résultats par année, sensibilité aux
  frais, comparaison au témoin aléatoire.

---

# Version 6 — 13 décembre 2026 : London Breakout avec entrée par ordre limite (EUR/JPY)

Écrit et versionné **avant** tout test de cette variante.

## Règles (C-L)

Identiques à la stratégie C, sauf l'entrée :

1. La cassure est détectée comme dans C (premier côté franchi entre 08:00 et
   12:00, heure de Londres). Aucun ordre stop n'est exécuté.
2. À la cassure, un ordre limite est placé au niveau de cassure (haut + 1 pip
   pour un achat, bas − 1 pip pour une vente), valable jusqu'à 12:00.
3. L'ordre est exécuté au niveau, sans slippage, dès qu'une bougie **suivante**
   revient le toucher (ask ≤ niveau pour un achat, bid ≥ niveau pour une vente).
   S'il n'est pas touché avant 12:00 : pas de trade.
4. Stop loss, take profit (1R depuis le niveau) et sortie à 16:00 inchangés.
   Dans la bougie d'exécution, seul le stop peut être touché (hypothèse
   prudente) ; l'objectif n'est compté qu'à partir de la bougie suivante.

Hypothèse d'exécution sensible, rapportée en plus de la base : exécution
seulement si le prix dépasse le niveau de 0,5 pip.

## Lecture des résultats

- Développement : EUR/JPY 2009–2016, six critères de la section 6 (grille de
  24 variantes de C, témoin aléatoire de C).
- **Il n'existe plus de données de validation vierges pour EUR/JPY** : 2017–2025
  a déjà servi à la version 5, et c'est son résultat qui motive cette variante.
  Le chiffre 2017–2025 est donc rapporté **à titre indicatif seulement** ; il
  ne constitue pas une validation.
- La variante est comparée à C (ordre stop) sur les mêmes jours et périodes.

---

# Version 7 — 17 décembre 2026 : stratégie Turtle sur Bitcoin et Ethereum

Écrit et versionné **avant** tout test. La stratégie et ses résultats
2021–2026 viennent d'une source externe ; l'objectif est de les vérifier de
façon indépendante.

## Données

Bougies M1 BTC/USDT et ETH/USDT (Binance, marché au comptant), août 2017 →
décembre 2026, dépôts publics `parshant231234-eng/*-Historical-Data`. Ces prix
ne sont pas ceux du courtier de la source (flux, spread et week-ends peuvent
différer) : un écart de résultat sur 2021–2026 est donc attendu.

## Deux périodes, deux rôles

- **2021-01-01 → fin des données : réplication.** Période déjà utilisée par la
  source pour choisir la stratégie et les marchés ; elle ne prouve rien.
- **2017-09-01 → 2020-12-31 : test indépendant.** Jamais utilisée par la
  source. C'est elle qui porte le verdict.

## Règles (telles que fournies)

- Bougies H4 calées sur 17:00 New York ; suivi intrabougie sur le M1.
- N = ATR (Wilder) de 20 bougies H4, pris sur la dernière bougie close à
  l'entrée, fixe pendant la position. 1 R = 2 N par unité.
- Système 1 : entrée quand le prix touche le plus haut (achat) ou le plus bas
  (vente) des 20 bougies H4 closes précédentes ; sortie sur le plus bas (plus
  haut) des 10 précédentes. Si la cassure précédente du système 1 (prise ou
  non, suivie sur une unité avec stop 2 N et sortie 10 bougies) était gagnante,
  le signal est ignoré.
- Système 2 : quand on est sans position, entrée sur le canal de 55 bougies,
  sortie sur le canal de 20.
- Une seule position à la fois. Stop : 2 N depuis la dernière entrée.
- Renforcement : jusqu'à 4 unités, une de plus à chaque avancée de 0,5 N
  depuis la dernière entrée ; le stop de toutes les unités suit.
- Sortie : stop ou canal de sortie, le premier touché. Achats et ventes.
- Exécution : au niveau, ou à l'ouverture de la bougie M1 si elle l'a déjà
  dépassé. Dans une même bougie M1, la sortie est testée avant le renforcement.
- Positions encore ouvertes à la fin : non comptées.

## Frais

Le spread de la source est inconnu. Hypothèse de base : 0,10 % du prix par
unité, aller-retour. Rapportés aussi : sans frais, 0,20 %, 0,40 %, et la base
plus 20 % par an de frais de portage sur la durée de détention.

## Verdict (test indépendant uniquement)

Pour chaque actif : total net > 0 R et profit factor > 1,0, frais de base.
La stratégie est dite « confirmée » si les deux actifs passent, « partiellement
confirmée » si un seul passe, « non confirmée » sinon. Sont aussi rapportés :
résultat par année, pire baisse en R, part de positions gagnantes.

## Lecture du risque

Une position complète porte 4 unités. Les résultats en R sont par unité : avec
x % du capital risqué par unité, la pire baisse en R se multiplie par x %.

# Version 8 — 26 décembre 2026 : Turtle sur neuf autres cryptos (test de solidité)

Écrite et enregistrée avant tout calcul sur ces actifs.

## Question

La stratégie Turtle H4 de la version 7 fonctionne-t-elle ailleurs que sur le
Bitcoin et l'Ethereum, sans aucun réglage ? Si son résultat vient d'un vrai
effet de tendance, il doit se retrouver sur d'autres cryptos. S'il vient d'un
hasard propre à deux actifs, il ne s'y retrouvera pas.

Ce test ne cherche pas une « meilleure » stratégie. Aucune stratégie ne gagne
à 100 %, et essayer des variantes jusqu'à ce que l'une passe ne prouverait
rien : la version 7 reste la seule configuration testée.

## Actifs

Les neuf grandes cryptos, hors BTC et ETH, pour lesquelles la même source
(Binance spot, M1) est disponible et qu'un courtier propose couramment :
SOL, XRP, BNB, ADA, LTC, DOGE, LINK, AVAX, DOT. Liste fixée avant le test,
toute l'histoire disponible de chaque actif est utilisée.

## Règles

Strictement celles de la version 7, paramètres inchangés (20/10, 55/20,
N = ATR 20, stop 2 N, 4 unités tous les 0,5 N). Un seul lancement.

## Frais

Base : 0,30 % du prix par unité, aller-retour. C'est le niveau mesuré en
démonstration chez un courtier sur BTC et ETH (décembre 2026) ; il est plus
sévère que la base de la version 7 (0,10 %). Rapportés aussi : sans frais,
0,10 %, 0,50 %, et 0,30 % plus 20 % par an de portage.

## Verdict

Un actif « passe » si, aux frais de base, total net > 0 R et profit factor
> 1,0 sur toute son histoire.

- « solide » : au moins 7 actifs sur 9 passent, et la somme des neuf est > 0 R ;
- « partielle » : 5 ou 6 passent ;
- « non confirmée » : 4 ou moins.

Rapportés aussi, à titre d'information : résultat par année, pire baisse en R,
part de positions gagnantes, nombre d'années positives.

## Limites connues d'avance

- Biais du survivant : ces neuf actifs sont ceux qui existent encore et sont
  devenus grands. Les cryptos disparues ne sont pas dans le test.
- Les neuf actifs évoluent souvent ensemble : neuf résultats ne valent pas
  neuf preuves indépendantes.
- Prix Binance spot, pas ceux d'un courtier ; les spreads réels sur ces actifs
  peuvent dépasser 0,30 %.

# Version 9 — 26 décembre 2026 : portefeuille Turtle sur onze cryptos

Écrite et enregistrée avant tout calcul de portefeuille.

## Question

Répartir le risque sur plusieurs cryptos, avec un risque plus petit sur
chacune, réduit-il assez les creux pour rendre la stratégie supportable ?

## Statut de ce test

Les résultats par actif (versions 7 et 8) sont déjà connus. Ce test n'apporte
donc pas une preuve nouvelle que la stratégie gagne : il mesure seulement
comment les gains et les pertes se combinent. Pour ne rien choisir après coup,
les onze actifs sont tous gardés, y compris les plus faibles (LTC, DOT).

## Construction

- Actifs : BTC, ETH, SOL, XRP, BNB, ADA, LTC, DOGE, LINK, AVAX, DOT. Règles
  Turtle de la version 7, inchangées, appliquées séparément à chaque actif.
- Période principale : du 2020-10-01 (les onze actifs existent) à la fin des
  données. Variante rapportée : depuis 2018-06-01, chaque actif entrant quand
  ses données commencent.
- Capital commun, intérêts composés. Chaque unité risque f % du capital
  réalisé au moment de son entrée ; son résultat est ajouté au capital à sa
  clôture.
- Frais de base : 0,30 % du prix par unité plus 20 % par an de portage.
  Rapporté aussi : 0,30 % sans portage, et 0,50 % avec portage.
- f testés : 0,05 %, 0,10 % (principal), 0,20 %.

## Verdict (période principale, f = 0,10 %, frais de base)

Le portefeuille est dit « tenable » si le pire creux est inférieur à 20 % du
capital et le rendement annualisé supérieur à 5 %. Sinon « non tenable ».

Rapportés aussi : résultat par année civile, durée du plus long creux, risque
ouvert maximal (somme des risques des unités ouvertes en même temps, en % du
capital), et le même calcul en R sans intérêts composés.

## Limites connues d'avance

- Le creux est mesuré sur le capital réalisé (à la clôture des unités). Le
  creux réel en cours de position est plus profond.
- Les tailles minimales des courtiers sont ignorées : avec un petit capital,
  un risque de 0,10 % par unité peut être impossible à exécuter.
- Biais du survivant, prix Binance spot, comme en version 8.

# Version 10 — 26 décembre 2026 : filtre de tendance lent, achat simple (cryptos)

Écrite et enregistrée avant tout calcul de cette règle.

## Idée et raison du choix

Les versions 7 à 9 montrent un effet de tendance réel sur les cryptos, mais
mangé par les frais (plus de 500 positions par actif) et par les ventes à
découvert. Cette version teste la forme la plus simple et la moins coûteuse du
même effet : détenir l'actif quand il est en tendance haussière, rester en
liquidités sinon. Pas de vente à découvert, pas de levier, pas de CFD.

## Règle

- Bougies journalières (00:00 UTC) construites à partir du M1 Binance spot.
- À la clôture du jour J : si clôture > moyenne simple des 100 dernières
  clôtures, la position cible est « investi », sinon « liquidités ».
- Tout changement est exécuté à l'ouverture du jour J+1.
- Frais : 0,25 % du montant à chaque achat et à chaque vente (commission et
  écart d'une plateforme au comptant). Rapporté aussi : 0,10 % et 0,50 %.
- Liquidités rémunérées à 0 %.

## Portefeuilles

- Principal : les onze actifs des versions 7 à 9, du 2020-10-01 à la fin des
  données. Le capital est partagé en onze parts égales au départ, chaque part
  suit sa règle, sans rééquilibrage.
- Période récente : même construction, repartant à parts égales le 2024-01-01.
  C'est la période où Turtle a cessé de gagner.
- Historique long (information) : BTC et ETH seuls depuis le 2017-12-01.
- Référence : acheter et garder les mêmes parts, mêmes frais d'entrée.

Les valeurs sont suivies chaque jour à la clôture ; le pire creux est mesuré
sur ces valeurs journalières (positions ouvertes comprises).

## Verdict

La règle est « validée » si les quatre conditions sont réunies :

1. Portefeuille principal : pire creux inférieur à 60 % de celui de la
   référence « acheter et garder ».
2. Portefeuille principal : rendement annualisé divisé par le pire creux
   supérieur à celui de la référence.
3. Période récente (2024-01-01 → fin) : résultat net positif.
4. Solidité : les conditions 1 à 3 tiennent aussi pour au moins quatre des cinq
   longueurs de moyenne 50, 75, 100, 150 et 200 jours.

Sinon « rejetée ». Aucune longueur n'est retenue après coup : la règle testée
est 100 jours, les autres ne servent qu'à la condition 4.

## Limites connues d'avance

- Ces données ont déjà servi aux versions 7 à 9 : je sais que ces actifs ont
  connu de grandes tendances. Ce test reste moins neutre qu'un test sur des
  données jamais vues.
- Biais du survivant (actifs encore cotés et devenus grands).
- Le gain d'une règle en achat simple dépend d'abord de la hausse des cryptos
  elles-mêmes ; le test mesure surtout si le filtre protège des grandes baisses.

# Version 11 — 26 décembre 2026 : retour à la moyenne journalier sur le Forex

Écrite et enregistrée avant tout calcul de cette règle.

## Idée

Toutes les règles testées jusqu'ici pariaient sur la poursuite d'un mouvement.
Celle-ci parie l'inverse : après un écart extrême par rapport à sa moyenne, une
paire de devises tend à y revenir. Peu de positions, tenues quelques jours.

## Données

Bougies M1 Axi avec spread enregistré (version 4), paires EUR/USD, EUR/JPY,
GBP/JPY, CHF/JPY. Bougies journalières se terminant à 17:00 New York.

- Sélection : 2009–2016, les quatre paires (2008 sert au calcul des moyennes).
- Réserve jamais utilisée, gardée pour une éventuelle validation : EUR/USD
  2019–2025, GBP/JPY et CHF/JPY 2017–2025. Non touchée par cette version.

## Règle

- z = (clôture − moyenne des 20 dernières clôtures) / écart-type des 20.
- À la clôture d'un jour, sans position : z < −2 → achat ; z > +2 → vente.
- Exécution au marché deux heures après le début du jour suivant (19:00 New
  York), pour éviter l'écart élargi du changement de jour.
- Stop à 3 × ATR(14 jours) du prix d'entrée. 1 R = 3 ATR.
- Sortie : à la clôture d'un jour où z a retraversé zéro, ou au bout de
  10 jours de détention ; exécutée au marché à 19:00 New York le jour suivant.
  Ou stop, s'il est touché avant.
- Une position à la fois par paire.

## Frais

Spread enregistré à chaque minute, glissement de 0,2 pip sur les ordres au
marché et les stops, pas de commission (comme en version 4). Les frais de
portage ne sont pas dans les données : une variante retire 1 pip par nuit de
détention. Rapporté aussi : spread × 1,5.

## Critères de sélection (2009–2016, quatre paires réunies)

Toutes les conditions doivent être réunies :

1. Au moins 200 positions.
2. Résultat moyen net > 0 R et profit factor > 1,2.
3. Résultat moyen > 0 R sur au moins trois des quatre paires.
4. Résultat moyen > 0 R dans la variante à 1 pip par nuit.
5. Solidité : résultat moyen > 0 R pour au moins 7 des 9 variantes
   (moyenne sur 15, 20 ou 30 jours × seuil 1,5, 2 ou 2,5).

Si une condition manque : « rejetée », sans réglage ultérieur. Si toutes
passent : « candidate », et une validation unique sur la réserve pourra être
décidée dans une version séparée.

# Version 12 — 26 décembre 2026 : rotation par force relative (cryptos)

Écrite et enregistrée avant tout calcul de cette règle. C'est la douzième
règle testée dans ce projet : plus on en teste, plus une réussite par hasard
devient probable. Le seuil statistique ci-dessous en tient compte.

## Idée

Les cryptos qui ont le plus monté récemment par rapport aux autres continuent,
en moyenne, de faire mieux pendant quelques semaines. La règle ne dit rien sur
la direction du marché : elle choisit seulement lesquelles détenir.

## Règle

- Univers : les onze actifs des versions 7 à 10, bougies journalières UTC.
- Chaque dimanche à la clôture : classement par rendement des 28 derniers
  jours. Les 3 premiers sont retenus, à parts égales.
- Exécution à l'ouverture du lundi. Frais : 0,25 % du montant échangé.
- Toujours investi (pas de filtre de marché), pas de levier, pas de vente à
  découvert.

## Périodes

- Principale : du 2020-11-02 à la fin des données (les onze actifs existent,
  avec 28 jours d'historique). Récente : depuis le 2024-01-01.

## Références

- Panier : les onze actifs à parts égales, rééquilibrés chaque lundi, mêmes
  frais.
- Hasard : 1 000 portefeuilles qui détiennent chaque semaine 3 actifs tirés au
  sort, mêmes frais. La valeur p est la part de ces portefeuilles qui
  finissent au moins aussi haut que la règle.

## Verdict

« Validée » si les quatre conditions sont réunies :

1. Période principale : valeur finale supérieure à celle du panier.
2. Période principale : valeur p face au hasard inférieure à 0,004 (seuil de
   0,05 divisé par douze règles testées).
3. Période récente : valeur finale supérieure à celle du panier.
4. Solidité : sur les 12 variantes (durée 14, 28, 56 ou 84 jours × 2, 3 ou
   4 actifs retenus), au moins 9 finissent au-dessus du panier sur la période
   principale.

Sinon « rejetée ».

## Limites connues d'avance

- Même validée, la règle resterait entièrement exposée aux baisses du marché
  des cryptos : elle ne mesure que la qualité de la sélection.
- Onze actifs seulement, tous survivants ; les études publiées portent sur des
  centaines d'actifs.

# Version 13 — 26 décembre 2026 : filtre de tendance mensuel sur les actions américaines

Écrite et enregistrée avant tout calcul. Treizième règle testée du projet.

## Idée et statut

Règle publiée par Mebane Faber en 2007 : rester investi en actions seulement
quand l'indice est au-dessus de sa moyenne de 10 mois. Je connais sa réputation
(elle réduit les grandes baisses, au prix d'un rendement souvent inférieur en
marché haussier) : ce test est une vérification avec nos frais et notre
méthode, pas une découverte. La période postérieure à la publication (depuis
2007) est la seule vraiment « jamais vue » par son auteur.

## Données

S&P 500 mensuel de Robert Shiller, 1871–2026, avec dividendes
(dépôt `datasets/s-and-p-500`). Les prix sont des moyennes mensuelles : pour
qu'aucune information future ne soit utilisée, la décision prise avec le mois
m est exécutée au prix moyen du mois m+1 et porte sur le rendement de m+1 à
m+2. Le dernier mois, provisoire, est écarté.

## Règle

- Indice de rendement total : prix plus un douzième du dividende annuel
  chaque mois (dividende manquant : dernière valeur connue).
- Fin du mois m : si le prix dépasse la moyenne des 10 derniers prix
  mensuels (m compris), position « actions », sinon « liquidités ».
- Liquidités rémunérées à 0 % (hypothèse prudente). Rapporté aussi, pour
  information : liquidités au taux long de la série.
- Frais : 0,20 % du capital à chaque changement de position.
- Résultats en valeur nominale, suivis chaque mois.

## Périodes

Complète : 1872 à 2026. Après publication : 2007 à 2026. Rapporté aussi par
tranches (1872–1925, 1926–1969, 1970–2006).

## Verdict

« Validée » si les quatre conditions sont réunies, face à « acheter et garder »
le même indice :

1. Période complète : pire creux inférieur à 60 % de celui de la référence.
2. Période complète : rendement annualisé divisé par le pire creux supérieur
   à celui de la référence.
3. Après publication : pire creux inférieur à 60 % de celui de la référence,
   et rendement annualisé au moins égal à la moitié de celui de la référence.
4. Solidité : les conditions 1 à 3 tiennent pour au moins quatre des cinq
   durées 6, 8, 10, 12 et 14 mois.

Sinon « rejetée ».

## Limites connues d'avance

- Un seul marché, celui qui a le mieux réussi au monde sur la période.
- Creux mesurés sur des moyennes mensuelles : les creux réels au jour le jour
  sont plus profonds, pour la règle comme pour la référence.
- Ce n'est pas un robot de trading : une décision par mois.

# Version 14 — 26 décembre 2026 : la règle des 10 mois hors des États-Unis

Écrite et enregistrée avant tout calcul. Quatorzième test du projet.

## Question

La version 13 a montré, sur le seul marché américain, que la règle des 10 mois
réduit les grandes baisses. Est-ce vrai ailleurs, ou est-ce propre au marché
qui a le mieux réussi au monde ?

## Données

Cours journaliers de huit indices nationaux hors États-Unis, tous ceux que
contient le dépôt `roman807/Predicting-Stock-Market-Crashes` (source Yahoo
Finance) : DAX (Allemagne, depuis 1987), Nikkei 225 (Japon, 1965), Hang Seng
(Hong Kong, 1986), SMI (Suisse, 1990), Sensex (Inde, 1997), Bovespa (Brésil,
1993), IPC (Mexique, 1991), SSE (Chine, 1995). Fin des données : automne 2018.
Seule la qualité des fichiers a été regardée avant d'écrire ce texte (dates,
trous, sauts de cours) ; aucun indice n'est écarté.

## Règle

- À la dernière clôture de chaque mois : si elle dépasse la moyenne des dix
  dernières clôtures de fin de mois (celle-ci comprise), position « actions »,
  sinon « liquidités » à 0 %.
- Exécution à la clôture du premier jour de bourse du mois suivant.
- Frais : 0,20 % du capital à chaque changement. Valeur suivie chaque jour.
- Monnaie locale, sans dividendes (sauf le DAX, qui les inclut), pour la règle
  comme pour la référence « acheter et garder ».

## Verdict

Un indice « passe » si, sur toute son histoire, le pire creux de la règle est
inférieur à 60 % de celui de la référence et si son rendement annualisé divisé
par le pire creux est supérieur à celui de la référence.

« Confirmée hors États-Unis » si les trois conditions sont réunies :

1. Au moins 6 indices sur 8 passent.
2. Sur 2007–2018 (après publication de la règle), le pire creux de la règle
   est inférieur à 60 % de celui de la référence pour au moins 6 indices sur 8.
3. Solidité : la condition 1 tient aussi pour au moins trois des quatre durées
   6, 8, 12 et 14 mois.

Sinon « non confirmée ».

## Limites connues d'avance

- Sans dividendes, la référence est plus pénalisée que la règle (elle est
  investie tout le temps) : la comparaison des rendements avantage un peu la
  règle. Les creux, eux, sont peu touchés.
- Liquidités à 0 % en monnaie locale : très sévère dans les pays à forte
  inflation (Brésil, Mexique, Inde), où cela avantage la référence.
- Les données s'arrêtent en 2018.
