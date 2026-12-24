"""Dessine les Tambours de guerre de la Horde orque (création originale du projet, CC0) ->
client/public/sprites/HordeDrummer.png et HordeDrummerAlt.png : l'orc de build_orcs.py, un gros tambour de peau tendue
porté sur le ventre, cerclé à la couleur d'équipe, et deux mailloches d'os qui frappent tour à tour. Mêmes cases que
les autres orcs (16 px, 5 x 8 : marche bas / haut / droite / gauche, puis attaque = grands coups, bras levés).

    python tools/build_drummer.py [dossier]
"""
import sys
from pathlib import Path

import build_orcs as bo
from build_elves import put

HIDE, HIDE_L, HIDE_D = (232, 212, 164, 255), (250, 238, 204, 255), (190, 160, 110, 255)
WOOD, WOOD_D = (140, 98, 56, 255), (92, 60, 34, 255)
FUR = (96, 74, 56, 255)
HEAD, HEAD_L = (150, 74, 52, 255), (206, 122, 84, 255)          # tampon de cuir des mailloches
HIT = (255, 236, 150, 255)


def stick(p, x, y, up, sg):
    """Mailloche tenue en (x, y) : levée au-dessus de l'épaule, ou abattue sur la peau (`sg` = vers le tambour)."""
    p[(x, y)] = bo.SK_L
    if up:
        put(p, [(x, y - 1), (x, y - 2), (x, y - 3)], bo.BONE)
        head(p, x - sg if 1 < x < 14 else x, y - 6, sg)
    else:
        p[(x + sg, y)] = bo.BONE
        head(p, x + 2 * sg, y, sg)


def head(p, x, y, sg):
    put(p, [(x, y), (x + sg, y), (x, y + 1), (x + sg, y + 1)], HEAD)
    p[(x, y)] = HEAD_L


def drum(p, d, frame, attack, team):
    """`frame` : 0 et 2 = la mailloche gauche est levée, 1 et 3 = la droite ; à l'attaque, les deux en l'air puis ensemble."""
    if attack:
        left, right = ((True, True), (False, False), (True, False), (False, True))[frame]
    else:
        left, right = ((True, False), (False, True))[frame % 2]
    beat = attack and frame == 1
    if d == "down":
        put(p, [(x, 7) for x in range(5, 11)], bo.SK_D)                                      # (cache le harnais)
        put(p, [(x, y) for x in range(4, 12) for y in range(9, 13)], WOOD)                  # caisse
        put(p, [(4, 12), (11, 12), (4, 11), (11, 11)], WOOD_D)
        put(p, [(x, 11) for x in range(4, 12)], team)                                        # cercle d'équipe
        put(p, [(x, 13) for x in range(5, 11)], WOOD_D)
        put(p, [(x, y) for x in range(4, 12) for y in (8, 9)], HIDE)                        # peau, vue de dessus
        put(p, [(x, 8) for x in range(5, 11)], HIDE_L)
        put(p, [(5, 10), (8, 10), (10, 10)], HIDE_D)                                         # lacets
        put(p, [(5, 12), (8, 12), (10, 12)], HIDE_D)
        stick(p, 3, 7, left, 1)
        stick(p, 12, 7, right, -1)
        if beat:
            put(p, [(7, 7), (8, 7), (4, 6), (11, 6)], HIT)
    elif d == "up":
        put(p, [(2, y) for y in range(9, 12)] + [(13, y) for y in range(9, 12)], WOOD)      # la caisse dépasse des hanches
        put(p, [(2, 8), (13, 8)], HIDE)
        put(p, [(2, 10), (13, 10)], team)
        put(p, [(5, 6), (6, 7), (7, 8), (8, 9), (9, 10)], FUR)                              # bretelle
        for x, up, sg in ((3, left, -1), (12, right, 1)):
            p[(x, 7)] = bo.SK_L
            if up:
                put(p, [(x, 6), (x, 5), (x, 4)], bo.BONE)
                head(p, x, 2, sg)
    else:
        q = {}
        put(q, [(x, y) for x in range(10, 15) for y in range(8, 13)], WOOD)
        put(q, [(10, 12), (14, 12), (14, 11)], WOOD_D)
        put(q, [(x, 11) for x in range(10, 15)], team)
        put(q, [(x, 8) for x in range(10, 15)], HIDE_L)
        put(q, [(x, 9) for x in range(10, 15)], HIDE)
        put(q, [(11, 10), (13, 10), (12, 12)], HIDE_D)
        put(q, [(8, 6), (9, 7)], FUR)                                                        # bretelle
        q[(9, 8)] = bo.SK_L
        if left:
            put(q, [(10, 7), (11, 6), (11, 5)], bo.BONE)
            head(q, 11, 3, 1)
        else:
            put(q, [(10, 7), (11, 7)], bo.BONE)
            head(q, 12, 7, 1)
        if beat:
            put(q, [(11, 8), (14, 8), (14, 6), (11, 6)], HIT)
        p.update(q if d == "right" else {(15 - x, y): c for (x, y), c in q.items()})


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else bo.OUT
    TEAM = [None]
    bo.weapon = lambda p, kind, d, frame, attack: drum(p, d, frame, attack, TEAM[0])
    for suffix, team in (("", (200, 60, 60, 255)), ("Alt", (60, 90, 200, 255))):
        TEAM[0] = team
        bo.infantry_sheet("Drummer", team).save(out / f"HordeDrummer{suffix}.png")
    print("ok")
