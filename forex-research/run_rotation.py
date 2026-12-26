"""Protocole v12 : rotation hebdomadaire par force relative. Écrit results/rotation.json."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from run_trend_filter import ALL, daily

OUT = Path(__file__).parent / "results" / "rotation.json"
FEE = 0.0025


def simulate(O, C, picks, start_i):
    """picks[d] = masque booléen des actifs à détenir à partir de l'ouverture du jour d (ou None).
    Retourne la valeur journalière à la clôture, base 1 à start_i."""
    n, k = C.shape
    qty, cash, val = np.zeros(k), 1.0, np.empty(n - start_i)
    for d in range(start_i, n):
        p = picks.get(d)
        if p is not None:
            cur = qty * O[d]
            v = cash + cur.sum()
            tgt = p / p.sum() * v
            v -= FEE * np.abs(tgt - cur).sum()
            qty, cash = p / p.sum() * v / O[d], 0.0
        val[d - start_i] = cash + (qty * C[d]).sum()
    return val


def stat(val, idx):
    v = pd.Series(val, index=idx)
    years = (idx[-1] - idx[0]).days / 365.25
    by = v.groupby(idx.year).last()
    prev = np.concatenate([[1.0], by.to_numpy()[:-1]])
    return {"valeur_finale": round(float(v.iloc[-1]), 3), "rendement_annualise_pct": round((v.iloc[-1] ** (1 / years) - 1) * 100, 1),
            "pire_creux_pct": round(float((1 - v / v.cummax()).max()) * 100, 1),
            "par_annee_pct": {int(y): round((a / b - 1) * 100, 1) for y, a, b in zip(by.index, by.to_numpy(), prev)}}


def main():
    if OUT.exists():
        sys.exit("results/rotation.json existe déjà.")
    data = {s: daily(s) for s in ALL}
    idx = pd.date_range("2020-09-01", min(d.index[-1] for d in data.values()), freq="D")
    O = np.column_stack([data[s]["o"].reindex(idx).ffill().to_numpy() for s in ALL])
    C = np.column_stack([data[s]["c"].reindex(idx).ffill().to_numpy() for s in ALL])
    assert not np.isnan(C[40:]).any()
    mondays = [i for i, t in enumerate(idx) if t.dayofweek == 0]

    def momentum_picks(look, top, start_i):
        out = {}
        for d in mondays:
            if d < start_i or d - 1 - look < 0:
                continue
            ret = C[d - 1] / C[d - 1 - look] - 1          # connu à la clôture du dimanche
            mask = np.zeros(len(ALL), bool)
            mask[np.argsort(-ret, kind="stable")[:top]] = True
            out[d] = mask
        return out

    def run_period(start, look=28, top=3, draws=0, seed=0):
        s = int(np.searchsorted(idx, pd.Timestamp(start)))
        s = next(d for d in mondays if d >= s)
        weeks = [d for d in mondays if d >= s]
        rule = simulate(O, C, momentum_picks(look, top, s), s)
        basket = simulate(O, C, {d: np.ones(len(ALL), bool) for d in weeks}, s)
        res = {"regle": stat(rule, idx[s:]), "panier": stat(basket, idx[s:])}
        if draws:
            rng, finals = np.random.default_rng(seed), np.empty(draws)
            for j in range(draws):
                picks = {}
                for d in weeks:
                    m = np.zeros(len(ALL), bool)
                    m[rng.choice(len(ALL), top, replace=False)] = True
                    picks[d] = m
                finals[j] = simulate(O, C, picks, s)[-1]
            res["hasard"] = {"mediane": round(float(np.median(finals)), 3), "p95": round(float(np.quantile(finals, 0.95)), 3),
                             "valeur_p": round(float((finals >= rule[-1]).mean()), 4)}
        return res

    out = {"principale": run_period("2020-11-02", draws=1000), "recente": run_period("2024-01-01", draws=1000, seed=1)}
    grid = {}
    for look in (14, 28, 56, 84):
        for top in (2, 3, 4):
            r = run_period("2020-11-30", look, top)       # même départ pour toutes (84 jours d'historique)
            grid[f"{look}j_top{top}"] = [r["regle"]["valeur_finale"], r["panier"]["valeur_finale"]]
    out["variantes_regle_vs_panier"] = grid
    p, rc = out["principale"], out["recente"]
    cond = {"bat_le_panier": p["regle"]["valeur_finale"] > p["panier"]["valeur_finale"],
            "valeur_p_sous_0.004": p["hasard"]["valeur_p"] < 0.004,
            "recent_bat_le_panier": rc["regle"]["valeur_finale"] > rc["panier"]["valeur_finale"],
            "solidite_9_sur_12": sum(a > b for a, b in grid.values()) >= 9}
    out["conditions"] = {k: bool(v) for k, v in cond.items()}
    out["verdict"] = "validee" if all(cond.values()) else "rejetee"
    OUT.write_text(json.dumps(out, indent=1))
    for k, v in out.items():
        print(k, v)


if __name__ == "__main__":
    main()
