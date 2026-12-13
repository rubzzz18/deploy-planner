"""Protocole v6 : London Breakout avec entrée limite sur EUR/JPY.

2009–2016 : développement (six critères). 2017–2025 : indicatif seulement,
ces données ayant déjà servi. Écrit results/limit_eurjpy.json.
"""
import itertools
import json
from dataclasses import replace
from pathlib import Path

import numpy as np

from fxr.data import epoch, load_axi
from fxr.stats import random_test, summary
from fxr.strategies import LondonParams, london_breakout, london_days, london_limit, london_random_pool
from run_insample import grid_report, verdict
from run_pairs import COSTS

KEYS = ("n", "win_rate", "mean_r", "t_stat", "profit_factor", "max_dd_pct", "final_equity")


def period(m, start, full):
    p = LondonParams()
    days = [d for d in london_days(m, p) if m.ts[d[0]] >= start]
    lim = london_limit(m, p, COSTS, days)
    out = {"stop": summary(london_breakout(m, p, COSTS, days)), "limit": summary(lim),
           "limit_through_0.5": summary(london_limit(m, p, COSTS, days, through_pips=0.5)),
           "limit_gross": summary(london_limit(m, p, replace(COSTS, mult=0.0), days)),
           "limit_costs_x1.5": summary(london_limit(m, p, replace(COSTS, mult=1.5), days)),
           "limit_costs_x2": summary(london_limit(m, p, replace(COSTS, mult=2.0), days))}
    if full:
        rng = np.random.default_rng(20261214)
        out["random"] = random_test(lim["r"], london_random_pool(m, p, COSTS, 100_000, rng, days)["r"], rng)
        variants = []
        for rend, sl, tp, ex in itertools.product((7 * 60, 8 * 60), ("opposite", "mid"), (1.0, 1.5, 2.0),
                                                  (16 * 60, 20 * 60)):
            q = replace(p, range_end=rend, sl_mode=sl, tp_r=tp, exit_min=ex)
            t = london_limit(m, q, COSTS)
            s = summary(t[t["ts"] >= start])
            variants.append({"range_end": rend // 60, "sl": sl, "tp_r": tp, "exit": ex // 60,
                             "n": s["n"], "mean_r": s["mean_r"], "profit_factor": s["profit_factor"]})
        out["robustness"] = grid_report(variants)
        out["verdict"] = verdict(out["limit"], out["robustness"]["share_positive"], out["random"]["p_value"])
    return out


def main():
    res = {"insample_2009_2016": period(load_axi("EURJPY", range(2009, 2017)), epoch("2009-01-01"), True),
           "indicatif_2017_2025": period(load_axi("EURJPY", range(2017, 2026)), epoch("2017-01-01"), False)}
    (Path(__file__).parent / "results" / "limit_eurjpy.json").write_text(json.dumps(res, indent=1))
    for name, r in res.items():
        print("==", name)
        for k in ("stop", "limit", "limit_through_0.5", "limit_gross", "limit_costs_x1.5", "limit_costs_x2"):
            print(f"  {k:18s}", {x: round(r[k][x], 4) for x in KEYS})
        print("  limite par annee:", {y: (d["n"], round(d["mean_r"], 3)) for y, d in r["limit"]["by_year"].items()})
        if "verdict" in r:
            g = r["robustness"]
            print(f"  hasard p={r['random']['p_value']:.4f}  robustes {g['share_positive']:.0%}"
                  f" (min {g['min_mean_r']:+.3f}, mediane {g['median_mean_r']:+.3f})")
            print("  criteres:", r["verdict"])


if __name__ == "__main__":
    main()
