"""Dessine Basile l'Herboriste en pixel art (création originale du projet, CC0) -> client/public/sprites/Basile.png et
BasileAlt.png : grand chapeau de paille orné d'une feuille, barbe grise, blouse vert mousse, TABLIER à la couleur
d'équipe (ce qui diffère entre les deux planches est repeint par le client), besace et bâton fleuri.

Même agencement que les soldats MiniWorld : cases de 16 px, 5 colonnes x 8 lignes (marche bas / haut / droite /
gauche, puis attaque dans le même ordre : il abat son bâton).

    python tools/build_basile.py
"""
from build_elves import OUT, WALK, outline, put
from PIL import Image

STRAW, STRAW_L, STRAW_D = (222, 184, 98, 255), (246, 218, 144, 255), (166, 124, 56, 255)
LEAF = (92, 176, 74, 255)
BEARD, BEARD_L = (176, 178, 182, 255), (224, 226, 228, 255)
SKIN = (226, 172, 128, 255)
MOSS, MOSS_L, MOSS_D = (92, 104, 62, 255), (128, 142, 86, 255), (62, 72, 44, 255)
BAG, BOOT = (128, 82, 46, 255), (74, 54, 38, 255)
WOOD = (150, 108, 64, 255)
PETAL, HEART = (188, 132, 232, 255), (255, 236, 150, 255)
EYE = (30, 26, 24, 255)


def staff(p, d, attack, frame):
    """Bâton terminé par une fleur mauve : debout dans la main, abattu vers l'avant à l'attaque."""
    if attack and frame in (1, 2):
        dx, dy, hx, hy = {"right": (1, 0, 10, 9), "left": (-1, 0, 5, 9), "down": (0, 1, 11, 9), "up": (0, -1, 4, 6)}[d]
        n = 3
        put(p, [(hx + dx * i, hy + dy * i) for i in range(n)], WOOD)
        cx, cy = hx + dx * n, hy + dy * n
    else:
        x = {"right": 12, "left": 3, "down": 12, "up": 3}[d]
        put(p, [(x, y) for y in range(6, 14)], WOOD)
        cx, cy = x, 5
    put(p, [(cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)], PETAL)
    p[(cx, cy)] = HEART


def basile(d, frame, attack, team):
    p = {}
    leg = 0 if attack else WALK[frame]
    if d in ("down", "up"):
        put(p, [(6, 13), (9, 13)], BOOT)
        if leg:
            p[(6 if leg > 0 else 9, 14)] = BOOT
        for y in range(7, 13):
            put(p, [(x, y) for x in range(5, 11)], MOSS if y < 11 else MOSS_D)
        put(p, [(5, 7), (10, 7)], MOSS_L)
        if d == "down":
            put(p, [(x, y) for x in range(6, 10) for y in range(9, 13)], team)          # tablier
            put(p, [(6, 5), (7, 5), (8, 5), (9, 5)], SKIN)
            put(p, [(6, 5), (9, 5)], EYE)
            put(p, [(x, y) for x in range(6, 10) for y in (6, 7)] + [(7, 8), (8, 8)], BEARD)
            put(p, [(7, 7), (8, 7)], BEARD_L)
            put(p, [(4, 10), (4, 11)], BAG)
        else:
            put(p, [(6, 9), (7, 10), (8, 10), (9, 9), (7, 9), (8, 9)], team)            # noeud du tablier
            put(p, [(x, 6) for x in range(6, 10)], BEARD)
            put(p, [(10, 10), (10, 11), (11, 10), (11, 11)], BAG)
        put(p, [(x, 4) for x in range(3, 13)], STRAW)                                     # large bord
        put(p, [(3, 4), (12, 4)], STRAW_D)
        put(p, [(x, 3) for x in range(5, 11)], STRAW_D)                                   # ruban
        put(p, [(x, 2) for x in range(5, 11)] + [(x, 1) for x in range(6, 10)], STRAW)
        put(p, [(6, 1), (7, 1), (6, 2)], STRAW_L)
        put(p, [(10, 2), (11, 1)], LEAF)
    else:
        s = 1 if d == "right" else -1
        c = 7 if d == "right" else 8

        def at(a, y):                                                                     # a > 0 = vers l'avant
            return c + s * a, y

        p[at(-1 + leg, 13)] = BOOT
        p[at(1 - leg, 13)] = BOOT
        for y in range(7, 13):
            put(p, [at(a, y) for a in range(-2, 3)], MOSS if y < 11 else MOSS_D)
        put(p, [at(a, y) for a in (1, 2) for y in range(9, 13)], team)                    # tablier
        put(p, [at(-2, 10), at(-3, 10), at(-2, 11), at(-3, 11)], BAG)
        put(p, [at(0, 5), at(1, 5), at(2, 5), at(3, 5)], SKIN)
        p[at(2, 5)] = EYE
        put(p, [at(a, 6) for a in range(0, 4)] + [at(1, 7), at(2, 7), at(3, 7), at(2, 8)], BEARD)
        p[at(2, 7)] = BEARD_L
        put(p, [at(a, 4) for a in range(-4, 6)], STRAW)
        put(p, [at(-4, 4), at(5, 4)], STRAW_D)
        put(p, [at(a, 3) for a in range(-2, 4)], STRAW_D)
        put(p, [at(a, 2) for a in range(-2, 4)] + [at(a, 1) for a in range(-1, 3)], STRAW)
        put(p, [at(0, 1), at(1, 1)], STRAW_L)
        put(p, [at(-3, 2), at(-4, 1)], LEAF)
    staff(p, d, attack, frame)
    return outline(p)


def sheet(team):
    img = Image.new("RGBA", (80, 128), (0, 0, 0, 0))
    for attack in (False, True):
        for row, d in enumerate(("down", "up", "right", "left")):
            for col in range(4 if attack else 5):
                for (x, y), c in basile(d, col, attack, team).items():
                    if 0 <= x < 16 and 0 <= y < 16:
                        img.putpixel((col * 16 + x, (row + 4 * attack) * 16 + y), c)
    return img


if __name__ == "__main__":
    sheet((200, 60, 60, 255)).save(OUT / "Basile.png")
    sheet((60, 90, 200, 255)).save(OUT / "BasileAlt.png")
    print("ok")
