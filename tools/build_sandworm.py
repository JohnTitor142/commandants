"""Dessine le Ver des sables (création originale du projet, CC0) -> client/public/sprites/Sandworm.png.

Comme le Colosse, c'est un petit modèle 3D rendu en pixel art : anneaux de chair et plaques de carapace enfilés sur une
courbe, gueule ronde à trois rangs de dents. Les 8 directions sortent du même modèle.
Cases de 128 px ; lignes = direction du serveur (0 est, 1 sud-est, 2 sud… 7 nord-est) ; colonnes : 0-3 dehors (il ondule),
4 il se cabre (acide en gorge), 5 il crache, 6-8 sortie de terre (à l'envers : il replonge), 9-10 mort, 11-14 bosse de terre
(sous le sol, il avance), 15 trou refermé.

    python3 tools/build_sandworm.py [dossier]        (Pillow et numpy)
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

CELL, GROUND = 128, 100
COLS = 16
TILT = 0.52
UP = math.sqrt(1 - TILT * TILT)
INK = (30, 18, 26)
FLESH = [(74, 34, 44), (112, 50, 54), (152, 74, 64), (190, 106, 80), (220, 146, 104), (240, 188, 138)]
PLATE = [(44, 32, 48), (70, 52, 66), (102, 78, 84), (138, 110, 104), (176, 148, 126), (214, 190, 156)]
BELLY = [(120, 74, 62), (156, 104, 78), (190, 138, 98), (216, 172, 124), (236, 204, 154), (248, 230, 188)]
MAW = [(30, 8, 20), (52, 12, 28), (84, 20, 36), (120, 32, 44), (150, 48, 54), (176, 66, 64)]
TOOTH = [(120, 104, 96), (164, 148, 130), (204, 190, 166), (230, 220, 196), (246, 240, 222), (255, 252, 240)]
ACID = [(50, 96, 24), (84, 148, 32), (128, 196, 44), (172, 232, 70), (212, 250, 120), (242, 255, 190)]
DIRT = [(58, 38, 30), (84, 56, 40), (112, 78, 52), (140, 102, 66), (166, 126, 82), (190, 152, 102)]
LIGHT = np.array([-0.45, -0.35, 0.82])
LIGHT = LIGHT / np.linalg.norm(LIGHT)


def frame(w):
    """Repère dont le 3e axe est `w` ; le 1er reste dans le plan vertical (dos de l'anneau)."""
    w = w / np.linalg.norm(w)
    v = np.cross(w, [0, 1.0, 0]) if abs(w[1]) < 0.95 else np.cross(w, [1.0, 0, 0])
    v /= np.linalg.norm(v)
    return np.c_[v, np.cross(w, v), w]


def spine(pose, k=0.0):
    """Points de l'échine, du sol à la gueule : x devant, y droite, z haut."""
    s = math.sin(k * 2 * math.pi)
    c = math.cos(k * 2 * math.pi)
    ctrl = {
        "idle": [(-6, 0, -8), (-20, 3 * s, 22), (-16, 5 * s, 58 + 1.5 * c), (8, 5 * s, 78 + 2 * c), (33, 2 * s, 68 + 2 * c)],
        "rear": [(-6, 0, -8), (-19, 0, 24), (-27, 0, 58), (-16, 0, 84), (8, 0, 88)],
        "spit": [(-6, 0, -8), (-17, 0, 20), (-9, 0, 50), (16, 0, 58), (42, 0, 44)],
        "up1": [(-2, 0, -18), (-2, 0, -10), (-1, 0, 0), (1, 0, 10), (2, 0, 20)],
        "up2": [(-4, 0, -10), (-8, 0, 8), (-9, 0, 24), (-4, 0, 42), (4, 0, 56)],
        "up3": [(-5, 0, -8), (-15, 0, 18), (-18, 0, 48), (-6, 0, 74), (12, 0, 84)],
        "die1": [(-6, 0, -8), (-10, 0, 16), (0, -3, 32), (16, -6, 32), (27, -8, 18)],
        "die2": [(-6, 0, -9), (0, 3, 7), (12, 3, 8), (22, -5, 8), (24, -20, 8)],
    }[pose]
    p = np.array(ctrl, float)
    t = np.linspace(0, 1, 60)
    b = [math.comb(4, i) * t ** i * (1 - t) ** (4 - i) for i in range(5)]
    path = sum(b[i][:, None] * p[i] for i in range(5))
    # la courbe de Bézier passe loin de ses points : on la tire vers une ligne brisée lissée
    seg = np.interp(t * 4, range(5), p[:, 0]), np.interp(t * 4, range(5), p[:, 1]), np.interp(t * 4, range(5), p[:, 2])
    return 0.45 * path + 0.55 * np.stack(seg, -1)


def worm(pose, k=0.0):
    """[(centre, repère, demi-axes, palette, genre)] : ellipsoïdes."""
    path = spine(pose, k)
    out = []
    step = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    n = max(4, int(step[-1] / 7.5))
    at = np.linspace(0, step[-1], n)
    pts = np.stack([np.interp(at, step, path[:, i]) for i in range(3)], -1)
    for i in range(n):
        u = i / (n - 1)
        d = pts[min(n - 1, i + 1)] - pts[max(0, i - 1)]
        m = frame(d)
        r = 17.5 - 3.5 * u + (2.2 if i % 2 else 0) + (1.5 if u > 0.86 else 0)
        out.append((pts[i], m, (r, r, 6.6), FLESH, "ring"))
        if i % 2 and u < 0.93:                                   # plaque dorsale : sur le dos, côté opposé au ventre
            back = m[:, 0] * (1 if m[2, 0] >= 0 or pose.startswith("up") else -1)
            if pose not in ("die2",):
                back = m[:, 0] if np.dot(m[:, 0], [-1, 0, 0.6]) > 0 else -m[:, 0]
            out.append((pts[i] + back * (r * 0.42), m, (r * 0.78, r * 0.92, 6.0), PLATE, "plate"))
            tip = pts[i] + back * (r * 1.12)
            out.append((tip, frame(back + np.array([0, 0, 0.15])), (2.6, 2.6, 7.5), TOOTH, "spike"))
    # Tête : bourrelet, gueule ouverte, dents
    d = pts[-1] - pts[-3]
    d /= np.linalg.norm(d)
    m = frame(d)
    gape = {"spit": 1.15, "rear": 0.8, "die2": 0.75}.get(pose, 1.0)
    head = pts[-1] + d * 5
    out.append((head, m, (16.5 * gape, 16.5 * gape, 7.5), PLATE, "lip"))
    out.append((head + d * 5.4, m, (12.6 * gape, 12.6 * gape, 3.6), MAW, "maw"))
    if pose in ("rear", "spit"):
        out.append((head + d * 7, m, (6.5, 6.5, 4.4), ACID, "acid"))
    for ring, (cnt, rad, ln, tilt) in enumerate(((12, 13.8, 5.2, 0.45), (8, 8.6, 4.4, 0.8))):
        for j in range(cnt):
            a = 2 * math.pi * (j + 0.5 * ring) / cnt
            side = m[:, 0] * math.cos(a) + m[:, 1] * math.sin(a)
            axis = d - side * tilt
            base = head + d * (5.2 + ring) + side * rad * gape
            out.append((base + axis * ln * 0.45, frame(axis), (2.3 - 0.4 * ring, 2.3 - 0.4 * ring, ln), TOOTH, "tooth"))
    return out


def crater(size=1.0, seed=3):
    """Mottes de terre autour du trou."""
    r = np.random.default_rng(seed)
    out = []
    for i in range(22):
        a = 2 * math.pi * i / 22 + r.uniform(-0.1, 0.1)
        d = r.uniform(22, 28) * size
        e = r.uniform(4, 8, 3) * (0.6 + 0.4 * size)
        out.append((np.array([math.cos(a) * d - 5, math.sin(a) * d, 0.5]), frame(r.normal(size=3)), tuple(e), DIRT, "dirt"))
    return out


def mound(k):
    """Bosse de terre qui avance : mottes soulevées à l'avant, qui retombent et s'écartent dans son sillage."""
    r = np.random.default_rng(11)
    out = [(np.array([2, 0, -3]), np.eye(3), (22, 16, 9), DIRT, "crack"),
           (np.array([-16, 0, -4]), np.eye(3), (20, 9, 6), DIRT, "crack")]
    n = 110
    for i in range(n):
        u = (i / n + k) % 1                                      # 0 = devant, 1 = bout du sillage
        across, big, e, m = r.uniform(-1, 1), r.uniform(0.7, 1.15), r.uniform(0.7, 1.15, 3), frame(r.normal(size=3))
        if u > 0.6 and i % 3 == 0:
            continue
        x = 25 - 74 * u
        side = across * (19 * math.sqrt(max(0.0, 1 - ((x - 2) / 25) ** 2)) if x > 2 else 19 - 9 * (2 - x) / 51)
        high = 10 * max(0.0, 1 - ((x - 2) / 30) ** 2) * max(0.0, 1 - (side / 21) ** 2)
        out.append((np.array([x, side, high - 0.5]), m, tuple((6.6 - 4.2 * u) * big * e * [1, 1, 0.7]), DIRT, "dirt"))
    return out


def closed():
    return [(c * np.array([0.7, 0.7, 1]), m, tuple(0.8 * np.array(e)), p, g) for c, m, e, p, g in crater(0.85, 5)] + [
        (np.array([-5, 0, -4]), np.eye(3), (22, 20, 7), DIRT, "dirt")]


def render(parts, d8, hole=0.0):
    ang = d8 * math.pi / 4
    c, s = math.cos(ang), math.sin(ang)
    spin = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])
    gx, gy = np.meshgrid(np.arange(CELL) + 0.5 - CELL / 2, np.arange(CELL) + 0.5 - GROUND)
    org = np.stack([gx, gy * TILT, -gy * UP], -1) + np.array([0, UP, TILT]) * 200
    ray = -np.array([0, UP, TILT])
    pic = np.zeros((CELL, CELL, 4), np.uint8)
    ground = 200 + gy * 0                                        # distance du sol le long du rayon (z = 0)
    ground = org[..., 2] / TILT
    if hole:                                                     # le trou, plat et sombre
        wx, wy = org[..., 0], org[..., 1] - UP * ground
        cx, cy = spin @ np.array([-5.0, 0, 0]) @ np.eye(3)[:, 0], (spin @ np.array([-5.0, 0, 0]))[1]
        rr = np.hypot(wx - cx, wy - cy)
        pic[rr < 25 * hole] = (46, 28, 26, 255)
        pic[rr < 20 * hole] = (26, 14, 18, 255)
    depth = np.full((CELL, CELL), np.inf)
    rgb = np.zeros((CELL, CELL, 3), np.uint8)
    for pos, m, e, pal, kind in parts:
        inv = np.diag(1 / np.array(e, float)) @ m.T @ spin.T
        o = (org - spin @ pos) @ inv.T
        d = inv @ ray
        A, B, C = d @ d, o @ d, (o * o).sum(-1) - 1
        disc = B * B - A * C
        with np.errstate(invalid="ignore"):
            t = (-B - np.sqrt(disc)) / A
        hit = (disc > 0) & (t < depth) & ((t < ground + 0.5) | (kind in ("dirt", "crack")))      # rien ne se voit sous le sol
        if not hit.any():
            continue
        p = o[hit] + d * t[hit][:, None]
        nrm = p @ inv
        nrm /= np.linalg.norm(nrm, axis=1)[:, None]
        z = org[..., 2][hit] + ray[2] * t[hit]
        v = (0.5 + 0.5 * nrm @ LIGHT) * 5.4 - 0.4 + np.clip((z - 30) / 70, -0.5, 0.35)
        if kind == "ring":                                       # pli sombre entre deux anneaux
            v -= 1.3 * np.clip(np.abs(p[:, 2]) - 0.45, 0, 1) * 1.6
        if kind == "maw":                                        # le fond de la gorge est noir
            v = np.clip(4.2 * np.hypot(p[:, 0], p[:, 1]) - 0.4, 0, 5)
        if kind == "crack":                                      # la terre ouverte entre les mottes
            v = v * 0 + 0.3
        if kind == "acid":
            v += 1.2
        col = np.array(pal)[np.clip(np.round(v).astype(int), 0, 5)]
        if kind == "ring":                                       # ventre clair
            under = nrm @ (spin @ np.array([0.75, 0, -0.65])) > 0.45
            col[under] = np.array(BELLY)[np.clip(np.round(v[under]).astype(int), 0, 5)]
        depth[hit] = t[hit]
        rgb[hit] = col
    full = np.isfinite(depth)
    pic[full, :3], pic[full, 3] = rgb[full], 255
    for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
        o = np.roll(depth, (-dy, -dx), (0, 1))
        cut = full & np.isfinite(o) & (depth > o + 4.0)
        pic[cut, :3] = (pic[cut, :3] * 0.6).astype(np.uint8)
    solid = pic[..., 3] > 0
    pad = np.zeros_like(solid)
    for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
        pad |= np.roll(np.pad(solid, 1), (dy, dx), (0, 1))[1:-1, 1:-1]
    pic[pad & ~solid] = (*INK, 255)
    return pic


def frames():
    ring = crater()
    for k in range(4):
        yield worm("idle", k / 4) + ring, 1.0
    yield worm("rear") + ring, 1.0
    yield worm("spit") + ring, 1.0
    yield worm("up1") + crater(0.8), 0.8
    yield worm("up2") + ring, 1.0
    yield worm("up3") + ring, 1.0
    yield worm("die1") + ring, 1.0
    yield worm("die2") + ring, 1.0
    for k in range(4):
        yield mound(k / 4), 0.0
    yield closed(), 0.0


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent.parent / "client/public/sprites")
    sheet = np.zeros((8 * CELL, COLS * CELL, 4), np.uint8)
    for c, (parts, hole) in enumerate(frames()):
        for d in range(8):
            sheet[d * CELL:(d + 1) * CELL, c * CELL:(c + 1) * CELL] = render(parts, d, hole)
    im = Image.fromarray(sheet).quantize(80, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    im.save(out / "Sandworm.png", optimize=True)
    return sheet


if __name__ == "__main__":
    main()
