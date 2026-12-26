"""Protocole v11 : retour à la moyenne journalier sur quatre paires, 2009–2016.

Écrit results/meanrev_insample.json.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from fxr.data import PIP, epoch, load_axi
from fxr.engine import Costs, simulate_exit

PAIRS = ["EURUSD", "EURJPY", "GBPJPY", "CHFJPY"]
YEARS, START, END = range(2008, 2017), "2009-01-01", "2017-01-01"
OUT = Path(__file__).parent / "results" / "meanrev_insample.json"


def daily_bars(m):
    """Jours se terminant à 17:00 New York. Retourne DataFrame (c, h, l, first, exec)."""
    key = m.ndate.astype(np.int64) + (m.nmin >= 17 * 60)
    first = np.flatnonzero(np.concatenate([[True], key[1:] != key[:-1]]))
    last = np.concatenate([first[1:] - 1, [len(m) - 1]])
    ex = np.searchsorted(m.ts, m.ts[first] + 7200)            # première bougie M1 deux heures après le début
    d = pd.DataFrame({"key": key[first], "first": first, "last": last, "exec": ex, "c": m.c[last],
                      "h": np.maximum.reduceat(m.h, first), "l": np.minimum.reduceat(m.l, first)})
    d = d[(d["last"] - d["first"] >= 600) & (d["exec"] <= d["last"])].reset_index(drop=True)   # écarte les jours tronqués
    return d


def run(m, d, window, zlim, costs, stop_atr=3.0, atr_n=14, max_days=10, t0=0, t1=np.inf):
    c = d["c"]
    z = ((c - c.rolling(window).mean()) / c.rolling(window).std(ddof=0)).to_numpy()
    pc = c.shift(1)
    atr = pd.concat([d["h"] - d["l"], (d["h"] - pc).abs(), (d["l"] - pc).abs()], axis=1).max(axis=1).rolling(atr_n).mean().to_numpy()
    ex, spr, slip = d["exec"].to_numpy(), costs.spread(m), costs.slip
    trades, k, n = [], max(window, atr_n) + 1, len(d)
    while k < n - 1:
        side = 1 if z[k] < -zlim else -1 if z[k] > zlim else 0
        if side == 0 or not atr[k] > 0:
            k += 1
            continue
        i0 = ex[k + 1]
        fill = m.o[i0] + spr[i0] + slip if side > 0 else m.o[i0] - slip
        risk = stop_atr * atr[k]
        sl = fill - side * risk
        e = k + 1                                            # jour d'entrée ; première décision de sortie à sa clôture
        while e < n - 1 and not (side * z[e] >= 0 or e - k >= max_days):
            e += 1
        i_end = ex[e + 1] if e < n - 1 else None
        i_out, px, why = simulate_exit(m, spr, i0, side, sl, np.inf * side, i_end, slip)
        nights = int(np.searchsorted(d["first"].to_numpy(), i_out, side="right") - np.searchsorted(d["first"].to_numpy(), i0, side="right"))
        if t0 <= m.ts[i0] < t1:
            trades.append((m.ts[i0], side, side * (px - fill) / risk, nights, risk / PIP, why))
        k = int(np.searchsorted(d["first"].to_numpy(), i_out, side="right")) - 1   # jour de la sortie : nouvelle décision à sa clôture
        k = max(k, e if why != "sl" else k)
    return pd.DataFrame(trades, columns=["ts", "side", "r", "nights", "risk_pips", "why"])


def summary(t, swap_pips=0.0):
    if len(t) == 0:
        return {"positions": 0, "mean_r": 0.0}
    r = (t["r"] - swap_pips * t["nights"] / t["risk_pips"]).to_numpy()
    wins, losses = r[r > 0].sum(), -r[r < 0].sum()
    cum = np.cumsum(r)
    yr = pd.to_datetime(t["ts"], unit="s").dt.year
    return {"positions": int(len(r)), "gagnantes": round(float((r > 0).mean()), 3), "mean_r": round(float(r.mean()), 4),
            "t_stat": round(float(r.mean() / r.std(ddof=1) * np.sqrt(len(r))), 2), "total_r": round(float(r.sum()), 1),
            "profit_factor": round(float(wins / losses), 3) if losses > 0 else None,
            "pire_creux_r": round(float((np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:] - cum).max()), 1),
            "stops": int((t["why"] == "sl").sum()), "nuits_moyennes": round(float(t["nights"].mean()), 1),
            "par_annee_r": {int(y): round(float(v), 1) for y, v in pd.Series(r).groupby(yr.to_numpy()).sum().items()}}


def main():
    if OUT.exists():
        sys.exit("results/meanrev_insample.json existe déjà.")
    t0, t1 = epoch(START), epoch(END)
    base, wide = Costs(commission_pips=0.0), Costs(commission_pips=0.0, mult=1.5)
    per, grid, allb, allw = {}, {}, [], []
    for p in PAIRS:
        m = load_axi(p, YEARS)
        d = daily_bars(m)
        t = run(m, d, 20, 2.0, base, t0=t0, t1=t1)
        per[p] = summary(t)
        allb.append(t)
        allw.append(run(m, d, 20, 2.0, wide, t0=t0, t1=t1))
        for w in (15, 20, 30):
            for zl in (1.5, 2.0, 2.5):
                grid.setdefault(f"{w}_{zl}", []).append(run(m, d, w, zl, base, t0=t0, t1=t1))
        print(p, len(d), "jours |", per[p], flush=True)
    pooled = pd.concat(allb).sort_values("ts")
    res = {"par_paire": per, "ensemble": summary(pooled), "ensemble_1pip_par_nuit": summary(pooled, 1.0),
           "ensemble_spread_x1.5": summary(pd.concat(allw).sort_values("ts")),
           "variantes_mean_r": {k: summary(pd.concat(v))["mean_r"] for k, v in grid.items()}}
    e = res["ensemble"]
    cond = {"positions_200": e["positions"] >= 200, "moyenne_et_pf": e["mean_r"] > 0 and (e["profit_factor"] or 0) > 1.2,
            "trois_paires_sur_quatre": sum(v["mean_r"] > 0 for v in per.values()) >= 3,
            "positif_avec_portage": res["ensemble_1pip_par_nuit"]["mean_r"] > 0,
            "solidite_7_sur_9": sum(v > 0 for v in res["variantes_mean_r"].values()) >= 7}
    res["conditions"] = {k: bool(v) for k, v in cond.items()}
    res["verdict"] = "candidate" if all(cond.values()) else "rejetee"
    OUT.write_text(json.dumps(res, indent=1))
    for k in ("ensemble", "ensemble_1pip_par_nuit", "ensemble_spread_x1.5", "variantes_mean_r", "conditions"):
        print(k, res[k])
    print("Verdict :", res["verdict"])


if __name__ == "__main__":
    main()
