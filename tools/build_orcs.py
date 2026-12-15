"""Dessine la horde orque joueuse en pixel art (création originale du projet, CC0) -> client/public/sprites/Horde<Type>.png
(+ Alt) : Grunt (brute à la hache), Javelin (lanceur), Shaman (chaman de guerre), Ogre (plus massif ; le client le grossit),
et WolfRider (cavalier de loup). Peau verte, défenses, crête noire ; pagne et bannière à la couleur d'équipe.
Mêmes agencements que tools/build_elves.py (fantassins 16 px, 5 x 8 cases ; loup 32 px, 4 x 12 cases).

    python tools/build_orcs.py
"""
from pathlib import Path

from PIL import Image

from build_elves import outline, put

OUT = Path(__file__).resolve().parent.parent / "client" / "public" / "sprites"
SK, SK_L, SK_D = (104, 156, 72, 255), (136, 190, 96, 255), (70, 112, 50, 255)
TUSK = (240, 236, 216, 255)
HAIR = (30, 28, 30, 255)
LEATHER, LEATHER_D = (118, 80, 50, 255), (80, 54, 36, 255)
STEEL, STEEL_D = (190, 198, 206, 255), (120, 128, 140, 255)
WOOD = (140, 98, 56, 255)
BONE = (226, 218, 190, 255)
FIRE, FIRE_L = (110, 240, 90, 255), (210, 255, 170, 255)
EYE = (210, 40, 30, 255)
KINDS = ("Grunt", "Javelin", "Shaman", "Ogre")
WALK = (0, 1, 0, -1, 0)


def weapon(p, kind, d, frame, attack):
    hx, hy, fx, fy = {"right": (10, 8, 1, 0), "left": (5, 8, -1, 0), "down": (12, 8, 0, 1), "up": (3, 7, 0, -1)}[d]
    sx, sy = fy, fx

    def at(a, b):
        return (hx + fx * a + sx * b, hy + fy * a + sy * b)
    act = attack and frame in (1, 2)
    if kind == "Grunt":
        n = 4 if not act else 2
        for a in range(0, n + 1):
            p[at(a, 0)] = WOOD
        if act:                                      # coup : la lame passe en travers
            for b in range(-2, 3):
                p[at(3, b)] = STEEL
        else:
            for b in (-1, 0, 1):
                p[at(4, b)] = STEEL
            p[at(4, 0)] = STEEL_D
    elif kind == "Javelin":
        for a in range(-1, 5 + (3 if act else 0)):
            p[at(a, 0)] = WOOD
        p[at(5 + (3 if act else 0), 0)] = STEEL
    elif kind == "Ogre":
        for a in range(0, 5):
            p[at(a, 0)] = WOOD
            p[at(a, 1)] = LEATHER_D
        for a in (4, 5):
            for b in (-1, 0, 1, 2):
                p[at(a if not act else a - 1, b)] = WOOD
    else:                                            # chaman : bâton à crâne et flamme verte
        bx = hx + (1 if d == "right" else 0)
        for y in range(hy - 3, hy + 4):
            p[(bx, y)] = WOOD
        put(p, [(bx, hy - 5), (bx + 1, hy - 5), (bx, hy - 4), (bx + 1, hy - 4)], BONE)
        p[(bx, hy - 6)] = FIRE_L if act else FIRE
        if act:
            put(p, [(bx - 1, hy - 6), (bx + 1, hy - 6), (bx, hy - 7)], FIRE)


def orc(kind, d, frame, attack, team):
    p = {}
    leg = WALK[frame] if not attack else 0
    big = 1 if kind == "Ogre" else 0
    if d in ("down", "up"):
        x0, x1 = 4 - big, 11 + big
        for y in range(11, 14):
            put(p, [(5, y), (6, y), (9, y), (10, y)], LEATHER_D)
        put(p, [(5, 13), (6, 13), (9, 13), (10, 13)], (50, 38, 28, 255))
        if leg:
            put(p, [(5, 14), (6, 14)] if leg > 0 else [(9, 14), (10, 14)], (50, 38, 28, 255))
        for y in range(6, 11):
            put(p, [(x, y) for x in range(x0, x1 + 1)], SK if y < 9 else SK_D)
        put(p, [(x, 6) for x in range(x0, x1 + 1)], SK_L)
        put(p, [(x0 - 1, 7), (x0 - 1, 8), (x1 + 1, 7), (x1 + 1, 8)], SK_D)       # bras épais
        if kind == "Shaman":
            put(p, [(x, y) for x in range(x0, x1 + 1) for y in range(7, 12)], LEATHER)   # robe de peaux
        if d == "down":
            put(p, [(x, 7) for x in range(5, 11)], LEATHER)                          # harnais
            put(p, [(6, 10), (7, 10), (8, 10), (9, 10), (7, 11), (8, 11)], team)    # pagne
            put(p, [(x, y) for x in range(5, 11) for y in (3, 4, 5)], SK)
            put(p, [(6, 4), (9, 4)], EYE)
            put(p, [(6, 5), (9, 5)], TUSK)
            put(p, [(x, 2) for x in range(6, 10)], SK_L)
            put(p, [(7, 1), (8, 1), (7, 2), (8, 2)], HAIR)                          # crête
            if kind == "Shaman":
                put(p, [(5, 2), (4, 1), (10, 2), (11, 1)], BONE)                    # cornes
        else:
            for y in range(6, 12):
                put(p, [(x, y) for x in range(5, 11)], team if y > 7 else LEATHER)  # bannière / pagne dans le dos
            put(p, [(x, y) for x in range(5, 11) for y in (3, 4, 5)], SK_D)
            put(p, [(7, 1), (8, 1), (7, 2), (8, 2), (7, 3), (8, 3)], HAIR)
            if kind == "Shaman":
                put(p, [(5, 2), (4, 1), (10, 2), (11, 1)], BONE)
    else:
        sg = 1 if d == "right" else -1
        c = 7 if d == "right" else 8
        put(p, [(c, 11), (c, 12), (c, 13), (c + sg, 11), (c + sg, 12)], LEATHER_D)
        p[(c - sg * leg, 13)] = (50, 38, 28, 255)
        p[(c + sg + sg * leg, 13)] = (50, 38, 28, 255)
        for y in range(6, 11):
            put(p, [(c - 2, y), (c - 1, y), (c, y), (c + 1, y), (c + 2, y)], SK if y < 9 else SK_D)
        put(p, [(c - 2, 6), (c - 1, 6), (c, 6), (c + 1, 6), (c + 2, 6)], SK_L)
        put(p, [(c + sg, 7), (c + sg * 2, 7)], LEATHER)
        put(p, [(c - sg * 1, 10), (c, 10), (c + sg, 10)], team)                       # pagne
        put(p, [(c - sg * 3, y) for y in range(6, 11)], team)                         # bannière dans le dos
        put(p, [(c - 1, 3), (c, 3), (c + 1, 3), (c + 2, 3), (c - 1, 4), (c, 4), (c + 1, 4), (c + 2, 4),
                (c, 5), (c + 1, 5), (c + 2, 5)], SK)
        put(p, [(c, 2), (c - sg, 2), (c - sg, 1)], HAIR)
        p[(c + sg * 2, 4)] = EYE
        p[(c + sg * 2, 5)] = TUSK
        if kind == "Shaman":
            put(p, [(c, 1), (c + sg, 0)], BONE)
    weapon(p, kind, d, frame, attack)
    return outline(p)


def infantry_sheet(kind, team):
    img = Image.new("RGBA", (80, 128), (0, 0, 0, 0))
    for attack in (False, True):
        for row, d in enumerate(("down", "up", "right", "left")):
            for col in range(4 if attack else 5):
                for (x, y), c in orc(kind, d, col, attack, team).items():
                    if 0 <= x < 16 and 0 <= y < 16:
                        img.putpixel((col * 16 + x, (row + (4 if attack else 0)) * 16 + y), c)
    return img


# ------------------------------------------------------------------ loup et cavalier (cases de 32 px)
FUR, FUR_L, FUR_D = (110, 112, 120, 255), (150, 152, 160, 255), (70, 72, 80, 255)
JAW = (200, 70, 60, 255)


def wolf_right(frame, mode, team):
    p = {}
    ph = (0, 1, 0, -1)[frame]
    put(p, [(x, y) for x in range(8, 22) for y in range(16, 22)], FUR)
    put(p, [(x, 16) for x in range(8, 22)], FUR_L)
    put(p, [(x, 21) for x in range(8, 22)], FUR_D)
    put(p, [(x, y) for x in range(21, 25) for y in range(13, 19)], FUR)                 # cou
    put(p, [(x, y) for x in range(24, 30) for y in range(14, 18)], FUR_L)               # tête
    put(p, [(x, 17) for x in range(28, 31)], FUR_D)
    put(p, [(29, 14), (30, 15)], FUR_D)
    p[(26, 15)] = EYE
    put(p, [(24, 12), (25, 12), (24, 13)], FUR_D)                                         # oreille
    p[(28, 18)] = TUSK
    put(p, [(5, 15), (6, 15), (6, 16), (7, 16), (4, 14), (5, 14), (7, 17)], FUR)         # queue
    for x, off in ((9, ph), (11, -ph), (19, -ph), (21, ph)):
        for y in range(22, 27):
            p[(x, y)] = FUR_D if y % 2 else FUR
        p[(x + (1 if off > 0 else 0), 27)] = K_DARK
        if off:
            p[(x + off, 26)] = FUR_D
    put(p, [(x, 15) for x in range(13, 18)], team)                                       # tapis de selle
    # cavalier (courbé, bras en avant)
    put(p, [(x, y) for x in range(12, 17) for y in range(9, 15)], SK)
    put(p, [(x, y) for x in range(12, 17) for y in range(11, 14)], LEATHER)
    put(p, [(x, y) for x in range(15, 20) for y in range(5, 9)], SK)
    put(p, [(17, 7), (18, 8)], TUSK)
    p[(18, 6)] = EYE
    put(p, [(14, 4), (15, 4), (16, 4), (15, 3)], HAIR)
    put(p, [(x, y) for x in range(10, 12) for y in range(6, 12)], team)                 # bannière dans le dos
    if mode == 2:
        put(p, [(x, 11) for x in range(17, 24)], WOOD)
        put(p, [(24, 10), (24, 11), (24, 12)], STEEL)
    else:
        put(p, [(x, y) for x in (17,) for y in range(2, 11)], WOOD)
        put(p, [(16, 2), (17, 2), (18, 2), (16, 3), (18, 3)], STEEL)
    return p


K_DARK = (30, 30, 34, 255)


def wolf_front(frame, mode, team, back=False):
    p = {}
    ph = (0, 1, 0, -1)[frame]
    put(p, [(x, y) for x in range(11, 21) for y in range(13, 24)], FUR)
    put(p, [(x, 13) for x in range(11, 21)], FUR_L)
    for x, off in ((12, ph), (14, -ph), (17, ph), (19, -ph)):
        put(p, [(x, y) for y in range(24, 28)], FUR_D)
        p[(x, 28 + (1 if off > 0 else 0))] = K_DARK
    put(p, [(x, 15) for x in range(13, 19)], team)
    if not back:
        put(p, [(x, y) for x in range(13, 19) for y in range(18, 23)], FUR_L)
        put(p, [(14, 19), (17, 19)], EYE)
        put(p, [(15, 22), (16, 22)], K_DARK)
        put(p, [(14, 22), (17, 22)], TUSK)
        put(p, [(13, 17), (13, 16), (18, 17), (18, 16)], FUR_D)                           # oreilles
    else:
        put(p, [(15, 23), (16, 23), (15, 24), (16, 24), (14, 24), (17, 24)], FUR)
    put(p, [(x, y) for x in range(13, 19) for y in range(6, 14)], LEATHER)
    put(p, [(x, y) for x in range(12, 20) for y in range(6, 11)], SK)
    if back:
        put(p, [(x, y) for x in range(12, 20) for y in range(6, 14)], team)
        put(p, [(15, 3), (16, 3), (15, 4), (16, 4), (15, 5), (16, 5)], HAIR)
        put(p, [(x, y) for x in range(14, 18) for y in range(4, 7)], SK_D)
    else:
        put(p, [(x, y) for x in range(14, 18) for y in range(3, 7)], SK)
        put(p, [(15, 2), (16, 2), (15, 1), (16, 1)], HAIR)
        put(p, [(14, 5), (17, 5)], TUSK)
        put(p, [(14, 4), (17, 4)], EYE)
    lx = 20 if not back else 11
    put(p, [(lx, y) for y in range(2 if mode != 2 else 5, 12)], WOOD)
    put(p, [(lx - 1, 2 if mode != 2 else 5), (lx, 2 if mode != 2 else 5), (lx + 1, 2 if mode != 2 else 5)], STEEL)
    return p


def wolf_sheet(team):
    img = Image.new("RGBA", (128, 384), (0, 0, 0, 0))
    for block, d in enumerate(("down", "right", "left", "up")):
        for mode in range(3):
            for col in range(4):
                if d == "down":
                    g = wolf_front(col, mode, team)
                elif d == "up":
                    g = wolf_front(col, mode, team, back=True)
                else:
                    g = wolf_right(col, mode, team)
                    if d == "left":
                        g = {(31 - x, y): c for (x, y), c in g.items()}
                g = outline(g, 32)
                for (x, y), c in g.items():
                    if 0 <= x < 32 and 0 <= y < 32:
                        img.putpixel((col * 32 + x, (block * 3 + mode) * 32 + y), c)
    return img


if __name__ == "__main__":
    for k in KINDS:
        infantry_sheet(k, (200, 60, 60, 255)).save(OUT / f"Horde{k}.png")
        infantry_sheet(k, (60, 90, 200, 255)).save(OUT / f"Horde{k}Alt.png")
    wolf_sheet((200, 60, 60, 255)).save(OUT / "HordeWolfRider.png")
    wolf_sheet((60, 90, 200, 255)).save(OUT / "HordeWolfRiderAlt.png")
    print("ok")
