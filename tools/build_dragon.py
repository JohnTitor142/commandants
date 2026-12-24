"""Dessine le Dragon de cendre (création originale du projet, CC0) -> client/public/sprites/AshDragon.png.
Même méthode que le Colosse (build_colossus.py : un petit modèle 3D de volumes convexes rendu en pixel art).

Cases de 208 px ; lignes = direction du serveur (0 est, 2 sud…) ; colonnes : 0 repos, 1-4 marche, 5 il inspire
(annonce du souffle), 6 il souffle, 7 queue armée, 8 queue lancée, 9-12 battement d'ailes, 13 passage en piqué,
14-15 il s'écroule.

    python3 tools/build_dragon.py [dossier]        (Pillow et numpy)
"""
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")            # (un processus par colonne suffit)

import build_colossus as bc
import numpy as np
from build_colossus import limb, prism, rock, turn
from PIL import Image

CELL, GROUND, COLS = 208, 142, 16
ASH = [(26, 24, 30), (42, 38, 46), (62, 56, 62), (88, 80, 82), (120, 110, 106), (158, 146, 136)]
DARK = [(18, 16, 22), (30, 26, 34), (46, 40, 48), (64, 56, 62), (86, 76, 78), (112, 100, 98)]
SKIN = [(38, 12, 20), (62, 18, 24), (92, 28, 26), (122, 40, 28), (152, 58, 34), (188, 88, 46)]
HORN = [(66, 56, 52), (104, 90, 78), (146, 130, 108), (186, 170, 140), (216, 202, 172), (240, 230, 204)]
EMBER = [(160, 40, 14), (214, 70, 18), (246, 118, 28), (255, 168, 52), (255, 214, 104), (255, 246, 196)]
FLAT = np.eye(3)


def at(p, m, e, f, pal):
    return np.array(p, float), m, e, f, pal


def plate(a, b, c, pal, th=0.9):
    """Triangle mince (membrane d'aile)."""
    p = np.array([a, b, c], float)
    mid = p.mean(0)
    n = np.cross(p[1] - p[0], p[2] - p[0])
    n /= np.linalg.norm(n) + 1e-9
    nrm, off = [n, -n], [th, th]
    for i in range(3):
        q, w = p[i], p[(i + 1) % 3] - p[i]
        out = np.cross(w, n)
        out /= np.linalg.norm(out) + 1e-9
        if out @ (mid - q) > 0:
            out = -out
        nrm.append(out)
        off.append(out @ (q - mid))
    size = float(np.linalg.norm(p - mid, axis=1).max())
    return mid, FLAT, (size, size, size), (np.array(nrm), np.array(off) / size), pal


def chain(pts, radii, seed, pal, spikes=0.0):
    """Suite de rochers le long d'une ligne (cou, queue), avec des épines dorsales."""
    out = []
    for i, (a, b) in enumerate(zip(pts, pts[1:], strict=False)):
        out.append(limb(a, b, radii[i], seed + i, pal))
        if spikes:
            m = (np.array(a, float) + np.array(b, float)) / 2
            r = radii[i]
            out.append(at(m + [0, 0, r * 0.95], turn(1, -0.5), (1.7, 1.4, spikes * r), prism(), HORN))
    return out


def wing(s, root, elbow, wrist, tips):
    """Aile : bras, trois doigts et la membrane tendue entre eux, jusqu'au flanc."""
    f = np.array([1, s, 1])
    root, elbow, wrist = (np.array(v, float) * f for v in (root, elbow, wrist))
    tips = [np.array(t, float) * f for t in tips]
    out = [limb(root, elbow, 4.2, 60, ASH), limb(elbow, wrist, 3.2, 62, ASH)]
    out.append(at(wrist + np.array([2, 0, 3]), turn(1, 0.5), (1.6, 1.6, 6), prism(), HORN))
    for t in tips:
        out.append(limb(wrist, t, 1.5, 64, DARK))
    flank = root + np.array([-24, 0, -3])
    ribs = [*tips, flank]
    for a, b in zip(ribs, ribs[1:], strict=False):
        low = (a + b) / 2 * 0.72 + wrist * 0.28                 # bord festonné
        out += [plate(wrist, a, low, SKIN), plate(wrist, low, b, SKIN)]
    out += [plate(elbow, wrist, flank, SKIN), plate(root, elbow, flank, SKIN)]
    return out


def body(pose="idle", k=0.0):
    ph = 2 * math.pi * k
    walk, fly = pose == "walk", pose in ("fly", "dive")
    sway = math.sin(ph)
    up = 10.0 if fly else (1.2 * abs(sway) if walk else 0.0)
    if pose == "fly":
        up += 4 * math.cos(ph)
    z = 30.0 + up
    out = [at((2, 0, z), turn(1, -0.06), (25, 14.5, 14), rock(3, 34), ASH), at((17, 0, z + 2), FLAT, (14, 13, 13.5), rock(4, 28), ASH),
           at((-19, 0, z - 2), FLAT, (14, 11.5, 11.5), rock(5, 26), ASH), at((6, 0, z - 7), FLAT, (20, 9.5, 8.5), rock(6, 20), SKIN)]
    for i, (x, y, dz) in enumerate(((20, 11.5, 0), (8, 13.6, 2), (-6, 13.2, -1), (-19, 10.4, 1))):       # braises entre les écailles
        for s in (1, -1):
            out.append(at((x, y * s, z + dz), turn(0, 0.5 * s), (4.4, 1.8, 2.2), rock(30 + i), EMBER))
    for i in range(6):
        out.append(at((22 - 9 * i, 0, z + 14.5 - abs(i - 2) * 0.9), turn(1, -0.55), (2.6, 1.7, 7.5), prism(), HORN))
    # Pattes
    for i, (x, y) in enumerate(((17, 13), (-17, 12))):
        for s in (1, -1):
            hip = np.array([x, y * s, z - 4])
            if fly:
                foot = np.array([x - 13, (y - 1) * s, z - 17])
                knee = np.array([x - 2, (y + 3) * s, z - 14])
            else:
                st = sway * 9 * (1 if (i == 0) == (s > 0) else -1) if walk else (3 if i == 0 else 0)
                foot = np.array([x + 2 + st, (y + 5) * s, 3.5 + max(0, st) * 0.25 * walk])
                knee = np.array([x - 4 + st * 0.4, (y + 5) * s, 16])
            out += [limb(hip, knee, 7.0 if i else 6.2, 40 + i, ASH), limb(knee, foot, 4.3, 42 + i, DARK),
                    at(foot + np.array([2.5, 0, 0]), FLAT, (6.5, 5, 3.6), rock(44), ASH)]
            for c in (-3, 0, 3):
                out.append(limb(foot + np.array([6, c, -0.5]), foot + np.array([11, c * 1.3, -2.4]), 1.3, 46, HORN))
    # Cou et tête
    nod = 1.6 * sway if walk else 0
    heads = {"inhale": ((22, z + 9), (24, z + 27), (22, z + 42), (30, z + 50)), "breath": ((29, z + 5), (42, z + 6), (53, z + 1), (63, z - 6)),
             "fly": ((29, z + 5), (41, z + 9), (52, z + 10), (62, z + 7)), "dive": ((30, z + 2), (43, z + 1), (55, z - 3), (65, z - 9))}
    n = heads.get(pose, ((28, z + 8), (36, z + 19), (44, z + 28 + nod), (55, z + 28 + nod)))
    bend = {"tail1": -9, "tail2": 9}.get(pose, 0)
    pts = [np.array([x, bend * i / 3, h]) for i, (x, h) in enumerate(n)]
    out += chain([(18, 0, z + 5), *pts], (9.2, 7.8, 6.6, 6.0), 50, ASH, 0.75)
    hd = pts[-1]
    tilt = {"inhale": -0.55, "breath": 0.42, "dive": 0.3}.get(pose, 0.12)
    m = turn(1, tilt)
    jaw = {"inhale": 0.25, "breath": 0.7, "dive": 0.6}.get(pose, 0.12)

    def h(x, y, dz):
        return hd + m @ np.array([x, y, dz], float)

    out += [at(h(2, 0, 1), m, (9.5, 7.6, 6.6), rock(70, 26), ASH), at(h(13, 0, -0.2), m, (9.5, 5.2, 4.0), rock(71, 22), ASH)]
    mj = turn(1, tilt + jaw)
    out.append(at(h(3, 0, -4.4) + mj @ np.array([8.5, 0, 0]), mj, (9.6, 4.6, 2.3), rock(72, 20), DARK))
    if pose in ("breath", "dive"):
        out.append(at(h(12, 0, -4.8), m, (6.5, 3.4, 3.0), rock(73), EMBER))
    for s in (1, -1):
        out += [limb(h(-3, 4.5 * s, 4.5), h(-16, 9 * s, 11), 2.5, 74, HORN), limb(h(-16, 9 * s, 11), h(-25, 8 * s, 9.5), 1.5, 75, HORN),
                limb(h(-3, 6.5 * s, -1), h(-13, 11 * s, -3), 1.7, 76, HORN), at(h(7.2, 5.2 * s, 2.6), m, (2.4, 1.5, 1.7), rock(78), EMBER),
                at(h(20, 2.6 * s, 2.2), m, (1.5, 1.2, 1.5), rock(79), EMBER)]
    # Queue
    swing = {"tail1": 1.0, "tail2": -1.0}.get(pose, 0.0)
    tail = [np.array([-26, 0, z - 1])]
    ang = 0.0
    for i in range(6):
        ang += swing * 0.27 + (0.16 * math.sin(ph - i * 0.8) if walk or fly else 0.09 * math.sin(i * 1.1))
        drop = -1.0 if fly else -(z - 8) / 6
        lift = 3.0 * abs(swing) if i > 2 else 0
        tail.append(tail[-1] + np.array([-11.5 * math.cos(ang), 11.5 * math.sin(ang), drop + lift]))
    out += chain(tail, (9.0, 7.6, 6.2, 5.0, 4.0, 3.2), 80, ASH, 0.9)
    e = tail[-1]
    out += [at(e + np.array([-3, 0, 0]), FLAT, (6, 6, 4.5), rock(88), EMBER)]
    for a in range(5):
        c = 2 * math.pi * a / 5
        out.append(limb(e, e + np.array([-7 - 4 * math.cos(c * 2), 10 * math.cos(c), 8 * math.sin(c)]), 1.7, 90 + a, HORN))
    # Ailes
    for s in (1, -1):
        root = (8, 9, z + 10)
        if pose == "fly":
            b = math.cos(ph)                                  # 1 : ailes hautes, -1 : ailes basses
            lag = math.cos(ph - 0.7)
            el = (17, 36, z + 14 + 20 * b)
            wr = (14, 62, z + 13 + 28 * b + 6 * lag)
            tips = [(4, 93, z + 8 + 20 * b + 20 * lag), (-22, 82, z + 6 + 14 * b + 18 * lag), (-38, 56, z + 4 + 8 * b + 14 * lag)]
        elif pose == "dive":
            el, wr = (10, 30, z + 20), (-8, 55, z + 22)
            tips = [(-52, 80, z + 17), (-60, 56, z + 13), (-56, 34, z + 8)]
        elif pose in ("inhale", "breath", "tail1", "tail2"):    # à demi ouvertes : il s'impose
            el, wr = (4, 25, z + 34), (12, 45, z + 45)
            tips = [(-14, 74, z + 30), (-32, 58, z + 14), (-36, 34, z + 4)]
        else:                                                  # repliées
            lift = 1.5 * sway if walk else 0
            el, wr = (-4, 21, z + 28 + lift), (14, 25, z + 33 + lift)
            tips = [(-52, 27, z + 13 + lift), (-46, 25, z + 6), (-34, 22, z + 1)]
        out += wing(s, root, el, wr, tips)
    return out


def fall(k):
    """Il s'écroule : tout s'affaisse, les ailes s'étalent au sol, les braises s'éteignent."""
    r = np.random.default_rng(2)
    out = []
    for c, m, e, f, pal in body("inhale" if k < 1 else "tail1"):
        if pal is EMBER and k == 1.0:
            pal = SKIN
        thin = pal is SKIN and len(f[1]) == 5
        c2 = np.array([c[0] - 4 * k, c[1] * (1 + 0.25 * k), max(3.0 if not thin else 1.5, c[2] * (1 - 0.8 * k))])
        if thin:                                              # membrane : aplatie
            sq = np.diag([1, 1 + 0.25 * k, 1 - 0.8 * k])
            n = f[0] @ np.linalg.inv(sq)
            ln = np.linalg.norm(n, axis=1)
            out.append((c2, m, e, (n / ln[:, None], np.maximum(f[1] / ln, 0.7 / e[0])), pal))
        else:
            out.append((c2, m @ turn(0, r.uniform(-0.4, 0.4) * k), tuple(np.array(e) * np.array([1, 1, 1 - 0.25 * k])), f, pal))
    return out


def poses():
    return [body(), *(body("walk", k / 4 + 0.125) for k in range(4)), body("inhale"), body("breath"), body("tail1"), body("tail2"),
            *(body("fly", k / 4) for k in range(4)), body("dive"), fall(0.5), fall(1.0)]


def column(parts):
    bc.CELL, bc.GROUND, bc.GEM = CELL, GROUND, EMBER              # (les braises : toujours lumineuses)
    return np.concatenate([bc.render(parts, d) for d in range(8)])


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent.parent / "client/public/sprites")
    with ProcessPoolExecutor(3) as pool:
        sheet = np.concatenate(list(pool.map(column_of, range(COLS))), axis=1)
    im = Image.fromarray(sheet).quantize(96, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    im.save(out / "AshDragon.png", optimize=True)


def column_of(i):
    return column(poses()[i])


if __name__ == "__main__":
    main()
