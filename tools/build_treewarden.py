"""Dessine les Gardiens de l'arbre, elfes ajoutés le 23/12/2026 (création originale du projet, CC0) ->
client/public/sprites/ElfTreewarden.png et ElfTreewardenAlt.png. Même agencement que les autres fantassins elfes (cases de
16 px, 5 x 8 : marche bas / haut / droite / gauche, puis attaque) : robe d'écorce, couronne de rameaux feuillus, bâton
vivant coiffé d'un feuillage qui s'illumine quand il lance un sort ; cape à la couleur d'équipe (repeinte par le client).

    python tools/build_treewarden.py [dossier de l'aperçu agrandi]
"""
import sys
from pathlib import Path

from PIL import Image

from build_elves import HAIR, HAIR_L, OUT, SKIN, WALK, outline, put

BARK_L, BARK, BARK_D = (176, 126, 78, 255), (134, 90, 52, 255), (94, 60, 36, 255)
LEAF_L, LEAF, LEAF_D = (150, 214, 84, 255), (86, 160, 58, 255), (48, 106, 46, 255)
WOOD, WOOD_L = (112, 76, 44, 255), (160, 114, 66, 255)
GLOW, GLOW_L = (170, 255, 120, 255), (240, 255, 200, 255)


def crown(p, d, sg=1):
    """Rameaux et feuilles autour de la tête : la silhouette qui les distingue des autres elfes."""
    if d in ("down", "up"):
        put(p, [(x, 2) for x in range(5, 11)], LEAF)
        put(p, [(6, 2), (9, 2), (7, 1), (8, 1)], LEAF_L)
        put(p, [(5, 1), (4, 1), (4, 0), (10, 1), (11, 1), (11, 0)], WOOD_L)
        return
    back = 5 if sg > 0 else 10
    put(p, [(x, 2) for x in range(6, 10)], LEAF)
    put(p, [(8, 2), (7, 1), (8, 1)], LEAF_L)
    put(p, [(back, 1), (back, 0), (back + sg, 1), (back + sg * 4, 1), (back + sg * 5, 0)], WOOD_L)


def staff(p, d, cast):
    """Bâton vivant : fût de bois et touffe de feuilles ; lancé, il est levé et la touffe rayonne."""
    x = {"down": 12, "up": 3, "right": 11, "left": 4}[d]
    top = 1 if cast else 3
    put(p, [(x, y) for y in range(top + 2, 14 - (2 if cast else 0))], WOOD)
    put(p, [(x, y) for y in range(top + 3, 13, 3)], WOOD_L)
    put(p, [(x - 1, top + 1), (x, top + 1), (x + 1, top + 1), (x - 1, top), (x + 1, top), (x, top - 1)], LEAF)
    put(p, [(x + 1, top + 1)], LEAF_D)
    p[(x, top)] = GLOW_L if cast else LEAF_L
    if cast:
        put(p, [(x - 1, top), (x + 1, top), (x, top + 1), (x, top - 1)], GLOW)
        put(p, [(x - 2, top + 2), (x + 2, top - 1)], GLOW)


def warden(d, frame, attack, team):
    p = {}
    leg = WALK[frame] if not attack else 0
    cast = attack and frame in (1, 2)
    if d in ("down", "up"):
        for y in range(6, 14):                                    # robe d'écorce, évasée, aux veines sombres
            w = 0 if y < 9 else 1
            put(p, [(x, y) for x in range(6 - w, 10 + w)], BARK)
        put(p, [(x, 13) for x in range(5, 11)], BARK_D)
        put(p, [(6, 10), (6, 11), (9, 9), (9, 11), (8, 12)], BARK_D)
        if leg:
            p[(6 if leg > 0 else 9, 14)] = BARK_D
        if d == "down":
            put(p, [(7, 7), (8, 7), (7, 8), (7, 9)], BARK_L)
            put(p, [(x, 6) for x in range(5, 11)], LEAF)           # étole de mousse
            put(p, [(6, 7), (9, 7), (5, 7), (10, 7)], LEAF_D)
            put(p, [(4, y) for y in range(7, 12)] + [(11, y) for y in range(7, 12)], team)       # pans de la cape
            put(p, [(x, 3) for x in range(6, 10)], HAIR)
            put(p, [(x, y) for x in range(6, 10) for y in (4, 5)], SKIN)
            put(p, [(5, 4), (10, 4), (4, 3), (11, 3)], SKIN)       # oreilles pointues
            put(p, [(5, 5), (10, 5)], HAIR_L)
        else:
            put(p, [(x, y) for x in range(5, 11) for y in range(6, 13)], team)
            put(p, [(x, 6) for x in range(5, 11)], LEAF)
            put(p, [(7, 7), (8, 7), (7, 8)], LEAF_D)               # feuille brodée dans le dos
            put(p, [(7, 9), (8, 9), (7, 10), (8, 8), (8, 10)], LEAF_L)
            put(p, [(x, y) for x in range(6, 10) for y in (3, 4, 5)], HAIR)
            put(p, [(7, 5), (8, 5)], HAIR_L)
            put(p, [(5, 4), (10, 4), (4, 3), (11, 3)], SKIN)
        crown(p, d)
    else:
        sg, c = (1, 7) if d == "right" else (-1, 7)                # c, c + 1 : milieu du corps
        for y in range(6, 14):
            put(p, [(x, y) for x in range(6, 10)], BARK)
        put(p, [(x, 13) for x in range(6, 10)], BARK_D)
        put(p, [(7, 9), (8, 11), (7, 12)], BARK_D)
        f = c + (1 if sg > 0 else 0)
        put(p, [(f, 7), (f, 8)], BARK_L)
        p[(f + sg * leg, 14 if leg else 13)] = BARK_D
        put(p, [(x, 6) for x in range(6, 10)], LEAF)
        put(p, [(6 if sg > 0 else 9, 7)], LEAF_D)
        back = 5 if sg > 0 else 10
        for y in range(6, 13):                                    # cape qui flotte derrière
            put(p, [(back, y)], team)
            if y > 7:
                put(p, [(back - sg, y + (1 if frame % 2 else 0))], team)
        put(p, [(x, 3) for x in range(6, 10)], HAIR)
        put(p, [(6 if sg > 0 else 9, 4), (6 if sg > 0 else 9, 5)], HAIR)
        put(p, [(x, y) for x in ((7, 8, 9) if sg > 0 else (6, 7, 8)) for y in (4, 5)], SKIN)
        put(p, [(7 if sg > 0 else 8, 4), (5 if sg > 0 else 10, 3)], SKIN)                       # oreille vers l'arrière
        p[(6 if sg > 0 else 9, 3)] = SKIN
        crown(p, d, sg)
        p[(10 if sg > 0 else 5, 8)] = SKIN                         # main sur le bâton
    staff(p, d, cast)
    return outline(p)


def sheet(team):
    img = Image.new("RGBA", (80, 128), (0, 0, 0, 0))
    for attack in (False, True):
        for row, d in enumerate(("down", "up", "right", "left")):
            for col in range(4 if attack else 5):
                for (x, y), c in warden(d, col, attack, team).items():
                    if 0 <= x < 16 and 0 <= y < 16:
                        img.putpixel((col * 16 + x, (row + (4 if attack else 0)) * 16 + y), c)
    return img


def preview(path):
    """Planche agrandie x 6 sur fond d'herbe, à côté des Arcanistes et des Gardes-lames."""
    grass = Image.open(OUT / "PunyWorld.png").convert("RGBA").crop((0, 0, 16, 16))
    names = ("ElfTreewarden", "ElfTreewardenAlt", "ElfArcanist", "ElfBlade")
    img = Image.new("RGBA", (len(names) * 88 + 8, 144))
    for x in range(0, img.width, 16):
        for y in range(0, img.height, 16):
            img.paste(grass, (x, y))
    for i, n in enumerate(names):
        s = Image.open(OUT / f"{n}.png").convert("RGBA")
        img.alpha_composite(s, (8 + i * 88, 8))
    img.resize((img.width * 6, img.height * 6), Image.NEAREST).save(path)


if __name__ == "__main__":
    for suffix, team in (("", (200, 60, 60, 255)), ("Alt", (60, 90, 200, 255))):
        sheet(team).save(OUT / f"ElfTreewarden{suffix}.png")
    if len(sys.argv) > 1:
        preview(Path(sys.argv[1]) / "elfes-gardien-de-l-arbre.png")
    print("ok")
