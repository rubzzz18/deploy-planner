"""Stratégie Turtle complète sur bougies H4, suivie sur le M1 (PROTOCOL.md, version 7)."""
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data"
UNIT = np.dtype([("pos", "i4"), ("t_in", "i8"), ("t_out", "i8"), ("side", "i1"), ("sys", "i1"),
                 ("p_in", "f8"), ("p_out", "f8"), ("n", "f8")])
YEAR = 365.25 * 86400


def load_binance(symbol: str, data_dir=DATA):
    files = sorted((Path(data_dir) / symbol / "1m").glob("*/*/*.csv"))
    d = pd.concat([pd.read_csv(f, usecols=["timestamp", "open", "high", "low", "close"]) for f in files],
                  ignore_index=True).drop_duplicates("timestamp").sort_values("timestamp")
    return ((d["timestamp"].to_numpy() // 1000).astype(np.int64),
            *(d[k].to_numpy(np.float64) for k in ("open", "high", "low", "close")))


def h4_bars(ts, o, h, l, c):
    """Bougies H4 calées sur 17:00 New York, avec les indices M1 de début et de fin."""
    ny = pd.Series(pd.to_datetime(ts, unit="s", utc=True)).dt.tz_convert("America/New_York").dt.tz_localize(None)
    nyl = ny.to_numpy().astype("datetime64[s]").astype(np.int64)
    bid = (nyl - 17 * 3600) // (4 * 3600)
    first = np.flatnonzero(np.concatenate([[True], bid[1:] != bid[:-1]]))
    last = np.concatenate([first[1:] - 1, [len(ts) - 1]])
    return pd.DataFrame({"first": first, "last": last, "o": o[first], "h": np.maximum.reduceat(h, first),
                         "l": np.minimum.reduceat(l, first), "c": c[last]})


def wilder_atr(b: pd.DataFrame, n: int = 20) -> np.ndarray:
    pc = b["c"].shift(1)
    tr = pd.concat([b["h"] - b["l"], (b["h"] - pc).abs(), (b["l"] - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False, min_periods=n).mean().to_numpy()


def simulate(ts, o, h, l, c, entry1=20, exit1=10, entry2=55, exit2=20, max_units=4, add_n=0.5, stop_n=2.0):
    """Retourne les unités clôturées (tableau UNIT). Les prix sont bruts, sans frais."""
    b = h4_bars(ts, o, h, l, c)
    N = wilder_atr(b)
    prev = lambda col, w, f: getattr(b[col].rolling(w), f)().shift(1).to_numpy()
    U1, L1 = prev("h", entry1, "max"), prev("l", entry1, "min")
    U2, L2 = prev("h", entry2, "max"), prev("l", entry2, "min")
    XU1, XL1 = prev("h", exit1, "max"), prev("l", exit1, "min")
    XU2, XL2 = prev("h", exit2, "max"), prev("l", exit2, "min")
    first, last, H, L = b["first"].to_numpy(), b["last"].to_numpy(), b["h"].to_numpy(), b["l"].to_numpy()

    out, pos_id = [], 0
    r_side = r_sys = 0          # position réelle
    r_units, r_n, r_stop, r_next = [], 0.0, 0.0, 0.0
    v_side, v_entry, v_stop, v_last_win = 0, 0.0, 0.0, None   # suivi virtuel du système 1

    for k in range(entry2 + 1, len(b)):
        n = N[k - 1]
        if not n > 0:
            continue
        rx_long = max(r_stop, XL1[k] if r_sys == 1 else XL2[k]) if r_side > 0 else -np.inf
        rx_short = min(r_stop, XU1[k] if r_sys == 1 else XU2[k]) if r_side < 0 else np.inf
        vx_long = max(v_stop, XL1[k]) if v_side > 0 else -np.inf
        vx_short = min(v_stop, XU1[k]) if v_side < 0 else np.inf
        up = min(U1[k] if v_side == 0 else np.inf, U2[k] if r_side == 0 else np.inf, rx_short, vx_short,
                 r_next if r_side > 0 and len(r_units) < max_units else np.inf)
        dn = max(L1[k] if v_side == 0 else -np.inf, L2[k] if r_side == 0 else -np.inf, rx_long, vx_long,
                 r_next if r_side < 0 and len(r_units) < max_units else -np.inf)
        if H[k] < up and L[k] > dn:
            continue
        for i in range(first[k], last[k] + 1):
            hi, lo, op = h[i], l[i], o[i]
            r_closed = v_closed = False
            if r_side != 0:                                   # 1. sortie puis renforcement
                if r_side > 0:
                    lvl = max(r_stop, XL1[k] if r_sys == 1 else XL2[k])
                    px = min(lvl, op) if lo <= lvl else None
                else:
                    lvl = min(r_stop, XU1[k] if r_sys == 1 else XU2[k])
                    px = max(lvl, op) if hi >= lvl else None
                if px is not None:
                    out += [(pos_id, t, ts[i], r_side, r_sys, e, px, r_n) for t, e in r_units]
                    r_side, r_units, r_closed = 0, [], True
                else:
                    while len(r_units) < max_units and (hi >= r_next if r_side > 0 else lo <= r_next):
                        e = max(r_next, op) if r_side > 0 else min(r_next, op)
                        r_units.append((ts[i], e))
                        r_stop, r_next = e - r_side * stop_n * r_n, e + r_side * add_n * r_n
            if v_side != 0:                                   # 2. sortie du suivi virtuel
                lvl = max(v_stop, XL1[k]) if v_side > 0 else min(v_stop, XU1[k])
                if (lo <= lvl) if v_side > 0 else (hi >= lvl):
                    px = min(lvl, op) if v_side > 0 else max(lvl, op)
                    v_last_win, v_side, v_closed = bool(v_side * (px - v_entry) > 0), 0, True
            new_s1, prev_win = 0, v_last_win                  # 3. nouvelles cassures
            if v_side == 0 and not v_closed:
                up20, dn20 = hi >= U1[k], lo <= L1[k]
                if up20 != dn20:
                    new_s1 = 1 if up20 else -1
                    v_entry = max(U1[k], op) if up20 else min(L1[k], op)
                    v_side, v_stop = new_s1, v_entry - new_s1 * stop_n * n
            if r_side == 0 and not r_closed:
                side = sysid = 0
                if new_s1 and prev_win is not True:
                    side, sysid, e = new_s1, 1, v_entry
                else:
                    up55, dn55 = hi >= U2[k], lo <= L2[k]
                    if up55 != dn55:
                        side, sysid = (1 if up55 else -1), 2
                        e = max(U2[k], op) if up55 else min(L2[k], op)
                if side:
                    pos_id += 1
                    r_side, r_sys, r_n, r_units = side, sysid, n, [(ts[i], e)]
                    r_stop, r_next = e - side * stop_n * n, e + side * add_n * n
                    while len(r_units) < max_units and (hi >= r_next if side > 0 else lo <= r_next):
                        e = r_next
                        r_units.append((ts[i], e))
                        r_stop, r_next = e - side * stop_n * n, e + side * add_n * n
                    if (lo <= r_stop) if side > 0 else (hi >= r_stop):   # stop dans la bougie d'entrée
                        out += [(pos_id, t, ts[i], side, sysid, e, r_stop, n) for t, e in r_units]
                        r_side, r_units = 0, []
    return np.array(out, dtype=UNIT)


def unit_r(u, cost_pct=0.10, carry_pct=0.0):
    """R par unité (1 R = 2 N), net de frais en % du prix et de portage annuel."""
    risk = 2 * u["n"]
    gross = u["side"] * (u["p_out"] - u["p_in"]) / risk
    hold = (u["t_out"] - u["t_in"]) / YEAR
    return gross - (cost_pct / 100 + carry_pct / 100 * hold) * u["p_in"] / risk


def report(u, r):
    """Statistiques par position (somme des unités), dans l'ordre de clôture."""
    if len(u) == 0:
        return {"units": 0, "positions": 0, "total_r": 0.0}
    df = pd.DataFrame({"pos": u["pos"], "r": r, "t_in": u["t_in"], "t_out": u["t_out"]})
    p = df.groupby("pos").agg(r=("r", "sum"), t_in=("t_in", "min"), t_out=("t_out", "max")).sort_values("t_out")
    cum = p["r"].cumsum().to_numpy()
    dd = float((np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:] - cum).max())
    wins, losses = r[r > 0].sum(), -r[r < 0].sum()
    yr = pd.to_datetime(p["t_in"], unit="s").dt.year
    return {"units": int(len(u)), "positions": int(len(p)), "win_positions": float((p["r"] > 0).mean()),
            "total_r": float(r.sum()), "mean_r_per_unit": float(r.mean()),
            "profit_factor": float(wins / losses) if losses > 0 else float("inf"), "max_drawdown_r": dd,
            "by_year": {int(y): round(float(v), 1) for y, v in p.groupby(yr)["r"].sum().items()}}
