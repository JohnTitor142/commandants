"""Nains : l'ENRACINEMENT (docs/FACTIONS.md). Un régiment qui ne marche pas monte en trois crans (jauge « root »)."""
from __future__ import annotations

import numpy as np

from ... import sim
from ..units import ROOTS
from .base import FactionRules


class Nains(FactionRules):
    id = "nains"

    def update(self, dt: float) -> None:
        """Temps passé sans marcher, par régiment en ligne. Être bousculé par la horde ne compte pas : seul un ordre de
        marche (`reg_moving`) déracine."""
        w = self.w
        mine = ROOTS[w.reg_kind] & ~w.reg_hero
        if not mine.any():
            return
        still = mine & (w.reg_state == sim.REG_LINE) & ~w.reg_moving
        w.reg_gauge[mine] = np.where(still, np.minimum(w.reg_gauge + dt, sim.ROOT_AT[-1]), 0.0)[mine]
