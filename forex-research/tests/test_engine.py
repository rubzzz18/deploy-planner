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
