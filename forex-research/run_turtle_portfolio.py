"""Protocole v9 : portefeuille Turtle H4 sur onze cryptos. Écrit results/turtle_portfolio.json."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from fxr.turtle import load_binance, simulate, unit_r

SYMBOLS = ["BTC", "ETH", "SOL", "XRP", "BNB", "ADA", "LTC", "DOGE", "LINK", "AVAX", "DOT"]
COSTS = {"base_0.30_portage_20": (0.30, 20.0), "0.30_sans_portage": (0.30, 0.0), "0.50_portage_20": (0.50, 20.0)}
PERIODS = {"principale_2020_10": "2020-10-01", "variante_2018_06": "2018-06-01"}
FRACS = [0.05, 0.10, 0.20]
OUT = Path(__file__).parent / "results" / "turtle_portfolio.json"
YEAR = 365.25 * 86400


def portfolio(t_in, t_out, r, f):
    """Capital composé : mise = f % du capital réalisé à l'entrée, résultat ajouté à la clôture."""
    n = len(r)
    ev = np.concatenate([np.stack([t_out, np.zeros(n), np.arange(n)], 1), np.stack([t_in, np.ones(n), np.arange(n)], 1)])
    ev = ev[np.lexsort((ev[:, 1], ev[:, 0]))]          # à temps égal, les clôtures d'abord
    eq, stake, open_risk = 1.0, np.zeros(n), 0.0
    times, curve, max_open = [], [], 0.0
    for t, kind, i in ev:
        i = int(i)
        if kind == 1:
            stake[i] = eq * f / 100
            open_risk += stake[i]
            max_open = max(max_open, open_risk / eq)
        else:
            eq += stake[i] * r[i]
            open_risk -= stake[i]
            times.append(t)
            curve.append(eq)
    times, curve = np.array(times), np.array(curve)
    peak = np.maximum.accumulate(np.concatenate([[1.0], curve]))[1:]
    dd = 1 - curve / peak
    under, longest, start = dd > 0, 0.0, None
    for t, u in zip(times, under):
        if u and start is None:
            start = t
        if not u and start is not None:
            longest, start = max(longest, t - start), None
    if start is not None:
        longest = max(longest, times[-1] - start)
    yrs = pd.to_datetime(times, unit="s").year
    s = pd.Series(curve, index=yrs).groupby(level=0).last()
    prev = np.concatenate([[1.0], s.to_numpy()[:-1]])
    span = (times[-1] - t_in.min()) / YEAR
    return {"capital_final": round(float(curve[-1]), 3), "rendement_annualise_pct": round((curve[-1] ** (1 / span) - 1) * 100, 1),
            "pire_creux_pct": round(float(dd.max()) * 100, 1), "plus_long_creux_mois": round(longest / YEAR * 12, 1),
            "risque_ouvert_max_pct": round(max_open * 100, 2),
            "par_annee_pct": {int(y): round((v / p - 1) * 100, 1) for y, v, p in zip(s.index, s.to_numpy(), prev)}}


def main():
    if OUT.exists():
        sys.exit("results/turtle_portfolio.json existe déjà.")
    units = {}
    for s in SYMBOLS:
        ts, o, h, l, c = load_binance(s + "USDT")
        units[s] = simulate(ts, o, h, l, c)
        print(s, len(units[s]), "unites", flush=True)
    out = {}
    for pname, start in PERIODS.items():
        t0 = pd.Timestamp(start).timestamp()
        out[pname] = {}
        for cname, cost in COSTS.items():
            tin, tout, r = [], [], []
            for s in SYMBOLS:
                u = units[s]
                first_in = pd.Series(u["t_in"]).groupby(u["pos"]).transform("min").to_numpy()
                sel = first_in >= t0
                tin.append(u["t_in"][sel]); tout.append(u["t_out"][sel]); r.append(unit_r(u[sel], *cost))
            tin, tout, r = map(np.concatenate, (tin, tout, r))
            order = np.argsort(tout)
            cum = np.cumsum(r[order])
            dd_r = float((np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:] - cum).max())
            res = {"unites": int(len(r)), "total_r": round(float(r.sum()), 1), "pire_creux_r": round(dd_r, 1)}
            for f in FRACS:
                res[f"f_{f:.2f}"] = portfolio(tin, tout, r, f)
            out[pname][cname] = res
            print(f"\n{pname} | {cname}: {res['unites']} unites, total {res['total_r']} R, pire creux {res['pire_creux_r']} R")
            for f in FRACS:
                print(f"  f={f:.2f}%:", res[f"f_{f:.2f}"])
    m = out["principale_2020_10"]["base_0.30_portage_20"]["f_0.10"]
    out["verdict"] = "tenable" if m["pire_creux_pct"] < 20 and m["rendement_annualise_pct"] > 5 else "non tenable"
    OUT.write_text(json.dumps(out, indent=1))
    print("\nVerdict :", out["verdict"])


if __name__ == "__main__":
    main()
