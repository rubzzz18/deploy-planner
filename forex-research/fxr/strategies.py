"""Stratégies C (London Breakout) et A (Trend Following), et leurs témoins aléatoires.

Chaque fonction retourne un tableau structuré de trades : ts (entrée, epoch UTC),
side, r (multiple de R net de frais), risk_pips, reason.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .data import PIP, Market
from .engine import Costs, r_multiple, simulate_exit

TRADE = np.dtype([("ts", "i8"), ("side", "i1"), ("r", "f8"), ("risk_pips", "f8"), ("reason", "U4")])


def _pack(rows):
    return np.array(rows, dtype=TRADE)


# --------------------------------------------------------------------------- C

@dataclass(frozen=True)
class LondonParams:
    range_end: int = 8 * 60      # minutes, heure de Londres
    entry_end: int = 12 * 60
    exit_min: int = 16 * 60
    sl_mode: str = "opposite"    # "opposite" | "mid"
    tp_r: float = 1.0
    buffer_pips: float = 1.0
    min_range_pips: float = 10.0
    min_coverage: float = 0.8


def london_days(m: Market, p: LondonParams):
    """Jours éligibles : (a, b, e, x, haut, bas) avec les indices M1 des bornes."""
    key = m.lkey
    out = []
    for d in np.unique(m.ldate):
        if (d + 3) % 7 > 4:  # samedi, dimanche
            continue
        base = int(d) * 1440
        a, b, e, x = (int(np.searchsorted(key, base + t))
                      for t in (0, p.range_end, p.entry_end, p.exit_min))
        if b - a < p.min_coverage * p.range_end or e - b < p.min_coverage * (p.entry_end - p.range_end):
            continue
        hi, lo = m.h[a:b].max(), m.l[a:b].min()
        if (hi - lo) / PIP < p.min_range_pips:
            continue
        out.append((a, b, e, x, hi, lo))
    return out


def _london_risk(hi, lo, p: LondonParams):
    buf = p.buffer_pips * PIP
    full = (hi + buf) - (lo - buf)
    return full if p.sl_mode == "opposite" else (hi + buf) - (hi + lo) / 2


def london_breakout(m: Market, p: LondonParams, costs: Costs, days=None):
    spr = costs.spread(m)
    buf = p.buffer_pips * PIP
    rows = []
    for a, b, e, x, hi, lo in (days if days is not None else london_days(m, p)):
        up, dn = hi + buf, lo - buf
        long_hit = m.h[b:e] + spr[b:e] >= up
        short_hit = m.l[b:e] <= dn
        il = int(np.argmax(long_hit)) if long_hit.any() else None
        is_ = int(np.argmax(short_hit)) if short_hit.any() else None
        if il is None and is_ is None:
            continue
        if il is not None and is_ is not None and il == is_:
            continue
        risk = _london_risk(hi, lo, p)
        if is_ is None or (il is not None and il < is_):
            i, side = b + il, 1
            fill = max(up, m.o[i] + spr[i]) + costs.slip
            sl, tp = up - risk, up + p.tp_r * risk
        else:
            i, side = b + is_, -1
            fill = min(dn, m.o[i]) - costs.slip
            sl, tp = dn + risk, dn - p.tp_r * risk
        _, px, reason = simulate_exit(m, spr, i, side, sl, tp, x, costs.slip)
        rows.append((m.ts[i], side, r_multiple(side, fill, px, risk, costs), risk / PIP, reason))
    return _pack(rows)


def london_limit(m: Market, p: LondonParams, costs: Costs, days=None, through_pips: float = 0.0):
    """Variante C-L : entrée par ordre limite au niveau de cassure, après retour du prix."""
    spr = costs.spread(m)
    buf, thr = p.buffer_pips * PIP, through_pips * PIP
    rows = []
    for a, b, e, x, hi, lo in (days if days is not None else london_days(m, p)):
        up, dn = hi + buf, lo - buf
        long_hit = m.h[b:e] + spr[b:e] >= up
        short_hit = m.l[b:e] <= dn
        il = int(np.argmax(long_hit)) if long_hit.any() else None
        is_ = int(np.argmax(short_hit)) if short_hit.any() else None
        if il is None and is_ is None:
            continue
        if il is not None and is_ is not None and il == is_:
            continue
        risk = _london_risk(hi, lo, p)
        if is_ is None or (il is not None and il < is_):
            side, j, level = 1, b + il + 1, up
            touch = m.l[j:e] + spr[j:e] <= level - thr
        else:
            side, j, level = -1, b + is_ + 1, dn
            touch = m.h[j:e] >= level + thr
        if not touch.any():
            continue
        i = j + int(np.argmax(touch))
        sl, tp = level - side * risk, level + side * p.tp_r * risk
        stopped = m.l[i] <= sl if side > 0 else m.h[i] + spr[i] >= sl
        if stopped:
            px, reason = sl - side * costs.slip, "sl"
        else:
            _, px, reason = simulate_exit(m, spr, i + 1, side, sl, tp, x, costs.slip)
        rows.append((m.ts[i], side, r_multiple(side, level, px, risk, costs), risk / PIP, reason))
    return _pack(rows)


def london_random_pool(m: Market, p: LondonParams, costs: Costs, n: int, rng, days=None):
    spr = costs.spread(m)
    days = days if days is not None else london_days(m, p)
    rows = []
    for k in rng.integers(0, len(days), n):
        a, b, e, x, hi, lo = days[k]
        i = int(rng.integers(b, e))
        side = 1 if rng.random() < 0.5 else -1
        risk = _london_risk(hi, lo, p)
        fill = m.o[i] + spr[i] + costs.slip if side > 0 else m.o[i] - costs.slip
        sl, tp = fill - side * risk, fill + side * p.tp_r * risk
        _, px, reason = simulate_exit(m, spr, i, side, sl, tp, x, costs.slip)
        rows.append((m.ts[i], side, r_multiple(side, fill, px, risk, costs), risk / PIP, reason))
    return _pack(rows)


# --------------------------------------------------------------------------- A

@dataclass(frozen=True)
class TrendParams:
    fast: int = 50
    slow: int = 200
    lookback: int = 10
    tp_r: float = 2.0
    buffer_pips: float = 1.0
    min_risk_pips: float = 8.0


def hourly(m: Market) -> pd.DataFrame:
    """Bougies H1 (UTC) avec l'indice M1 de leur première minute."""
    df = pd.DataFrame({"hr": m.ts // 3600, "o": m.o, "h": m.h, "l": m.l, "c": m.c,
                       "i": np.arange(len(m))})
    return df.groupby("hr", sort=True).agg(o=("o", "first"), h=("h", "max"), l=("l", "min"),
                                           c=("c", "last"), i=("i", "first")).reset_index()


def trend_following(m: Market, p: TrendParams, costs: Costs, start_ts: int, h1=None):
    spr = costs.spread(m)
    h1 = hourly(m) if h1 is None else h1
    c, o, h, l = (h1[k].to_numpy() for k in ("c", "o", "h", "l"))
    ef = h1["c"].ewm(span=p.fast, adjust=False).mean().to_numpy()
    es = h1["c"].ewm(span=p.slow, adjust=False).mean().to_numpy()
    lo_n = h1["l"].rolling(p.lookback).min().to_numpy()
    hi_n = h1["h"].rolling(p.lookback).max().to_numpy()
    long_sig = (c > es) & (ef > es) & (l <= ef) & (c > ef) & (c > o)
    short_sig = (c < es) & (ef < es) & (h >= ef) & (c < ef) & (c < o)
    hr, first = h1["hr"].to_numpy(), h1["i"].to_numpy()
    buf, min_risk = p.buffer_pips * PIP, p.min_risk_pips * PIP
    rows, free = [], 0
    for j in np.flatnonzero((long_sig | short_sig)[:-1]):
        if j < p.slow * 3 or hr[j + 1] - hr[j] != 1:
            continue
        i = int(first[j + 1])
        if i < free or m.ts[i] < start_ts:
            continue
        if long_sig[j]:
            side, fill = 1, m.o[i] + spr[i] + costs.slip
            sl = lo_n[j] - buf
        else:
            side, fill = -1, m.o[i] - costs.slip
            sl = hi_n[j] + buf
        risk = side * (fill - sl)
        if not risk >= min_risk:
            continue
        tp = fill + side * p.tp_r * risk
        ix, px, reason = simulate_exit(m, spr, i, side, sl, tp, None, costs.slip)
        rows.append((m.ts[i], side, r_multiple(side, fill, px, risk, costs), risk / PIP, reason))
        free = ix + 1
    return _pack(rows)


def trend_random_pool(m: Market, p: TrendParams, costs: Costs, start_ts: int, risks_pips,
                      n: int, rng, h1=None):
    spr = costs.spread(m)
    h1 = hourly(m) if h1 is None else h1
    hr, first = h1["hr"].to_numpy(), h1["i"].to_numpy()
    ok = np.flatnonzero((np.diff(hr) == 1) & (m.ts[first[1:]] >= start_ts)) + 1
    rows = []
    for j in rng.choice(ok, n):
        i = int(first[j])
        side = 1 if rng.random() < 0.5 else -1
        risk = float(rng.choice(risks_pips)) * PIP
        fill = m.o[i] + spr[i] + costs.slip if side > 0 else m.o[i] - costs.slip
        sl, tp = fill - side * risk, fill + side * p.tp_r * risk
        _, px, reason = simulate_exit(m, spr, i, side, sl, tp, None, costs.slip)
        rows.append((m.ts[i], side, r_multiple(side, fill, px, risk, costs), risk / PIP, reason))
    return _pack(rows)


# --------------------------------------------------------------------------- D

@dataclass(frozen=True)
class TimeOfDayParams:
    short_start: int = 3 * 60    # minutes, heure de New York
    switch: int = 11 * 60
    end: int = 16 * 60
    stop_atr: float = 1.0
    atr_days: int = 14
    max_gap: int = 5
    jpy: bool = False            # variante yen : achat depuis utc_start, puis vente
    utc_start: int = 0           # minute UTC de l'achat (variante yen)


def time_of_day_legs(m: Market, p: TimeOfDayParams, start_ts: int):
    """Jambes éligibles : (i_entrée, i_sortie, sens prévu, distance de stop)."""
    key = m.nkey
    wd = (m.ndate + 3) % 7 <= 4
    day = pd.DataFrame({"d": m.ndate[wd], "h": m.h[wd], "l": m.l[wd]}).groupby("d").agg(
        h=("h", "max"), l=("l", "min"))
    atr = (day["h"] - day["l"]).rolling(p.atr_days).mean().shift(1)
    legs = []
    for d, a in atr.dropna().items():
        base = int(d) * 1440
        idx = []
        for t in ((p.switch if p.jpy else p.short_start), p.switch, p.end):
            i = int(np.searchsorted(key, base + t))
            idx.append(i if i < len(m) and key[i] - (base + t) <= p.max_gap else None)
        plan = ((idx[0], idx[1], -1), (idx[1], idx[2], 1))
        if p.jpy:
            i_buy = None
            if idx[1] is not None:
                # dernier passage de l'heure UTC d'achat avant la bascule
                t = (m.ts[idx[1]] - p.utc_start * 60) // 86400 * 86400 + p.utc_start * 60
                j = int(np.searchsorted(m.ts, t))
                i_buy = j if j < idx[1] and m.ts[j] - t <= p.max_gap * 60 else None
            plan = ((i_buy, idx[1], 1), (idx[1], idx[2], -1))
        for i0, i1, side in plan:
            if i0 is not None and i1 is not None and m.ts[i0] >= start_ts:
                legs.append((i0, i1, side, p.stop_atr * a))
    return legs


def time_of_day(m: Market, legs, costs: Costs, flip: bool = False):
    """Exécute les jambes dans le sens prévu (ou dans le sens opposé si flip)."""
    spr = costs.spread(m)
    rows = []
    for i0, i1, side, risk in legs:
        side = -side if flip else side
        fill = m.o[i0] + spr[i0] + costs.slip if side > 0 else m.o[i0] - costs.slip
        sl, tp = fill - side * risk, side * np.inf
        _, px, reason = simulate_exit(m, spr, i0, side, sl, tp, i1, costs.slip)
        rows.append((m.ts[i0], side, r_multiple(side, fill, px, risk, costs), risk / PIP, reason))
    return _pack(rows)
