"""Dessine le Roi-liche et ses reliquaires (création originale du projet, CC0) -> client/public/sprites/Lich.png et
Phylactery.png. Même méthode que le Colosse (build_colossus.py : un petit modèle 3D de volumes convexes rendu en pixel
art, donc 8 directions cohérentes).

Lich.png : cases de 144 px ; lignes = direction du serveur (0 est, 2 sud…) ; colonnes : 0 repos, 1-4 marche, 5 faux
levée (annonce de la Fauche), 6 faux abattue, 7 bras levés (il relève les morts), 8-9 il s'effondre.
Phylactery.png : cases de 64 x 80 px : 0-1 intact (l'âme palpite), 2 fendu, 3 brisé.

    python3 tools/build_lich.py [dossier]        (Pillow et numpy)
"""
import math
import sys
from pathlib import Path

import build_colossus as bc
import numpy as np
from build_colossus import limb, prism, rock, turn
from PIL import Image

CELL, GROUND, COLS = 144, 122, 10
ROBE = [(22, 14, 34), (36, 22, 54), (54, 34, 78), (76, 50, 104), (102, 72, 132), (134, 102, 160)]
CAPE = [(14, 20, 30), (22, 34, 46), (32, 50, 62), (46, 70, 80), (66, 94, 100), (92, 122, 122)]
BONE = [(82, 72, 66), (122, 110, 96), (164, 152, 128), (202, 192, 164), (230, 222, 196), (250, 246, 226)]
GOLD = [(88, 50, 18), (136, 84, 24), (188, 126, 34), (226, 170, 52), (250, 212, 98), (255, 242, 170)]
STEEL = [(40, 48, 58), (68, 80, 92), (104, 120, 132), (146, 164, 172), (192, 208, 210), (236, 246, 242)]
WOOD = [(34, 24, 24), (52, 36, 32), (74, 52, 42), (98, 70, 54), (122, 90, 68), (146, 112, 84)]
SOUL = [(16, 92, 66), (24, 140, 90), (48, 194, 116), (104, 236, 148), (180, 255, 196), (240, 255, 244)]
STONE = [(34, 32, 44), (52, 50, 64), (76, 74, 88), (102, 100, 112), (132, 130, 138), (164, 162, 164)]


def cone(r0, r1, n=12):
    """Tronc de cône d'axe z (rayon r0 en bas, r1 en haut)."""
    a = (np.arange(n) + 0.5) * 2 * math.pi / n
    k = (r0 - r1) / 2
    return (np.r_[np.c_[np.cos(a), np.sin(a), np.full(n, k)], [[0, 0, 1], [0, 0, -1]]],
            np.r_[np.full(n, (r0 + r1) / 2), [1, 1]])


def at(p, m, e, f, pal):
    return np.array(p, float), m, e, f, pal


FLAT = np.eye(3)
BALL = rock(77, 70)


def scythe(hand, axis, blade_dir, ln=(34, 50)):
    """Manche passant par la main, et lame courbe au bout. `axis` : vers la lame ; `blade_dir` : où elle pointe."""
    hand, axis, side = (np.array(v, float) for v in (hand, axis, blade_dir))
    axis /= np.linalg.norm(axis)
    side -= axis * (side @ axis)
    side /= np.linalg.norm(side)
    top = hand + axis * ln[1]
    out = [limb(hand - axis * ln[0], top, 1.7, 90, WOOD), at(top, FLAT, (3.2, 3.2, 3.2), rock(91), GOLD)]
    n = np.cross(axis, side)
    pts = [top + side * (32 * math.sin(a)) + axis * (5 - 22 * (1 - math.cos(a)) * 1.15)
           for a in np.linspace(-0.12, 1.45, 8)]
    for i, (a, b) in enumerate(zip(pts, pts[1:], strict=False)):
        w = (b - a) / np.linalg.norm(b - a)
        m = np.c_[np.cross(n, w), n, w]
        thick = 5.0 * (1 - i / 8.5)
        out.append(((a + b) / 2, m, (thick, 1.4, np.linalg.norm(b - a) / 2 + 0.7),
                    (np.r_[FLAT, -FLAT], np.ones(6)), STEEL))
    return out


def body(pose="idle", k=0.0):
    ph = k * 2 * math.pi
    sway = math.sin(ph) if pose == "walk" else 0.0
    lift = 2.0 + (1.2 * math.cos(2 * ph) if pose == "walk" else 0.0)
    lean = {"walk": 3.0, "raise": -2.0, "sweep": 6.0, "cast": -1.0}.get(pose, 1.0)
    out = []
    # Robe : elle flotte au-dessus du sol, en lambeaux
    out.append(at((-1 + lean * 0.2, 0, 23 + lift), turn(1, 0.02 * lean), (17, 17, 19), cone(1.0, 0.55), ROBE))
    r = np.random.default_rng(5)
    for i in range(11):
        a = 2 * math.pi * i / 11
        drag = (-4.0 if pose == "walk" else 0) + 2.5 * sway * math.sin(a * 2)
        top = np.array([11 * math.cos(a), 11 * math.sin(a), 24 + lift])
        low = np.array([17.5 * math.cos(a) + drag, 17.5 * math.sin(a) + 1.5 * sway, 3 + lift + r.uniform(0, 5)])
        out.append(limb(top, low, 4.3, 100 + i, ROBE if i % 2 else CAPE))
    out.append(at((lean * 0.6, 0, 43 + lift), FLAT, (9.5, 11, 4), cone(1, 1), GOLD))                     # ceinture
    chest = 54 + lift
    out.append(at((lean, 0, chest), turn(1, 0.02 * lean), (9.5, 14.5, 11), cone(0.72, 1.0), ROBE))
    for i, z in enumerate((-5, 0, 5)):                                                                 # côtes
        for s in (1, -1):
            out.append(limb((lean + 9.5 - i * 0.3, 1.0 * s, chest + z + 1), (lean + 6, (7 + i) * s, chest + z - 1.5), 1.7,
                            60 + i, BONE))
    out.append(limb((lean + 10, 0, chest - 7), (lean + 9.5, 0, chest + 8), 1.5, 64, BONE))
    # Cape et grand col
    out.append(at((lean - 9 - (3 if pose == "walk" else 0), 0, 33 + lift), turn(1, 0.2), (3.5, 16, 29), cone(1, 0.85, 8), CAPE))
    for s in (1, -1):
        out.append(limb((lean - 5, 5 * s, chest + 9), (lean - 10, 13 * s, chest + 27), 3.6, 70 + s, CAPE))
        out.append(at((lean, 15.5 * s, chest + 9), turn(0, 0.35 * s), (8.5, 7.5, 5.5), rock(72 + s, 20), STEEL))
        out.append(at((lean, 19 * s, chest + 15), turn(0, 0.5 * s), (2.4, 2.4, 7), prism(), GOLD))
    # Crâne et couronne
    hz, hx = chest + 21, lean + 3.0
    out.append(at((hx, 0, hz), FLAT, (9.4, 8.6, 9.0), BALL, BONE))
    out.append(at((hx + 5.4, 0, hz - 7.6), FLAT, (4.4, 5.2, 3.6), rock(80, 30), BONE))
    out.append(at((hx - 1.6, 0, hz + 7.6), turn(1, -0.12), (8.6, 8.4, 1.9), cone(0.95, 1.05), GOLD))
    for i in range(7):
        a = 2 * math.pi * i / 7
        out.append(at((hx - 1.6 + 7.4 * math.cos(a), 7.4 * math.sin(a), hz + 11.5 + 0.9 * math.cos(a)), FLAT,
                      (2.1, 2.1, 4.2 if i else 5.6), prism(), GOLD))
    out.append(at((hx + 7.0, 0, hz + 8.6), FLAT, (1.6, 1.6, 2.0), rock(82), SOUL))
    # Bras (gauche : l'âme ; droite : la faux)
    left, right, axis, blade = (12, -23, chest - 7), (10, 22, chest - 9), (0.1, 0.16, 1), (1, 0.35, 0)
    if pose == "walk":
        left, right = (9 + 3 * sway, -23, chest - 8), (11 - 2 * sway, 22, chest - 9 + sway)
    elif pose == "raise":
        left, right, axis, blade = (3, -6, chest + 6), (-3, 23, chest + 12), (-0.55, 0.6, 0.75), (0.6, 0.2, 0.9)
    elif pose == "sweep":
        left, right, axis, blade = (17, 2, chest - 12), (22, -9, chest - 16), (0.72, -0.72, -0.18), (-0.5, -0.8, 0)
    elif pose == "cast":
        left, right, axis = (13, -24, chest + 27), (9, 25, chest + 16), (0.05, 0.12, 1)
    for hand, s, seed in ((left, -1, 84), (right, 1, 87)):
        sh, h = np.array([lean, 15.0 * s, chest + 6]), np.array(hand, float)
        el = (sh + h) / 2 + np.array([-2.0, 4.0 * s, -4.0])
        out.append(limb(sh, el, 5.0, seed, ROBE))
        out.append(at((el * 0.62 + h * 0.38), limb(el, h, 1, 1)[1], (6.2, 6.2, 6.5), cone(0.7, 1.0), ROBE))
        out.append(limb(el, h, 2.0, seed + 1, BONE))
        out.append(at(h, FLAT, (3.4, 3.4, 3.4), rock(seed + 2), BONE))
    if pose not in ("raise", "sweep"):
        big = 1.5 if pose == "cast" else 1.0
        lx, ly, lz = left
        out.append(at((lx + 1, ly, lz + 7 * big), FLAT, (4.4 * big, 4.4 * big, 5.6 * big), rock(95, 16), SOUL))
    out += scythe(right, axis, blade, (34, 42) if pose != "sweep" else (40, 34))
    return out, (hx, hz)


def heap(k):
    """Il s'effondre : la robe se vide, la couronne reste dessus et la faux tombe d'un bloc."""
    parts, head = body("idle")
    r = np.random.default_rng(4)
    out = []
    for c, m, e, f, pal in parts[:-9]:                       # (les 9 derniers volumes : la faux)
        if pal is SOUL and k == 1.0:
            continue
        crown = c[2] > head[1] + 5                           # couronne et crâne : ensemble, sur le tas
        if crown or abs(c[2] - head[1]) < 9 and pal is BONE:
            out.append((c - np.array([-6 * k, 0, (head[1] - 20) * k]), m, e, f, pal))
            continue
        a = r.uniform(0, 2 * math.pi)
        c2 = np.array([c[0] + math.cos(a) * 11 * k, c[1] + math.sin(a) * 11 * k, max(min(e) * 0.8, c[2] * (1 - 0.9 * k))])
        flat = np.array(e) * (np.array([1, 1, 1 - 0.6 * k]) if e[2] > 9 else 1)
        out.append((c2, m @ turn(0, r.uniform(-1.3, 1.3) * k), flat, f, pal))
    return out + scythe((8, 26, 40 - 37 * k), (0.9 * k + 0.1, 0.3, 1.02 - k), (0.2, 1, 0), (34 - 8 * k, 42 - 14 * k))


def eyes(pic, head, d8, soul=True):
    """Deux orbites sombres où brûle une flamme verte, cachées quand il est de dos."""
    ang = d8 * math.pi / 4
    c, s = math.cos(ang), math.sin(ang)
    for y in (-3.8, 3.8):
        x = head[0] + 8.4
        wx, wy = c * x - s * y, s * x + c * y
        facing = c * 0 + s * 1 + (0.32 if abs(s) < 0.2 else 0)                    # vers nous (sud = bas de l'écran)
        side = abs(s) < 0.2 and (y * c > 0) is False                             # de profil : un seul œil
        if facing < -0.1 or side:
            continue
        px, py = int(round(wx + bc.CELL / 2)), int(round(bc.TILT * wy - bc.UP * (head[1] - 0.5) + bc.GROUND))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1, 2):
                if 0 <= py + dy < bc.CELL and pic[py + dy, px + dx, 3]:
                    pic[py + dy, px + dx, :3] = (20, 24, 30)
        for dx, dy, col in ((0, 0, (190, 255, 200)), (0, 1, (70, 230, 130)), (-1, 0, (40, 170, 96)), (1, 0, (40, 170, 96))):
            pic[py + dy, px + dx, :3] = col


def shrine(state):
    out = [at((0, 0, 3), FLAT, (17, 17, 4), cone(1, 0.86, 8), STONE), at((0, 0, 9), FLAT, (12, 12, 4), cone(1, 0.8, 8), STONE)]
    for i in range(4):                                       # quatre griffes d'os qui tiennent le cristal
        a = math.pi / 4 + i * math.pi / 2
        c, s = math.cos(a), math.sin(a)
        if state == 3 and i in (0, 3):
            out.append(limb((13 * c, 13 * s, 7), (24 * c, 24 * s, 3), 2.6, 20 + i, BONE))
            continue
        out.append(limb((11 * c, 11 * s, 9), (15 * c, 15 * s, 25), 2.8, 20 + i, BONE))
        out.append(limb((15 * c, 15 * s, 25), (9 * c, 9 * s, 42), 2.2, 24 + i, BONE))
    out.append(at((14, 0, 11), FLAT, (4.4, 4.2, 4.4), rock(31, 40), BONE))          # un crâne au pied
    if state == 3:
        r = np.random.default_rng(8)
        for i in range(7):
            a = r.uniform(0, 6.28)
            d = r.uniform(4, 19)
            out.append(at((d * math.cos(a), d * math.sin(a), 11 if d < 10 else 3), turn(1, r.uniform(-1.5, 1.5)), (2.6, 2.6, 5), prism(), STONE))
        return out
    big = 1.06 if state == 1 else 1.0
    tip, low = prism(), prism()
    if state == 2:                                           # fendu : la moitié haute a glissé
        out.append(at((0, 0, 27), turn(0, math.pi), (8, 8, 13), low, SOUL))
        out.append(at((3.5, 3, 45), turn(0, 0.35), (7.2, 7.2, 11), tip, SOUL))
        out.append(at((-7, 6, 14), turn(1, 1.0), (2.6, 2.6, 5), tip, SOUL))
    else:
        out.append(at((0, 0, 28), turn(0, math.pi), (8.6 * big, 8.6 * big, 14), low, SOUL))
        out.append(at((0, 0, 48), FLAT, (8.6 * big, 8.6 * big, 17), tip, SOUL))
    return out


def save(sheet, path, colors):
    Image.fromarray(sheet).quantize(colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(path, optimize=True)


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent.parent / "client/public/sprites")
    bc.CELL, bc.GROUND, bc.GEM = CELL, GROUND, SOUL            # (l'âme et le cristal : toujours lumineux)
    poses = [body("idle"), *(body("walk", k / 4) for k in range(4)), body("raise"), body("sweep"), body("cast"),
             (heap(0.5), None), (heap(1.0), None)]
    sheet = np.zeros((8 * CELL, COLS * CELL, 4), np.uint8)
    for c, (parts, head) in enumerate(poses):
        for d in range(8):
            pic = bc.render(parts, d)
            if head:
                eyes(pic, head, d)
            sheet[d * CELL:(d + 1) * CELL, c * CELL:(c + 1) * CELL] = pic
    save(sheet, out / "Lich.png", 96)
    bc.CELL, bc.GROUND = 80, 68
    small = np.concatenate([bc.render(shrine(s), 2)[:, 8:72] for s in range(4)], axis=1)
    save(small, out / "Phylactery.png", 64)


if __name__ == "__main__":
    main()
