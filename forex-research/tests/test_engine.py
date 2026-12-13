import numpy as np
import pandas as pd

from fxr.data import PIP, from_ny_local
from fxr.engine import Costs, r_multiple, simulate_exit
from fxr.strategies import LondonParams, london_breakout, london_days
from fxr.stats import summary

ZERO = Costs(spread_pips=0, rollover_spread_pips=0, commission_pips=0, slip_pips=0)


def market(start, closes, wick=0.0):
    """Bougies M1 continues à partir de `start` (heure de New York)."""
    c = np.asarray(closes, float)
    o = np.concatenate([[c[0]], c[:-1]])
    t = pd.Series(pd.date_range(start, periods=len(c), freq="min"))
    return from_ny_local(t, o, np.maximum(o, c) + wick, np.minimum(o, c) - wick, c)


def test_timezone_winter_and_summer():
    w = market("2015-01-14 03:00", [1.1] * 3)   # 03:00 NY = 08:00 Londres (hiver)
    s = market("2015-07-15 03:00", [1.1] * 3)   # idem en été
    assert w.lmin[0] == 8 * 60 and s.lmin[0] == 8 * 60
    assert w.ts[0] % 86400 == 8 * 3600 and s.ts[0] % 86400 == 7 * 3600


def test_long_tp_then_sl_same_bar_is_sl():
    m = market("2015-01-14 03:00", [1.1000, 1.1005, 1.1012, 1.1012])
    spr = ZERO.spread(m)
    assert simulate_exit(m, spr, 0, 1, 1.0990, 1.1010, None, 0)[1:] == (1.1010, "tp")
    m.l[2] = 1.0985  # stop et objectif dans la même bougie
    assert simulate_exit(m, spr, 0, 1, 1.0990, 1.1010, None, 0)[1:] == (1.0990, "sl")


def test_short_stop_triggers_on_ask_and_costs_reduce_r():
    m = market("2015-01-14 03:00", [1.1000, 1.1008, 1.1008])
    c = Costs(spread_pips=1.0, rollover_spread_pips=1.0, commission_pips=1.0, slip_pips=0.5)
    spr = c.spread(m)
    # bid max 1.1008, ask 1.1009 : un stop à 1.1009 est touché à l'ask seulement
    i, px, why = simulate_exit(m, spr, 0, -1, 1.1009, 1.0900, None, c.slip)
    assert why == "sl" and abs(px - 1.10095) < 1e-9
    r = r_multiple(-1, 1.1000, px, 9 * PIP, c)
    assert abs(r - (-(9.5 + 1.0) / 9)) < 1e-9


def test_time_exit_and_gap_through_stop():
    m = market("2015-01-14 03:00", [1.1000, 1.1001, 1.1002, 1.1003])
    spr = ZERO.spread(m)
    assert simulate_exit(m, spr, 0, 1, 1.09, 1.11, 2, 0) == (2, m.o[2], "time")
    g = market("2015-01-14 03:00", [1.1000, 1.1000, 1.0950])
    g.o[2] = 1.0950  # ouverture sous le stop
    assert simulate_exit(g, ZERO.spread(g), 0, 1, 1.0980, 1.11, None, 0)[1:] == (1.0950, "sl")


def test_london_breakout_long_hits_1r():
    # Mercredi 14 janvier 2015. Londres = NY + 5 h : 00:00 Londres = 19:00 NY la veille.
    asia = 1.1000 + 0.0010 * np.sin(np.linspace(0, 20, 480))        # range ±10 pips
    rally = np.linspace(1.1000, 1.1060, 120)                         # cassure haussière
    flat = np.full(600, 1.1060)
    m = market("2015-01-13 19:00", np.concatenate([asia, rally, flat]))
    p = LondonParams()
    days = london_days(m, p)
    assert len(days) == 1
    t = london_breakout(m, p, ZERO)
    assert len(t) == 1 and t["side"][0] == 1 and t["reason"][0] == "tp"
    assert abs(t["r"][0] - 1.0) < 1e-6
    hi, lo = days[0][4], days[0][5]
    assert abs(t["risk_pips"][0] - ((hi - lo) / PIP + 2)) < 1e-6


def test_summary_drawdown():
    tr = np.zeros(4, dtype=[("ts", "i8"), ("r", "f8"), ("risk_pips", "f8")])
    tr["r"] = [1, -1, -1, 2]
    s = summary(tr)
    assert s["n"] == 4 and s["max_losing_streak"] == 2
    assert abs(s["max_dd_pct"] - (1 - 0.995 ** 2) * 100) < 1e-9
    assert abs(s["profit_factor"] - 1.5) < 1e-9


def test_time_of_day_short_then_long():
    from fxr.strategies import TimeOfDayParams, time_of_day, time_of_day_legs
    # 20 jours ouvrés plats puis un jour type : baisse de 03:00 à 11:00, hausse de 11:00 à 16:00.
    days = pd.bdate_range("2015-01-05", periods=21)
    t, px = [], []
    for k, d in enumerate(days):
        mins = pd.date_range(d, periods=1440, freq="min")
        p = np.full(1440, 1.1000)
        p[::2] += 0.0050                                   # amplitude journalière de 50 pips
        if k == 20:
            p = np.full(1440, 1.1000)
            p[180:660] = np.linspace(1.1000, 1.0980, 480)  # −20 pips
            p[660:960] = np.linspace(1.0980, 1.0990, 300)  # +10 pips
            p[960:] = 1.0990
        t.append(mins); px.append(p)
    t = pd.Series(np.concatenate([x.values for x in t])); c = np.concatenate(px)
    m = from_ny_local(t, c, c, c, c)
    legs = time_of_day_legs(m, TimeOfDayParams(), 0)
    last = [g for g in legs if m.ndate[g[0]] == m.ndate[-1]]
    assert [g[2] for g in last] == [-1, 1] and abs(last[0][3] - 50 * PIP) < 1e-9
    tr = time_of_day(m, last, ZERO)
    assert abs(tr["r"][0] - 20 / 50) < 0.01 and abs(tr["r"][1] - 10 / 50) < 0.01
    assert np.allclose(time_of_day(m, last, ZERO, flip=True)["r"], -tr["r"])


def test_time_of_day_jpy_variant_and_recorded_spread():
    from fxr.strategies import TimeOfDayParams, time_of_day, time_of_day_legs
    last = pd.Timestamp("2015-02-03")                 # mardi, hiver : 00:00 UTC = 19:00 New York la veille
    t = pd.Series(pd.date_range("2015-01-05", periods=31 * 1440, freq="min"))
    t = t[t.dt.dayofweek < 5].reset_index(drop=True)
    c = np.full(len(t), 1.2000)
    c[::2] += 0.0050                                   # amplitude journalière de 50 pips
    buy = ((t >= last - pd.Timedelta(hours=5)) & (t < last + pd.Timedelta(hours=3))).values   # 19:00 -> 03:00
    sell = ((t >= last + pd.Timedelta(hours=3)) & (t < last + pd.Timedelta(hours=11))).values
    c[buy] = np.linspace(1.2000, 1.2030, buy.sum())
    c[sell] = np.linspace(1.2030, 1.2010, sell.sum())
    c[(t >= last + pd.Timedelta(hours=11)).values] = 1.2010
    m = from_ny_local(t, c, c, c, c, spr=np.full(len(t), 2 * PIP))
    day = (last - pd.Timestamp("1970-01-01")).days
    legs = [g for g in time_of_day_legs(m, TimeOfDayParams(jpy=True, switch=180, end=660), 0)
            if m.ndate[g[1]] == day]
    assert [g[2] for g in legs] == [1, -1]
    assert m.ts[legs[0][0]] % 86400 == 0 and m.nmin[legs[0][1]] == 180
    gross = time_of_day(m, legs, Costs(mult=0.0))["r"] * legs[0][3] / PIP
    assert abs(gross[0] - 30) < 0.5 and abs(gross[1] - 20) < 0.5
    net = time_of_day(m, legs, Costs(commission_pips=0, slip_pips=0))["r"] * legs[0][3] / PIP
    assert np.allclose(gross - net, 2, atol=0.01)      # le spread enregistré (2 pips) est payé une fois par jambe


def test_london_limit_needs_retest():
    from fxr.strategies import london_limit
    asia = 1.1000 + 0.0010 * np.sin(np.linspace(0, 20, 480))
    flat = np.full(600, 1.1060)
    straight = np.concatenate([asia, np.linspace(1.1000, 1.1060, 120), flat])      # cassure sans retour
    assert len(london_limit(market("2015-01-13 19:00", straight), LondonParams(), ZERO)) == 0
    up = asia.max() + PIP
    retest = np.concatenate([asia, np.linspace(1.1000, up + 5 * PIP, 40), np.linspace(up + 5 * PIP, up - 2 * PIP, 20),
                             np.linspace(up - 2 * PIP, 1.1060, 60), flat])          # cassure, retour, puis hausse
    t = london_limit(market("2015-01-13 19:00", retest), LondonParams(), ZERO)
    assert len(t) == 1 and t["side"][0] == 1 and t["reason"][0] == "tp" and abs(t["r"][0] - 1.0) < 1e-6
    assert len(london_limit(market("2015-01-13 19:00", retest), LondonParams(), ZERO, through_pips=5.0)) == 0
