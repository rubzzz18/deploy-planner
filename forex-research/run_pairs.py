"""Protocole v4 : stratégies A, C et D-JPY sur EUR/JPY, GBP/JPY, CHF/JPY, 2009–2016.

Ne charge aucune donnée de validation. Écrit results/pairs_insample.json.
"""
import itertools
import json
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from fxr.data import epoch, load_axi
from fxr.engine import Costs
from fxr.stats import random_test, summary
from fxr.strategies import TimeOfDayParams, time_of_day, time_of_day_legs
from run_insample import SEED, START, THRESH, cost_sensitivity, grid_report, run_london, run_trend, verdict

PAIRS = ("EURJPY", "GBPJPY", "CHFJPY")
YEARS = range(2008, 2017)
P_THRESHOLD = 0.05 / 9
COSTS = Costs(commission_pips=0.0)
D_BASE = TimeOfDayParams(jpy=True, switch=3 * 60, end=11 * 60, utc_start=0)


def run_tod_jpy(m, costs, rng):
    start = epoch(START)
    legs = time_of_day_legs(m, D_BASE, start)
    trades = time_of_day(m, legs, costs)
    base = summary(trades)
    pool = np.concatenate([trades["r"], time_of_day(m, legs, costs, flip=True)["r"]])
    rnd = random_test(trades["r"], pool, rng)
    variants = []
    for u0, sw, en, st in itertools.product((23 * 60, 0, 60), (120, 180, 240), (600, 660, 720), (0.5, 1.0, 2.0)):
        p = replace(D_BASE, utc_start=u0, switch=sw, end=en, stop_atr=st)
        s = summary(time_of_day(m, time_of_day_legs(m, p, start), costs))
        variants.append({"utc_start": u0 // 60, "switch": sw // 60, "end": en // 60, "stop_atr": st,
                         "n": s["n"], "mean_r": s["mean_r"], "profit_factor": s["profit_factor"]})
    grid = grid_report(variants)
    zero = replace(costs, mult=0.0)
    return {"params": asdict(D_BASE), "base": base, "random": rnd, "robustness": grid,
            "gross_pips_per_leg": float((time_of_day(m, legs, zero)["r"] * trades["risk_pips"]).mean()),
            "cost_sensitivity": cost_sensitivity(lambda c: time_of_day(m, legs, replace(c, commission_pips=0.0)))}


def main():
    out = {"period": [START, "2016-12-31"], "costs": asdict(COSTS), "p_threshold": P_THRESHOLD, "results": {}}
    k = 0
    for pair in PAIRS:
        m = load_axi(pair, YEARS)
        assert m.ts[-1] < epoch("2017-01-02"), "données de validation chargées par erreur"
        for name, fn in (("C_london_breakout", run_london), ("A_trend_following", run_trend),
                         ("D_time_of_day_jpy", run_tod_jpy)):
            k += 1
            r = fn(m, COSTS, np.random.default_rng(SEED + 100 + k))
            v = verdict(r["base"], r["robustness"]["share_positive"], r["random"]["p_value"])
            v["checks"].pop("aleatoire p < 0.05")
            v["checks"]["aleatoire p < 0.0056"] = bool(r["random"]["p_value"] < P_THRESHOLD)
            v["passed"] = bool(all(v["checks"].values()))
            r["verdict"] = v
            out["results"][f"{pair}/{name}"] = r
            b, g = r["base"], r["robustness"]
            print(f"{pair} {name:20s} {'PASSE  ' if v['passed'] else 'REJETEE'} n={b['n']:5d} gain {b['win_rate']:.1%}"
                  f" R {b['mean_r']:+.4f} t {b['t_stat']:+.2f} PF {b['profit_factor']:.3f} DD {b['max_dd_pct']:5.1f}%"
                  f" final {b['final_equity']:5.0f} | hasard p={r['random']['p_value']:.4f}"
                  f" | robustes {g['share_positive']:.0%} | brut R {r['cost_sensitivity']['gross']['mean_r']:+.4f}"
                  f" | annees + {sum(d['mean_r'] > 0 for d in b['by_year'].values())}/{len(b['by_year'])}", flush=True)
    passed = [k for k, r in out["results"].items() if r["verdict"]["passed"]]
    out["selected"] = max(passed, key=lambda k: out["results"][k]["base"]["t_stat"]) if passed else None
    (Path(__file__).parent / "results" / "pairs_insample.json").write_text(json.dumps(out, indent=1))
    print("Selection:", out["selected"])


if __name__ == "__main__":
    main()
