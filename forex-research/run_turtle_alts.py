"""Protocole v8 : Turtle H4 (règles v7 inchangées) sur neuf autres cryptos.

Écrit results/turtle_alts.json. Un seul lancement.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from fxr.turtle import load_binance, report, simulate, unit_r

SYMBOLS = ["SOL", "XRP", "BNB", "ADA", "LTC", "DOGE", "LINK", "AVAX", "DOT"]
COSTS = {"sans_frais": (0.0, 0.0), "0.10": (0.10, 0.0), "base_0.30": (0.30, 0.0), "0.50": (0.50, 0.0),
         "base_plus_portage_20": (0.30, 20.0)}
OUT = Path(__file__).parent / "results" / "turtle_alts.json"


def main():
    if OUT.exists():
        sys.exit("results/turtle_alts.json existe déjà : ce test ne se lance qu'une fois.")
    out, pooled, passed = {}, 0.0, 0
    for s in SYMBOLS:
        sym, t0 = s + "USDT", time.time()
        ts, o, h, l, c = load_binance(sym)
        gaps = int((np.diff(ts) > 3600).sum())
        u = simulate(ts, o, h, l, c)
        res = {k: report(u, unit_r(u, *v)) for k, v in COSTS.items()}
        base = res["base_0.30"]
        ok = bool(base["total_r"] > 0 and base["profit_factor"] > 1.0)
        years = base["by_year"]
        res.update(data=[str(pd.Timestamp(ts[0], unit="s")), str(pd.Timestamp(ts[-1], unit="s"))], bars_m1=len(ts),
                   trous_de_plus_1h=gaps, passe=ok, annees_positives=f"{sum(v > 0 for v in years.values())}/{len(years)}")
        out[sym] = res
        pooled += base["total_r"]
        passed += ok
        print(f"\n== {sym} {res['data'][0][:10]} -> {res['data'][1][:10]} ({len(ts)} M1, {gaps} trous, {time.time() - t0:.0f} s)"
              f"  {'PASSE' if ok else 'ECHOUE'}")
        print(f"  {base['positions']} positions, {base['units']} unites, gagnantes {base['win_positions']:.0%},"
              f" PF {base['profit_factor']:.2f}, pire baisse {base['max_drawdown_r']:.0f} R")
        print("  total R:", {k: round(v["total_r"], 1) for k, v in res.items() if isinstance(v, dict)})
        print("  par annee (base):", years)
    out["actifs_qui_passent"] = passed
    out["somme_base_r"] = round(pooled, 1)
    out["verdict"] = ("solide" if passed >= 7 and pooled > 0 else "partielle" if passed >= 5 else "non confirmee")
    OUT.write_text(json.dumps(out, indent=1))
    print(f"\nVerdict : {out['verdict']} ({passed}/9 passent, somme {pooled:.1f} R aux frais de base)")


if __name__ == "__main__":
    main()
