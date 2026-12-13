"""Frais et simulation de sortie sur bougies M1 (voir PROTOCOL.md, section 2)."""
from dataclasses import dataclass

import numpy as np

from .data import PIP, Market


@dataclass(frozen=True)
class Costs:
    spread_pips: float = 0.4
    rollover_spread_pips: float = 1.5
    commission_pips: float = 0.7   # aller-retour
    slip_pips: float = 0.2         # ordres stop et au marché
    mult: float = 1.0              # multiplicateur de sensibilité

    def spread(self, m: Market) -> np.ndarray:
        if m.spr is not None:  # spread réel enregistré
            return m.spr * self.mult
        roll = (m.ny_hour == 16) | (m.ny_hour == 17)
        return np.where(roll, self.rollover_spread_pips, self.spread_pips) * self.mult * PIP

    @property
    def slip(self) -> float:
        return self.slip_pips * self.mult * PIP

    @property
    def commission(self) -> float:
        return self.commission_pips * self.mult


def simulate_exit(m: Market, spr: np.ndarray, i0: int, side: int, sl: float, tp: float,
                  i_end, slip: float):
    """Parcourt les bougies à partir de i0 (incluse) jusqu'à i_end (exclue).

    Retourne (indice de sortie, prix de sortie, raison). Position longue : sortie
    au bid. Position courte : sortie à l'ask (bid + spread). Stop et objectif dans
    la même bougie : stop. À i_end : sortie au marché à l'ouverture.
    """
    n = len(m)
    limit = n if i_end is None else min(i_end, n)
    start, chunk = i0, 512
    while start < limit:
        stop = min(start + chunk, limit)
        hi, lo = m.h[start:stop], m.l[start:stop]
        if side > 0:
            sl_hit, tp_hit = lo <= sl, hi >= tp
        else:
            sp = spr[start:stop]
            sl_hit, tp_hit = hi + sp >= sl, lo + sp <= tp
        hit = sl_hit | tp_hit
        if hit.any():
            k = int(np.argmax(hit))
            i = start + k
            if sl_hit[k]:
                if side > 0:
                    px = (sl if i == i0 else min(sl, m.o[i])) - slip
                else:
                    px = (sl if i == i0 else max(sl, m.o[i] + spr[i])) + slip
                return i, px, "sl"
            return i, tp, "tp"
        start, chunk = stop, chunk * 2
    if limit < n:
        px = m.o[limit] - slip if side > 0 else m.o[limit] + spr[limit] + slip
        return limit, px, "time"
    px = m.c[n - 1] if side > 0 else m.c[n - 1] + spr[n - 1]
    return n - 1, px, "eod"


def r_multiple(side: int, fill: float, exit_px: float, risk: float, costs: Costs) -> float:
    pnl_pips = side * (exit_px - fill) / PIP - costs.commission
    return pnl_pips / (risk / PIP)
