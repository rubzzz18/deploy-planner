"""Protocole v2 : stratégie D (effet horaire) sur 2009–2016 uniquement.

Ne charge aucune donnée de validation. Écrit results/insample_v2.json.
"""
import itertools
import json
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from fxr.data import epoch, load_years
from fxr.engine import Costs
from fxr.stats import random_test, summary
from fxr.strategies import TimeOfDayParams, time_of_day, time_of_day_legs
from run_insample import IS_YEARS, SEED, START, THRESH, WARMUP_YEAR, cost_sensitivity, grid_report, verdict


def main():
    m = load_years([WARMUP_YEAR, *IS_YEARS])
    assert m.ts[-1] < epoch("2017-01-02"), "données de validation chargées par erreur"
    costs, start, base_p = Costs(), epoch(START), TimeOfDayParams()
    rng = np.random.default_rng(SEED + 2)
    legs = time_of_day_legs(m, base_p, start)
    trades = time_of_day(m, legs, costs)
    base = summary(trades)
    pool = np.concatenate([trades["r"], time_of_day(m, legs, costs, flip=True)["r"]])
    rnd = random_test(trades["r"], pool, rng)
    by_leg = {name: {k: s[k] for k in ("n", "win_rate", "mean_r", "t_stat", "profit_factor")}
              for name, side in (("vente_03h_11h", -1), ("achat_11h_16h", 1))
              for s in [summary(trades[trades["side"] == side])]}
    variants = []
    for s0, sw, en, st in itertools.product((120, 180, 240), (600, 660, 720), (900, 960, 1020),
                                            (0.5, 1.0, 2.0)):
        p = replace(base_p, short_start=s0, switch=sw, end=en, stop_atr=st)
        s = summary(time_of_day(m, time_of_day_legs(m, p, start), costs))
        variants.append({"short_start": s0 // 60, "switch": sw // 60, "end": en // 60, "stop_atr": st,
                         "n": s["n"], "mean_r": s["mean_r"], "profit_factor": s["profit_factor"]})
    grid = grid_report(variants)
    v = verdict(base, grid["share_positive"], rnd["p_value"])
    gross_pips = float((time_of_day(m, legs, Costs(mult=0.0))["r"] * trades["risk_pips"]).mean())
    out = {"period": [START, "2016-12-31"], "costs": asdict(costs), "thresholds": THRESH,
           "D_time_of_day": {"params": asdict(base_p), "base": base, "by_leg": by_leg,
                             "gross_pips_per_leg": gross_pips, "random": rnd, "robustness": grid,
                             "cost_sensitivity": cost_sensitivity(lambda c: time_of_day(m, legs, c)),
                             "verdict": v},
           "selected": "D_time_of_day" if v["passed"] else None}
    (Path(__file__).parent / "results" / "insample_v2.json").write_text(json.dumps(out, indent=1))
    b = base
    print(f"== D effet horaire  ->  {'PASSE' if v['passed'] else 'REJETEE'}")
    print(f"  trades {b['n']}  gain {b['win_rate']:.1%}  R moyen {b['mean_r']:+.4f}  t {b['t_stat']:+.2f}"
          f"  PF {b['profit_factor']:.3f}  DD {b['max_dd_pct']:.1f}%  capital final {b['final_equity']:.0f}"
          f"  stop moyen {b['avg_risk_pips']:.0f} pips  brut {gross_pips:+.2f} pips/jambe")
    print("  par annee:", {y: (d["n"], round(d["mean_r"], 4)) for y, d in b["by_year"].items()})
    print("  par jambe:", {k: (x["n"], round(x["mean_r"], 4), round(x["t_stat"], 2)) for k, x in by_leg.items()})
    print(f"  aleatoire: R moyen {rnd['pool_mean_r']:+.4f}  seuil 95% {rnd['random_p95_mean_r']:+.4f}  p={rnd['p_value']:.4f}")
    print(f"  robustesse: {grid['share_positive']:.0%} positives sur {grid['n_variants']}"
          f"  (min {grid['min_mean_r']:+.4f}, mediane {grid['median_mean_r']:+.4f}, max {grid['max_mean_r']:+.4f})")
    print("  frais:", {c: (round(x["mean_r"], 4), round(x["profit_factor"], 3))
                       for c, x in out["D_time_of_day"]["cost_sensitivity"].items()})
    print("  criteres:", v["checks"])


if __name__ == "__main__":
    main()
