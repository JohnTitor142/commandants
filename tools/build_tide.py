"""Dessine Excanor (fichier Helior.png, son premier nom) et Dracula en pixel art (créations originales du projet, CC0) ->
client/public/sprites/Helior.png, Dracula.png et leurs planches Alt (ce qui diffère, la couleur d'équipe, est repeint
par le client).
Excanor : crinière et barbe d'or, soleil sur le front, larges épaulières, tunique d'équipe, immense hache à deux tranchants.
Dracula : visage pâle, cheveux noirs plaqués en pointe, haut col, cape noire doublée à la couleur d'équipe.

Même agencement que les soldats MiniWorld : 5 colonnes x 8 lignes (marche bas / haut / droite / gauche, puis attaque dans
le même ordre). Cases de 16 px pour Dracula, de 32 px pour Excanor (la hache déborde) : corps au milieu, à la même taille.

    python tools/build_tide.py
"""
import math

from build_elves import OUT, WALK, outline, put
from PIL import Image

GOLD, GOLD_L, GOLD_D = (240, 176, 48, 255), (255, 224, 120, 255), (176, 112, 28, 255)
SKIN, SKIN_D = (222, 156, 108, 255), (178, 112, 74, 255)
BOOT, WOOD = (92, 60, 36, 255), (128, 84, 48, 255)
STONE, STONE_L = (232, 206, 150, 255), (255, 244, 206, 255)
EYE = (30, 24, 24, 255)
PALE, PALE_D = (228, 220, 224, 255), (184, 172, 186, 255)
HAIR, HAIR_L = (34, 30, 44, 255), (74, 68, 94, 255)
CAPE, CAPE_L = (46, 38, 58, 255), (78, 64, 94, 255)
VEST, SHIRT = (110, 24, 40, 255), (240, 236, 236, 255)
RED = (220, 30, 44, 255)
STEEL, STEEL_L, STEEL_D = (206, 216, 226, 255), (255, 255, 255, 255), (138, 152, 170, 255)


def side(d):
    """Repère d'un profil : `at(a, y)`, a > 0 vers l'avant."""
    s, c = (1, 7) if d == "right" else (-1, 8)
    return lambda a, y: (c + s * a, y)


# Hache : (main x, main y, angle du manche en degrés : 0 = droite, 90 = bas) portée, puis aux 4 temps du coup (armé,
# fauche, frappe, retour), dans la case de 32 px. Le profil gauche est le miroir du droit.
AXE = {"right": ((16, 21, -142), ((17, 18, -122), (17, 18, -35), (17, 18, 22), (17, 19, 0))),
       "down": ((21, 19, -72), ((21, 18, -65), (18, 17, 12), (16, 17, 68), (15, 17, 98))),
       "up": ((10, 19, -108), ((13, 18, -172), (13, 17, -130), (16, 15, -88), (18, 15, -65)))}


def axe(d, attack, frame):
    p = {}
    carry, blows = AXE["right" if d == "left" else d]
    hx, hy, a = blows[frame] if attack else carry
    a = math.radians(a)
    ux, uy = math.cos(a), math.sin(a)
    for x in range(32):
        for y in range(32):
            u, v = (x - hx) * ux + (y - hy) * uy, -(x - hx) * uy + (y - hy) * ux
            if abs(v) < 0.75 and -4.5 <= u <= 12.5:
                p[(x, y)] = GOLD_L if u < -3.4 or u > 11.4 else WOOD
            side = abs(v)
            if 0.75 <= side <= 6.4 and abs(u - 8.5) <= 1.0 + side * 0.62 - max(0.0, side - 5.2) * 1.4:
                p[(x, y)] = GOLD if side < 2.0 else STEEL_D if side < 3.2 else STEEL if side < 5.0 else STEEL_L
    if d == "left":
        p = {(31 - x, y): c for (x, y), c in p.items()}
    return outline(p, 32)


def helior(d, frame, attack, team):
    p = {}
    leg = 0 if attack else WALK[frame]
    if d in ("down", "up"):
        put(p, [(5, 13), (6, 13), (9, 13), (10, 13)], BOOT)
        if leg:
            p[(6 if leg > 0 else 9, 14)] = BOOT
        put(p, [(x, y) for x in range(5, 11) for y in range(8, 13)], team)
        put(p, [(x, 11) for x in range(5, 11)], GOLD_D)                          # ceinture
        put(p, [(3, 8), (4, 8), (3, 9), (4, 9), (11, 8), (12, 8), (11, 9), (12, 9)], GOLD)   # épaulières
        put(p, [(3, 8), (4, 8), (11, 8), (12, 8)], GOLD_L)
        put(p, [(3, 10), (3, 11), (12, 10), (12, 11)], SKIN)
        put(p, [(x, y) for x in range(4, 12) for y in range(2, 7)], GOLD)        # crinière
        put(p, [(5, 1), (7, 1), (8, 1), (10, 1), (3, 4), (12, 4), (3, 6), (12, 6)], GOLD_L)
        if d == "down":
            put(p, [(x, y) for x in range(6, 10) for y in (4, 5)], SKIN)
            put(p, [(6, 4), (9, 4)], EYE)
            put(p, [(7, 3), (8, 3)], STONE_L)                                    # soleil du front
            put(p, [(x, 6) for x in range(5, 11)] + [(6, 7), (7, 7), (8, 7), (9, 7)], GOLD_D)   # barbe
            put(p, [(7, 9), (8, 9)], GOLD_L)
        else:
            put(p, [(x, 7) for x in range(5, 11)] + [(5, 5), (8, 4), (10, 6)], GOLD_D)
    else:
        at = side(d)
        put(p, [at(-1 + leg, 13), at(-2 + leg, 13), at(1 - leg, 13), at(2 - leg, 13)], BOOT)
        put(p, [at(a, y) for a in range(-2, 3) for y in range(8, 13)], team)
        put(p, [at(a, 11) for a in range(-2, 3)], GOLD_D)
        put(p, [at(a, y) for a in range(-2, 2) for y in (8, 9)], GOLD)
        put(p, [at(a, 8) for a in range(-2, 2)], GOLD_L)
        put(p, [at(0, 10), at(1, 10)], SKIN)
        put(p, [at(a, y) for a in range(-4, 3) for y in range(2, 7)], GOLD)
        put(p, [at(-3, 1), at(-1, 1), at(1, 1), at(-5, 4), at(-4, 7), at(-5, 6)], GOLD_L)
        put(p, [at(a, y) for a in (1, 2, 3) for y in (4, 5)], SKIN)
        put(p, [at(3, 5)], SKIN_D)
        p[at(2, 4)] = EYE
        put(p, [at(a, 6) for a in range(0, 4)] + [at(1, 7), at(2, 7)], GOLD_D)
    body = {(x + 8, y + 8): c for (x, y), c in outline(p).items()}
    blade = axe(d, attack, frame)
    return {**blade, **body} if d == "up" or (d != "down" and not (attack and frame)) else {**body, **blade}


def dracula(d, frame, attack, team):
    p = {}
    leg = 0 if attack else WALK[frame]
    wide = attack and frame in (1, 2)                                            # cape ouverte, griffes en avant
    if d in ("down", "up"):
        put(p, [(6, 14), (9, 14)], HAIR)
        if leg:
            p[(6 if leg > 0 else 9, 13)] = HAIR
        for y in range(7, 14):
            w = (3 if y < 9 else 4) + (2 if wide and y < 12 else 0)
            put(p, [(x, y) for x in range(8 - w, 8 + w)], CAPE)
            put(p, [(8 - w, y), (7 + w, y)], CAPE_L)
        if d == "down":
            for y in range(7, 13):
                put(p, [(5, y), (10, y)], team)                                  # doublure
                put(p, [(x, y) for x in range(6, 10)], VEST)
            if wide:
                put(p, [(x, y) for x in (3, 4, 11, 12) for y in range(8, 12)], team)
                put(p, [(1, 8), (14, 8), (1, 9), (14, 9)], PALE)
            put(p, [(7, 7), (8, 7), (7, 8), (8, 8)], SHIRT)
            p[(7, 9)] = RED
            put(p, [(x, y) for x in range(5, 11) for y in range(3, 7)], PALE)
            put(p, [(5, 6), (10, 6)], PALE_D)
            put(p, [(6, 4), (9, 4)], RED)
            put(p, [(7, 6), (8, 6)], SHIRT)
            put(p, [(x, 1) for x in range(6, 10)] + [(x, 2) for x in range(5, 11)], HAIR)
            put(p, [(5, 3), (10, 3), (7, 3), (8, 3), (4, 3), (11, 3)], HAIR)
            put(p, [(4, 5), (4, 6), (11, 5), (11, 6), (3, 4), (12, 4)], team)    # haut col
        else:
            put(p, [(x, y) for x in range(5, 11) for y in range(2, 6)] + [(x, 1) for x in range(6, 10)], HAIR)
            put(p, [(6, 2), (7, 2)], HAIR_L)
            put(p, [(x, 6) for x in range(4, 12)] + [(4, 5), (11, 5), (3, 4), (12, 4)], team)
            put(p, [(7, 9), (8, 9), (7, 10), (8, 10), (6, 8), (9, 8)], team)     # blason dans le dos
    else:
        at = side(d)
        put(p, [at(-1 + leg, 14), at(1 - leg, 14)], HAIR)
        for y in range(7, 14):
            put(p, [at(a, y) for a in range(-3 - (y > 10), 3)], CAPE)
            p[at(-3 - (y > 10), y)] = CAPE_L
        put(p, [at(2, y) for y in range(8, 13)] + [at(1, y) for y in range(9, 13)], VEST)
        put(p, [at(0, y) for y in range(8, 14)], team)
        p[at(2, 8)] = SHIRT
        if wide:
            put(p, [at(a, 9) for a in (3, 4)], CAPE)
            put(p, [at(5, 8), at(5, 9), at(5, 10), at(6, 8)], PALE)
        put(p, [at(a, y) for a in range(0, 4) for y in range(3, 7)], PALE)
        p[at(4, 5)] = PALE_D
        p[at(2, 4)] = RED
        p[at(3, 6)] = SHIRT
        put(p, [at(a, y) for a in range(-2, 2) for y in (2, 3)] + [at(a, 1) for a in range(-1, 3)], HAIR)
        put(p, [at(2, 2), at(3, 2), at(-2, 4), at(-1, 4), at(-1, 5)], HAIR)
        p[at(0, 1)] = HAIR_L
        put(p, [at(-3, 4), at(-2, 5), at(-3, 5), at(-2, 6), at(-1, 6)], team)
    return outline(p)


def sheet(draw, team, cell):
    img = Image.new("RGBA", (5 * cell, 8 * cell), (0, 0, 0, 0))
    for attack in (False, True):
        for row, d in enumerate(("down", "up", "right", "left")):
            for col in range(4 if attack else 5):
                for (x, y), c in draw(d, col, attack, team).items():
                    if 0 <= x < cell and 0 <= y < cell:
                        img.putpixel((col * cell + x, (row + 4 * attack) * cell + y), c)
    return img


if __name__ == "__main__":
    for name, draw, cell in (("Helior", helior, 32), ("Dracula", dracula, 16)):
        sheet(draw, (200, 60, 60, 255), cell).save(OUT / f"{name}.png")
        sheet(draw, (60, 90, 200, 255), cell).save(OUT / f"{name}Alt.png")
    print("ok")
