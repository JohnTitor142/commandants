"""Attaques de zone des boss (docs/PLAN.md § 7, V2) : une forme au sol annoncée `warn` secondes à l'avance, puis des
dégâts (part des PV max de chaque soldat touché). Pur : aucune I/O, la simulation (sim.py `_update_bosses`) l'utilise.

Formes (paramètres = x, y de départ, puis) :
- `circle` : rayon ;                      centrée sur la cible (le soldat le plus proche) au moment de l'annonce ;
                                           `chase` > 0 : MARQUE qui suit le régiment de cette cible, plus lentement
                                           que lui (un régiment qui marche sans s'arrêter la sème)
- `ring`   : rayon intérieur, extérieur ; centrée sur le boss : le centre est SÛR, le bord aussi, l'anneau tue
- `line`   : angle, longueur, largeur ;   part du boss vers la cible
- `cone`   : angle, portée, demi-angle ;  part du boss vers la cible
Le tracé est figé à l'annonce : on esquive en bougeant, on encaisse avec Mur de boucliers / Tortue.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

WARN_MIN = 2.5            # un régiment marche en bloc : jamais moins de 2,5 s d'avertissement
DMG_CAP = 0.9             # un soldat touché perd au plus 90 % de ses PV max
DMG_GROWTH = 0.015        # dégâts x (1 + 0,015 par vague après la première) : vague 45 x 1,66, vague 99 x 2,5
DASH_SPEED = 1100.0       # px/s d'une ruée (une ligne de 560 px dure ~0,5 s)
FIRST_DELAY = 6.0         # s entre l'arrivée d'un boss et sa première attaque


@dataclass(frozen=True)
class BossAttack:
    name: str
    shape: str            # circle | ring | line | cone
    params: tuple         # voir l'en-tête (ce qui suit x, y)
    warn: float           # s d'avertissement (>= WARN_MIN)
    dmg: float            # part des PV max de chaque soldat touché (vague 1)
    cooldown: float       # s avant la prochaine attaque de ce boss
    reach: float          # un soldat doit être à moins de `reach` px du boss pour qu'il attaque
    dash: bool = False    # ligne seulement : à la chute, le boss FONCE sur toute la longueur
    chase: float = 0.0    # cercle seulement : > 0 = MARQUE qui poursuit le régiment visé à ce nombre de px/s


def inside(shape: str, p: tuple, x: float, y: float, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """Masque des points (xs, ys) dans la forme posée en (x, y). `p` = paramètres de la forme (voir l'en-tête)."""
    dx, dy = xs - x, ys - y
    d = np.hypot(dx, dy)
    if shape == "circle":
        return d <= p[0]
    if shape == "ring":
        return (d >= p[0]) & (d <= p[1])
    ang, length, third = p
    c, s = math.cos(ang), math.sin(ang)
    along, across = dx * c + dy * s, -dx * s + dy * c
    if shape == "line":
        return (along >= 0) & (along <= length) & (np.abs(across) <= third / 2)
    if shape == "cone":
        off = np.abs((np.arctan2(dy, dx) - ang + math.pi) % (2 * math.pi) - math.pi)
        return (d <= length) & (off <= third)
    raise ValueError(f"forme inconnue : {shape}")


def damage_for(base: float, wave: int) -> float:
    """Part des PV max retirée aux soldats touchés à la vague `wave` : croît avec la vague, plafonnée."""
    return min(DMG_CAP, base * (1.0 + DMG_GROWTH * max(0, wave - 1)))


def aim(attack: BossAttack, bx: float, by: float, tx: float, ty: float) -> tuple[float, float, tuple]:
    """(x, y, paramètres) de la forme à poser : le boss vise (tx, ty). Cercle : posé sur la cible ; anneau : sur le
    boss ; ligne et cône : du boss vers la cible."""
    ang = math.atan2(ty - by, tx - bx)
    if attack.shape == "circle":
        return tx, ty, attack.params
    if attack.shape == "ring":
        return bx, by, attack.params
    return bx, by, (ang, attack.params[0], attack.params[1])


# Attaques par identifiant de type (sim.MOTHER, sim.WARLORD) : on parcourt la liste dans l'ordre, en boucle.
ATTACKS: dict[int, tuple[BossAttack, ...]] = {
    16: (BossAttack("Éclaboussure", "circle", (120.0,), 5.0, 0.35, 8.0, 520.0),),                  # Mère-Gelée
    18: (BossAttack("Ruée", "line", (560.0, 100.0), 4.0, 0.55, 7.0, 600.0, dash=True),     # Seigneur de guerre
         BossAttack("Onde de choc", "ring", (140.0, 320.0), 4.5, 0.45, 7.0, 340.0),
         BossAttack("Marque du chef", "circle", (160.0,), 5.0, 0.4, 6.0, 600.0, chase=200.0)),
}
