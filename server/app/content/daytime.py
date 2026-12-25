"""Jour et nuit (22/12/2026) : deux vagues de jour, deux vagues de nuit, et ainsi de suite. Module pur, testé par
tests/test_daytime.py.

L'heure est un nombre `t` de 0 à 1 (un tour = 4 vagues) : 0 = aube, 0,25 = midi, 0,5 = crépuscule, 0,75 = minuit.
Elle avance avec la PARTIE et non avec une montre : pendant une pause, avec le compte à rebours ; pendant une vague,
avec la part des monstres déjà éliminés. La pause appartient à la vague qu'elle prépare : la nuit tombe dès que la 2e
vague de jour est finie, ce qui laisse la pause pour s'organiser.
"""
from __future__ import annotations

import math

WAVES_EACH = 2                 # vagues de jour d'affilée, puis autant de nuit
CYCLE = 2 * WAVES_EACH
# La nuit : monstres plus rapides, or des monstres tués (ni PV ni dégâts : Excanor, faible la nuit, paierait deux fois)
NIGHT_SPEED, NIGHT_GOLD = 1.15, 1.25
PAUSE_PART = 0.12              # part de l'horloge d'une vague qui passe pendant la pause avant elle


def is_night(t: float) -> bool:
    return t >= 0.5


def night_wave(wave: int) -> bool:
    return is_night(clock(wave, 0.0, pause=False))


def clock(wave: int, progress: float, pause: bool) -> float:
    """Heure pendant la vague `wave` (1, 2, 3…) ou la pause qui la précède ; `progress` de 0 à 1. Toujours dans la
    période de cette vague : la fin de la 2e vague est le soir, pas encore la nuit."""
    p = min(max(progress, 0.0), 0.999)
    p = PAUSE_PART * p if pause else PAUSE_PART + (1.0 - PAUSE_PART) * p
    return ((max(wave, 1) - 1) % CYCLE + p) / CYCLE


def height(t: float) -> float:
    """Hauteur du soleil : 1 à midi, 0 à l'aube et au crépuscule, -1 à minuit."""
    return math.sin(2.0 * math.pi * t)
