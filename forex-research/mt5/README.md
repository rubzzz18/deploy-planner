# TurtleH4 — programme MetaTrader 5

Applique la stratégie Turtle du protocole version 7 (voir `../PROTOCOL.md`).

**État : écrit sans pouvoir être compilé ni exécuté ici. À compiler dans
MetaEditor, puis à vérifier dans le testeur de stratégie et sur un compte de
démonstration avant tout usage réel.**

## Installation

1. Dans MetaTrader 5 : « Fichier » → « Ouvrir le dossier des données », puis
   `MQL5/Experts`. Y copier `TurtleH4.mq5`.
2. Ouvrir le fichier dans MetaEditor (touche F4) et compiler (touche F7). La
   fenêtre du bas doit afficher « 0 erreur ».
3. Ouvrir un graphique H4 du symbole (Bitcoin, puis un second pour Ethereum),
   glisser « TurtleH4 » dessus, cocher « Autoriser le trading algorithmique ».
4. Activer le bouton « Algo Trading » de la barre d'outils.

## Réglages

| Paramètre | Valeur par défaut | Rôle |
|---|---|---|
| RiskPercentPerUnit | 0,5 | % du capital risqué par unité (une position complète = 4 unités) |
| Entry1 / Exit1 | 20 / 10 | Canaux du système 1 |
| Entry2 / Exit2 | 55 / 20 | Canaux du système 2 |
| AtrPeriod | 20 | Période de N |
| StopN / AddN / MaxUnits | 2 / 0,5 / 4 | Stop, pas de renforcement, unités maximales |
| SpreadMultipleMax | 5 | Entrée refusée si le spread dépasse 5 fois le spread habituel du courtier (0 = désactivé) |
| MaxSpreadPoints | 0 | Plafond fixe du spread, en points (0 = sans limite) |

## Adaptation au spread

Le programme mesure lui-même le spread habituel du courtier : une valeur par
minute, lissée sur environ une journée, conservée entre deux redémarrages.
Aucun chiffre à saisir. Pendant la première heure, aucun filtre n'est appliqué.
Une entrée ou un renforcement est différé si le spread dépasse 5 fois cette
habitude ; un signal du système 1 reste valable tant que la cassure est en
cours et que le prix est au-delà du niveau. Les sorties ne sont jamais
bloquées.

## Différences avec le backtest

- Le backtest n'a aucun filtre de spread. Le seuil de 5 fois l'habitude ne doit
  écarter que les spreads anormaux ; pour reproduire le backtest à
  l'identique, mettre `SpreadMultipleMax` à 0.

- Le backtest suit des bougies M1 Binance ; le programme réagit à chaque
  cotation du courtier. Les déclenchements se font sur le prix bid ; les achats
  sont exécutés à l'ask, le spread est donc payé comme dans le backtest.
- Les bougies H4 sont celles du courtier. Elles ne sont calées sur 17:00
  New York que si le serveur est à New York + 7 h (cas le plus courant).
- N est recalculé en ATR de Wilder sur les bougies closes, comme le backtest
  (l'indicateur ATR intégré de MetaTrader utilise une moyenne simple).
- Le stop est posé chez le courtier : il reste actif si l'ordinateur s'éteint.
  Les entrées, renforcements et sorties sur canal exigent que MetaTrader
  tourne en permanence.
- Si la taille calculée est inférieure au lot minimal du courtier, l'entrée
  est ignorée et un message est écrit dans le journal.

## Vérifications à faire

1. Testeur de stratégie, mode « Chaque tick basé sur des ticks réels », sur
   2021–2026 : le nombre de positions et le sens du résultat doivent
   ressembler au backtest (`../results/turtle.json`).
2. Compte de démonstration pendant deux à trois mois : comparer chaque trade
   au journal, et relever le spread et les frais de nuit réels.
