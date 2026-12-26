"""Protocole v14 : règle des 10 mois sur huit indices hors États-Unis. Écrit results/faber_world.json."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SRC = Path(__file__).parent / "data" / "indices"
OUT = Path(__file__).parent / "results" / "faber_world.json"
NAMES = {"GDAXI": "Allemagne", "N225": "Japon", "HSI": "Hong Kong", "SSMI": "Suisse", "BSESN": "Inde", "BVSP": "Brésil",
         "MXX": "Mexique", "SSE": "Chine"}
FEE = 0.002


def load(sym):
    d = pd.read_csv(SRC / f"{sym}.csv", na_values=["null"], parse_dates=["Date"]).dropna(subset=["Close"])
    return d.drop_duplicates("Date").set_index("Date")["Close"].sort_index()


def run(c, n):
    """Rendements journaliers de la référence et de la règle."""
    ym = c.index.to_period("M")
    last = pd.Series(c.index, index=c.index).groupby(ym).max()         # dernière séance de chaque mois
    first = pd.Series(c.index, index=c.index).groupby(ym).min()        # première séance de chaque mois
    me = c.loc[last.to_numpy()]
    sig = (me > me.rolling(n).mean()).to_numpy()
    ok = me.rolling(n).mean().notna().to_numpy()
    pos = pd.Series(np.nan, index=c.index)
    for k in range(len(last) - 1):                                      # décision du mois k, exécutée au 1er jour du mois k+1
        if ok[k]:
            pos.loc[first.iloc[k + 1]] = float(sig[k])
    start = pos.first_valid_index()
    held = pos.ffill().fillna(0.0)                                      # position à la clôture de chaque jour
    r = c.pct_change().fillna(0.0)
    active = held.shift(1).fillna(0.0)                                  # la position de la veille porte le rendement du jour
    fee = FEE * (held != held.shift(1).fillna(0.0))
    rule = (1 + active * r) * (1 - fee) - 1
    out = rule.loc[start:].iloc[1:].copy()
    out.iloc[0] = (1 + out.iloc[0]) * (1 - fee.loc[start]) - 1           # frais de la toute première entrée
    return r.loc[start:].iloc[1:], out, held.loc[start:], fee.loc[start:] > 0


def stat(ret):
    v = (1 + ret).cumprod()
    years = (ret.index[-1] - ret.index[0]).days / 365.25
    dd = float((1 - v / np.maximum(v.cummax(), 1.0)).max())
    cagr = float(v.iloc[-1] ** (1 / years) - 1)
    return {"valeur_finale": round(float(v.iloc[-1]), 2), "rendement_annualise_pct": round(cagr * 100, 2),
            "pire_creux_pct": round(dd * 100, 1), "rendement_sur_creux": round(cagr / dd, 3)}


def main():
    if OUT.exists():
        sys.exit("results/faber_world.json existe déjà.")
    out, passes, post = {}, {}, 0
    for n in (10, 6, 8, 12, 14):
        cnt = 0
        for sym, name in NAMES.items():
            ref, rule, held, sw = run(load(sym), n)
            a, b = stat(ref), stat(rule)
            ok = b["pire_creux_pct"] < 0.6 * a["pire_creux_pct"] and b["rendement_sur_creux"] > a["rendement_sur_creux"]
            cnt += ok
            if n == 10:
                pa, pb = stat(ref.loc["2007":]), stat(rule.loc["2007":])
                pok = pb["pire_creux_pct"] < 0.6 * pa["pire_creux_pct"]
                post += pok
                out[name] = {"debut": str(ref.index[0].date()), "fin": str(ref.index[-1].date()), "reference": a, "regle": b,
                             "passe": bool(ok), "2007_2018": {"reference": pa, "regle": pb, "creux_reduit": bool(pok)},
                             "part_du_temps_investi": round(float(held.mean()), 3),
                             "changements_par_an": round(float(sw.sum() / ((ref.index[-1] - ref.index[0]).days / 365.25)), 2)}
                print(f"{name:10s} {out[name]['debut']} | ref {a} | regle {b} | {'PASSE' if ok else 'ECHOUE'}")
                print(f"{'':10s} 2007-2018 | ref {pa['rendement_annualise_pct']}%/an creux {pa['pire_creux_pct']}% | regle {pb['rendement_annualise_pct']}%/an creux {pb['pire_creux_pct']}% | {pok}")
        passes[n] = int(cnt)
    c1, c2 = passes[10] >= 6, post >= 6
    c3 = sum(passes[n] >= 6 for n in (6, 8, 12, 14)) >= 3
    out["indices_qui_passent_par_duree"] = {str(k): v for k, v in passes.items()}
    out["creux_reduit_2007_2018"] = int(post)
    out["conditions"] = {"six_sur_huit": bool(c1), "apres_publication": bool(c2), "solidite": bool(c3)}
    out["verdict"] = "confirmee hors Etats-Unis" if c1 and c2 and c3 else "non confirmee"
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print("\nIndices qui passent, par duree :", passes, "| creux reduit 2007-2018 :", post, "/ 8")
    print("Conditions :", out["conditions"], "\nVerdict :", out["verdict"])


if __name__ == "__main__":
    main()
