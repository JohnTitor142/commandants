"""Dessine le héros Boutefeu et ses explosifs en pixel art (création originale du projet, CC0) :
- client/public/sprites/Boutefeu.png (+ Alt) : 5 x 8 cases de 16 px, agencement des soldats MiniWorld (marche bas / haut /
  droite / gauche, puis attaque). Un artificier trapu : barbe rousse roussie, lunettes de cuivre, tablier de cuir, tonnelet
  sur le dos, et son bâton à mèche allumée (le « boutefeu » des canonniers). Foulard et ceinture = couleur d'équipe.
- client/public/sprites/BoutefeuBits.png (+ Alt) : cases de 32 px : 0-3 roulade, 4-5 baril, 6 fiole, 7-8 grande charge,
  9 bloc de glace.

    python tools/build_boutefeu.py
"""
import math
from pathlib import Path

from PIL import Image

from build_elves import outline, put

OUT = Path(__file__).resolve().parent.parent / "client" / "public" / "sprites"
TEAMS = {"Boutefeu": (70, 110, 220, 255), "BoutefeuAlt": (210, 60, 60, 255)}
KD = (30, 26, 28, 255)
SKIN = (226, 170, 128, 255)
BEARD, BEARD_L, BEARD_D = (196, 92, 36, 255), (232, 134, 58, 255), (136, 58, 26, 255)
COPPER, LENS = (214, 142, 74, 255), (150, 230, 220, 255)
APRON, APRON_L, APRON_D = (112, 76, 48, 255), (150, 106, 68, 255), (76, 50, 34, 255)
SHIRT = (92, 96, 104, 255)
WOOD, WOOD_L, WOOD_D = (156, 104, 56, 255), (196, 142, 84, 255), (104, 66, 36, 255)
IRON, IRON_L = (92, 98, 110, 255), (160, 168, 182, 255)
FIRE, FIRE_L = (255, 140, 30, 255), (255, 236, 140, 255)
WALK = (0, 1, 0, -1, 0)


def box(x0, y0, x1, y1):
    return [(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]


def linstock(p, d, frame, attack):
    """Le bâton à mèche : tenu droit en marchant, abattu devant lui à l'attaque."""
    act = attack and frame in (1, 2)
    if not act:
        x = {"down": 13, "up": 2, "right": 12, "left": 3}[d]
        put(p, box(x, 4, x, 12), WOOD_D)
        put(p, [(x, 3)], FIRE)
        put(p, [(x, 2)], FIRE_L if frame % 2 else FIRE)
        return
    fx, fy = {"down": (0, 1), "up": (0, -1), "right": (1, 0), "left": (-1, 0)}[d]
    x, y = {"down": (12, 9), "up": (3, 6), "right": (10, 9), "left": (5, 9)}[d]
    for a in range(4):
        p[(x + fx * a, y + fy * a)] = WOOD_D
    put(p, [(x + fx * 4, y + fy * 4), (x + fx * 4 + fy, y + fy * 4 + fx), (x + fx * 4 - fy, y + fy * 4 - fx)], FIRE)
    p[(x + fx * 5, y + fy * 5)] = FIRE_L


def artificer(d, frame, attack, team):
    p = {}
    leg = 0 if attack else WALK[frame]
    if d in ("down", "up"):
        put(p, box(5, 12, 6, 13) + box(9, 12, 10, 13), KD)
        if leg:
            p[(5 if leg > 0 else 10, 14)] = KD
        put(p, box(3, 7, 12, 11), SHIRT)                       # large d'épaules
        put(p, [(3, 10), (12, 10)], SKIN)
        if d == "down":
            put(p, box(5, 8, 10, 12), APRON)
            put(p, box(5, 12, 10, 12), APRON_D)
            put(p, box(4, 11, 11, 11), team)                   # ceinture
            put(p, box(5, 3, 10, 6), SKIN)
            put(p, box(5, 1, 10, 2) + [(4, 2), (11, 2)], team)  # foulard noué
            put(p, box(5, 4, 10, 4), COPPER)
            put(p, [(6, 4), (9, 4)], LENS)
            put(p, box(4, 6, 11, 7) + box(5, 8, 10, 9) + box(7, 10, 8, 10), BEARD)
            put(p, [(5, 7), (8, 6), (7, 8), (9, 8)], BEARD_L)
            put(p, [(6, 9), (9, 9), (4, 7)], BEARD_D)
        else:
            put(p, box(4, 3, 11, 5), BEARD_D)
            put(p, box(5, 1, 10, 3) + [(4, 2), (11, 2)], team)
            put(p, [(7, 4), (8, 4), (7, 5)], team)              # nœud du foulard
            put(p, box(4, 6, 11, 11), WOOD)                     # tonnelet
            put(p, box(5, 6, 5, 11) + box(8, 6, 8, 11), WOOD_L)
            put(p, box(4, 7, 11, 7) + box(4, 10, 11, 10), IRON)
    else:
        put(p, box(6, 12, 7, 13) + box(9, 12, 10, 13), KD)
        if leg:
            put(p, [(6 - leg, 13), (10 + leg, 13)], KD)
        put(p, box(5, 7, 10, 12), SHIRT)
        put(p, box(8, 8, 11, 12), APRON)
        put(p, box(6, 11, 11, 11), team)
        put(p, box(2, 6, 5, 11), WOOD)                          # tonnelet sur le dos
        put(p, box(3, 6, 3, 11), WOOD_L)
        put(p, box(2, 7, 5, 7) + box(2, 10, 5, 10), IRON)
        put(p, box(6, 3, 10, 6), SKIN)
        put(p, [(11, 5)], SKIN)
        put(p, box(5, 1, 10, 2) + [(5, 3), (4, 3), (3, 4)], team)
        put(p, box(6, 4, 10, 4), COPPER)
        put(p, [(9, 4), (10, 4)], LENS)
        put(p, box(7, 6, 11, 7) + box(8, 8, 11, 9) + [(10, 10)], BEARD)
        put(p, [(9, 7), (11, 7), (10, 8)], BEARD_L)
        put(p, [(7, 7), (8, 9)], BEARD_D)
        if d == "left":
            p = {(15 - x, y): c for (x, y), c in p.items()}
    linstock(p, d, frame, attack)
    return outline(p)


def sheet(team):
    img = Image.new("RGBA", (80, 128), (0, 0, 0, 0))
    for attack in (False, True):
        for row, d in enumerate(("down", "up", "right", "left")):
            for col in range(4 if attack else 5):
                for (x, y), c in artificer(d, col, attack, team).items():
                    if 0 <= x < 16 and 0 <= y < 16:
                        img.putpixel((col * 16 + x, (row + (4 if attack else 0)) * 16 + y), c)
    return img


def ball(turn, team):
    """Roulé en boule : tonnelet, barbe, foulard et bottes tournent autour du centre."""
    p = {}
    for x, y in box(5, 5, 26, 26):
        dx, dy = x - 15.5, y - 15.5
        r = math.hypot(dx, dy)
        if r > 10.5:
            continue
        a = (math.degrees(math.atan2(dy, dx)) - turn * 90) % 360
        c = WOOD if a < 130 else team if a < 175 else BEARD if a < 265 else KD if a < 300 else APRON
        if c == WOOD and (r > 9 or 5 < r < 6.3):
            c = IRON
        elif c == WOOD and int(a / 14) % 3 == 0:
            c = WOOD_L
        elif c == BEARD and int(a / 11 + r / 2) % 3 == 0:
            c = BEARD_L
        elif c == APRON and r < 5:
            c = APRON_L
        p[(x, y)] = c
    return outline(p, 32)


def cask(x0, y0, x1, y1, hoops, spark, band=IRON, mark=None):
    """Tonneau debout, bombé au milieu, mèche allumée au-dessus."""
    p = {}
    for y in range(y0, y1 + 1):
        k = (y - y0) / (y1 - y0)
        bulge = 0 if k < 0.15 or k > 0.85 else 1
        for x in range(x0 - bulge, x1 + bulge + 1):
            u = (x - x0) / (x1 - x0)
            p[(x, y)] = WOOD_L if u < 0.25 else WOOD_D if u > 0.8 else WOOD
            if (x - x0) % 4 == 3:
                p[(x, y)] = WOOD_D
        if y in hoops:
            put(p, box(x0 - bulge, y, x1 + bulge, y), band)
            p[(x0 + 1, y)] = IRON_L
    put(p, box(x0 + 1, y0, x1 - 1, y0), WOOD_L)
    if mark:
        put(p, mark, FIRE_L)
    cx = (x0 + x1) // 2
    put(p, [(cx, y0 - 1), (cx, y0 - 2), (cx + 1, y0 - 3)], (214, 200, 170, 255))
    p = outline(p, 32)
    put(p, [(cx + 2, y0 - 4), (cx + 1, y0 - 4)], FIRE_L)
    put(p, [(cx + 2, y0 - 5), (cx + 3, y0 - 4)] if spark else [(cx, y0 - 5), (cx + 3, y0 - 5), (cx + 2, y0 - 3)], FIRE)
    return p


def flask():
    p = {}
    for x, y in box(8, 10, 23, 26):
        r = math.hypot(x - 15.5, y - 19)
        if r <= 6.8:
            p[(x, y)] = (120, 200, 250, 255) if y > 17 else (206, 236, 250, 255)
    put(p, box(14, 8, 17, 12), (206, 236, 250, 255))
    put(p, box(14, 6, 17, 8), WOOD_D)
    put(p, [(12, 16), (12, 17), (13, 15)], (255, 255, 255, 255))
    put(p, [(17, 21), (16, 20), (18, 20), (16, 22), (18, 22)], (240, 252, 255, 255))
    return outline(p, 32)


def ice():
    """Bloc translucide posé sur un monstre gelé."""
    p = {}
    for y in range(4, 28):
        w = 9 - max(0, 9 - y) - max(0, y - 25)
        for x in range(16 - w, 16 + w):
            edge = x in (16 - w, 15 + w) or y in (4, 27)
            shine = (x + y) % 11 < 2
            p[(x, y)] = (226, 248, 255, 235) if edge else (236, 252, 255, 190) if shine else (120, 200, 246, 120)
    return p


def bits(team):
    # la grande charge : quatre éclairs de peinture jaune, cercles de fer, posée sur un socle
    bolt = [(16, 14), (15, 15), (14, 16), (15, 17), (16, 17), (17, 17), (16, 18), (15, 19), (14, 20), (17, 13)]
    big = [cask(7, 9, 24, 27, (11, 12, 23, 24), s, mark=bolt) for s in (0, 1)]
    keg = [cask(10, 11, 21, 25, (14, 22), s) for s in (0, 1)]
    cells = [ball(i, team) for i in range(4)] + keg + [flask()] + big + [ice()]
    img = Image.new("RGBA", (32 * len(cells), 32), (0, 0, 0, 0))
    for i, p in enumerate(cells):
        for (x, y), c in p.items():
            if 0 <= x < 32 and 0 <= y < 32:
                img.putpixel((i * 32 + x, y), c)
    return img


if __name__ == "__main__":
    for name, color in TEAMS.items():
        sheet(color).save(OUT / f"{name}.png")
        bits(color).save(OUT / f"{name.replace('Boutefeu', 'BoutefeuBits')}.png")
        print(name)
