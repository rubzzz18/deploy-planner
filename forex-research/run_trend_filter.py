"""Protocole v10 : filtre de tendance journalier, achat simple. Écrit results/trend_filter.json."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from fxr.turtle import load_binance

ALL = ["BTC", "ETH", "SOL", "XRP", "BNB", "ADA", "LTC", "DOGE", "LINK", "AVAX", "DOT"]
LENGTHS = [50, 75, 100, 150, 200]
FEES = {"base_0.25": 0.25, "0.10": 0.10, "0.50": 0.50}
OUT = Path(__file__).parent / "results" / "trend_filter.json"
CACHE = Path(__file__).parent / "data" / "daily_cache"


def daily(sym):
    f = CACHE / f"{sym}.csv"
    if f.exists():
        return pd.read_csv(f, index_col=0, parse_dates=True)
    ts, o, h, l, c = load_binance(sym + "USDT")
    d = pd.DataFrame({"o": o, "c": c}, index=pd.to_datetime(ts, unit="s")).resample("1D").agg({"o": "first", "c": "last"}).dropna()
    CACHE.mkdir(parents=True, exist_ok=True)
    d.to_csv(f)
    return d


def sleeve(d, start, length, fee, hold=False):
    """Valeur journalière (clôture) d'une part de 1, à partir de `start`."""
    want = (d["c"] > d["c"].rolling(length).mean()).shift(1).fillna(False).to_numpy()   # décidé la veille
    d2 = d.loc[start:]
    want = want[len(d) - len(d2):]
    o, c = d2["o"].to_numpy(), d2["c"].to_numpy()
    if hold:
        want = np.ones(len(d2), bool)
    f = fee / 100
    cash, qty, val, trades = 1.0, 0.0, np.empty(len(d2)), 0
    for i in range(len(d2)):
        if want[i] and qty == 0:
            qty, cash, trades = cash * (1 - f) / o[i], 0.0, trades + 1
        elif not want[i] and qty > 0:
            cash, qty, trades = qty * o[i] * (1 - f), 0.0, trades + 1
        val[i] = cash + qty * c[i]
    return pd.Series(val, index=d2.index), trades


def stats(v):
    years = (v.index[-1] - v.index[0]).days / 365.25
    dd = float((1 - v / v.cummax()).max())
    cagr = float(v.iloc[-1] ** (1 / years) - 1)
    by = v.groupby(v.index.year).last()
    prev = np.concatenate([[1.0], by.to_numpy()[:-1]])
    return {"valeur_finale": round(float(v.iloc[-1]), 3), "rendement_annualise_pct": round(cagr * 100, 1),
            "pire_creux_pct": round(dd * 100, 1), "rendement_sur_creux": round(cagr / dd, 2) if dd > 0 else None,
            "par_annee_pct": {int(y): round((a / b - 1) * 100, 1) for y, a, b in zip(by.index, by.to_numpy(), prev)}}


def port(data, syms, start, length, fee, hold=False):
    parts = [sleeve(data[s], start, length, fee, hold) for s in syms]
    v = pd.concat([p[0] for p in parts], axis=1).ffill().mean(axis=1)
    st = stats(v)
    st["transactions_par_actif_par_an"] = round(sum(p[1] for p in parts) / len(syms) / ((v.index[-1] - v.index[0]).days / 365.25), 1)
    return st


def main():
    if OUT.exists():
        sys.exit("results/trend_filter.json existe déjà.")
    data = {s: daily(s) for s in ALL}
    out, passes = {}, {}
    for L in LENGTHS:
        out[f"moyenne_{L}"] = {}
        for fname, fee in FEES.items():
            r = {"principal": port(data, ALL, "2020-10-01", L, fee), "principal_reference": port(data, ALL, "2020-10-01", L, fee, True),
                 "recent": port(data, ALL, "2024-01-01", L, fee), "recent_reference": port(data, ALL, "2024-01-01", L, fee, True),
                 "btc_eth_long": port(data, ["BTC", "ETH"], "2017-12-01", L, fee),
                 "btc_eth_long_reference": port(data, ["BTC", "ETH"], "2017-12-01", L, fee, True)}
            out[f"moyenne_{L}"][fname] = r
            if fname == "base_0.25":
                p, ref = r["principal"], r["principal_reference"]
                c1 = p["pire_creux_pct"] < 0.6 * ref["pire_creux_pct"]
                c2 = p["rendement_sur_creux"] > ref["rendement_sur_creux"]
                c3 = r["recent"]["valeur_finale"] > 1
                passes[L] = {"creux": bool(c1), "rendement_sur_creux": bool(c2), "recent_positif": bool(c3), "tout": bool(c1 and c2 and c3)}
                print(f"\n== moyenne {L} j, frais 0,25 % : {passes[L]}")
                for k, v in r.items():
                    print(f"  {k:24s}", v)
    n = sum(p["tout"] for p in passes.values())
    out["conditions"] = {str(k): v for k, v in passes.items()}
    out["verdict"] = "validee" if passes[100]["tout"] and n >= 4 else "rejetee"
    OUT.write_text(json.dumps(out, indent=1))
    print(f"\nVerdict : {out['verdict']} (regle 100 j : {passes[100]['tout']}, longueurs qui passent : {n}/5)")


if __name__ == "__main__":
    main()
