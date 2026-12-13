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
