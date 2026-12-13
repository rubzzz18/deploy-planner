"""Chargement des bougies M1 EUR/USD (bid) et des axes de temps dérivés."""
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

PIP = 1e-4
DEFAULT_DIR = Path(__file__).resolve().parent.parent / "data" / "eurusd-market-data"


@dataclass
class Market:
    ts: np.ndarray       # secondes epoch UTC, strictement croissant
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    ldate: np.ndarray    # jour civil à Londres (jours depuis 1970-01-01)
    lmin: np.ndarray     # minute du jour à Londres
    ny_hour: np.ndarray  # heure locale à New York
    ndate: np.ndarray = None  # jour civil à New York
    nmin: np.ndarray = None   # minute du jour à New York

    def __len__(self):
        return len(self.ts)

    @property
    def nkey(self):
        """Clé monotone (jour, minute) en heure de New York."""
        return self.ndate.astype(np.int64) * 1440 + self.nmin

    @property
    def lkey(self):
        """Clé monotone (jour, minute) en heure de Londres."""
        return self.ldate.astype(np.int64) * 1440 + self.lmin


def _epoch_s(naive: pd.Series) -> np.ndarray:
    return naive.to_numpy().astype("datetime64[s]").astype(np.int64)


def from_ny_local(t_naive: pd.Series, o, h, l, c) -> Market:
    """Construit un Market à partir d'horodatages en heure locale de New York."""
    ny = t_naive.dt.tz_localize("America/New_York", ambiguous="NaT", nonexistent="NaT")
    ok = ny.notna().to_numpy()
    ny = ny[ok]
    ts = _epoch_s(ny.dt.tz_convert("UTC").dt.tz_localize(None))
    lon = _epoch_s(ny.dt.tz_convert("Europe/London").dt.tz_localize(None))
    arr = [np.asarray(x, dtype=np.float64)[ok] for x in (o, h, l, c)]
    ny_hour = ny.dt.hour.to_numpy()
    nyl = _epoch_s(ny.dt.tz_localize(None))
    keep = np.concatenate([[True], np.diff(ts) > 0])  # retire doublons / retours arrière
    ts, lon, ny_hour, nyl = ts[keep], lon[keep], ny_hour[keep], nyl[keep]
    o, h, l, c = (a[keep] for a in arr)
    return Market(ts, o, h, l, c, lon // 86400, (lon % 86400) // 60, ny_hour,
                  nyl // 86400, (nyl % 86400) // 60)


def load_years(years, data_dir=DEFAULT_DIR) -> Market:
    frames = [
        pd.read_csv(Path(data_dir) / f"EURUSD_{y}.csv", sep=";", header=None,
                    names=["t", "o", "h", "l", "c", "v"], dtype={"t": str})
        for y in years
    ]
    d = pd.concat(frames, ignore_index=True)
    t = pd.to_datetime(d["t"], format="%Y%m%d %H%M%S")
    return from_ny_local(t, d["o"], d["h"], d["l"], d["c"])


def epoch(date: str) -> int:
    return int(pd.Timestamp(date).timestamp())
