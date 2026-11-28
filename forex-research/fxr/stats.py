"""Indicateurs de performance et test contre les entrées aléatoires."""
import numpy as np

RISK = 0.005
CAPITAL = 1000.0


def summary(trades) -> dict:
    r = trades["r"]
    n = len(r)
    if n == 0:
        return {"n": 0, "mean_r": float("nan")}
    wins, losses = r[r > 0].sum(), -r[r < 0].sum()
    eq = CAPITAL * np.cumprod(1 + RISK * r)
    peak = np.maximum.accumulate(np.concatenate([[CAPITAL], eq]))[1:]
    streak = best = 0
    for x in r:
        streak = streak + 1 if x < 0 else 0
        best = max(best, streak)
    sd = r.std(ddof=1) if n > 1 else float("nan")
    years = np.asarray(trades["ts"]).astype("datetime64[s]").astype("datetime64[Y]").astype(int) + 1970
    return {
        "n": n,
        "win_rate": float((r > 0).mean()),
        "mean_r": float(r.mean()),
        "t_stat": float(r.mean() / (sd / np.sqrt(n))) if sd and sd > 0 else float("nan"),
        "profit_factor": float(wins / losses) if losses > 0 else float("inf"),
        "max_dd_pct": float((1 - eq / peak).max() * 100),
        "final_equity": float(eq[-1]),
        "total_r": float(r.sum()),
        "max_losing_streak": int(best),
        "avg_risk_pips": float(trades["risk_pips"].mean()),
        "by_year": {int(y): {"n": int((years == y).sum()), "mean_r": float(r[years == y].mean())}
                    for y in np.unique(years)},
    }


def random_test(strategy_r, pool_r, rng, draws: int = 10_000) -> dict:
    n = len(strategy_r)
    means = np.empty(draws)
    for k in range(0, draws, 500):
        means[k:k + 500] = rng.choice(pool_r, (min(500, draws - k), n)).mean(axis=1)
    return {
        "pool_size": int(len(pool_r)),
        "pool_mean_r": float(pool_r.mean()),
        "random_p95_mean_r": float(np.quantile(means, 0.95)),
        "p_value": float((means >= strategy_r.mean()).mean()),
    }
