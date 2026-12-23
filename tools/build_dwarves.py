"""Dessine les nains ajoutés le 23/12/2026 (création originale du projet, CC0) : marteliers, ingénieurs et canons ->
client/public/sprites/Dwarf*.png et Dwarf*Alt.png. Les fantassins reprennent le moteur de build_factions.py (cases de
16 px, 5 x 8 : marche bas / haut / droite / gauche, puis attaque) ; le canon est vu de trois quarts, avec son servant.

    python tools/build_dwarves.py
"""
from PIL import Image

import build_factions as bf
from build_elves import outline, put

K, STEEL, STEEL_D, WOOD, WOOD_D, GOLD = bf.KD, bf.STEEL, bf.STEEL_D, bf.WOOD, bf.WOOD_D, bf.GOLD
BRONZE_L, BRONZE, BRONZE_D = (226, 178, 98, 255), (184, 130, 62, 255), (126, 82, 40, 255)
FLASH, FLASH2 = (255, 240, 170, 255), (255, 160, 60, 255)
SKIN = (232, 184, 146, 255)
RED, BROWN = (196, 92, 40, 255), (122, 74, 42, 255)

bf.SPECS |= {
    "DwarfHammer": dict(skin=SKIN, hair=None, helm=("greathelm", STEEL_D), body=((170, 176, 188, 255),
                        (118, 124, 138, 255), (78, 84, 98, 255)), legs=(70, 60, 56, 255), boots=K, team="cape",
                        weapon="maul", big=True, beard=RED),
    "DwarfEngineer": dict(skin=SKIN, hair=BROWN, helm=("cap", (196, 150, 60, 255)), body=((168, 118, 70, 255),
                          (132, 88, 50, 255), (92, 60, 34, 255)), legs=(76, 66, 60, 255), boots=K, team="sash",
                          weapon="handgun", beard=BROWN),
}


def beard(p, spec, d):
    c = spec["beard"]
    if d == "down":
        put(p, [(x, 6) for x in range(5, 11)] + [(x, 7) for x in range(6, 10)] + [(7, 8), (8, 8)], c)
        put(p, [(6, 5), (9, 5)], c)
    elif d != "up":
        sg, x = (1, 8) if d == "right" else (-1, 7)
        put(p, [(x, 6), (x + sg, 6), (x + sg * 2, 6), (x + sg, 7), (x + sg * 2, 7), (x + sg, 5)], c)


def weapon(p, spec, d, frame, attack):
    beard(p, spec, d)
    act = attack and frame in (1, 2)
    if spec["weapon"] == "maul":
        head = {"right": [(13, 9), (14, 9), (13, 10), (14, 10), (13, 11), (14, 11)], "down": [(x, y) for x in (10, 11, 12)
                for y in (12, 13)], "up": [(x, y) for x in (3, 4, 5) for y in (3, 4)]}
        grip = {"right": [(10, 9), (11, 10), (12, 10)], "down": [(11, 9), (11, 10), (11, 11)],
                "up": [(4, 5), (4, 6), (4, 7)]}
        up_head = [(11, 1), (12, 1), (13, 1), (11, 2), (12, 2), (13, 2), (11, 3), (12, 3), (13, 3)]
        up_grip = [(12, y) for y in range(4, 10)]
        side = "right" if d == "left" else d
        g, h = (grip[side], head[side]) if act else (up_grip, up_head)
        flip = d == "left" or (d == "up" and not act)
        for cells, c in ((g, WOOD), (h, STEEL_D)):
            put(p, [(15 - x, y) if flip else (x, y) for x, y in cells], c)
        for x, y in h[::3]:
            p[(15 - x if flip else x, y)] = STEEL
        return
    # pistolet court et clé à molette dans le dos
    hx, hy, fx, fy = {"right": (10, 8, 1, 0), "left": (5, 8, -1, 0), "down": (11, 9, 0, 1), "up": (4, 6, 0, -1)}[d]
    p[(hx, hy)] = WOOD
    for a in (1, 2, 3):
        p[(hx + fx * a, hy + fy * a)] = STEEL_D
    if act:
        p[(hx + fx * 4, hy + fy * 4)] = FLASH
        p[(hx + fx * 3 + fy, hy + fy * 3 + fx)] = FLASH2
    if d == "up":                                       # sac à outils
        put(p, [(x, y) for x in range(6, 10) for y in (7, 8, 9)], WOOD_D)
        put(p, [(10, 4), (10, 5), (10, 6), (9, 3), (11, 3)], STEEL)


def cannon(d, frame, fire, team):
    """Pièce sur affût et son servant derrière ; `frame` fait tourner les roues, `fire` = éclair et recul."""
    p = {}
    hat = STEEL_D
    # servant de profil : casque, visage, barbe, tunique d'équipe, bottes (3 px de large, 9 de haut)
    dwarf = {0: (hat, hat, hat), 1: (hat, hat, hat), 2: (hat, SKIN, K), 3: (SKIN, SKIN, SKIN), 4: (team, RED, RED),
             5: (team, team, RED), 6: (team, team, SKIN), 7: (team, team, team), 8: (K, WOOD_D, K)}
    if d in ("right", "left"):
        back = 1 if fire else 0
        for dy, row in dwarf.items():
            for dx, c in enumerate(row):
                p[(1 + dx, 4 + dy)] = c
        put(p, [(x, 11) for x in range(4, 9)], WOOD_D)                                       # flèche de l'affût
        for x in range(5 - back, 14 - back):
            p[(x, 7)], p[(x, 8)], p[(x, 9)] = BRONZE_L, BRONZE, BRONZE_D
        put(p, [(13 - back, 6), (13 - back, 10), (5 - back, 6)], BRONZE)                      # bourrelet
        put(p, [(13 - back, 7), (13 - back, 8), (13 - back, 9)], K)
        for x, y in ((8, 9), (9, 9), (7, 10), (10, 10), (7, 11), (10, 11), (8, 12), (9, 12)):
            p[(x, y)] = WOOD
        put(p, [(8, 10), (9, 11)] if frame % 2 else [(9, 10), (8, 11)], GOLD)                 # rayons
        put(p, [(9, 10), (8, 11)] if frame % 2 else [(8, 10), (9, 11)], WOOD_D)
        if fire:
            put(p, [(13, 8), (14, 7), (14, 8), (14, 9)], FLASH)
            put(p, [(14, 6), (14, 10)], FLASH2)
        if d == "left":
            p = {(15 - x, y): c for (x, y), c in p.items()}
    else:
        down = d == "down"
        oy = 1 if down else 8                          # servant : derrière la pièce
        rows = (hat, hat, SKIN, RED, RED, team) if down else (hat, hat, team, team, team, K)
        body = [((x, oy + y), c) for x in range(6, 10) for y, c in enumerate(rows)] + [
            ((x, oy + y), team) for x in (5, 10) for y in (3, 4)]
        if down:
            body += [((6, oy + 2), K), ((9, oy + 2), K)]
        for y in range(8, 13) if down else range(5, 10):                                     # roues
            put(p, [(3, y), (4, y), (11, y), (12, y)], WOOD if (y + frame) % 3 else GOLD)
        put(p, [(x, 10 if down else 6) for x in range(5, 11)], WOOD_D)
        if not down:
            for y in range(3, 9):
                p[(6, y)], p[(7, y)], p[(8, y)], p[(9, y)] = BRONZE_L, BRONZE, BRONZE, BRONZE_D
            put(p, [(5, 3), (10, 3), (5, 7), (10, 7)], BRONZE)                                # bourrelet et renfort
            put(p, [(7, 3), (8, 3)], K)                                                       # bouche
            for c, col in body:
                p[c] = col
            if fire:
                put(p, [(7, 1), (8, 1), (7, 2), (8, 2)], FLASH)
                put(p, [(6, 2), (9, 2)], FLASH2)
        else:
            for c, col in body:
                p[c] = col
            for y in range(6, 13):
                p[(6, y)], p[(7, y)], p[(8, y)], p[(9, y)] = BRONZE_L, BRONZE, BRONZE, BRONZE_D
            put(p, [(5, 12), (10, 12)], BRONZE)
            put(p, [(7, 12), (8, 12), (7, 13), (8, 13)], K)
            if fire:
                put(p, [(7, 13), (8, 13), (7, 14), (8, 14)], FLASH)
                put(p, [(6, 14), (9, 14)], FLASH2)
    return outline(p)


def cannon_sheet(team):
    img = Image.new("RGBA", (80, 128), (0, 0, 0, 0))
    for attack in (False, True):
        for row, d in enumerate(("down", "up", "right", "left")):
            for col in range(4 if attack else 5):
                for (x, y), c in cannon(d, 0 if attack else col, attack and col == 1, team).items():
                    if 0 <= x < 16 and 0 <= y < 16:
                        img.putpixel((col * 16 + x, (row + (4 if attack else 0)) * 16 + y), c)
    return img


if __name__ == "__main__":
    bf.weapon_infantry = weapon
    for suffix, team in (("", (200, 60, 60, 255)), ("Alt", (60, 90, 200, 255))):
        for name in ("DwarfHammer", "DwarfEngineer"):
            bf.infantry_sheet(name, team).save(bf.OUT / f"{name}{suffix}.png")
        cannon_sheet(team).save(bf.OUT / f"DwarfCannon{suffix}.png")
    print("ok")
