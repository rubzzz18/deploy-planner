"""Exécute le protocole sur la période de développement (2009–2016) uniquement.

Ne charge aucune donnée de validation. Écrit results/insample.json.
"""
import itertools
import json
import time
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from fxr.data import epoch, load_years
from fxr.engine import Costs
from fxr.stats import random_test, summary
from fxr.strategies import (LondonParams, TrendParams, hourly, london_breakout, london_days,
                            london_random_pool, trend_following, trend_random_pool)

START, WARMUP_YEAR, IS_YEARS = "2009-01-01", 2008, range(2009, 2017)
THRESH = {"min_trades": 300, "profit_factor": 1.2, "max_dd_pct": 10.0,
          "robust_share": 0.70, "p_value": 0.05}
SEED = 20261128


def verdict(base, robust_share, p_value):
    checks = {
        "trades >= 300": base["n"] >= THRESH["min_trades"],
        "esperance nette > 0": base["mean_r"] > 0,
        "profit factor > 1.2": base["profit_factor"] > THRESH["profit_factor"],
        "drawdown < 10 %": base["max_dd_pct"] < THRESH["max_dd_pct"],
        "robustesse >= 70 %": robust_share >= THRESH["robust_share"],
        "aleatoire p < 0.05": p_value < THRESH["p_value"],
    }
    return {"checks": {k: bool(v) for k, v in checks.items()}, "passed": bool(all(checks.values()))}


def cost_sensitivity(run):
    out = {"gross": summary(run(Costs(mult=0.0)))}
    for mult in (1.5, 2.0):
        out[f"x{mult}"] = summary(run(Costs(mult=mult)))
    return {k: {x: v[x] for x in ("n", "mean_r", "profit_factor", "max_dd_pct")} for k, v in out.items()}


def grid_report(variants):
    means = np.array([v["mean_r"] for v in variants])
    return {"n_variants": len(variants), "share_positive": float((means > 0).mean()),
            "median_mean_r": float(np.median(means)), "min_mean_r": float(means.min()),
            "max_mean_r": float(means.max()), "variants": variants}


def run_london(m, costs, rng):
    base_p = LondonParams()
    in_sample = lambda t: t[t["ts"] >= epoch(START)]
    base_days = [d for d in london_days(m, base_p) if m.ts[d[0]] >= epoch(START)]
    trades = london_breakout(m, base_p, costs, base_days)
    base = summary(trades)
    pool = london_random_pool(m, base_p, costs, 100_000, rng, base_days)
    rnd = random_test(trades["r"], pool["r"], rng)
    variants = []
    for rend, sl, tp, ex in itertools.product((7 * 60, 8 * 60), ("opposite", "mid"),
                                              (1.0, 1.5, 2.0), (16 * 60, 20 * 60)):
        p = replace(base_p, range_end=rend, sl_mode=sl, tp_r=tp, exit_min=ex)
        s = summary(in_sample(london_breakout(m, p, costs)))
        variants.append({"range_end": rend // 60, "sl": sl, "tp_r": tp, "exit": ex // 60,
                         "n": s["n"], "mean_r": s["mean_r"], "profit_factor": s["profit_factor"]})
    grid = grid_report(variants)
    return {"params": asdict(base_p), "eligible_days": len(base_days), "base": base, "random": rnd,
            "robustness": grid,
            "cost_sensitivity": cost_sensitivity(lambda c: london_breakout(m, base_p, c, base_days)),
            "verdict": verdict(base, grid["share_positive"], rnd["p_value"])}


def run_trend(m, costs, rng):
    base_p, start, h1 = TrendParams(), epoch(START), hourly(m)
    trades = trend_following(m, base_p, costs, start, h1)
    base = summary(trades)
    pool = trend_random_pool(m, base_p, costs, start, trades["risk_pips"], 30_000, rng, h1)
    rnd = random_test(trades["r"], pool["r"], rng)
    variants = []
    for fast, slow, lb, tp in itertools.product((40, 50, 60), (150, 200, 250), (5, 10, 20),
                                                (1.5, 2.0, 3.0)):
        p = replace(base_p, fast=fast, slow=slow, lookback=lb, tp_r=tp)
        s = summary(trend_following(m, p, costs, start, h1))
        variants.append({"fast": fast, "slow": slow, "lookback": lb, "tp_r": tp,
                         "n": s["n"], "mean_r": s["mean_r"], "profit_factor": s["profit_factor"]})
    grid = grid_report(variants)
    return {"params": asdict(base_p), "base": base, "random": rnd, "robustness": grid,
            "cost_sensitivity": cost_sensitivity(lambda c: trend_following(m, base_p, c, start, h1)),
            "verdict": verdict(base, grid["share_positive"], rnd["p_value"])}


def main():
    t0 = time.time()
    m = load_years([WARMUP_YEAR, *IS_YEARS])
    assert m.ts[-1] < epoch("2017-01-02"), "données de validation chargées par erreur"
    costs = Costs()
    out = {"period": [START, "2016-12-31"], "m1_bars": len(m), "seed": SEED,
           "costs": asdict(costs), "thresholds": THRESH,
           "C_london_breakout": run_london(m, costs, np.random.default_rng(SEED)),
           "A_trend_following": run_trend(m, costs, np.random.default_rng(SEED + 1))}
    passed = [k for k in ("C_london_breakout", "A_trend_following") if out[k]["verdict"]["passed"]]
    out["selected"] = (max(passed, key=lambda k: out[k]["base"]["t_stat"]) if passed else None)
    path = Path(__file__).parent / "results" / "insample.json"
    path.write_text(json.dumps(out, indent=1))
    for k in ("C_london_breakout", "A_trend_following"):
        s, v = out[k], out[k]["verdict"]
        b = s["base"]
        print(f"\n== {k}  ->  {'PASSE' if v['passed'] else 'REJETEE'}")
        print(f"  trades {b['n']}  gain {b['win_rate']:.1%}  R moyen {b['mean_r']:+.4f}  t {b['t_stat']:+.2f}"
              f"  PF {b['profit_factor']:.3f}  DD {b['max_dd_pct']:.1f}%  capital final {b['final_equity']:.0f}"
              f"  pertes consecutives {b['max_losing_streak']}  stop moyen {b['avg_risk_pips']:.1f} pips")
        print("  par annee:", {y: (d["n"], round(d["mean_r"], 3)) for y, d in b["by_year"].items()})
        r, g = s["random"], s["robustness"]
        print(f"  aleatoire: R moyen {r['pool_mean_r']:+.4f}  seuil 95% {r['random_p95_mean_r']:+.4f}  p={r['p_value']:.4f}")
        print(f"  robustesse: {g['share_positive']:.0%} positives sur {g['n_variants']}"
              f"  (min {g['min_mean_r']:+.3f}, mediane {g['median_mean_r']:+.3f}, max {g['max_mean_r']:+.3f})")
        print("  frais:", {c: (round(x["mean_r"], 4), round(x["profit_factor"], 3)) for c, x in s["cost_sensitivity"].items()})
        print("  criteres:", v["checks"])
    print(f"\nSelection: {out['selected']}   ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
