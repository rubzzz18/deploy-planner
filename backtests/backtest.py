"""Simulation des stratégies de trading "virales" (TikTok / Instagram) sur données historiques.

Usage : ./fetch_data.sh && python3 backtest.py
Aucun argent réel : tout est rejoué sur des prix passés, frais inclus.

Règles communes
- Un signal calculé à la clôture d'une bougie n'est exécuté qu'à la bougie suivante (pas de triche).
- Frais + glissement comptés à chaque entrée et sortie.
- Si stop et objectif sont touchés dans la même bougie, on suppose que le stop est touché d'abord.
"""
import os
import sys

import numpy as np
import pandas as pd

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
FEE_BTC = 0.0006      # 0,06 % par ordre (frais taker + glissement)
COST_NQ_PTS = 1.0     # 1 point NQ aller-retour (commission + 1 tick de glissement par côté)
RISK = 0.01           # 1 % du capital risqué par trade pour les stratégies à stop


# ----------------------------------------------------------------------------- données
def load_btc_1h():
    d = pd.read_csv(os.path.join(DATA, "btc_1h.csv"))
    d.columns = [c.lower() for c in d.columns]
    d = d[d.unix_timestamp >= 1514764800]  # depuis 2018-01-01
    d.index = pd.to_datetime(d.unix_timestamp, unit="s", utc=True)
    return d[["open", "high", "low", "close"]].astype(float)


def load_nq_1m():
    d = pd.read_csv(os.path.join(DATA, "nq_1m.csv"), parse_dates=["datetime"]).set_index("datetime")
    return d[["open", "high", "low", "close"]].astype(float)


def load_daily(name):
    d = pd.read_csv(os.path.join(DATA, name))
    d.columns = [c.lower() for c in d.columns]
    d.index = pd.to_datetime(d.iloc[:, 0].astype(str).str[:10], utc=True)
    d = d[["open", "high", "low", "close"]].astype(float).dropna()
    return d[d.index >= "2018-01-01"]


def resample(d, rule):
    return d.resample(rule).agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()


# ----------------------------------------------------------------------------- indicateurs
def ema(s, n):
    return s.ewm(span=n, adjust=False).mean()


def rsi(s, n=14):
    d = s.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn)


def atr(d, n):
    pc = d.close.shift()
    tr = pd.concat([d.high - d.low, (d.high - pc).abs(), (d.low - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def supertrend_dir(d, n=10, mult=3.0):
    a = atr(d, n).values
    hl2 = ((d.high + d.low) / 2).values
    c = d.close.values
    ub, lb = hl2 + mult * a, hl2 - mult * a
    fu, fl, dr = ub.copy(), lb.copy(), np.ones(len(c))
    for i in range(1, len(c)):
        fu[i] = ub[i] if (ub[i] < fu[i - 1] or c[i - 1] > fu[i - 1]) else fu[i - 1]
        fl[i] = lb[i] if (lb[i] > fl[i - 1] or c[i - 1] < fl[i - 1]) else fl[i - 1]
        dr[i] = 1 if c[i] > fu[i - 1] else (-1 if c[i] < fl[i - 1] else dr[i - 1])
    return pd.Series(dr, index=d.index)


# ----------------------------------------------------------------------------- stratégies "position"
def hold_state(entry, exit_):
    """1 après un signal d'entrée, 0 après un signal de sortie, sinon on garde l'état."""
    s = pd.Series(np.nan, index=entry.index)
    s[entry] = 1.0
    s[exit_] = 0.0
    return s.ffill().fillna(0.0)


def positions(d, allow_short):
    c = d.close
    out = {}
    e9, e21, e200 = ema(c, 9), ema(c, 21), ema(c, 200)
    x = np.sign(e9 - e21)
    out["Croisement EMA 9/21"] = x if allow_short else x.clip(lower=0)

    s50, s200 = c.rolling(50).mean(), c.rolling(200).mean()
    out["Golden cross SMA 50/200"] = (s50 > s200).astype(float).where(s200.notna(), 0.0)

    r = rsi(c)
    out["RSI 14 : achat <30, vente >70"] = hold_state(r < 30, r > 70)

    mid, sd = c.rolling(20).mean(), c.rolling(20).std()
    out["Rebond Bollinger (20,2)"] = hold_state(c < mid - 2 * sd, c > mid)

    st = supertrend_dir(d)
    out["Supertrend (10,3)"] = st if allow_short else st.clip(lower=0)

    macd = ema(c, 12) - ema(c, 26)
    sig = ema(macd, 9)
    out["MACD croise signal + filtre EMA 200"] = ((macd > sig) & (c > e200)).astype(float)

    out["Référence : acheter et garder"] = pd.Series(1.0, index=d.index)
    return out


def known_traders(d, allow_short):
    """Stratégies publiées par des traders connus (règles simplifiées, sans pyramidage)."""
    c, out = d.close, {}

    def turtle(n_in, n_out):
        up, dn = d.high.rolling(n_in).max().shift(), d.low.rolling(n_in).min().shift()
        xl, xs = d.low.rolling(n_out).min().shift(), d.high.rolling(n_out).max().shift()
        pos = hold_state(c > up, c < xl)
        return pos - hold_state(c < dn, c > xs) if allow_short else pos

    out["Tortues (R. Dennis) : cassure 20 jours, sortie 10 jours"] = turtle(20, 10)
    out["Tortues (R. Dennis) : cassure 55 jours, sortie 20 jours"] = turtle(55, 20)
    if not allow_short:
        s200 = c.rolling(200).mean()
        out["Larry Connors : RSI 2 < 10 au-dessus de la SMA 200, sortie SMA 5"] = hold_state(
            (rsi(c, 2) < 10) & (c > s200), c > c.rolling(5).mean())
        out["Meb Faber : acheté au-dessus de la SMA 200 jours, sinon cash"] = (c > s200).astype(float)
        out["Référence : acheter et garder"] = pd.Series(1.0, index=d.index)
    return out


def overnight(d, fee, ppy=252):
    """"Élan de nuit" : acheter à la clôture, revendre à l'ouverture suivante (et l'inverse, en journée)."""
    night = d.open / d.close.shift() - 1
    dayr = d.close / d.open - 1
    rows = []
    for label, r, f in [("Nuit seulement (achat clôture, vente ouverture), sans frais", night, 0.0),
                        ("Nuit seulement, frais inclus", night, fee),
                        ("Journée seulement (achat ouverture, vente clôture), frais inclus", dayr, fee),
                        ("Acheter et garder", d.close.pct_change(), 0.0)]:
        net = (r.dropna() - 2 * f)
        eq = (1 + net).cumprod()
        rows.append({"stratégie": label, **stats(eq, net, ppy)})
    return rows


def run_position(d, pos, fee, periods_per_year):
    ret = d.close.pct_change().fillna(0.0)
    p = pos.shift().fillna(0.0)                      # exécuté à la bougie suivante
    turn = p.diff().abs().fillna(p.abs())
    net = p * ret - turn * fee
    eq = (1 + net).cumprod()
    # trades = segments de position constante non nulle
    seg = (p != p.shift()).cumsum()
    tr = (1 + net).groupby(seg).prod() - 1
    tr = tr[p.groupby(seg).first() != 0]
    return stats(eq, tr, periods_per_year), eq


def stats(eq, tr, periods_per_year):
    years = len(eq) / periods_per_year
    total = eq.iloc[-1] - 1
    dd = (eq / eq.cummax() - 1).min()
    gains, losses = tr[tr > 0].sum(), -tr[tr < 0].sum()
    return {
        "trades": len(tr),
        "gagnants %": 100 * (tr > 0).mean() if len(tr) else np.nan,
        "profit factor": gains / losses if losses > 0 else np.nan,
        "rendement total %": 100 * total,
        "par an %": 100 * ((1 + total) ** (1 / years) - 1) if total > -1 else -100.0,
        "pire chute %": 100 * dd,
    }


def split_returns(eq, cut):
    a, b = eq[eq.index < cut], eq[eq.index >= cut]
    return 100 * (a.iloc[-1] - 1), 100 * (b.iloc[-1] / a.iloc[-1] - 1)


# ----------------------------------------------------------------------------- stratégies à stop / objectif
def walk(h, l, c, i0, side, entry, stop, tp, skip_tp_first=False):
    """Suit un trade à partir de la bougie i0. Retourne (prix de sortie, index de sortie)."""
    for i in range(i0, len(c)):
        if (l[i] <= stop) if side > 0 else (h[i] >= stop):
            return stop, i
        if tp is not None and not (skip_tp_first and i == i0):
            if (h[i] >= tp) if side > 0 else (l[i] <= tp):
                return tp, i
    return c[-1], len(c) - 1


def r_stats(rs, days, label):
    rs = np.array(rs)
    if len(rs) == 0:
        return {"stratégie": label, "trades": 0}
    eq = np.cumprod(1 + RISK * rs)
    dd = (eq / np.maximum.accumulate(eq) - 1).min()
    g, lo = rs[rs > 0].sum(), -rs[rs < 0].sum()
    return {
        "stratégie": label,
        "jours": days,
        "trades": len(rs),
        "gagnants %": 100 * (rs > 0).mean(),
        "R moyen / trade": rs.mean(),
        "profit factor": g / lo if lo > 0 else np.nan,
        "rendement total % (1 % risqué)": 100 * (eq[-1] - 1),
        "pire chute %": 100 * dd,
    }


def sessions(d):
    """Découpe en séances de New York 9h30-16h00."""
    x = d.copy()
    x.index = x.index.tz_convert("America/New_York")
    x = x.between_time("09:30", "15:59")
    x = x[x.index.dayofweek < 5]
    for day, g in x.groupby(x.index.date):
        if len(g) >= 380:
            yield day, g


def orb(d, or_min, rr, cost_fn):
    """Opening Range Breakout : cassure du range des `or_min` premières minutes, stop de l'autre côté."""
    rs, days = [], 0
    for _, g in sessions(d):
        days += 1
        h, l, c = g.high.values, g.low.values, g.close.values
        hi, lo = h[:or_min].max(), l[:or_min].min()
        rng = hi - lo
        if rng <= 0:
            continue
        for i in range(or_min, len(c)):
            up, dn = h[i] > hi, l[i] < lo
            if not (up or dn):
                continue
            if up and dn:        # bougie qui casse les deux côtés : on ignore la journée
                break
            side = 1 if up else -1
            entry = hi if up else lo
            stop = lo if up else hi
            tp = None if rr is None else entry + side * rr * rng
            px, _ = walk(h, l, c, i, side, entry, stop, tp, skip_tp_first=True)
            rs.append((side * (px - entry) - cost_fn(entry)) / rng)
            break
    return rs, days


def orb_retest(d, or_min, rr, cost_fn, stop_mid=False, tf=5):
    """ORB "cassure + retest" (type indicateur ORB de Flux Charts) : clôture hors du range,
    retour sur le niveau cassé, puis entrée à la clôture de la bougie qui tient le niveau."""
    rs, days = [], 0
    for _, g in sessions(d):
        days += 1
        hi, lo = g.high.values[:or_min].max(), g.low.values[:or_min].min()
        b = resample(g.iloc[or_min:], f"{tf}min")
        h, l, c = b.high.values, b.low.values, b.close.values
        t = b.index.strftime("%H:%M").values
        side = 0
        for i in range(len(c)):
            if t[i] >= "15:00":
                break
            if side == 0:                                   # on attend une clôture hors du range
                side = 1 if c[i] > hi else (-1 if c[i] < lo else 0)
                continue
            lvl = hi if side > 0 else lo
            touched = l[i] <= lvl if side > 0 else h[i] >= lvl
            if not touched:
                continue
            held = c[i] > lvl if side > 0 else c[i] < lvl
            if not held:                                    # retest raté : la cassure est annulée
                side = 1 if c[i] > hi else (-1 if c[i] < lo else 0)
                continue
            entry = c[i]
            stop = (hi + lo) / 2 if stop_mid else (lo if side > 0 else hi)
            risk = side * (entry - stop)
            if i + 1 >= len(c) or risk <= 0:
                break
            px, _ = walk(h, l, c, i + 1, side, entry, stop, entry + side * rr * risk)
            rs.append((side * (px - entry) - cost_fn(entry)) / risk)
            break
    return rs, days


def fvg(d, tf, rr, cost_fn, start="10:00", end="11:00"):
    """ICT "Silver Bullet" : premier fair value gap entre 10h et 11h NY, entrée au retour dans le gap."""
    rs, days = [], 0
    for _, g in sessions(d):
        days += 1
        if tf > 1:
            g = resample(g, f"{tf}min")
        h, l, c = g.high.values, g.low.values, g.close.values
        t = g.index.strftime("%H:%M").values
        for i in range(2, len(c)):
            if not (start <= t[i] < end):
                continue
            bull, bear = l[i] > h[i - 2], h[i] < l[i - 2]
            if not (bull or bear):
                continue
            side = 1 if bull else -1
            entry = l[i] if bull else h[i]          # bord du gap
            stop = l[i - 2] if bull else h[i - 2]   # au-delà de la 1re bougie du motif
            risk = abs(entry - stop)
            if risk < entry * 0.0002:               # gap minuscule : on attend le suivant
                continue
            tp = entry + side * rr * risk
            for j in range(i + 1, len(c)):          # ordre limite valable jusqu'à la fin de la fenêtre
                if t[j] >= end:
                    break
                if (l[j] <= entry) if bull else (h[j] >= entry):
                    px, _ = walk(h, l, c, j, side, entry, stop, tp, skip_tp_first=True)
                    rs.append((side * (px - entry) - cost_fn(entry)) / risk)
                    break
            break                                    # un seul motif par jour
    return rs, days


def macd_rr(d, rr=1.5, fee=FEE_BTC):
    """Version virale : MACD croise sous zéro, prix au-dessus de l'EMA 200, stop sous le dernier creux, objectif 1,5R."""
    c, h, l = d.close.values, d.high.values, d.low.values
    macd = ema(d.close, 12) - ema(d.close, 26)
    sig = ema(macd, 9)
    e200 = ema(d.close, 200).values
    m, s = macd.values, sig.values
    lo10 = d.low.rolling(10).min().values
    hi10 = d.high.rolling(10).max().values
    rs, busy_until = [], 0
    for i in range(200, len(c) - 1):
        if i < busy_until:
            continue
        long_ = m[i] > s[i] and m[i - 1] <= s[i - 1] and m[i] < 0 and c[i] > e200[i]
        short = m[i] < s[i] and m[i - 1] >= s[i - 1] and m[i] > 0 and c[i] < e200[i]
        if not (long_ or short):
            continue
        side = 1 if long_ else -1
        entry = d.open.values[i + 1]
        stop = lo10[i] if long_ else hi10[i]
        risk = side * (entry - stop)
        if risk <= entry * 0.001:
            continue
        px, j = walk(h, l, c, i + 1, side, entry, stop, entry + side * rr * risk)
        rs.append((side * (px - entry) - 2 * fee * entry) / risk)
        busy_until = j + 1
    return rs


# ----------------------------------------------------------------------------- rapport
def table(rows):
    df = pd.DataFrame(rows)
    fmt = lambda v: "" if pd.isna(v) else (f"{v:.2f}" if isinstance(v, float) else str(v))
    lines = ["| " + " | ".join(df.columns) + " |", "|" + "---|" * len(df.columns)]
    lines += ["| " + " | ".join(fmt(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(lines)


def main():
    out = []
    btc = load_btc_1h()
    cut = pd.Timestamp("2022-07-01", tz="UTC")

    for name, d, ppy in [("BTC, bougies 1 heure", btc, 24 * 365), ("BTC, bougies 1 jour", resample(btc, "1D"), 365)]:
        for allow_short in (False, True):
            rows = []
            for label, pos in positions(d, allow_short).items():
                if allow_short and not label.startswith(("Croisement", "Supertrend")):
                    continue                          # les autres n'ont pas de version "short"
                st, eq = run_position(d, pos, FEE_BTC, ppy)
                a, b = split_returns(eq, cut)
                rows.append({"stratégie": label, **st, "2018-mi 2022 %": a, "mi 2022-2026 %": b})
            mode = "achat + vente à découvert" if allow_short else "achat seulement"
            out.append(f"### {name} — {mode} ({d.index[0].date()} → {d.index[-1].date()})\n\n{table(rows)}\n")

    day = resample(btc, "1D")
    for allow_short in (False, True):
        rows = []
        for label, pos in known_traders(day, allow_short).items():
            st, eq = run_position(day, pos, FEE_BTC, 365)
            x, y = split_returns(eq, cut)
            rows.append({"stratégie": label, **st, "2018-mi 2022 %": x, "mi 2022-2026 %": y})
        mode = "achat + vente à découvert" if allow_short else "achat seulement"
        out.append(f"### Traders connus, BTC 1 jour — {mode}\n\n{table(rows)}\n")

    assets = [("Bitcoin", day, FEE_BTC, 365), ("Ethereum", load_daily("eth_1d.csv"), FEE_BTC, 365),
              ("Nasdaq-100 (ETF QQQ)", load_daily("qqq_1d.csv"), 0.0002, 252),
              ("Or (futures GC)", load_daily("gold_1d.csv"), 0.0002, 252)]
    for allow_short in (False, True):
        rows = []
        for asset, d, fee, ppy in assets:
            strat = known_traders(d, allow_short)
            for label, pos in strat.items():
                if not label.startswith(("Tortues", "Référence")):
                    continue
                st, _ = run_position(d, pos, fee, ppy)
                short = label.replace("Tortues (R. Dennis) : ", "Tortues ").replace("Référence : ", "")
                rows.append({"actif": asset, "période": f"{d.index[0].date()} → {d.index[-1].date()}",
                             "stratégie": short, **st})
        mode = "achat + vente à découvert" if allow_short else "achat seulement"
        out.append(f"### Tortues sur plusieurs actifs, bougies 1 jour — {mode}\n\n{table(rows)}\n")

    for asset, file in [("Nasdaq-100 (ETF QQQ)", "qqq_1d.csv"), ("S&P 500 (ETF SPY)", "spy_1d.csv")]:
        d = load_daily(file)
        out.append(f"### Élan de nuit — {asset} ({d.index[0].date()} → {d.index[-1].date()})\n\n"
                   + table(overnight(d, 0.0002)) + "\n")

    rs = macd_rr(btc)
    out.append("### BTC 1 heure — MACD + EMA 200 avec stop et objectif 1,5R\n\n"
               + table([r_stats(rs, None, "MACD viral (stop dernier creux, objectif 1,5R)")]) + "\n")

    nq_cost = lambda px: COST_NQ_PTS
    intraday = [("NQ (futures Nasdaq) 1 min, avr.-sept. 2026", load_nq_1m(), nq_cost)]
    for name, d, cost in intraday:
        rows = []
        for or_min in (5, 15, 30):
            for rr in (1, 2, None):
                r, days = orb(d, or_min, rr, cost)
                tgt = "sortie à la clôture" if rr is None else f"objectif {rr}R"
                rows.append(r_stats(r, days, f"ORB {or_min} min, {tgt}"))
        for or_min in (5, 15, 30):
            for stop_mid in (False, True):
                for rr in (0.5, 1, 2):
                    r, days = orb_retest(d, or_min, rr, cost, stop_mid)
                    sl = "stop milieu du range" if stop_mid else "stop côté opposé"
                    rows.append(r_stats(r, days, f"ORB {or_min} min + retest, {sl}, objectif {rr}R"))
        for tf in (1, 5):
            for rr in (1, 2, 3):
                r, days = fvg(d, tf, rr, cost)
                rows.append(r_stats(r, days, f"Fair value gap 10h-11h, bougies {tf} min, objectif {rr}R"))
        out.append(f"### {name}\n\n{table(rows)}\n")

    text = "\n".join(out)
    print(text)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "resultats_bruts.md"), "w") as f:
        f.write(text)


if __name__ == "__main__":
    sys.exit(main())
