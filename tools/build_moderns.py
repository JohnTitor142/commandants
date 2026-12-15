"""Dessine l'infanterie de l'armée moderne en pixel art (création originale du projet, CC0) -> client/public/sprites/
Modern<Type>.png et Modern<Type>Alt.png pour 4 types : Pistol, Smg, Hmg, Gren.
Même agencement que les soldats MiniWorld (cases de 16 px, 5 colonnes x 8 lignes) : lignes 0-3 marche (bas, haut, droite,
gauche), colonnes 0-4 ; lignes 4-7 attaque (même ordre), colonnes 0-3. Les deux fichiers ne diffèrent que par la couleur
d'équipe (brassard, sac) : le client la repeint à celle du commandant.

    python tools/build_moderns.py
"""
from pathlib import Path

from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "client" / "public" / "sprites"
K = (22, 20, 20, 255)
UNI, UNI_L, UNI_D = (98, 110, 66, 255), (126, 140, 86, 255), (70, 80, 46, 255)
HEL, HEL_L = (78, 90, 56, 255), (110, 124, 78, 255)
SKIN = (226, 178, 142, 255)
BOOT = (46, 38, 32, 255)
GUN, GUN_L = (46, 48, 54, 255), (92, 96, 106, 255)
WOOD = (120, 82, 46, 255)
FLASH, FLASH2 = (255, 228, 120, 255), (255, 150, 60, 255)
GREN, GREN_L = (60, 84, 52, 255), (120, 150, 100, 255)
BELT = (150, 120, 70, 255)
KINDS = ("Pistol", "Smg", "Hmg", "Gren")
WALK = (0, 1, 0, -1, 0)                       # décalage des jambes selon l'image de marche


def put(p, pts, c):
    for xy in pts:
        p[xy] = c


def weapon(p, kind, d, fire, throw):
    """Arme tenue, selon la direction (d = down, up, right, left)."""
    # point d'accroche (main) et sens de l'arme
    if d == "right":
        hx, hy, dx, dy = 9, 8, 1, 0
    elif d == "left":
        hx, hy, dx, dy = 6, 8, -1, 0
    elif d == "down":
        hx, hy, dx, dy = 11, 8, 0, 1
    else:
        hx, hy, dx, dy = 4, 7, 0, -1
    if kind == "Gren":
        if throw:                                  # grenade levée au-dessus de la tête
            gx = hx + (dx if dx else 0)
            gy = 1
            put(p, [(gx, gy), (gx + 1, gy), (gx, gy + 1), (gx + 1, gy + 1)], GREN)
            p[(gx, gy)] = GREN_L
        else:
            put(p, [(hx, hy), (hx + dx, hy + dy), (hx, hy + 1)] if dx == 0 else [(hx, hy), (hx + dx, hy), (hx, hy + 1)], GREN)
            p[(hx, hy)] = GREN_L
        return
    length = {"Pistol": 2, "Smg": 3, "Hmg": 6}[kind]
    for i in range(length):
        x, y = hx + dx * i, hy + dy * i
        p[(x, y)] = GUN
        if kind == "Hmg" and i in (0, 1):          # crosse bois
            p[(x, y)] = WOOD
    if kind == "Hmg":                              # bande de munitions et bipied
        bx, by = hx - dx * 0, hy - dy * 0
        p[(bx + (dy), by + (dx))] = BELT
        tip = (hx + dx * (length - 1), hy + dy * (length - 1))
        p[(tip[0] + dy, tip[1] + dx)] = GUN_L
        p[(tip[0] - dy, tip[1] - dx)] = GUN_L
    if kind == "Smg":
        p[(hx + dx, hy + dy + (1 if dx else 0))] = GUN_L     # chargeur
    if fire:
        tx, ty = hx + dx * length, hy + dy * length
        p[(tx, ty)] = FLASH2
        p[(tx + dx, ty + dy)] = FLASH
        p[(tx + dy, ty + dx)] = FLASH
        p[(tx - dy, ty - dx)] = FLASH


def soldier(kind, d, frame, attack, team):
    p = {}
    leg = WALK[frame] if not attack else 0
    fire = attack and frame in (1, 2)
    throw = attack and frame in (1, 2)
    wide = 1 if kind == "Hmg" else 0               # le mitrailleur lourd est plus massif
    if d in ("down", "up"):
        x0, x1 = 5 - wide, 10 + wide
        # jambes
        for y in range(11, 14):
            lyo = leg if y == 13 else 0
            p[(6, y + (lyo if False else 0))] = UNI_D
            p[(9, y)] = UNI_D
        p[(6, 13 + (1 if leg > 0 else 0))] = BOOT
        p[(9, 13 + (1 if leg < 0 else 0))] = BOOT
        p[(6, 13)] = BOOT
        p[(9, 13)] = BOOT
        # torse
        for y in range(6, 11):
            for x in range(x0, x1 + 1):
                p[(x, y)] = UNI if y < 9 else UNI_D
        put(p, [(x, 6) for x in range(x0, x1 + 1)], UNI_L)
        # bras
        put(p, [(x0 - 1, 7), (x0 - 1, 8), (x1 + 1, 7), (x1 + 1, 8)], UNI_D)
        # brassard / sac aux couleurs de l'équipe
        if d == "down":
            put(p, [(x0 - 1, 7), (x0 - 1, 8)], team)
        else:
            for y in range(6, 10):
                for x in (7, 8):
                    p[(x, y)] = team
        # tête
        for y in (3, 4):
            for x in range(6, 10):
                p[(x, y)] = HEL
        put(p, [(6, 3), (7, 3)], HEL_L)
        if kind == "Pistol":                       # képi d'officier
            put(p, [(x, 2) for x in range(6, 10)], HEL)
            put(p, [(x, 3) for x in range(5, 11)], HEL_L)
        else:
            put(p, [(x, 2) for x in (7, 8)], HEL)
        if d == "down":
            put(p, [(6, 5), (7, 5), (8, 5), (9, 5)], SKIN)
            p[(6, 6)] = p[(9, 6)] = UNI_L
            if kind == "Gren":
                put(p, [(6, 6), (7, 7), (8, 8)], BELT)      # bandoulière de grenades
        else:
            put(p, [(6, 5), (7, 5), (8, 5), (9, 5)], HEL)
    else:
        sgn = 1 if d == "right" else -1
        c = 7 if d == "right" else 8                # centre du corps
        # jambes (deux, qui s'écartent)
        put(p, [(c, 11), (c, 12), (c, 13)], UNI_D)
        put(p, [(c + sgn * 1, 11), (c + sgn * 1, 12)], UNI_D)
        p[(c - sgn * leg, 13)] = BOOT
        p[(c + sgn * 1 + sgn * leg, 13)] = BOOT
        p[(c, 13)] = BOOT if leg == 0 else p.get((c, 13), BOOT)
        # torse
        for y in range(6, 11):
            for x in (c - 1, c, c + 1, c + 2):
                p[(x, y)] = UNI if y < 9 else UNI_D
        put(p, [(c - 1, 6), (c, 6), (c + 1, 6), (c + 2, 6)], UNI_L)
        put(p, [(c - sgn * 2, 7), (c - sgn * 2, 8), (c - sgn * 2, 9)], team)   # sac à dos de l'équipe
        if kind == "Gren":
            put(p, [(c, 7), (c + 1, 8)], BELT)
        # tête
        for y in (3, 4):
            for x in (c - 1, c, c + 1, c + 2):
                p[(x, y)] = HEL
        put(p, [(c - 1, 3), (c, 3)], HEL_L)
        if kind == "Pistol":
            put(p, [(c - 1, 2), (c, 2), (c + 1, 2)], HEL)
            put(p, [(c + sgn * 2, 3), (c + sgn * 3, 3)], HEL_L)
        else:
            put(p, [(c, 2), (c + 1, 2)], HEL)
        put(p, [(c + sgn * 1, 5), (c + sgn * 2, 5)], SKIN)
    weapon(p, kind, d, fire, throw)
    return outline(p)


def outline(p):
    out = dict(p)
    for (x, y) in p:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = (x + dx, y + dy)
            if q not in p and 0 <= q[0] < 16 and 0 <= q[1] < 16:
                out[q] = K
    return out


def sheet(kind, team):
    img = Image.new("RGBA", (80, 128), (0, 0, 0, 0))
    for attack in (False, True):
        for row, d in enumerate(("down", "up", "right", "left")):
            for col in range(4 if attack else 5):
                for (x, y), c in soldier(kind, d, col, attack, team).items():
                    if 0 <= x < 16 and 0 <= y < 16:
                        img.putpixel((col * 16 + x, (row + (4 if attack else 0)) * 16 + y), c)
    return img


if __name__ == "__main__":
    for k in KINDS:
        sheet(k, (200, 60, 60, 255)).save(OUT / f"Modern{k}.png")
        sheet(k, (60, 90, 200, 255)).save(OUT / f"Modern{k}Alt.png")
    print("ok")
