"""Dessine les Commissaires et les Crieurs de l'Empire (23/12/2026, création originale du projet, CC0) ->
client/public/sprites/EmpireCommissar.png, EmpireCrier.png et leurs versions Alt. Moteur de build_factions.py : cases de
16 px, 5 x 8 (marche bas / haut / droite / gauche, puis attaque sur 4 colonnes).

Crieurs : la colonne 0 (repos) et les colonnes d'attaque les montrent DEBOUT SUR LEUR PODIUM ; en marche, n'utiliser que
les colonnes 1 à 4.

    python tools/build_empire.py [dossier des aperçus]
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

import build_factions as bf
from build_elves import put

K, STEEL, STEEL_D, GOLD, WOOD, WOOD_D = bf.KD, bf.STEEL, bf.STEEL_D, bf.GOLD, bf.WOOD, bf.WOOD_D
SKIN = (232, 190, 150, 255)
COAT_L, COAT, COAT_D = (92, 96, 116, 255), (62, 64, 82, 255), (44, 45, 60, 255)
CAP, CAP_L = (52, 54, 72, 255), (104, 108, 130, 255)
BRASS_L, BRASS = (255, 226, 130, 255), (222, 170, 60, 255)
CREAM_L, CREAM, CREAM_D = (255, 246, 220, 255), (232, 214, 170, 255), (186, 160, 112, 255)
PLUME = (250, 250, 250, 255)
FLASH, FLASH2 = (255, 240, 170, 255), (255, 150, 60, 255)
CRATE_L, CRATE, CRATE_D = (188, 138, 84, 255), (150, 104, 60, 255), (104, 70, 40, 255)

bf.SPECS |= {
    "EmpireCommissar": dict(skin=SKIN, hair=(58, 42, 34, 255), helm=("none", None), body=(COAT_L, COAT, COAT_D),
                            legs=COAT_D, boots=K, team="none", weapon="sabre", robe=True),
    "EmpireCrier": dict(skin=SKIN, hair=(96, 60, 34, 255), helm=("none", None), body=(CREAM_L, CREAM, CREAM_D),
                        legs=(96, 66, 90, 255), boots=K, team="none", weapon="horn"),
}


def commissar(p, d, attack, frame, team):
    """Longue capote sombre à boutons dorés, brassard et ceinture d'équipe, casquette à visière, sabre."""
    act = attack and frame in (1, 2)
    if d in ("down", "up"):
        put(p, [(x, 9) for x in range(5, 11)], team)                                      # ceinture
        put(p, [(4, 7), (11, 7), (4, 8), (11, 8)], COAT)                                    # manches
        put(p, [(4, 7), (11, 7)], team)                                                    # brassards
        put(p, [(4, 9), (11, 9)], SKIN)
        put(p, [(x, 1) for x in range(5, 11)], CAP_L)                                     # casquette large
        put(p, [(x, 2) for x in range(4, 12)], CAP)
        if d == "down":
            put(p, [(x, 3) for x in range(5, 11)], K)                                     # visière
            put(p, [(7, 2), (8, 2)], BRASS_L)
            put(p, [(7, 1), (8, 1)], BRASS)
            put(p, [(6, 6), (9, 6)], team)                                                # revers
            put(p, [(7, 7), (7, 8), (7, 10)], BRASS)
            put(p, [(8, y) for y in range(10, 14)], K)                                    # fente de la capote
            p[(7, 9)] = BRASS_L
        else:
            put(p, [(x, 3) for x in range(5, 11)], team)
            put(p, [(7, y) for y in range(10, 14)], K)
    else:
        sg, c = (1, 7) if d == "right" else (-1, 8)
        put(p, [(c + i, 9) for i in range(-1, 3)], team)
        put(p, [(c, 7), (c + 1, 7)] if d == "right" else [(c, 7), (c + 1, 7)], team)       # brassard
        put(p, [(c + i * sg, 1) for i in range(-2, 3)], CAP_L)
        put(p, [(c + i * sg, 2) for i in range(-2, 3)], CAP)
        put(p, [(c + i * sg, 3) for i in range(0, 4)], K)
        p[(c + sg * 2, 2)] = BRASS_L
        p[(c - sg, 3)] = team
        p[(c - sg * 2, 12)] = p[(c - sg * 2, 13)] = COAT_D                               # pan qui vole
    # sabre : au clair vers l'avant au repos, abattu en arc à l'attaque
    if d in ("right", "left"):
        sg, hx = (1, 10) if d == "right" else (-1, 5)
        p[(hx, 9)] = SKIN
        p[(hx + sg, 9)] = BRASS
        if act:
            put(p, [(hx + sg * 2, 9), (hx + sg * 3, 9), (hx + sg * 4, 8)], STEEL)
            put(p, [(hx + sg * 2, 5), (hx + sg * 3, 6), (hx + sg * 4, 7)], (240, 244, 250, 255))
        else:
            put(p, [(hx + sg * 1, y) for y in (8, 7, 6)] + [(hx + sg * 2, 5), (hx + sg * 2, 4)], STEEL)
    else:
        x = 12 if d == "down" else 3
        p[(x, 9)] = BRASS
        if act:
            ys = (10, 11, 12, 13) if d == "down" else (8, 7, 6, 5)
            put(p, [(x, y) for y in ys], STEEL)
            sx = -1 if d == "down" else 1
            put(p, [(x + sx, ys[-1]), (x + 2 * sx, ys[-1])], (240, 244, 250, 255))
        else:
            put(p, [(x, y) for y in (8, 7, 6, 5, 4)], STEEL)


def crier(p, d, attack, frame, team):
    """Pourpoint clair galonné, chapeau à plume, porte-voix de cuivre et bannière d'équipe dans le dos."""
    act = attack and frame in (1, 2)
    wave = frame % 2
    if d in ("down", "up"):
        put(p, [(4, 7), (11, 7), (4, 8), (11, 8)], CREAM_D)
        put(p, [(x, 9) for x in range(5, 11)], (150, 84, 52, 255))
        put(p, [(x, 2) for x in range(4, 12)], (120, 66, 44, 255))                        # chapeau à large bord
        put(p, [(x, 1) for x in range(6, 10)], (150, 84, 52, 255))
        put(p, [(10, 1), (11, 0), (11, 1)] if d == "down" else [(5, 1), (4, 0), (4, 1)], PLUME)
        if d == "down":
            put(p, [(6, 3), (9, 3)], (96, 60, 34, 255))
            put(p, [(7, 6), (8, 7), (7, 8)], GOLD)
            put(p, [(5, y) for y in (6, 7, 8)] + [(10, y) for y in (6, 7, 8)], CREAM_L)
    else:
        sg, c = (1, 7) if d == "right" else (-1, 8)
        put(p, [(c + i, 9) for i in range(-1, 3)], (150, 84, 52, 255))
        put(p, [(c + i * sg, 2) for i in range(-2, 4)], (120, 66, 44, 255))
        put(p, [(c + i * sg, 1) for i in range(-1, 2)], (150, 84, 52, 255))
        put(p, [(c - sg * 2, 1), (c - sg * 3, 0), (c - sg * 3, 1)], PLUME)
        put(p, [(c + sg, 6), (c + sg, 8)], GOLD)
    # bannière d'équipe, hampe derrière l'épaule
    if d == "down":
        put(p, [(3, y) for y in range(1, 13)], WOOD)
        put(p, [(x, y) for x in (1, 2) for y in range(2, 8)] + [(1 + wave, 8)], team)
        put(p, [(1, 4), (2, 5)], GOLD)
    elif d == "up":
        put(p, [(12, y) for y in range(1, 13)], WOOD)
        put(p, [(x, y) for x in (13, 14) for y in range(2, 8)] + [(13 + wave, 8)], team)
        put(p, [(14, 4), (13, 5)], GOLD)
    else:
        sg, x = (1, 4) if d == "right" else (-1, 11)
        put(p, [(x, y) for y in range(1, 13)], WOOD)
        put(p, [(x - sg * i, y) for i in (1, 2, 3) for y in range(2, 7)] + [(x - sg * (1 + wave), 7)], team)
        put(p, [(x - sg * 2, 4)], GOLD)
    # porte-voix : devant la bouche ; à l'attaque, le pistolet crache
    if d in ("right", "left"):
        sg, x = (1, 10) if d == "right" else (-1, 5)
        if act:
            put(p, [(x, 7)], SKIN)
            put(p, [(x + sg, 7), (x + sg * 2, 7)], STEEL_D)
            put(p, [(x + sg * 3, 7), (x + sg * 4, 7)], FLASH)
            put(p, [(x + sg * 4, 6), (x + sg * 4, 8)], FLASH2)
        else:
            put(p, [(x, 6)], SKIN)
            put(p, [(x, 5), (x + sg, 5)], BRASS)
            put(p, [(x + sg * 2, y) for y in (4, 5, 6)], BRASS)
            put(p, [(x + sg * 3, y) for y in (3, 4, 5, 6, 7)], BRASS_L)
    elif d == "down":
        if act:
            put(p, [(11, 9)], SKIN)
            put(p, [(11, 10), (11, 11)], STEEL_D)
            put(p, [(11, 12), (11, 13)], FLASH)
            put(p, [(10, 13), (12, 13)], FLASH2)
        else:
            # levé devant la bouche, tourné vers le côté : pavillon ouvert vers nous, cerné de sombre, la chemise dégagée
            put(p, [(8, 4), (9, 4), (10, 4), (8, 6), (9, 6), (10, 6), (7, 5), (11, 3), (11, 7), (12, 2), (13, 2), (12, 8), (13, 8)], K)
            put(p, [(8, 5), (9, 5), (10, 5), (11, 4), (11, 5), (11, 6)], BRASS)
            put(p, [(12, y) for y in range(3, 8)] + [(13, 3), (13, 7)] + [(14, y) for y in (4, 5, 6)], BRASS_L)
            put(p, [(13, 4), (13, 5), (13, 6)], WOOD_D)
            put(p, [(10, 7), (10, 8)], SKIN)                 # la main sous le tube
    elif act:
        put(p, [(4, 7)], SKIN)
        put(p, [(4, 6), (4, 5)], STEEL_D)
        put(p, [(4, 4), (4, 3)], FLASH)
        put(p, [(3, 3), (5, 3)], FLASH2)
    else:
        put(p, [(4, 5), (3, 5), (4, 4), (3, 4)], BRASS)
        put(p, [(2, 3), (3, 3), (4, 3), (5, 3)], BRASS_L)


def podium(p):
    """Le personnage monte d'un pixel, debout sur une caisse."""
    q = {(x, y - 1): c for (x, y), c in p.items() if 1 <= y < 14}
    for x in range(3, 13):
        q[(x, 13)], q[(x, 14)] = CRATE_L, CRATE
    put(q, [(3, 14), (7, 14), (8, 14), (12, 14)], CRATE_D)
    return q


DRAW = {"sabre": commissar, "horn": crier}


def sheet(name, team):
    spec = bf.SPECS[name]
    img = Image.new("RGBA", (80, 128), (0, 0, 0, 0))
    raw, bf.outline = bf.outline, lambda p: p                  # le contour se pose une fois le personnage complet
    try:
        for attack in (False, True):
            for row, d in enumerate(("down", "up", "right", "left")):
                for col in range(4 if attack else 5):
                    bf.weapon_infantry = lambda *a: None
                    p = bf.humanoid(spec, d, col, attack, team)
                    DRAW[spec["weapon"]](p, d, attack, col, team)
                    if spec["weapon"] == "horn" and (attack or col == 0):
                        p = podium(p)
                    for (x, y), c in raw(p).items():
                        if 0 <= x < 16 and 0 <= y < 16:
                            img.putpixel((col * 16 + x, (row + (4 if attack else 0)) * 16 + y), c)
    finally:
        bf.outline = raw
    return img


def preview(name, other, label, out):
    """Aperçu agrandi x 6 sur de l'herbe : toutes les cases, et une troupe existante pour l'échelle."""
    z, pad = 6, 24
    s = Image.open(bf.OUT / f"{name}.png").convert("RGBA")
    o = Image.open(bf.OUT / f"{other}.png").convert("RGBA")
    alt = Image.open(bf.OUT / f"{name}Alt.png").convert("RGBA")
    img = Image.new("RGBA", (pad * 5 + 16 * z * 12, pad * 2 + 64 * z), (104, 146, 76, 255))
    x = pad
    for crop in (s.crop((0, 0, 80, 64)), s.crop((0, 64, 64, 128)), alt.crop((0, 0, 16, 64)), o.crop((0, 0, 16, 64))):
        big = crop.resize((crop.width * z, crop.height * z), Image.NEAREST)
        img.alpha_composite(big, (x, pad + 8))
        x += big.width + pad
    ImageDraw.Draw(img).text((pad, 6), f"{label} : marche (bas, haut, droite, gauche)  |  attaque  |  autre camp  |  "
                             f"existant : {other}", fill=(255, 255, 255, 255))
    img.save(out)


if __name__ == "__main__":
    for suffix, team in (("", (200, 60, 60, 255)), ("Alt", (60, 90, 200, 255))):
        for name in ("EmpireCommissar", "EmpireCrier"):
            sheet(name, team).save(bf.OUT / f"{name}{suffix}.png")
    if len(sys.argv) > 1:
        preview("EmpireCommissar", "Legionary", "Commissaires", Path(sys.argv[1]) / "empire-commissaires.png")
        preview("EmpireCrier", "Legionary", "Crieurs", Path(sys.argv[1]) / "empire-crieurs.png")
    print("ok")
