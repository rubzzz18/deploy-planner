# Forex Strategy Research — EUR/USD

Backtest de deux stratégies selon un protocole fixé à l'avance : voir
[PROTOCOL.md](PROTOCOL.md) (versionné avant le premier résultat).

## Résultat in-sample (2009–2016, frais inclus)

**Aucune des deux stratégies ne passe. Aucune n'est sélectionnée ; les données
de validation (2017–2018, 2026) n'ont pas été utilisées.**

| | C. London Breakout | A. Trend Following | Seuil |
|---|---|---|---|
| Trades | 1 815 | 819 | ≥ 300 |
| Taux de réussite | 50,7 % | 32,7 % | — |
| R moyen net | −0,011 | −0,051 | > 0 |
| Profit factor | 0,97 | 0,93 | > 1,2 |
| Drawdown maximal | 17,1 % | 26,6 % | < 10 % |
| Variantes positives | 12 % (3 sur 24) | 25 % (20 sur 81) | ≥ 70 % |
| p contre entrées aléatoires | 0,094 | 0,46 | < 0,05 |
| Capital final (départ 1 000 €) | 889 € | 797 € | — |
| R moyen sans aucun frais | +0,023 | −0,010 | — |
| Verdict | Rejetée | Rejetée | |

- C est proche de zéro avant frais et les frais la rendent perdante. Elle fait
  un peu mieux que le hasard, sans atteindre le seuil de significativité.
- A ne se distingue pas d'entrées aléatoires, même sans frais.
- Années positives : 3 sur 8 pour C, 1 sur 8 pour A.

Détail complet (par année, grilles, sensibilité aux frais) :
`results/insample.json`.

## Version 2 — stratégie D, effet horaire (2009–2016, frais inclus)

Règle publiée reprise telle quelle : vente EUR/USD de 03:00 à 11:00 (New York),
achat de 11:00 à 16:00. **Rejetée in-sample sur un seul critère (profit factor), puis rejetée en
validation finale (voir version 3).**

| | D. Effet horaire | Seuil |
|---|---|---|
| Trades | 4 140 | ≥ 300 |
| R moyen net | +0,012 (t = 1,89) | > 0 |
| Profit factor | 1,085 | > 1,2 |
| Drawdown maximal | 9,4 % | < 10 % |
| Variantes positives | 81 sur 81 | ≥ 70 % |
| p contre sens aléatoire | < 0,0001 | < 0,05 |
| Années positives | 8 sur 8 | — |
| Capital final (départ 1 000 €) | 1 281 € (≈ 3,1 % par an) | — |
| Gain brut par jambe | +3,15 pips, pour 1,5 pip de frais | — |
| Frais ×1,5 / ×2 | R moyen +0,006 / −0,002 | — |

L'effet existe et il est stable, mais il est mince : la moitié du gain brut
part en frais, et des frais doublés l'annulent. Détail :
`results/insample_v2.json` (`python run_insample_v2.py`).

## Version 3 — validation finale de la stratégie D (hors échantillon)

Lancée malgré le rejet in-sample, par décision explicite (écart noté dans
PROTOCOL.md). Une seule exécution. **Résultat : rejetée. L'effet horaire n'a
pas tenu sur les données jamais vues.**

| | 2017–2018 | Mars–sept. 2026 | Ensemble | Seuil |
|---|---|---|---|---|
| Trades | 1 036 | 238 | 1 274 | — |
| R moyen net | −0,019 | −0,067 | −0,028 (t = −2,4) | > 0 |
| Profit factor | 0,88 | 0,65 | 0,83 | > 1,0 |
| Gain brut par jambe | +0,26 pip | −2,37 pips | — | — |
| Capital final (départ 1 000 €) | 906 € | 923 € | 837 € | — |

Le gain brut passe de +3,15 pips par jambe (2009–2016) à +0,26 pip (2017–2018)
puis devient négatif (2026) : l'effet a disparu avant même les frais. Les
données de validation sont maintenant consommées. Détail :
`results/validation.json`.

## Version 4 — autres paires (2009–2016, spreads réels enregistrés)

Seules paires disponibles avec un historique long : EUR/JPY, GBP/JPY, CHF/JPY.
**Les neuf combinaisons sont rejetées ; aucune validation n'a été lancée.**

| Paire | Stratégie | Trades | R moyen net | Profit factor | Drawdown | Variantes + | p hasard | Capital final |
|---|---|---|---|---|---|---|---|---|
| EUR/JPY | C. London Breakout | 1 698 | +0,057 | 1,18 | 6,7 % | 100 % | < 0,0001 | 1 601 € |
| EUR/JPY | A. Trend Following | 852 | −0,014 | 0,98 | 20,7 % | 6 % | 0,11 | 923 € |
| EUR/JPY | D. Effet horaire | 4 139 | −0,012 | 0,92 | 27,6 % | 0 % | 0,29 | 782 € |
| GBP/JPY | C. London Breakout | 1 817 | −0,028 | 0,92 | 34,6 % | 0 % | 0,019 | 763 € |
| GBP/JPY | A. Trend Following | 895 | −0,104 | 0,85 | 50,3 % | 2 % | 0,27 | 615 € |
| GBP/JPY | D. Effet horaire | 4 140 | −0,037 | 0,78 | 54,3 % | 0 % | 0,89 | 465 € |
| CHF/JPY | C. London Breakout | 1 763 | −0,024 | 0,93 | 26,1 % | 0 % | 0,0045 | 798 € |
| CHF/JPY | A. Trend Following | 942 | −0,137 | 0,81 | 52,4 % | 0 % | 0,40 | 513 € |
| CHF/JPY | D. Effet horaire | 4 108 | −0,049 | 0,71 | 64,2 % | 0 % | 0,99 | 359 € |

London Breakout sur EUR/JPY remplit cinq critères sur six et manque le profit
factor de peu (1,183 pour un seuil de 1,2). Détail :
`results/pairs_insample.json` (`python run_pairs.py`).

## Version 5 — validation finale de London Breakout sur EUR/JPY (2017–2025)

Lancée malgré le rejet in-sample, par décision explicite (écart noté dans
PROTOCOL.md). Une seule exécution. **Résultat : validée selon le critère fixé
(R moyen > 0 et profit factor > 1,0), mais avec une marge trop faible pour
être exploitable.**

| | 2009–2016 (développement) | 2017–2025 (validation) |
|---|---|---|
| Trades | 1 698 | 1 959 |
| R moyen net | +0,057 (t = 3,05) | +0,016 (t = 0,93) |
| Profit factor | 1,18 | 1,05 |
| Drawdown maximal | 6,7 % | 16,5 % |
| Capital final (départ 1 000 €) | 1 601 € | 1 156 € (≈ 1,6 % par an) |
| R moyen sans frais | +0,089 | +0,063 |
| p contre entrées aléatoires | < 0,0001 | 0,0003 |
| Frais ×1,5 | — | R moyen −0,006 (perdante) |

L'avantage avant frais a tenu hors échantillon et reste supérieur au hasard,
mais les frais en absorbent les trois quarts. Le gain net n'est pas
statistiquement distinct de zéro (t = 0,93) et disparaît si les frais réels
dépassent l'hypothèse de 50 %. Années de validation négatives : 2019, 2024.
Détail : `results/validation_eurjpy.json`.

## Version 6 — London Breakout avec entrée par ordre limite (EUR/JPY)

Ordre limite placé au niveau de cassure, exécuté quand le prix revient le
toucher. **Résultat : moins bon que l'ordre stop sur les deux périodes ;
variante rejetée.**

| R moyen net par trade | Ordre stop (C) | Ordre limite (C-L) | Limite, exécution prudente |
|---|---|---|---|
| 2009–2016 (développement) | +0,057 (PF 1,18) | +0,023 (PF 1,07) | +0,014 (PF 1,04) |
| 2017–2025 (indicatif, données déjà vues) | +0,016 (PF 1,05) | −0,005 (PF 0,99) | −0,011 (PF 0,97) |

Le prix revient toucher le niveau dans 94 % des cas : l'ordre limite n'évite
donc presque aucun trade perdant, mais il manque les 6 % de cassures qui
partent sans retour, qui sont les meilleures. Il n'économise que le slippage
d'entrée (0,2 pip), alors que le coût principal est le spread. Détail :
`results/limit_eurjpy.json` (`python run_limit.py`).

## Version 7 — Turtle H4 sur Bitcoin et Ethereum

Stratégie et résultats 2021–2026 fournis par une source externe ; vérification
indépendante sur des prix Binance M1 (août 2017 → décembre 2026).
**Verdict du test indépendant (2017–2020, jamais vu par la source) : confirmée
sur les deux actifs.**

| Total en R, frais 0,10 % par unité | BTC | ETH |
|---|---|---|
| **2017–2020 (test indépendant)** | **+480 R** (PF 2,51) | **+517 R** (PF 2,87) |
| Positions / unités | 239 / 741 | 227 / 700 |
| Positions gagnantes | 28 % | 30 % |
| Pire baisse | −27 R | −26 R |
| Par année 2017 / 2018 / 2019 / 2020 | +12 / +108 / +149 / +212 | −3 / +217 / +79 / +225 |
| **2021–2026 (réplication)** | **+408 R** (PF 1,56) | **+369 R** (PF 1,52) |
| Annoncé par la source | +662 R | +625 R |
| Positions gagnantes | 22 % | 21 % |
| Pire baisse | −36 R | −46 R |
| Par année 2021 → 2026 | −2 / +28 / +168 / +97 / +4 / +113 | −8 / +75 / +41 / +115 / +74 / +73 |
| 2021–2026 avec frais 0,40 % | +232 R | +235 R |
| 2021–2026 avec portage 20 % par an | +324 R | +305 R |

Contrôle du simulateur : sur des rendements M1 de Bitcoin mélangés au hasard
(trois tirages), le total brut est de −75, −85 et +103 R, contre +972 R sur les
prix réels. Le résultat ne vient donc pas d'un biais du code.

Réserves : les deux actifs ont été choisis a posteriori parmi ceux qui ont le
plus monté ; le profit factor baisse de 2,5–2,9 à 1,5 entre les deux périodes ;
2021 et 2025 sont nulles ou négatives ; les prix sont ceux de Binance au
comptant, pas ceux d'un courtier (spread, week-ends et ventes à découvert
diffèrent). Détail : `results/turtle.json` (`python run_turtle.py`).

## Limites

- Données 2009–2016 seulement pour le développement ; rien entre 2019 et
  février 2026 n'était accessible.
- Spread modélisé (0,4 pip, 1,5 pip au rollover), pas mesuré : l'historique ne
  contient que le bid.
- Contrôle du simulateur : des entrées aléatoires sans frais donnent un R moyen
  nul à l'erreur d'échantillonnage près.

## Reproduire

```bash
pip install numpy pandas pytest
scripts/fetch_data.sh          # ~320 Mo, non versionné
python -m pytest -q tests
python run_insample.py         # ~15 s
```

## Version 8 — Turtle sur neuf autres cryptos (26 décembre 2026)

Règles de la version 7 inchangées, un seul lancement, frais de 0,30 % par
unité (niveau mesuré en démonstration chez un courtier). Détail :
`results/turtle_alts.json`.

| Actif | Période | Positions | Gagnantes | PF | Total net | Pire baisse | Avec portage 20 %/an |
|---|---|---|---|---|---|---|---|
| SOL | 2020–2026 | 528 | 22 % | 1,37 | +294 R | 74 R | +246 R |
| XRP | 2018–2026 | 672 | 21 % | 1,50 | +548 R | 114 R | +474 R |
| BNB | 2017–2026 | 733 | 22 % | 1,36 | +403 R | 155 R | +306 R |
| ADA | 2018–2026 | 646 | 26 % | 1,49 | +455 R | 78 R | +387 R |
| LTC | 2017–2026 | 754 | 21 % | 1,03 | +33 R | 269 R | −40 R |
| DOGE | 2019–2026 | 615 | 18 % | 1,65 | +632 R | 126 R | +577 R |
| LINK | 2019–2026 | 646 | 21 % | 1,24 | +225 R | 93 R | +168 R |
| AVAX | 2020–2026 | 523 | 21 % | 1,25 | +197 R | 74 R | +156 R |
| DOT | 2020–2026 | 538 | 23 % | 1,05 | +34 R | 103 R | −14 R |

Verdict selon le critère fixé d'avance : **solide** (9 sur 9 passent, somme
+2 820 R). À lire avec ces réserves :

- LTC et DOT ne passent que de justesse et deviennent perdants dès qu'on
  ajoute des frais de portage ou un spread de 0,50 %.
- Les pires baisses sont très profondes : 74 à 269 R. À 0,5 % de risque par
  unité, 100 R de baisse représentent la moitié du compte.
- L'avantage s'affaiblit : somme des neuf actifs +912 R en 2021, +337 R en
  2023, puis +164 R (2024), +46 R (2025) et +72 R (2026).
- Biais du survivant et actifs corrélés : voir PROTOCOL.md, version 8.

## Version 9 — portefeuille Turtle sur onze cryptos (26 décembre 2026)

Capital commun, intérêts composés, frais de 0,30 % par unité plus 20 % par an
de portage, depuis octobre 2020. Détail : `results/turtle_portfolio.json`.

| Risque par unité | Rendement annualisé | Pire creux | Plus long creux | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|
| 0,05 % | +13,6 % | 24 % | 10 mois | +55 % | +6 % | +18 % | +11 % | −1 % | +1 % |
| 0,10 % | +22,9 % | 43 % | 11 mois | +123 % | +10 % | +32 % | +18 % | −4 % | −6 % |
| 0,20 % | +28,9 % | 69 % | 22 mois | +290 % | +8 % | +44 % | +23 % | −17 % | −28 % |

Verdict selon le critère fixé d'avance (0,10 % : creux < 20 % et rendement
> 5 %) : **non tenable**, le creux atteint 43 %.

- La diversification n'aide presque pas : les cryptos montent et baissent
  ensemble. Le portefeuille gagne 1 867 R pour un creux de 549 R, soit le même
  rapport qu'un actif seul.
- Les deux dernières années sont nulles ou négatives à tous les niveaux de
  risque. Avec des frais de 0,50 %, 2025 et 2026 perdent 17 % et 21 % à 0,10 %.
- Le creux est mesuré sur le capital réalisé ; le creux réel est plus profond.

## Version 10 — filtre de tendance lent, achat simple (26 décembre 2026)

Détenir chaque crypto seulement au-dessus de sa moyenne de 100 jours, sans
levier ni vente à découvert, frais de 0,25 % par transaction. Détail :
`results/trend_filter.json`.

| Portefeuille | Règle 100 jours | Acheter et garder |
|---|---|---|
| Onze cryptos, oct. 2020 → déc. 2026 | +44,9 %/an, pire creux 85,6 % | +35,2 %/an, pire creux 85,8 % |
| Onze cryptos, janv. 2024 → déc. 2026 | +16 % au total, pire creux 43,6 % | −34 % au total, pire creux 75,3 % |
| BTC et ETH, déc. 2017 → déc. 2026 | +35,6 %/an, pire creux 64,3 % | +17,0 %/an, pire creux 88,9 % |

Verdict selon le critère fixé d'avance : **rejetée**. La règle fait mieux que
« acheter et garder » en rendement et sur la période récente, mais elle ne
réduit pas assez les creux (condition 1 manquée pour les cinq longueurs de
moyenne, 0 sur 5). Un creux de 44 à 86 % n'est pas une protection.

Le creux du portefeuille principal vient en grande partie de sa
concentration : sans rééquilibrage, les parts qui ont le plus monté en 2021
pèsent presque tout le portefeuille quand elles rechutent. La construction
était fixée d'avance ; elle n'est pas modifiée après coup.

## Version 11 — retour à la moyenne journalier sur le Forex (26 décembre 2026)

Achat quand le prix est à plus de 2 écarts-types sous sa moyenne de 20 jours,
vente dans le cas inverse, sortie au retour à la moyenne ou après 10 jours,
stop à 3 ATR. EUR/USD, EUR/JPY, GBP/JPY, CHF/JPY, 2009–2016, spreads
enregistrés. Détail : `results/meanrev_insample.json`.

| Paire | Positions | Gagnantes | Résultat moyen | PF | Total |
|---|---|---|---|---|---|
| EUR/USD | 97 | 53 % | +0,004 R | 1,02 | +0,4 R |
| EUR/JPY | 101 | 48 % | −0,056 R | 0,81 | −5,6 R |
| GBP/JPY | 96 | 49 % | −0,132 R | 0,61 | −12,7 R |
| CHF/JPY | 104 | 52 % | −0,026 R | 0,91 | −2,7 R |
| Ensemble | 398 | 50 % | −0,052 R | 0,83 | −20,6 R |

Verdict : **rejetée**. Une seule condition sur cinq est remplie (le nombre de
positions). Les neuf variantes sont négatives, cinq années sur huit aussi. Le
simulateur donne +0,013 R ± 0,024 sur des prix aléatoires : le résultat n'est
pas dû à un biais de calcul. La réserve de données (EUR/USD 2019–2025, GBP/JPY
et CHF/JPY 2017–2025) n'a pas été touchée.

## Version 12 — rotation par force relative sur les cryptos (26 décembre 2026)

Chaque lundi, détenir à parts égales les 3 cryptos (sur 11) qui ont le plus
monté sur 28 jours ; frais de 0,25 %. Détail : `results/rotation.json`.

| Période | Règle | Panier des 11 | 3 actifs au hasard (médiane) | Valeur p |
|---|---|---|---|---|
| Nov. 2020 → déc. 2026 | ×3,63 (creux 90 %) | ×8,99 (creux 81 %) | ×1,94 | 0,24 |
| Janv. 2024 → déc. 2026 | ×0,20 | ×0,59 | ×0,32 | 0,89 |

Verdict : **rejetée**, aucune des quatre conditions n'est remplie. La règle
fait moins bien que le simple panier, elle n'est pas distinguable d'un tirage
au sort, et aucune des 12 variantes ne bat le panier. Sur la période récente,
elle perd 80 % : choisir les cryptos les plus fortes revient à acheter au plus
haut juste avant les rechutes.

## Version 13 — filtre de tendance mensuel sur les actions américaines (26 décembre 2026)

S&P 500 mensuel de Shiller avec dividendes, 1872–2026. Investi quand le prix
dépasse sa moyenne de 10 mois, sinon liquidités à 0 % ; frais de 0,20 % par
changement ; exécution décalée d'un mois. Détail : `results/faber.json`.

| Période | Acheter et garder | Règle 10 mois |
|---|---|---|
| 1872–2026 | +9,4 %/an, pire creux 81,8 % | +7,4 %/an, pire creux 51,7 % |
| 1872–1925 | +7,3 %/an, creux 33,9 % | +5,4 %/an, creux 18,9 % |
| 1926–1969 | +9,7 %/an, creux 81,8 % | +8,1 %/an, creux 51,7 % |
| 1970–2006 | +11,2 %/an, creux 41,6 % | +8,6 %/an, creux 26,6 % |
| 2007–2026 (après publication) | +11,0 %/an, creux 49,0 % | +9,4 %/an, creux 18,9 % |

Verdict selon le critère fixé d'avance : **rejetée**. La condition 1 est
manquée de peu sur la période complète (creux de 51,7 % pour un seuil de
49,1 %, à cause de 1929–1932), et seules deux durées sur cinq (12 et 14 mois)
remplissent toutes les conditions. Le critère n'est pas assoupli après coup.

À noter quand même : c'est la seule règle du projet qui tient sur la période
postérieure à sa publication (creux divisé par 2,6 pour 1,6 point de rendement
en moins par an), et le rapport rendement sur creux est meilleur que la
référence dans chacune des quatre tranches. La règle est investie 64 % du
temps et change de position 1,3 fois par an. Les creux sont mesurés sur des
moyennes mensuelles et sont donc sous-estimés des deux côtés.

## Version 14 — la règle des 10 mois hors des États-Unis (26 décembre 2026)

Huit indices nationaux en cours journaliers jusqu'en 2018, monnaie locale,
frais de 0,20 % par changement, liquidités à 0 %. Détail :
`results/faber_world.json`.

| Pays (depuis) | Acheter et garder | Règle 10 mois | Passe |
|---|---|---|---|
| Allemagne (1988) | +7,8 %/an, creux 73 % | +7,4 %/an, creux 35 % | oui |
| Japon (1965) | +5,7 %/an, creux 82 % | +5,9 %/an, creux 53 % | non |
| Hong Kong (1987) | +6,5 %/an, creux 65 % | +3,7 %/an, creux 51 % | non |
| Suisse (1991) | +6,3 %/an, creux 56 % | +6,4 %/an, creux 40 % | non |
| Inde (1998) | +10,9 %/an, creux 61 % | +10,0 %/an, creux 52 % | non |
| Brésil (1994) | +20,3 %/an, creux 65 % | +12,4 %/an, creux 69 % | non |
| Mexique (1992) | +14,6 %/an, creux 49 % | +8,9 %/an, creux 54 % | non |
| Chine (1996) | +5,8 %/an, creux 72 % | +8,3 %/an, creux 44 % | non |

Verdict : **non confirmée** (1 indice sur 8 passe ; sur 2007–2018 le creux est
nettement réduit pour 4 indices sur 8 ; aucune durée de moyenne ne fait
mieux). La règle réduit le creux dans six pays sur huit, mais rarement de
moitié, et elle coûte cher en rendement à Hong Kong, au Brésil et au Mexique.
Le bon résultat américain de la version 13 ne se généralise donc pas.

Note de méthode : la vérification à la main a révélé, après le premier
lancement, que les frais de la toute première entrée n'étaient pas comptés
(0,2 % une seule fois). Corrigé et relancé ; aucun verdict ni aucun creux n'a
changé, les valeurs finales baissent de 0,2 % au plus.
