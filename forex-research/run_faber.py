"""Protocole v13 : filtre de tendance mensuel sur le S&P 500 (Shiller). Écrit results/faber.json."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).parent / "results" / "faber.json"
SRC = Path(__file__).parent / "data" / "shiller" / "data.csv"
FEE = 0.002
PERIODS = {"complete_1872_2026": ("1872-01", "2027-01"), "apres_publication_2007_2026": ("2007-01", "2027-01"),
           "1872_1925": ("1872-01", "1926-01"), "1926_1969": ("1926-01", "1970-01"), "1970_2006": ("1970-01", "2007-01")}


def build(p, div, rate, n):
    """Rendements mensuels (référence, règle à 0 %, règle au taux long) alignés sur l'index de p."""
    r = (p + div / 12) / p.shift(1) - 1                 # rendement total du mois t (de t-1 à t)
    sig = (p > p.rolling(n).mean()).shift(2)            # décision du mois t-2, exécutée au prix moyen de t-1
    sig = sig.where(sig.notna(), False).astype(bool)
    switch = sig != sig.shift(1).fillna(False)
    fee = np.where(switch, FEE, 0.0)
    cash = rate.shift(1) / 100 / 12
    rule0 = (1 + np.where(sig, r, 0.0)) * (1 - fee) - 1
    rule_rate = (1 + np.where(sig, r, cash)) * (1 - fee) - 1
    return pd.DataFrame({"ref": r, "regle": rule0, "regle_taux_long": rule_rate, "investi": sig, "switch": switch}, index=p.index)


def stat(ret):
    v = (1 + ret).cumprod()
    years = len(ret) / 12
    dd = float((1 - v / np.maximum(v.cummax(), 1.0)).max())
    cagr = float(v.iloc[-1] ** (1 / years) - 1)
    return {"valeur_finale": round(float(v.iloc[-1]), 2), "rendement_annualise_pct": round(cagr * 100, 2),
            "pire_creux_pct": round(dd * 100, 1), "rendement_sur_creux": round(cagr / dd, 3)}


def main():
    if OUT.exists():
        sys.exit("results/faber.json existe déjà.")
    d = pd.read_csv(SRC, parse_dates=["Date"]).set_index("Date").iloc[:-1]
    p, div, rate = d["SP500"], d["Dividend"].ffill(), d["Long Interest Rate"]
    out, ok = {}, {}
    for n in (6, 8, 10, 12, 14):
        b = build(p, div, rate, n)
        res = {}
        for name, (a, z) in PERIODS.items():
            s = b.loc[a:z].iloc[:-1] if z == "2027-01" else b.loc[a:pd.Timestamp(z) - pd.Timedelta(days=1)]
            res[name] = {"reference": stat(s["ref"]), "regle": stat(s["regle"]), "regle_taux_long": stat(s["regle_taux_long"]),
                         "part_du_temps_investi": round(float(s["investi"].mean()), 3),
                         "changements_par_an": round(float(s["switch"].sum() / (len(s) / 12)), 2)}
        f, q = res["complete_1872_2026"], res["apres_publication_2007_2026"]
        c1 = f["regle"]["pire_creux_pct"] < 0.6 * f["reference"]["pire_creux_pct"]
        c2 = f["regle"]["rendement_sur_creux"] > f["reference"]["rendement_sur_creux"]
        c3 = (q["regle"]["pire_creux_pct"] < 0.6 * q["reference"]["pire_creux_pct"]
              and q["regle"]["rendement_annualise_pct"] >= 0.5 * q["reference"]["rendement_annualise_pct"])
        ok[n] = {"creux": bool(c1), "rendement_sur_creux": bool(c2), "apres_publication": bool(c3), "tout": bool(c1 and c2 and c3)}
        out[f"moyenne_{n}_mois"] = res
        print(f"\n== {n} mois : {ok[n]}")
        if n == 10:
            for k, v in res.items():
                print(" ", k, v)
        else:
            for k in ("complete_1872_2026", "apres_publication_2007_2026"):
                print(" ", k, {x: res[k][x] for x in ("reference", "regle")})
    npass = sum(v["tout"] for v in ok.values())
    out["conditions"] = {str(k): v for k, v in ok.items()}
    out["verdict"] = "validee" if ok[10]["tout"] and npass >= 4 else "rejetee"
    OUT.write_text(json.dumps(out, indent=1))
    print(f"\nVerdict : {out['verdict']} (10 mois : {ok[10]['tout']}, durees qui passent : {npass}/5)")


if __name__ == "__main__":
    main()
