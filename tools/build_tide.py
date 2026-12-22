"""Dessine Hélior et Dracula en pixel art (créations originales du projet, CC0) -> client/public/sprites/Helior.png,
Dracula.png et leurs planches Alt (ce qui diffère, la couleur d'équipe, est repeint par le client).
Hélior : crinière et barbe d'or, soleil sur le front, larges épaulières, tunique d'équipe, grand marteau.
Dracula : visage pâle, cheveux noirs plaqués en pointe, haut col, cape noire doublée à la couleur d'équipe.

Même agencement que les soldats MiniWorld : cases de 16 px, 5 colonnes x 8 lignes (marche bas / haut / droite /
gauche, puis attaque dans le même ordre).

    python tools/build_tide.py
"""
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


def side(d):
    """Repère d'un profil : `at(a, y)`, a > 0 vers l'avant."""
    s, c = (1, 7) if d == "right" else (-1, 8)
    return lambda a, y: (c + s * a, y)


def hammer(p, d, attack, frame):
    """Marteau : porté sur l'épaule, abattu vers l'avant à l'attaque."""
    if attack and frame in (1, 2):
        dx, dy, hx, hy = {"right": (1, 0, 10, 9), "left": (-1, 0, 5, 9), "down": (0, 1, 11, 10),
                          "up": (0, -1, 4, 5)}[d]
        put(p, [(hx + dx * i, hy + dy * i) for i in range(3)], WOOD)
        cx, cy = hx + dx * 4, hy + dy * 4
        head = [(cx + a, cy + b) for a in (-1, 0, 1) for b in (-1, 0, 1)]
    else:
        x = {"right": 3, "left": 12, "down": 13, "up": 2}[d]
        put(p, [(x, y) for y in range(4, 12)], WOOD)
        cx, cy = x, 2
        head = [(cx + a, cy + b) for a in (-1, 0, 1) for b in (-1, 0, 1)]
    put(p, head, STONE)
    put(p, head[:3], STONE_L)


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
    hammer(p, d, attack, frame)
    return outline(p)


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


def sheet(draw, team):
    img = Image.new("RGBA", (80, 128), (0, 0, 0, 0))
    for attack in (False, True):
        for row, d in enumerate(("down", "up", "right", "left")):
            for col in range(4 if attack else 5):
                for (x, y), c in draw(d, col, attack, team).items():
                    if 0 <= x < 16 and 0 <= y < 16:
                        img.putpixel((col * 16 + x, (row + 4 * attack) * 16 + y), c)
    return img


if __name__ == "__main__":
    for name, draw in (("Helior", helior), ("Dracula", dracula)):
        sheet(draw, (200, 60, 60, 255)).save(OUT / f"{name}.png")
        sheet(draw, (60, 90, 200, 255)).save(OUT / f"{name}Alt.png")
    print("ok")
