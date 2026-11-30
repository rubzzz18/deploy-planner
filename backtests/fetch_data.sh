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

# Ethereum (Binance, 2017 ->), QQQ = ETF Nasdaq-100 (2018 ->), or = futures GC (2021 ->), en bougies 1 jour
R=https://raw.githubusercontent.com
[ -s eth_1d.csv ] || curl -fsSL -o eth_1d.csv $R/alighazanfer59/Eth-Options-Strategies-/HEAD/data/ETHUSDT_1d_binance_full.csv
[ -s spy_1d.csv ] || curl -fsSL -o spy_1d.csv $R/alighazanfer59/Eth-Options-Strategies-/HEAD/data/SPY_1d.csv
[ -s qqq_1d.csv ] || curl -fsSL -o qqq_1d.csv $R/alighazanfer59/Eth-Options-Strategies-/HEAD/data/QQQ_1d.csv
[ -s gold_1d.csv ] || curl -fsSL -o gold_1d.csv $R/shikerkattiyar11-debug/xauusd-gold-data/HEAD/data/xauusd_1d.csv

ls -la
