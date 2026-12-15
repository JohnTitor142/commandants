"""Dessine les elfes en pixel art (création originale du projet, CC0) -> client/public/sprites/Elf<Type>.png (+ Alt) :
Sentinel (archer), Blade (garde-lame), Watcher (veilleur, grand arc), Arcanist (mage), et StagRider (cavalier sur cerf).
Oreilles pointues, cheveux clairs, tunique verte, CAPE à la couleur d'équipe (le client la repeint).

Fantassins : même agencement que les soldats MiniWorld (cases de 16 px, 5 colonnes x 8 lignes : marche bas / haut /
droite / gauche, puis attaque). Cerf : cases de 32 px, 4 colonnes x 12 lignes (3 par direction : repos, marche, charge ;
directions dans l'ordre bas, droite, gauche, haut, comme le cavalier MiniWorld).

    python tools/build_elves.py
"""
from pathlib import Path

from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "client" / "public" / "sprites"
K = (22, 24, 20, 255)
TUN, TUN_L, TUN_D = (60, 120, 70, 255), (96, 164, 100, 255), (38, 84, 52, 255)
HAIR, HAIR_L = (226, 220, 170, 255), (250, 246, 210, 255)
SKIN = (240, 200, 164, 255)
BOOT = (96, 70, 44, 255)
WOOD, WOOD_L = (130, 90, 50, 255), (176, 130, 76, 255)
STEEL = (200, 214, 222, 255)
CRYS, CRYS_L = (90, 220, 240, 255), (220, 255, 255, 255)
ARROW = (240, 236, 200, 255)
KINDS = ("Sentinel", "Blade", "Watcher", "Arcanist")
WALK = (0, 1, 0, -1, 0)


def put(p, pts, c):
    for xy in pts:
        p[xy] = c


def outline(p, size=16):
    out = dict(p)
    for (x, y) in p:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = (x + dx, y + dy)
            if q not in p and 0 <= q[0] < size and 0 <= q[1] < size:
                out[q] = K
    return out


def weapon(p, kind, d, frame, attack):
    hx, hy, fx, fy = {"right": (9, 8, 1, 0), "left": (6, 8, -1, 0), "down": (11, 8, 0, 1), "up": (4, 7, 0, -1)}[d]
    sx, sy = fy, fx                                   # perpendiculaire

    def at(a, b):
        return (hx + fx * a + sx * b, hy + fy * a + sy * b)
    act = attack and frame in (1, 2)
    if kind in ("Sentinel", "Watcher"):
        r = 3 if kind == "Watcher" else 2             # le grand arc est plus haut
        for b in range(-r, r + 1):
            p[at(1 + (0 if abs(b) == r else 1), b)] = WOOD_L if b == 0 else WOOD
        if kind == "Watcher":                         # carquois sur le dos
            p[(8 - fx * 2 + (0 if fx else 1), 5)] = WOOD
        if act:
            for a in range(0, 4):
                p[at(a, 0)] = ARROW
            p[at(4, 0)] = STEEL
    elif kind == "Blade":
        if act:                                       # coup de taille : la lame passe en travers
            for b in range(-2, 3):
                p[at(2, b)] = STEEL
            p[at(2, 0)] = CRYS_L
        else:
            for a in range(1, 5):
                p[at(a, 0)] = STEEL
            p[at(0, 0)] = WOOD
    else:                                             # Arcanist : bâton vertical à cristal
        bx, by = (hx, hy) if d in ("down", "right") else (hx, hy)
        for y in range(by - 3, by + 4):
            p[(bx + (1 if d == "right" else 0), y)] = WOOD
        cx = bx + (1 if d == "right" else 0)
        p[(cx, by - 4)] = CRYS_L if act else CRYS
        p[(cx, by - 5)] = CRYS
        if act:
            put(p, [(cx - 1, by - 5), (cx + 1, by - 5), (cx, by - 6)], CRYS_L)


def elf(kind, d, frame, attack, team):
    p = {}
    leg = WALK[frame] if not attack else 0
    robe = kind == "Arcanist"
    cloth = TUN_D if not robe else TUN
    if d in ("down", "up"):
        for y in range(11, 14):
            put(p, [(6, y), (9, y)], cloth)
        if robe:
            for y in (11, 12, 13):
                put(p, [(x, y) for x in range(6, 10)], TUN)
        put(p, [(6, 13), (9, 13)], BOOT)
        if leg:
            p[(6 if leg > 0 else 9, 14)] = BOOT
        for y in range(6, 11):
            put(p, [(x, y) for x in range(6, 10)], TUN if y < 9 else TUN_D)
        put(p, [(x, 6) for x in range(6, 10)], TUN_L)
        if d == "down":
            put(p, [(5, 6), (5, 7), (5, 8), (10, 6), (10, 7), (10, 8)], team)      # cape vue de face : pans sur les côtés
            put(p, [(x, 2) for x in range(6, 10)], HAIR)
            put(p, [(6, 3), (9, 3)], HAIR)
            put(p, [(7, 3), (8, 3), (6, 4), (7, 4), (8, 4), (9, 4), (7, 5), (8, 5)], SKIN)
            put(p, [(5, 4), (10, 4), (4, 3), (11, 3)], SKIN)                       # oreilles pointues
            put(p, [(6, 5), (9, 5)], HAIR_L)
        else:
            for y in range(6, 13):
                put(p, [(x, y) for x in range(5, 11)], team)                         # cape dans le dos
            put(p, [(5, 12), (10, 12)], K)
            put(p, [(x, 2) for x in range(6, 10)], HAIR)
            put(p, [(x, y) for x in range(6, 10) for y in (3, 4, 5)], HAIR)
            put(p, [(5, 4), (10, 4), (4, 3), (11, 3)], SKIN)
    else:
        sg = 1 if d == "right" else -1
        c = 7 if d == "right" else 8
        put(p, [(c, 11), (c, 12), (c, 13), (c + sg, 11), (c + sg, 12)], cloth)
        if robe:
            put(p, [(x, y) for x in (c - 1, c, c + 1, c + 2) for y in (11, 12, 13)], TUN)
        p[(c - sg * leg, 13)] = BOOT
        p[(c + sg + sg * leg, 13)] = BOOT
        for y in range(6, 11):
            put(p, [(c - 1, y), (c, y), (c + 1, y), (c + 2, y)], TUN if y < 9 else TUN_D)
        put(p, [(c - 1, 6), (c, 6), (c + 1, 6), (c + 2, 6)], TUN_L)
        for y in range(6, 12):                                                         # cape qui flotte derrière
            put(p, [(c - sg * 2, y), (c - sg * 3, y + (1 if frame % 2 else 0))], team)
        put(p, [(c - 1, 2), (c, 2), (c + 1, 2), (c - 1, 3), (c - 1, 4), (c, 3)], HAIR)
        put(p, [(c + 1, 3), (c + 2, 3), (c + 1, 4), (c + 2, 4), (c + 1, 5), (c, 5)], SKIN)
        put(p, [(c - sg * 0, 4)], HAIR_L)
        put(p, [(c - sg * 1, 3), (c - sg * 2, 2)], SKIN)                              # oreille pointue, vers l'arrière
    weapon(p, kind, d, frame, attack)
    return outline(p)


def infantry_sheet(kind, team):
    img = Image.new("RGBA", (80, 128), (0, 0, 0, 0))
    for attack in (False, True):
        for row, d in enumerate(("down", "up", "right", "left")):
            for col in range(4 if attack else 5):
                for (x, y), c in elf(kind, d, col, attack, team).items():
                    if 0 <= x < 16 and 0 <= y < 16:
                        img.putpixel((col * 16 + x, (row + (4 if attack else 0)) * 16 + y), c)
    return img


# ------------------------------------------------------------------ cerf et cavalier (cases de 32 px)
FUR, FUR_L, FUR_D = (150, 100, 60, 255), (190, 138, 84, 255), (104, 66, 40, 255)
ANTLER = (232, 214, 170, 255)
LANCE = (190, 150, 90, 255)


def stag_right(frame, mode, team):
    """Cerf vu de côté, tourné vers la droite (grille 32 x 32) ; mode : 0 repos, 1 marche, 2 charge (lance baissée)."""
    p = {}
    ph = (0, 1, 0, -1)[frame]
    body = [(x, y) for x in range(8, 22) for y in range(15, 21)]
    put(p, body, FUR)
    put(p, [(x, 15) for x in range(8, 22)], FUR_L)
    put(p, [(x, 20) for x in range(8, 22)], FUR_D)
    put(p, [(x, y) for x in range(20, 24) for y in range(10, 16)], FUR)                 # cou
    put(p, [(x, y) for x in range(23, 28) for y in range(9, 12)], FUR_L)                # tête
    put(p, [(27, 11), (28, 11)], FUR_D)
    p[(24, 9)] = K
    for (x, y) in ((24, 8), (24, 7), (23, 6), (25, 6), (24, 5), (22, 4), (26, 4), (21, 7), (22, 8)):
        p[(x, y)] = ANTLER                                                                  # bois
    put(p, [(7, 16), (7, 15), (6, 16)], (240, 240, 232, 255))                          # queue claire
    for x, off in ((9, ph), (11, -ph), (19, -ph), (21, ph)):                            # pattes
        for y in range(21, 27):
            p[(x, y + (1 if (y == 26 and off > 0) else 0))] = FUR_D if y % 2 else FUR
        p[(x, 27)] = K
        if off:
            p[(x + off, 26)] = FUR_D
    put(p, [(x, 16) for x in range(14, 18)], team)                                       # tapis de selle
    # cavalier
    put(p, [(x, y) for x in range(13, 17) for y in range(9, 15)], TUN)
    put(p, [(x, 9) for x in range(13, 17)], TUN_L)
    put(p, [(x, y) for x in range(11, 14) for y in range(8, 16)], team)                  # cape qui flotte
    put(p, [(x, y) for x in range(14, 17) for y in range(4, 8)], SKIN)
    put(p, [(x, 3) for x in range(13, 17)], HAIR)
    put(p, [(13, 4), (13, 5), (14, 4)], HAIR)
    put(p, [(13, 3), (12, 2)], SKIN)                                                     # oreille pointue
    if mode == 2:
        put(p, [(x, 12) for x in range(16, 31)], LANCE)
        put(p, [(31, 12), (30, 11), (30, 13)], STEEL)
    else:
        put(p, [(x, y) for x in (17,) for y in range(2, 13)], LANCE)
        p[(17, 1)] = STEEL
    return p


def stag_front(frame, mode, team, back=False):
    """Cerf vu de face (bas) ou de dos (haut)."""
    p = {}
    ph = (0, 1, 0, -1)[frame]
    put(p, [(x, y) for x in range(11, 21) for y in range(12, 24)], FUR)
    put(p, [(x, 12) for x in range(11, 21)], FUR_L)
    put(p, [(x, 23) for x in range(11, 21)], FUR_D)
    for x, off in ((12, ph), (14, -ph), (17, ph), (19, -ph)):
        put(p, [(x, y) for y in range(24, 28)], FUR_D)
        p[(x, 28 + (1 if off > 0 else 0))] = K
    put(p, [(x, 14) for x in range(13, 19)], team)
    if not back:
        put(p, [(x, y) for x in range(13, 19) for y in range(18, 23)], FUR_L)           # tête dressée vers nous
        put(p, [(15, 22), (16, 22)], K)
        put(p, [(14, 19), (17, 19)], K)
        for (x, y) in ((12, 18), (11, 17), (10, 16), (11, 15), (9, 15), (19, 18), (20, 17), (21, 16), (20, 15), (22, 15)):
            p[(x, y)] = ANTLER
    else:
        put(p, [(21, 15), (22, 14)], FUR_L)
        p[(10, 17)] = (240, 240, 232, 255)
        p[(16, 23)] = p[(15, 23)] = (240, 240, 232, 255)
    # cavalier
    put(p, [(x, y) for x in range(13, 19) for y in range(5, 13)], TUN)
    put(p, [(x, 5) for x in range(13, 19)], TUN_L)
    if back:
        put(p, [(x, y) for x in range(12, 20) for y in range(5, 14)], team)
        put(p, [(x, y) for x in range(14, 18) for y in range(1, 5)], HAIR)
    else:
        put(p, [(12, 6), (12, 7), (19, 6), (19, 7), (12, 8), (19, 8)], team)
        put(p, [(x, y) for x in range(14, 18) for y in range(1, 5)], SKIN)
        put(p, [(x, 1) for x in range(14, 18)], HAIR)
        put(p, [(14, 2), (17, 2)], HAIR)
        put(p, [(13, 3), (12, 2), (18, 3), (19, 2)], SKIN)
    lx = 20 if not back else 12
    put(p, [(lx, y) for y in range(0 if mode != 2 else 4, 14)], LANCE)
    p[(lx, 0 if mode != 2 else 3)] = STEEL
    return p


def stag_sheet(team):
    img = Image.new("RGBA", (128, 384), (0, 0, 0, 0))
    for block, d in enumerate(("down", "right", "left", "up")):
        for mode in range(3):
            for col in range(4):
                fr = col
                if d == "down":
                    g = stag_front(fr, mode, team)
                elif d == "up":
                    g = stag_front(fr, mode, team, back=True)
                else:
                    g = stag_right(fr, mode, team)
                    if d == "left":
                        g = {(31 - x, y): c for (x, y), c in g.items()}
                g = outline(g, 32)
                for (x, y), c in g.items():
                    if 0 <= x < 32 and 0 <= y < 32:
                        img.putpixel((col * 32 + x, (block * 3 + mode) * 32 + y), c)
    return img


if __name__ == "__main__":
    for k in KINDS:
        infantry_sheet(k, (200, 60, 60, 255)).save(OUT / f"Elf{k}.png")
        infantry_sheet(k, (60, 90, 200, 255)).save(OUT / f"Elf{k}Alt.png")
    stag_sheet((200, 60, 60, 255)).save(OUT / "ElfStagRider.png")
    stag_sheet((60, 90, 200, 255)).save(OUT / "ElfStagRiderAlt.png")
    print("ok")
