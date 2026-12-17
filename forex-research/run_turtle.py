"""Protocole v7 : Turtle H4 sur BTC et ETH. Réplication 2021+ et test indépendant 2017–2020.

Écrit results/turtle.json.
"""
import json
import time
from pathlib import Path

import pandas as pd

from fxr.turtle import load_binance, report, simulate, unit_r

PERIODS = {"independant_2017_2020": ("2017-09-01", "2021-01-01"), "replication_2021_2026": ("2021-01-01", "2027-01-01")}
COSTS = {"sans_frais": (0.0, 0.0), "base_0.10": (0.10, 0.0), "0.20": (0.20, 0.0), "0.40": (0.40, 0.0),
         "base_plus_portage_20": (0.10, 20.0)}


def main():
    out = {}
    for sym in ("BTCUSDT", "ETHUSDT"):
        t0 = time.time()
        ts, o, h, l, c = load_binance(sym)
        u = simulate(ts, o, h, l, c)
        first_in = pd.Series(u["t_in"]).groupby(u["pos"]).transform("min").to_numpy()
        out[sym] = {"data": [str(pd.Timestamp(ts[0], unit="s")), str(pd.Timestamp(ts[-1], unit="s"))], "bars_m1": len(ts)}
        print(f"\n== {sym}  {out[sym]['data'][0]} -> {out[sym]['data'][1]}  ({len(ts)} bougies M1, {time.time() - t0:.0f} s)")
        for name, (a, b) in PERIODS.items():
            sel = (first_in >= pd.Timestamp(a).timestamp()) & (first_in < pd.Timestamp(b).timestamp())
            res = {k: report(u[sel], unit_r(u[sel], *v)) for k, v in COSTS.items()}
            base = res["base_0.10"]
            res["verdict_passe"] = bool(base["total_r"] > 0 and base["profit_factor"] > 1.0)
            out[sym][name] = res
            print(f"  {name}: {base['positions']} positions, {base['units']} unites, gagnantes {base['win_positions']:.0%},"
                  f" PF {base['profit_factor']:.2f}, pire baisse {base['max_drawdown_r']:.0f} R")
            print("     total R:", {k: round(v["total_r"], 1) for k, v in res.items() if k != "verdict_passe"})
            print("     par annee (base):", base["by_year"], "| avec portage:", res["base_plus_portage_20"]["by_year"])
    ok = [out[s]["independant_2017_2020"]["verdict_passe"] for s in ("BTCUSDT", "ETHUSDT")]
    out["verdict"] = "confirmee" if all(ok) else "partiellement confirmee" if any(ok) else "non confirmee"
    (Path(__file__).parent / "results" / "turtle.json").write_text(json.dumps(out, indent=1))
    print("\nVerdict (test independant):", out["verdict"])


if __name__ == "__main__":
    main()
