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
    spr: np.ndarray = None    # spread enregistré (unités de prix), si disponible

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


def from_ny_local(t_naive: pd.Series, o, h, l, c, spr=None) -> Market:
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
    spr = None if spr is None else np.asarray(spr, dtype=np.float64)[ok][keep]
    return Market(ts, o, h, l, c, lon // 86400, (lon % 86400) // 60, ny_hour,
                  nyl // 86400, (nyl % 86400) // 60, spr)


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


AXI_DIR = Path(__file__).resolve().parent.parent / "data" / "axi-m1"


def axi_server_to_ny(server: pd.Series) -> pd.Series:
    """Heure serveur du courtier -> heure locale de New York (naïve).

    Régimes mesurés en comparant les prix à l'historique HistData et le pic de
    volatilité de 08:30 New York : heure de Berlin jusqu'au 2014-11-22, heure
    d'Athènes jusqu'à fin 2019, puis New York + 7 h.
    """
    out = pd.Series(pd.NaT, index=server.index, dtype="datetime64[ns]")
    for zone, lo, hi in (("Europe/Berlin", None, "2014-11-23"), ("Europe/Athens", "2014-11-23", "2020-01-01")):
        sel = (server < hi) if lo is None else (server >= lo) & (server < hi)
        loc = server[sel].dt.tz_localize(zone, ambiguous="NaT", nonexistent="NaT")
        out[sel] = loc.dt.tz_convert("America/New_York").dt.tz_localize(None)
    late = server >= "2020-01-01"
    out[late] = server[late] - pd.Timedelta(hours=7)
    return out


def load_axi(pair: str, years, data_dir=AXI_DIR) -> Market:
    """Bougies M1 MT5 avec spread enregistré. Paires en JPY ramenées à 1 pip = 1e-4."""
    d = pd.concat([pd.read_parquet(Path(data_dir) / f"{pair}_M1" / f"{y}.parquet",
                                   columns=["time_server", "open", "high", "low", "close", "spread"])
                   for y in years], ignore_index=True)
    scale = 100.0 if pair.endswith("JPY") else 1.0
    ny = axi_server_to_ny(d["time_server"])
    ok = ny.notna()
    d, ny = d[ok], ny[ok]
    return from_ny_local(ny, d["open"] / scale, d["high"] / scale, d["low"] / scale, d["close"] / scale,
                         d["spread"] * 1e-5)
