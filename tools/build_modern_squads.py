"""Dessine les soldats des escouades modernes (23/12/2026, création originale du projet, CC0) -> client/public/sprites/
Modern<Nom>.png et Modern<Nom>Alt.png : Sergeant, Rifle, Lmg, Sniper, Mortar. Même agencement et même corps que
build_moderns.py (cases de 16 px, 5 x 8 : marche bas / haut / droite / gauche, puis attaque) ; ce qui change est la coiffe,
le sac et surtout la SILHOUETTE de l'arme, seule chose lisible à cette taille.

    python tools/build_modern_squads.py
"""
from PIL import Image

import build_moderns as bm
from build_moderns import FLASH, FLASH2, GUN, GUN_L, K, SKIN, UNI, UNI_D, UNI_L, WALK, WOOD, put

KINDS = ("Sergeant", "Rifle", "Lmg", "Sniper", "Mortar")
BERET, BERET_L = (52, 58, 66, 255), (84, 92, 102, 255)
GHIL, GHIL_L, GHIL_D = (112, 104, 56, 255), (150, 140, 84, 255), (72, 70, 40, 255)      # tenue camouflée
TUBE_L, TUBE, TUBE_D = (150, 156, 146, 255), (104, 110, 102, 255), (66, 70, 66, 255)
BRASS = (214, 170, 78, 255)
SMOKE, SMOKE_D = (222, 218, 204, 255), (176, 172, 160, 255)
STRIPE = (238, 214, 120, 255)                    # galons
HAT = {"Rifle": (bm.HEL, bm.HEL_L), "Lmg": ((92, 88, 58, 255), (126, 120, 82, 255)), "Mortar": (bm.HEL, bm.HEL_L)}


def body(p, kind, d, leg, team):
    """Jambes, torse, bras, couleur d'équipe, tête."""
    wide = 1 if kind == "Lmg" else 0
    uni, uni_l, uni_d = (GHIL, GHIL_L, GHIL_D) if kind == "Sniper" else (UNI, UNI_L, UNI_D)
    hel, hel_l = HAT.get(kind, (BERET, BERET_L))
    if kind == "Sniper":
        hel, hel_l = GHIL, GHIL_L
    if d in ("down", "up"):
        x0, x1 = 5 - wide, 10 + wide
        for y in (11, 12):
            put(p, [(6, y), (7, y), (8, y), (9, y)], uni_d)
        put(p, [(7, 12), (8, 12)], K)
        put(p, [(6, 13 + (leg > 0)), (6, 13), (9, 13 + (leg < 0)), (9, 13)], bm.BOOT)
        for y in range(6, 11):
            put(p, [(x, y) for x in range(x0, x1 + 1)], uni if y < 9 else uni_d)
        put(p, [(x, 6) for x in range(x0, x1 + 1)], uni_l)
        put(p, [(x0 - 1, 7), (x0 - 1, 8), (x1 + 1, 7), (x1 + 1, 8)], uni_d)
        if d == "down":
            put(p, [(x0 - 1, 7), (x0 - 1, 8), (x0, 7), (x0, 8)], team)                 # brassard large
            put(p, [(x, 10) for x in range(x0, x1 + 1)], bm.BOOT)                      # ceinturon
            put(p, [(6, 5), (7, 5), (8, 5), (9, 5)], SKIN)
            if kind == "Sergeant":
                put(p, [(9, 7), (10, 7), (9, 9), (10, 9)], STRIPE)
        else:
            put(p, [(x, y) for x in (6, 7, 8, 9) for y in range(6, 10)], team)         # sac à dos
            put(p, [(6, 9), (7, 9), (8, 9), (9, 9)], uni_d)
            put(p, [(6, 5), (7, 5), (8, 5), (9, 5)], hel)
        put(p, [(x, y) for x in range(6, 10) for y in (3, 4)] + [(7, 2), (8, 2)], hel)
        put(p, [(6, 3), (7, 3), (7, 2)], hel_l)
        if kind == "Sergeant":                                                          # béret penché, écusson
            put(p, [(9, 2), (10, 3), (10, 2)], hel)
            if d == "down":
                put(p, [(6, 4), (7, 4), (8, 4), (9, 4)], SKIN)
                put(p, [(6, 5), (9, 5)], K)
                p[(7, 3)] = STRIPE
        elif kind == "Sniper":                                                          # capuche en feuillage
            put(p, [(5, 4), (10, 4), (5, 5), (10, 5), (4, 6), (11, 6), (6, 1)], hel)
            put(p, [(5, 7), (10, 9), (7, 8), (9, 1)], uni_d)
            put(p, [(8, 9), (6, 10), (9, 7)], uni_l)
        elif kind == "Lmg":
            put(p, [(5, 4), (10, 4)], hel)
        return
    # profil, tourné vers la droite (la gauche est son miroir)
    c = 7
    put(p, [(c - 1, 11), (c, 11), (c + 1, 11), (c - 1, 12), (c + 1, 12)], uni_d)
    put(p, [(c - 1 - max(leg, 0), 13), (c + 1 + max(leg, 0), 13)] if leg >= 0 else [(c, 13), (c + 1, 13)], bm.BOOT)
    for y in range(6, 11):
        put(p, [(x, y) for x in range(c - 1 - wide, c + 3)], uni if y < 9 else uni_d)
    put(p, [(x, 6) for x in range(c - 1, c + 3)], uni_l)
    put(p, [(x, 10) for x in range(c - 1, c + 3)], bm.BOOT)
    put(p, [(c - 3 - wide, 7), (c - 3 - wide, 8), (c - 2 - wide, 6), (c - 2 - wide, 7), (c - 2 - wide, 8), (c - 2 - wide, 9)],
        team)                                                                            # sac à dos de l'équipe
    if kind == "Sergeant":
        put(p, [(c, 7), (c, 9)], STRIPE)
    put(p, [(x, y) for x in range(c - 1, c + 3) for y in (3, 4)] + [(c, 2), (c + 1, 2)], hel)
    put(p, [(c - 1, 3), (c, 3), (c, 2)], hel_l)
    put(p, [(c + 1, 5), (c + 2, 5), (c, 5)], SKIN)
    if kind == "Sergeant":
        put(p, [(c + 1, 4), (c + 2, 4)], SKIN)
        put(p, [(c - 2, 3), (c - 2, 4)], hel)
        p[(c + 1, 3)] = STRIPE
    elif kind == "Sniper":
        put(p, [(c - 1, 5), (c - 2, 4), (c - 2, 5), (c - 1, 1), (c + 3, 3)], hel)
        put(p, [(c, 8), (c + 2, 9), (c - 1, 9)], uni_d)
        put(p, [(c + 1, 9), (c, 6)], uni_l)
    elif kind == "Lmg":
        put(p, [(c + 3, 4)], hel)


def arm(p, kind, d, frame, attack):
    """Arme. Attaque : images 1 et 2 = coup de feu ; hors attaque, le fusil est porté en travers."""
    fire = attack and frame in (1, 2)
    if kind == "Mortar":
        return mortar(p, d, frame, attack)
    # (longueur, bois de crosse, détail) le long du sens du regard
    ln = {"Sergeant": 3, "Rifle": 5, "Lmg": 6, "Sniper": 6}[kind]
    if d == "right":
        hx, hy, fx, fy = 8, 8, 1, 0
    elif d == "down":
        hx, hy, fx, fy = 10, 7, 0, 1
    else:
        hx, hy, fx, fy = 4, 8, 0, -1
    at = lambda a, b: (hx + fx * a + fy * b, hy + fy * a + fx * b)          # noqa: E731  (a : vers l'avant, b : de côté)
    for a in range(ln):
        p[at(a, 0)] = GUN if a else WOOD
    if kind == "Sergeant":
        p[at(1, 1)] = GUN_L                                                # chargeur
    elif kind == "Rifle":
        p[at(-1, 0)] = WOOD
        p[at(2, 1)] = GUN_L                                                 # chargeur courbe
        p[at(1, -1)] = GUN
    elif kind == "Lmg":
        for q in (at(1, 1), at(2, 1), at(1, 2), at(2, 2)):                  # boîte de munitions
            p[q] = BRASS
        p[at(ln - 1, 1)] = p[at(ln - 2, 2)] = GUN_L                         # bipied
        for a in range(1, 4):
            p[at(a, -1)] = GUN
    else:
        p[at(1, 0)] = WOOD
        for a in (1, 2, 3):
            p[at(a, -1)] = GUN_L                                            # lunette
    p[at(1, 0)] = SKIN if kind != "Sniper" else p[at(1, 0)]                 # la main
    if fire:
        big = kind == "Sniper" and frame == 1
        p[at(ln, 0)] = FLASH2
        for q in (at(ln + 1, 0), at(ln, 1), at(ln, -1)) + ((at(ln + 1, 1), at(ln + 1, -1)) if big else ()):
            p[q] = FLASH


def mortar(p, d, frame, attack):
    """Tube court sur bipied et plaque de base, devant le servant ; marche : tube porté sur l'épaule."""
    if not attack:
        if d == "right":
            cells = [(4 + i, 5 - (i + 1) // 3) for i in range(8)]
        elif d == "down":
            cells = [(10, 2), (10, 3), (10, 4), (10, 5), (10, 6), (10, 7), (10, 8)]
        else:
            cells = [(5, 2), (5, 3), (5, 4), (5, 5), (5, 6), (5, 7), (5, 8)]
        for x, y in cells:
            p[(x, y)] = TUBE
            p[(x, y + 1) if d == "right" else (x + 1, y)] = TUBE_D
        p[cells[0]] = TUBE_L
        return
    boom = frame == 1
    if d == "right":                                                        # tube incliné vers l'avant
        for i in range(5):
            x, y = 9 + (i + 1) // 2, 11 - i + (1 if boom else 0)
            p[(x, y)], p[(x + 1, y)] = TUBE_L, TUBE
        put(p, [(8, 13), (9, 13), (10, 13), (11, 13)], TUBE_D)
        put(p, [(12, 11), (13, 12), (13, 13)], TUBE_D)
        mx, my = 12, 6
        if frame in (0, 3):
            put(p, [(10, 6), (11, 5)], BRASS if frame == 0 else TUBE)      # obus glissé dans le tube
    else:
        x0 = 10 if d == "down" else 4
        for i in range(5):
            y = 12 - i + (1 if boom else 0)
            p[(x0, y)], p[(x0 + 1, y)] = TUBE_L, TUBE
        put(p, [(x0 - 1, 13), (x0, 13), (x0 + 1, 13), (x0 + 2, 13)], TUBE_D)
        mx, my = x0, 7
        if frame == 0:
            put(p, [(x0, 7), (x0, 6)], BRASS)
    if boom:
        put(p, [(mx, my), (mx + 1, my), (mx, my - 1), (mx + 1, my - 1)], FLASH)
        put(p, [(mx - 1, my), (mx + 2, my), (mx, my - 2), (mx + 1, my - 2)], FLASH2)
    elif frame == 2:
        put(p, [(mx, my - 1), (mx + 1, my - 1), (mx + 1, my - 2), (mx, my - 2), (mx + 2, my - 2)], SMOKE)
        put(p, [(mx, my - 3), (mx + 1, my - 3), (mx + 2, my - 1)], SMOKE_D)


def soldier(kind, d, frame, attack, team):
    p = {}
    side = "right" if d == "left" else d
    body(p, kind, side, WALK[frame] if not attack else 0, team)
    arm(p, kind, side, frame, attack)
    if d == "left":
        p = {(15 - x, y): c for (x, y), c in p.items()}
    return bm.outline({q: c for q, c in p.items() if 0 <= q[0] < 16 and 0 <= q[1] < 16})


def sheet(kind, team):
    img = Image.new("RGBA", (80, 128), (0, 0, 0, 0))
    for attack in (False, True):
        for row, d in enumerate(("down", "up", "right", "left")):
            for col in range(4 if attack else 5):
                for (x, y), c in soldier(kind, d, col, attack, team).items():
                    img.putpixel((col * 16 + x, (row + (4 if attack else 0)) * 16 + y), c)
    return img


if __name__ == "__main__":
    for k in KINDS:
        sheet(k, (200, 60, 60, 255)).save(bm.OUT / f"Modern{k}.png")
        sheet(k, (60, 90, 200, 255)).save(bm.OUT / f"Modern{k}Alt.png")
    print("ok")
