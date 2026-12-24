"""Expérience des régiments : une seule valeur par régiment, 5 niveaux, de petits bonus.

Elle vient des monstres tués (partagée comme l'or) et des vagues tenues au contact. Chaque nouveau venu la dilue, une
débandade la perd : on gagne à garder un régiment entier, jamais à le faire fuir. Module pur ; appliqué par sim.py."""
from __future__ import annotations

import numpy as np

XP_AT = (0, 80, 220, 480, 900)   # expérience pour atteindre les niveaux 1 à 5
ATK = 0.04                         # par niveau au-delà du premier : dégâts donnés en plus
TAKEN = 0.03                       # dégâts reçus en moins
MORALE = 0.05                      # moral perdu en moins


def level(xp):
    """Niveau (1 à 5) d'une expérience, ou d'un tableau."""
    return np.searchsorted(XP_AT, np.asarray(xp) + 1e-9, side="right")


def progress(xp: float) -> int:
    """Avancement vers le niveau suivant (%) ; 100 au niveau maximal."""
    n = int(level(xp))
    return 100 if n == len(XP_AT) else int(100 * (xp - XP_AT[n - 1]) / (XP_AT[n] - XP_AT[n - 1]))


def wave_xp(wave: int) -> float:
    """Vague tenue au contact de l'ennemi (y compris les troupes de soutien, qui ne tuent pas)."""
    return 10.0 + 5.0 * wave


def info() -> dict:
    return {"max": len(XP_AT), "atk": ATK, "taken": TAKEN, "morale": MORALE}
