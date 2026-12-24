"""Niveau GLOBAL du compte (progression méta, 21/12/2026) : pure, sans I/O, testée dans tests/test_progression.py.

Chaque vague TENUE rapporte de l'expérience de compte, et la prime croît avec le numéro de la vague : aller plus loin
rapporte de plus en plus (la vague 40 vaut 5 fois la vague 5). Le niveau se déduit de l'XP totale ; il servira à
verrouiller des factions, des héros et des atouts (voir docs/PLAN.md § 7), rien n'est encore verrouillé.
"""
from __future__ import annotations

MAX_LEVEL = 100
WIN_BONUS = 0.25          # une partie gagnée rapporte 25 % de plus
LEVEL_BASE, LEVEL_POWER = 80.0, 1.7


def wave_xp(wave: int) -> int:
    """XP de compte rapportée par la vague n° `wave` une fois tenue (1 = première) : 10 + 3 n + n² / 4, arrondi.
    Vague 1 : 13 ; 5 : 31 ; 10 : 65 ; 20 : 170 ; 50 : 785 ; 100 : 2 810."""
    return round(10 + 3 * wave + wave * wave / 4)


def game_xp(waves_held: int, won: bool = False) -> int:
    """XP d'une partie qui a tenu `waves_held` vagues (somme des primes), + WIN_BONUS si elle est gagnée."""
    total = sum(wave_xp(w) for w in range(1, max(0, waves_held) + 1))
    return round(total * (1 + WIN_BONUS)) if won else total


def waves_held(wave: int, won: bool) -> int:
    """Vagues tenues d'une partie finie à la vague `wave` (la vague où l'on a perdu n'est pas tenue)."""
    return wave if won else max(0, wave - 1)


def xp_for_level(level: int) -> int:
    """XP totale nécessaire pour ATTEINDRE ce niveau (niveau 1 = 0)."""
    return round(LEVEL_BASE * (max(1, level) - 1) ** LEVEL_POWER)


def level_of(xp: int) -> int:
    level = 1
    while level < MAX_LEVEL and xp >= xp_for_level(level + 1):
        level += 1
    return level


def level_info(xp: int) -> dict:
    """Niveau, XP dans le niveau et XP nécessaire pour le suivant (None au niveau maximal)."""
    lv = level_of(xp)
    base = xp_for_level(lv)
    nxt = xp_for_level(lv + 1) if lv < MAX_LEVEL else None
    return {"level": lv, "xp": xp, "xp_level": base, "xp_next": nxt}
