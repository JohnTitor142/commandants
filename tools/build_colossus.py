"""Dessine le Colosse de pierre (création originale du projet, CC0) -> client/public/sprites/Colossus.png.

Le géant est un petit modèle 3D de rochers à facettes (polyèdres convexes), rendu en pixel art : les 8 directions sortent
donc du MÊME modèle, et son dos (cristal bleu : le point faible) se voit exactement là où le serveur le place.
Cases de 120 px ; lignes = direction du serveur (0 est, 1 sud-est, 2 sud… 7 nord-est) ; colonnes : 0 repos, 1-4 marche,
5 poings levés (annonce), 6 poing planté dans le sol (coincé), 7-8 effondrement.

    python3 tools/build_colossus.py [dossier]        (Pillow et numpy)
"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

CELL, GROUND = 120, 94                 # taille d'une case ; ligne du sol (pieds)
COLS = 9
TILT = 0.52                            # part de la profondeur vue à l'écran (vue de trois quarts)
UP = math.sqrt(1 - TILT * TILT)
INK = (24, 22, 30)
ROCK = [(50, 47, 60), (78, 74, 86), (108, 104, 112), (140, 135, 136), (172, 166, 158), (206, 200, 184)]
DARK = [(38, 35, 48), (58, 55, 70), (82, 79, 92), (108, 105, 114), (134, 130, 134), (160, 155, 152)]
MOSS = [(30, 48, 40), (44, 68, 46), (64, 94, 52), (92, 124, 60), (126, 154, 74), (160, 182, 96)]
GEM = [(22, 60, 140), (30, 98, 196), (46, 148, 236), (92, 200, 252), (168, 236, 255), (240, 255, 255)]
LIGHT = np.array([-0.45, -0.35, 0.82])          # repère écran-monde : la lumière vient du haut à gauche, toujours
LIGHT = LIGHT / np.linalg.norm(LIGHT)


def rock(seed, n=22):
    """Normales et distances des faces d'un rocher (rayon ~1)."""
    r = np.random.default_rng(seed)
    v = r.normal(size=(n, 3))
    v /= np.linalg.norm(v, axis=1)[:, None]
    return np.r_[v, np.eye(3), -np.eye(3)], np.r_[r.uniform(0.78, 0.98, n), np.ones(6)]


def prism():
    """Cristal : six pans et une pointe, axe z."""
    a = np.arange(6) * math.pi / 3
    side = np.c_[np.cos(a), np.sin(a), np.zeros(6)]
    tip = np.c_[np.cos(a), np.sin(a), np.full(6, 0.75)] / 1.25
    return np.r_[side, tip, [[0, 0, -1]]], np.r_[np.full(6, 0.9), np.full(6, 0.72), [1.0]]


def turn(axis, ang):
    c, s = math.cos(ang), math.sin(ang)
    i, j = [(1, 2), (0, 2), (0, 1)][axis]
    m = np.eye(3)
    m[i, i] = m[j, j] = c
    m[i, j], m[j, i] = -s, s
    return m


def limb(a, b, r, seed, pal=ROCK):
    """Rocher allongé de A à B."""
    a, b = np.array(a, float), np.array(b, float)
    d = b - a
    ln = np.linalg.norm(d)
    w = d / ln
    u = np.cross(w, [0.3, 1, 0.1])
    u /= np.linalg.norm(u)
    return ((a + b) / 2, np.c_[u, np.cross(w, u), w], (r, r * 0.95, ln / 2 + r * 0.45), rock(seed), pal)


def body(pose, k=0.0):
    """Liste de (centre, rotation, demi-axes, facettes, palette). x = devant, y = sa droite, z = haut."""
    sw = math.sin(k * 2 * math.pi) if pose == "walk" else 0.0
    bob = abs(sw) * 1.6 if pose == "walk" else 0.0
    lean = {"raise": -3.0, "stuck": 9.0}.get(pose, 2.0)
    low = 7.0 if pose == "stuck" else 0.0
    out = []
    hip = 21 - low * 0.7 + bob
    for s, side in ((1, 1), (-1, -1)):                     # jambes
        st = sw * 8 * side + (7 * side if pose == "stuck" else 0)
        lift = max(0.0, sw * side) * 3
        out.append(limb((0, 9.5 * s, hip), (st * 0.8, 11 * s, 7 + lift), 6.8, 10 + s, DARK))
        out.append((np.array([st + 2.5, 11.5 * s, 4 + lift]), np.eye(3), (9.5, 7.5, 5.5), rock(20 + s), ROCK))
    top = 42 - low + bob
    out.append((np.array([lean * 0.3, 0, hip + 3]), np.eye(3), (10, 13, 8), rock(3), DARK))
    out.append((np.array([lean, 0, top]), turn(1, 0.12 + low * 0.03), (14.5, 19, 16.5), rock(4, 30), ROCK))
    out.append((np.array([lean + 5, 0, top + 1.5]), np.eye(3), (11, 12, 10), rock(41, 18), ROCK))
    out.append((np.array([lean + 10, 0, top + 14 - low * 0.3]), turn(1, 0.1), (7.6, 7.2, 7.4), rock(5, 16), ROCK))  # tête
    sh = top + 8
    fists = {"raise": ((13, 20, 80), (13, -20, 80)), "stuck": ((34, 7, 6), (-2, -29, 15))}.get(pose)
    for i, s in enumerate((1, -1)):                         # bras
        a = np.array([lean, 21.0 * s, sh])
        if fists:
            f = np.array(fists[i], float)
        else:
            f = np.array([5 - sw * 11 * s, 28 * s, 14 + bob + max(0, -sw * s) * 3])
        elbow = (a + f) / 2 + np.array([-3.0 if not fists else 1.0, 5.0 * s, 0])
        out.append(limb(a, elbow, 6.6, 30 + s, DARK))
        out.append(limb(elbow, f, 7.6, 34 + s))
        out.append((f, turn(2, 0.4 * s), (10.5, 9.5, 9.5), rock(38 + s, 18), ROCK))
        out.append((a + np.array([0, 1.0 * s, 4]), np.eye(3), (10.5, 9.5, 8.5), rock(44 + s, 18), ROCK))      # épaule
        out.append((a + np.array([-1, 1.0 * s, 9.2]), np.eye(3), (7.5, 6.6, 4.2), rock(48 + s, 14), MOSS))
    gem = prism()
    for y, z, r, ln, ty, tx in ((0, 5, 7.6, 21, 0.0, -0.62), (9, 2, 5.2, 15, 0.45, -0.75), (-9, 1, 5.4, 16, -0.5, -0.72),
                                (4, -8, 4.4, 11, 0.25, -1.3), (-5, -9, 3.8, 9, -0.3, -1.35)):     # cristaux du dos
        m = turn(0, -ty) @ turn(1, -tx)
        c = np.array([lean - 12, y, top + z]) + m @ np.array([0, 0, ln * 0.45])
        out.append((c, m, (r, r, ln), gem, GEM))
    return out


def crumble(parts, k):
    """Effondrement : chaque rocher tombe et s'écarte."""
    r = np.random.default_rng(9)
    out = []
    for c, m, e, f, pal in parts:
        a = r.uniform(0, 2 * math.pi)
        c2 = np.array([c[0] * (1 - 0.35 * k) + math.cos(a) * 9 * k, c[1] * (1 - 0.1 * k) + math.sin(a) * 9 * k,
                       max(min(e) * 0.7, c[2] * (1 - 0.87 * k))])
        out.append((c2, m @ turn(0, r.uniform(-1, 1) * k), e, f, pal))
    return out


def render(parts, d8, eyes=None):
    ang = d8 * math.pi / 4
    c, s = math.cos(ang), math.sin(ang)
    spin = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])       # modèle -> monde (x est, y sud, z haut)
    gx, gy = np.meshgrid(np.arange(CELL) + 0.5 - CELL / 2, np.arange(CELL) + 0.5 - GROUND)
    # écran y = TILT * Y - UP * Z ; rayon vers la scène : (0, -UP, -TILT)
    org = np.stack([gx, gy * TILT, -gy * UP], -1) + np.array([0, UP, TILT]) * 200
    ray = -np.array([0, UP, TILT])
    depth, idx = np.full((CELL, CELL), np.inf), np.full((CELL, CELL), -1)
    rgb = np.zeros((CELL, CELL, 3), np.uint8)
    lum = np.zeros((CELL, CELL))
    for n, (pos, m, e, (nrm, off), pal) in enumerate(parts):
        inv = np.diag(1 / np.array(e, float)) @ m.T @ spin.T
        at, r = spin @ pos, 1.8 * max(e) + 1                    # carré de l'image où ce volume peut tomber
        px, py = at[0] + CELL / 2, TILT * at[1] - UP * at[2] + GROUND
        box = np.s_[max(0, int(py - r)):max(0, int(py + r) + 2), max(0, int(px - r)):max(0, int(px + r) + 2)]
        o = (org[box] - at) @ inv.T
        d = inv @ ray
        den, num = nrm @ d, off - o @ nrm.T
        with np.errstate(divide="ignore", invalid="ignore"):
            t = num / den
        tin = np.where(den < -1e-9, t, -np.inf)
        near, face = tin.max(-1), tin.argmax(-1)
        farr = np.where(den > 1e-9, t, np.inf).min(-1)
        hit = (near <= farr) & (near < depth[box])
        world = (inv.T @ nrm.T).T
        world /= np.linalg.norm(world, axis=1)[:, None]
        shade = 0.5 + 0.5 * (world @ LIGHT)
        depth[box][hit], idx[box][hit] = near[hit], n
        z = org[box][..., 2] + ray[2] * near
        v = shade[face] * 5.2 + (0.5 if pal is GEM else np.clip((z - 34) / 60, -0.45, 0.4))     # le bas, plus sombre
        lum[box][hit] = v[hit]
        p = np.array(pal)
        rgb[box][hit] = p[np.clip(np.round(v[hit]).astype(int), 0, 5)]
    full = idx >= 0
    pic = np.zeros((CELL, CELL, 4), np.uint8)
    pic[full, :3], pic[full, 3] = rgb[full], 255
    # Arêtes sombres entre deux rochers éloignés en profondeur, puis contour
    for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
        o = np.roll(depth, (-dy, -dx), (0, 1))
        cut = full & np.isfinite(o) & (depth > o + 3.2)
        pic[cut, :3] = (pic[cut, :3] * 0.62).astype(np.uint8)
    pad = np.zeros_like(full)
    for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0)):
        pad |= np.roll(np.pad(full, 1), (dy, dx), (0, 1))[1:-1, 1:-1]
    pic[pad & ~full] = (*INK, 255)
    if eyes is not None:                                        # deux yeux braisés, cachés quand il est de dos
        for y in (-3.1, 3.1):
            w = spin @ (eyes + np.array([0, y, 0]))
            px, py = int(w[0] + CELL / 2), int(TILT * w[1] - UP * w[2] + GROUND)
            dist = 200 - (w[1] * UP + w[2] * TILT)
            if dist <= depth[py, px] + 2.6:
                pic[py, px] = pic[py, px + 1] = (255, 196, 92, 255)
                pic[py + 1, px] = pic[py + 1, px + 1] = (232, 110, 40, 255)
    return pic


def frames():
    yield body("idle"), (18.5, 57.5)
    for k in range(4):
        yield body("walk", k / 4 + 0.125), (18.5, 57.5 + 1.1)
    yield body("raise"), (13.5, 57.5)
    yield body("stuck"), (25.5, 48.5)
    yield crumble(body("stuck"), 0.5), None
    yield crumble(body("stuck"), 1.0), None


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent.parent / "client/public/sprites")
    sheet = np.zeros((8 * CELL, COLS * CELL, 4), np.uint8)
    for c, (parts, eye) in enumerate(frames()):
        for d in range(8):
            pic = render(parts, d, None if eye is None else np.array([eye[0], 0, eye[1]]))
            sheet[d * CELL:(d + 1) * CELL, c * CELL:(c + 1) * CELL] = pic
    im = Image.fromarray(sheet).quantize(64, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    im.save(out / "Colossus.png", optimize=True)
    return sheet


if __name__ == "__main__":
    main()
