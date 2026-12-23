"""Dessine les Clercs du Royaume (23/12/2026, création originale du projet, CC0) ->
client/public/sprites/RoyalCleric.png et RoyalClericAlt.png. Moteur de build_factions.py : cases de 16 px, 5 x 8
(marche bas / haut / droite / gauche, puis attaque sur 4 colonnes).

    python tools/build_royaume.py [dossier des aperçus]
"""
import sys
from pathlib import Path

from PIL import Image

import build_factions as bf
from build_elves import put
from build_empire import preview

K, WOOD, WOOD_D = bf.KD, bf.WOOD, bf.WOOD_D
SKIN = (232, 190, 150, 255)
IVORY_L, IVORY, IVORY_D = (255, 252, 240, 255), (232, 226, 206, 255), (182, 172, 150, 255)
GOLD_L, GOLD, GOLD_D = (255, 236, 150, 255), (236, 190, 70, 255), (176, 128, 40, 255)
LIGHT, LIGHT2 = (255, 255, 230, 255), (255, 232, 120, 255)

SPEC = dict(skin=SKIN, hair=(150, 104, 60, 255), helm=("none", None), body=(IVORY_L, IVORY, IVORY_D), legs=IVORY, boots=K,
            team="none", weapon="", robe=True)


def cleric(p, d, attack, frame, team):
    """Aube ivoire galonnée d'or, étole d'équipe, mitre basse, crosse à soleil d'or qui s'illumine à l'attaque."""
    act = attack and frame in (1, 2)
    if d in ("down", "up"):
        put(p, [(4, 7), (11, 7), (4, 8), (11, 8)], IVORY_D)                                # manches larges
        put(p, [(4, 9), (11, 9)], SKIN)
        put(p, [(x, 12) for x in range(5, 11)], GOLD)                                      # galon du bas
        put(p, [(x, 2) for x in range(5, 11)], GOLD)                                       # mitre
        put(p, [(x, 1) for x in range(6, 10)] + [(7, 0), (8, 0)], IVORY_L)
        if d == "down":
            put(p, [(7, 1), (8, 1), (7, 0), (8, 0)], team)
            put(p, [(6, y) for y in range(6, 12)] + [(9, y) for y in range(6, 12)], team)   # étole
            put(p, [(6, 11), (9, 11)], GOLD_L)
            put(p, [(7, 8), (8, 8)], GOLD)
        else:
            put(p, [(6, 1), (9, 1)], team)
            put(p, [(x, y) for x in range(6, 10) for y in range(7, 11)], team)              # chasuble dans le dos
            put(p, [(7, 8), (8, 8), (7, 9), (8, 9)], GOLD)
    else:
        sg, c = (1, 7) if d == "right" else (-1, 8)
        put(p, [(c + i, 12) for i in range(-1, 3)], GOLD)
        put(p, [(c + i * sg, 2) for i in range(-1, 3)], GOLD)
        put(p, [(c + i * sg, 1) for i in range(-1, 2)] + [(c, 0)], IVORY_L)
        put(p, [(c, 1)], team)
        put(p, [(c - sg, y) for y in range(6, 11)] + [(c, 6)], team)                       # étole sur l'épaule
        p[(c - sg, 11)] = GOLD_L
        put(p, [(c + sg, 8), (c + sg * 2, 8)], IVORY_D)
    # crosse : hampe tenue à la main, soleil au sommet ; à l'attaque elle se lève et rayonne
    x = {"right": 11, "left": 4, "down": 12, "up": 3}[d]
    top = 2 if act else 4
    put(p, [(x, y) for y in range(top + 2, 14 if not act else 12)], WOOD)
    p[(x, 9)] = SKIN
    put(p, [(x - 1, top), (x + 1, top), (x, top - 1), (x, top + 1)], GOLD)
    p[(x, top)] = GOLD_L
    if act:
        p[(x, top)] = LIGHT
        put(p, [(x - 1, top - 1), (x + 1, top - 1), (x - 1, top + 1), (x + 1, top + 1)], LIGHT2)
        far = 2 if frame == 1 else 3
        put(p, [(x - far, top), (x + far, top), (x, top - 2), (x, top + far)], LIGHT)


def sheet(team):
    img = Image.new("RGBA", (80, 128), (0, 0, 0, 0))
    raw, weapon = bf.outline, bf.weapon_infantry
    bf.outline, bf.weapon_infantry = (lambda p: p), (lambda *a: None)      # le contour, une fois le clerc complet
    try:
        for attack in (False, True):
            for row, d in enumerate(("down", "up", "right", "left")):
                for col in range(4 if attack else 5):
                    p = bf.humanoid(SPEC, d, col, attack, team)
                    cleric(p, d, attack, col, team)
                    for (x, y), c in raw(p).items():
                        if 0 <= x < 16 and 0 <= y < 16:
                            img.putpixel((col * 16 + x, (row + (4 if attack else 0)) * 16 + y), c)
    finally:
        bf.outline, bf.weapon_infantry = raw, weapon
    return img


if __name__ == "__main__":
    for suffix, team in (("", (200, 60, 60, 255)), ("Alt", (60, 90, 200, 255))):
        sheet(team).save(bf.OUT / f"RoyalCleric{suffix}.png")
    if len(sys.argv) > 1:
        preview("RoyalCleric", "SwordsmanRed", "Clercs", Path(sys.argv[1]) / "royaume-clercs.png")
    print("ok")
