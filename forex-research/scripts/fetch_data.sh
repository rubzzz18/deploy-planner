#!/usr/bin/env bash
# Télécharge les données EUR/USD M1 (non versionnées ici : ~320 Mo).
set -euo pipefail
cd "$(dirname "$0")/../data"
[ -d eurusd-market-data ] || git clone --depth 1 https://github.com/vdtdg/EURUSD-market-data eurusd-market-data
[ -d eurusd-1m-2026 ] || git clone --depth 1 https://github.com/getdata-finance/eurusd-1m-ohlcv-forex-historical-data eurusd-1m-2026
