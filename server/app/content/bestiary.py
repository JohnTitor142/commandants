"""Bestiaire (22/12/2026) : la fiche de chaque monstre, envoyée au client dans `hello.bestiary`.

Tout est tiré du registre (units.py) et des stats RÉGLÉES de la partie (`World.ks`) : la fiche dit la vérité même quand
les joueurs changent la force des monstres au salon. Le client en déduit les particularités à afficher et cache les
fiches des monstres que le joueur n'a pas encore rencontrés (client/src/bestiary.js)."""
from __future__ import annotations

import numpy as np

from .bossattacks import ATTACKS, BODIES
from .lich import LICH, SHIELD
from .units import BONUS, DPS, HP, KIND_INDEX, MONSTER_KINDS, REACH, SPEED, UNITS

MONSTER_IDS = frozenset(UNITS[k].id for k in MONSTER_KINDS)


def bestiary(ks: np.ndarray) -> list[dict]:
    """Une fiche par type de monstre ; `weak` = troupes qui ont un bonus contre lui, [[type, multiplicateur], …] ;
    `attacks` = attaques de zone annoncées d'un boss (bossattacks.py)."""
    out = []
    for k in MONSTER_KINDS:
        u, body = UNITS[k], BODIES.get(k)
        out.append({
            "kind": k, "id": u.id, "hp": round(float(ks[k, HP])), "dps": round(float(ks[k, DPS]), 1),
            "speed": round(float(ks[k, SPEED])), "reach": round(float(ks[k, REACH])), "gold": u.gold,
            "xp": u.gold if u.xp is None else u.xp, "hq": u.base_dmg, "fly": u.fly, "splash": u.splash,
            "morale": u.morale_hit, "heal": u.heal, "boss": u.boss,
            "splits": [KIND_INDEX[u.splits_into], u.split_count] if u.splits_into else None,
            "attacks": [{"name": a.name, "shape": a.shape, "warn": a.warn, "dash": a.dash, "chase": a.chase > 0,
                         "stuck": a.stuck, "count": a.count, "burrow": a.burrow, "when": a.script}
                        for a in ATTACKS.get(k, ())],
            "body": ({"front": body.front, "back": body.back, "siege": body.siege}
                     if body and body.front != body.back else None),
            "shield": list(SHIELD) if k == LICH else None,      # dégâts reçus x, par nombre de reliquaires debout
            "weak": [[int(a), float(BONUS[a, k])] for a in np.flatnonzero(BONUS[:, k] > 1)],
        })
    return out
