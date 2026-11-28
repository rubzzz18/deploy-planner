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
