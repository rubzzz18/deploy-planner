import numpy as np

from fxr.turtle import h4_bars, report, simulate, unit_r


def series(closes):
    """Bougies M1 sans mèche à partir du 2019-01-07 22:00 UTC (17:00 New York)."""
    c = np.asarray(closes, float)
    o = np.concatenate([[c[0]], c[:-1]])
    ts = 1546898400 + 60 * np.arange(len(c))
    return ts, o, np.maximum(o, c), np.minimum(o, c), c


def flat_then(path, bars=70):
    """Oscillation dont l'amplitude décroît lentement : aucune bougie ne retouche ses extrêmes passés."""
    amp = np.repeat(0.5 * (1 - 0.002 * np.arange(bars)), 240)
    wave = np.tile(np.concatenate([np.linspace(-1, 1, 120), np.linspace(1, -1, 120)]), bars)
    return series(np.concatenate([100.5 + amp * wave, path]))


def test_h4_alignment():
    ts, o, h, l, c = series(np.full(600, 100.0))
    b = h4_bars(ts, o, h, l, c)
    assert list(b["first"][:3]) == [0, 240, 480]


def test_breakout_pyramids_to_four_units_then_stops():
    up = np.linspace(100.1, 104.5, 400)           # hausse : cassure à 101 puis ajouts tous les 0,5 N
    down = np.linspace(104, 96, 400)          # retournement : stop 2 N sous la dernière entrée
    u = simulate(*flat_then(np.concatenate([up, down])))
    first = u[u["pos"] == u["pos"][0]]
    assert len(first) == 4 and (first["side"] == 1).all()
    n = first["n"][0]
    assert 0.8 < n < 1.2
    assert np.allclose(np.diff(first["p_in"]), 0.5 * n, atol=0.02)
    assert np.allclose(first["p_out"], first["p_in"][-1] - 2 * n, atol=0.02)
    r = unit_r(first, cost_pct=0.0)
    assert np.allclose(r, [-0.25, -0.5, -0.75, -1.0], atol=0.02)   # (sortie − entrée) / 2 N par unité
    assert abs(report(first, r)["total_r"] + 2.5) < 0.05


def test_costs_and_carry_reduce_r():
    u = simulate(*flat_then(np.concatenate([np.linspace(100.1, 104.5, 400), np.linspace(104, 96, 400)])))
    one = u[:1]
    base = unit_r(one, 0.0)[0]
    assert abs(base - unit_r(one, 0.10)[0] - 0.001 * one["p_in"][0] / (2 * one["n"][0])) < 1e-9
    assert unit_r(one, 0.10, 20.0)[0] < unit_r(one, 0.10)[0]
