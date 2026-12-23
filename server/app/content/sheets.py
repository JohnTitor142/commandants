"""Fiches du menu de préparation (23/12/2026) : héros et troupes, tirées des registres pour que le menu dise la vérité.
Les textes de style de jeu (points forts, points faibles…) sont côté client (client/src/codex.js)."""
from __future__ import annotations

import numpy as np

from .heroes import HEROES
from .stats import Stat
from .units import BONUS, DPS, HP, IS_MONSTER, KIND_CHARGE, MARCH_FIRE, REACH, SPEED, UNITS, ZONE

_STATS = (Stat.HP, Stat.ATTACK, Stat.ARMOR, Stat.MOVE_SPEED, Stat.MANA, Stat.HP_REGEN)


def hero_sheets() -> list[dict]:
    """Un héros par entrée ; `stats` = [au niveau 1, gain par niveau] ; `kit` = ses sorts, dans l'ordre des touches."""
    return [{"id": h.id, "name": h.name, "desc": h.desc, "role": h.role, "spells": [[s.name, s.desc] for s in h.spells],
             "stats": {s.value: [round(h.stats.base(s, 1), 2), round(h.stats.growth(s), 2)] for s in _STATS},
             "kit": [{"id": s.id, "level": s.level, "cooldown": s.cooldown, "mana": s.mana} for s in h.spells]}
            for h in HEROES.values()]


def troop_sheets(ks: np.ndarray) -> list[dict | None]:
    """Par type d'unité : chiffres PAR SOLDAT, réglés pour cette partie ; None = pas une troupe (monstre, héros,
    ouvrier). `bonus` = [[monstre, multiplicateur de dégâts], …]."""
    out: list[dict | None] = []
    for k, u in enumerate(UNITS):
        if u.role in ("monster", "hero", "worker"):
            out.append(None)
            continue
        out.append({"hp": round(float(ks[k, HP])), "dps": round(float(ks[k, DPS]), 1),
                    "speed": round(float(ks[k, SPEED])), "reach": round(float(ks[k, REACH])), "zone": bool(ZONE[k]),
                    "role": u.role, "charge": float(KIND_CHARGE[k]), "morale": u.morale_taken,
                    "march": float(MARCH_FIRE[k]), "min_reach": u.min_reach, "settle": u.settle,
                    "bonus": [[int(m), float(BONUS[k, m])] for m in np.flatnonzero((BONUS[k] > 1) & IS_MONSTER)]})
    return out
