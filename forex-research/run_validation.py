"""Validation finale (protocole v3) : stratégie D, une seule exécution.

--dry ne fait que charger les données et vérifier les axes de temps.
"""
import json
import sys
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

from fxr.data import epoch, from_ny_local, load_years
from fxr.engine import Costs
from fxr.stats import summary
from fxr.strategies import TimeOfDayParams, time_of_day, time_of_day_legs

ROOT = Path(__file__).parent
CSV_2026 = ROOT / "data" / "eurusd-1m-2026" / "EURUSD_1m.csv"
KEYS = ("n", "win_rate", "mean_r", "t_stat", "profit_factor", "max_dd_pct", "final_equity")


def load_2026():
    d = pd.read_csv(CSV_2026)
    t = pd.to_datetime(d["datetime"], utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
    return from_ny_local(t, d["open"], d["high"], d["low"], d["close"])


def main():
    sets = {"2017-2018": (load_years([2016, 2017, 2018]), epoch("2017-01-01")), "2026": (load_2026(), 0)}
    for name, (m, _) in sets.items():
        first, last = (pd.Timestamp(x, unit="s") for x in (m.ts[0], m.ts[-1]))
        print(f"{name}: {len(m)} bougies, {first} -> {last} UTC, "
              f"amplitude M1 mediane {np.median(m.h - m.l) * 1e4:.2f} pips")
    if "--dry" in sys.argv:
        return
    out_path = ROOT / "results" / "validation.json"
    assert not out_path.exists(), "validation déjà exécutée : une seule exécution autorisée"
    p, parts, report = TimeOfDayParams(), [], {}
    for name, (m, start) in sets.items():
        legs = time_of_day_legs(m, p, start)
        tr = time_of_day(m, legs, Costs())
        parts.append(tr)
        report[name] = {"net": summary(tr),
                        "gross_pips_per_leg": float((time_of_day(m, legs, Costs(mult=0.0))["r"] * tr["risk_pips"]).mean()),
                        "costs_x1.5_mean_r": float(time_of_day(m, legs, Costs(mult=1.5))["r"].mean()),
                        "costs_x2_mean_r": float(time_of_day(m, legs, Costs(mult=2.0))["r"].mean()),
                        "by_leg": {k: {x: s[x] for x in ("n", "mean_r", "t_stat", "profit_factor")}
                                   for k, side in (("vente", -1), ("achat", 1))
                                   for s in [summary(tr[tr["side"] == side])]}}
    allt = np.concatenate(parts)
    total = summary(allt)
    passed = bool(total["mean_r"] > 0 and total["profit_factor"] > 1.0)
    out = {"strategy": "D_time_of_day", "params": asdict(p), "costs": asdict(Costs()),
           "combined": total, "periods": report, "validated": passed}
    out_path.write_text(json.dumps(out, indent=1))
    print(f"\n== VALIDATION FINALE D  ->  {'VALIDEE' if passed else 'REJETEE'}")
    print("  ensemble:", {k: round(total[k], 4) for k in KEYS})
    for name, r in report.items():
        print(f"  {name}:", {k: round(r['net'][k], 4) for k in KEYS})
        print("     par annee:", {y: (d["n"], round(d["mean_r"], 4)) for y, d in r["net"]["by_year"].items()},
              " brut %.2f pips/jambe" % r["gross_pips_per_leg"],
              " frais x1.5 %+.4f  x2 %+.4f" % (r["costs_x1.5_mean_r"], r["costs_x2_mean_r"]))
        print("     par jambe:", {k: (x["n"], round(x["mean_r"], 4), round(x["t_stat"], 2)) for k, x in r["by_leg"].items()})


if __name__ == "__main__":
    main()
