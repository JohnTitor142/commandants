"""Mode « Continuer » (25/12/2026, docs/FICHE_CONTINUER.md) : la partie après la dernière vague. Règles PURES.

La victoire est déjà acquise et enregistrée. Les vagues ne grossissent plus (SIZE monstres, composition de la vague TOP)
mais les monstres deviennent plus forts à chaque vague : PV x HP_GROW, dégâts x DPS_GROW, cumulés. Un boss toutes les
BOSS_EVERY vagues, tiré parmi tous ; il doit mourir pour que la vague se termine et rend BOSS_HQ PV au château.
Valeurs = premiers jets."""
from __future__ import annotations

import numpy as np

from .units import KIND_INDEX

TOP = 20                            # la composition et les bonus « par vague » s'arrêtent à cette vague
SIZE = 6000                         # monstres par vague au-delà (avant le réglage de la partie)
HP_GROW, DPS_GROW = 1.04, 1.02      # force des monstres, par vague au-delà de la victoire
PAUSE = 60.0                        # s : première pause après « Continuer »
BOSS_EVERY, TWO_FROM = 5, 40
BOSSES = tuple(KIND_INDEX[k] for k in ("mother", "warlord", "colossus", "sandworm", "lich", "dragon"))
APART = {KIND_INDEX["dragon"], KIND_INDEX["sandworm"]}   # l'un en l'air, l'autre sous terre : jamais ensemble
BOSS_HQ = 30.0

# Une partie compte pour le record si tout est au moins aussi dur que le réglage « Normal » (client/src/params.js)
AT_LEAST = {"monster_hp": 3.5, "monster_dps": 2.75, "monster_speed": 0.6, "difficulty": 1.0}
AT_MOST = {"troop_speed": 0.9, "ai_gold": 1.0, "ai_hp": 1.0}   # (« Difficile » accélère un peu les troupes)


def growth(wave: int, last: int) -> tuple[float, float]:
    """x PV et x dégâts des monstres à la vague `wave` d'une partie gagnée à la vague `last`."""
    n = max(0, wave - last)
    return HP_GROW ** n, DPS_GROW ** n


def draw(rng: np.random.Generator, wave: int, before: tuple[int, ...]) -> tuple[int, ...]:
    """Boss de cette vague ; jamais un de ceux de la fois d'avant (`before`)."""
    if wave % BOSS_EVERY:
        return ()
    pool = [k for k in BOSSES if k not in before]
    first = int(rng.choice(pool))
    if wave < TWO_FROM:
        return (first,)
    rest = [k for k in pool if k != first and not {first, k} >= APART]
    return first, int(rng.choice(rest))


def ranked(params: dict[str, float]) -> bool:
    return (all(params[k] >= v - 1e-9 for k, v in AT_LEAST.items())
            and all(params[k] <= v + 1e-9 for k, v in AT_MOST.items()))
