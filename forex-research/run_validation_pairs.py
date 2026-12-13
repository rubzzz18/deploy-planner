"""Validation finale (protocole v5) : London Breakout sur EUR/JPY, 2017–2025, une seule exécution.

--dry ne fait que charger les données et vérifier les axes de temps.
"""
import json
import sys
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np
import pandas as pd

from fxr.data import load_axi
from fxr.stats import random_test, summary
from fxr.strategies import LondonParams, london_breakout, london_days, london_random_pool
from run_pairs import COSTS

OUT = Path(__file__).parent / "results" / "validation_eurjpy.json"


def main():
    m = load_axi("EURJPY", range(2017, 2026))
    print(f"EURJPY: {len(m)} bougies, {pd.Timestamp(m.ts[0], unit='s')} -> {pd.Timestamp(m.ts[-1], unit='s')} UTC,"
          f" spread median {np.median(m.spr) * 1e4:.1f} pips")
    if "--dry" in sys.argv:
        return
    assert not OUT.exists(), "validation déjà exécutée : une seule exécution autorisée"
    p = LondonParams()
    days = london_days(m, p)
    tr = london_breakout(m, p, COSTS, days)
    s = summary(tr)
    rng = np.random.default_rng(20261213)
    rnd = random_test(tr["r"], london_random_pool(m, p, COSTS, 100_000, rng, days)["r"], rng)
    sens = {k: summary(london_breakout(m, p, replace(COSTS, mult=mult), days))
            for k, mult in (("gross", 0.0), ("x1.5", 1.5), ("x2", 2.0))}
    passed = bool(s["mean_r"] > 0 and s["profit_factor"] > 1.0)
    OUT.write_text(json.dumps({"strategy": "C_london_breakout", "pair": "EURJPY", "period": ["2017-01-01", "2025-12-31"],
                               "params": asdict(p), "costs": asdict(COSTS), "net": s, "random": rnd,
                               "cost_sensitivity": {k: {x: v[x] for x in ("mean_r", "profit_factor")} for k, v in sens.items()},
                               "validated": passed}, indent=1))
    print(f"\n== VALIDATION FINALE C / EURJPY  ->  {'VALIDEE' if passed else 'REJETEE'}")
    print("  ", {k: round(s[k], 4) for k in ("n", "win_rate", "mean_r", "t_stat", "profit_factor", "max_dd_pct",
                                              "final_equity", "max_losing_streak", "avg_risk_pips")})
    print("   par annee:", {y: (d["n"], round(d["mean_r"], 3)) for y, d in s["by_year"].items()})
    print("   hasard:", {k: round(v, 4) for k, v in rnd.items()})
    print("   frais:", {k: (round(v["mean_r"], 4), round(v["profit_factor"], 3)) for k, v in sens.items()})


if __name__ == "__main__":
    main()
