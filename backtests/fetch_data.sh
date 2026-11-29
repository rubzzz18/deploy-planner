#!/usr/bin/env bash
# Télécharge les historiques de prix publics utilisés par backtest.py dans ./data
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p data
cd data

# BTC/USD horaire 2010 -> aujourd'hui (colonnes: UNIX_TIMESTAMP,DATETIME,OPEN,HIGH,CLOSE,LOW,...)
[ -s btc_1h.csv ] || curl -fsSL -o btc_1h.csv \
  https://media.githubusercontent.com/media/mouadja02/bitcoin-technical-indicators-dataset/main/bitcoin-hourly-ohlcv.csv

# Futures Nasdaq (NQ) 1 minute, échantillon gratuit avril -> septembre 2026
[ -s nq_1m.csv ] || curl -fsSL -o nq_1m.csv \
  https://raw.githubusercontent.com/getdata-finance/nq-1m-ohlcv-stocks-historical-data/main/NQ_1m.csv

ls -la
