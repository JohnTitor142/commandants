"""Dessine le héros Drake en pixel art (création originale du projet, CC0) -> client/public/sprites/Drake.png et
DrakeAlt.png. Un petit modèle 3D (boules pour le corps, triangles pour les ailes) est projeté en vue 3/4 dans les 8
directions, puis réduit à quelques tons avec un contour noir : les 8 directions et le battement d'ailes sont cohérents.

Cases de CELL px. Lignes = orientation du serveur (d8 : 0 = droite, 2 = bas, 4 = gauche, 6 = haut). Colonnes : 0-5 vol,
6-7 gueule ouverte (attaque, boule de feu, cri), 8-9 tête vers le ciel (artillerie volcanique). Les deux fichiers ne
diffèrent que par la voilure, que le client repeint à la couleur du commandant (heroes/drakefx.js).

    python tools/build_drake.py            (demande Pillow et numpy)
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "client" / "public" / "sprites"
CELL, SS = 80, 4                   # case ; suréchantillonnage
FLAPS, COLS = 6, 10
UP, DOWN = 0.62, 0.78              # projection : hauteur et profondeur à l'écran
OUTLINE = (18, 14, 20)
# Matière -> tons du plus sombre au plus clair
TONES = {
    "body": [(38, 34, 48), (58, 52, 70), (82, 74, 96), (112, 102, 126)],
    "belly": [(120, 62, 30), (170, 92, 40), (212, 132, 62), (236, 170, 96)],
    "horn": [(150, 132, 104), (190, 172, 138), (226, 212, 180), (248, 240, 218)],
    "ember": [(214, 70, 20), (250, 120, 30), (255, 176, 60), (255, 230, 140)],
    "bone": [(46, 40, 56), (66, 58, 80), (92, 82, 106), (120, 110, 134)],
    "wing": [(30, 58, 132), (44, 84, 176), (62, 112, 214), (96, 146, 236)],
}
WING_ALT = [(132, 30, 30), (176, 44, 44), (214, 62, 62), (236, 96, 96)]
LIGHT = np.array([-0.35, -0.45, 0.82]) / np.linalg.norm([-0.35, -0.45, 0.82])
MATS = list(TONES)


def model(phase: float, pose: str):
    """(boules, triangles) dans le repère du dragon : x vers l'avant, y sur le côté, z vers le haut."""
    balls, tris = [], []
    beat = math.sin(phase)
    bob = -1.6 * beat                                                 # le corps monte quand les ailes descendent

    def chain(pts, mat):
        for (a, ra), (b, rb) in zip(pts, pts[1:]):
            n = max(2, int(math.dist(a, b) / 0.7))
            for i in range(n + 1):
                t = i / n
                balls.append((np.array(a) * (1 - t) + np.array(b) * t, ra + (rb - ra) * t, mat))

    sway = 2.2 * math.sin(phase + 0.8)
    chain([((-31, sway * 1.5, bob - 2), 0.7), ((-23, sway, bob - 1), 1.6), ((-15, sway * 0.3, bob), 2.8),
           ((-7, 0, bob), 5.4), ((2, 0, bob + 0.5), 6.6), ((8, 0, bob + 1.5), 4.6)], "body")
    chain([((-9, 0, bob - 2.2), 3.2), ((4, 0, bob - 2.0), 4.4)], "belly")
    for s in (-1, 1):                                                 # fer de lance au bout de la queue, pattes
        tris.append(([(-30, sway * 1.5, bob - 1), (-34, sway * 1.5 + s * 3.0, bob - 1), (-37, sway * 1.6, bob - 1)],
                     "ember"))
        chain([((-6, s * 4.4, bob - 3), 2.0), ((-10, s * 5.6, bob - 6), 1.1)], "body")
        chain([((4, s * 4.2, bob - 3), 1.6), ((6, s * 5.4, bob - 6.5), 0.9)], "body")
    if pose == "up":
        neck, head, nose = (12, 0, bob + 7), (13.5, 0, bob + 14), (15.5, 0, bob + 19)
    elif pose == "open":
        neck, head, nose = (14, 0, bob + 3), (20, 0, bob + 3.2), (25.5, 0, bob + 3.6)
    else:
        neck, head, nose = (13, 0, bob + 4), (18.5, 0, bob + 4.6), (23, 0, bob + 3.6)
    chain([((8, 0, bob + 1.5), 4.4), (neck, 3.3), (head, 4.1), (nose, 2.3)], "body")
    d = np.array(nose, float) - head
    d /= np.linalg.norm(d)
    side = np.array([0, 1.0, 0])
    top = np.cross(d, side) * (1 if np.cross(d, side)[2] >= 0 or pose == "up" else -1)
    if pose == "up":
        top = np.array([-1.0, 0, 0.1])
    h = np.array(head, float)
    for s in (-1, 1):
        chain([(h - d * 1 + side * s * 2.6 + top * 2.6, 1.5), (h - d * 8 + side * s * 5 + top * 4.6, 0.6)], "horn")
        balls.append((h + d * 1.6 + side * s * 2.7 + top * 2.6, 1.05, "ember"))
    if pose != "fly":                                                 # gueule ouverte : braise dedans
        n = np.array(nose, float)
        chain([(n - top * 0.5, 2.0), (n + d * 1.6 - top * 0.6, 2.4)], "ember")
        chain([(h - top * 2.0 + d, 1.5), (n - top * 3.2 - d * 0.5, 0.9)], "body")
    for i in range(9):                                                # crête de braise du cou à la queue
        x = 9 - i * 4
        r = np.interp(x, [-31, -23, -15, -7, 2, 9], [0.7, 1.6, 2.8, 5.4, 6.6, 4.6])
        yy = np.interp(x, [-31, -23, -15, -7], [sway * 1.5, sway, sway * 0.3, 0])
        balls.append((np.array([x, yy, bob + r + 0.2]), 0.95, "ember"))

    z1, z2, z3 = 6 * beat + 2, 12 * beat + 1, 15 * math.sin(phase - 0.55)
    pull = 1 - 0.13 * abs(beat)
    for s in (-1, 1):
        sh = (4, s * 3.5, bob + 3)
        el = (9, s * 13 * pull, bob + 3 + z1)
        wr = (6, s * 22 * pull, bob + 2 + z2)
        tips = [(-3, s * 33 * pull, bob + z3), (-14, s * 27 * pull, bob + z3 * 0.85), (-19, s * 18 * pull, bob + z3 * 0.6),
                (-16, s * 9.5 * pull, bob + z3 * 0.25)]
        root = (-9, s * 3.5, bob + 1)
        chain([(sh, 1.8), (el, 1.4), (wr, 1.1)], "bone")
        for t in tips[:3]:
            chain([(wr, 0.8), (t, 0.45)], "bone")
        chain([(el, 0.8), (tips[3], 0.45)], "bone")
        balls.append((np.array(wr) + (1.5, 0, 1), 1.1, "horn"))
        rim = tips + [root]
        fan = [wr, wr, wr, el]
        for (a, b), o in zip(zip(rim, rim[1:]), fan):                 # bord festonné : milieu tiré vers l'os
            m = tuple((np.array(a) + b) / 2 * 0.74 + np.array(o) * 0.26)
            tris.append(([o, a, m], "wing"))
            tris.append(([o, m, b], "wing"))
        tris += [([wr, tips[3], el], "wing"), ([el, root, sh], "wing")]
    return balls, tris


def render(d8: int, col: int) -> tuple[np.ndarray, np.ndarray]:
    """(matière, ton) par pixel ; matière -1 = vide."""
    if col < FLAPS:
        phase, pose = 2 * math.pi * col / FLAPS, "fly"
    elif col < 8:
        phase, pose = math.pi * (0.35 + (col - 6)), "open"
    else:
        phase, pose = math.pi * (0.35 + (col - 8)), "up"
    balls, tris = model(phase, pose)
    a = d8 * math.pi / 4
    c, s = math.cos(a), math.sin(a)

    def turn(p):
        x, y, z = p
        return np.array([x * c - y * s, x * s + y * c, z])

    n = CELL * SS
    depth = np.full((n, n), -1e9)
    mat = np.full((n, n), -1)
    lum = np.zeros((n, n))
    yy, xx = np.mgrid[0:n, 0:n]
    gx, gy = (xx + 0.5) / SS - CELL / 2, (yy + 0.5) / SS - CELL / 2

    def put(mask, dep, m, li, box=np.s_[:, :]):
        ok = mask & (dep > depth[box])
        depth[box][ok] = dep[ok]                                      # (box = tranches : vues, écrites sur place)
        mat[box][ok] = MATS.index(m)
        lum[box][ok] = li[ok] if isinstance(li, np.ndarray) else li

    for p, m in tris:
        q = [turn(v) for v in p]
        P = [(v[0], v[1] * DOWN - v[2] * UP, v[1] * UP + v[2] * DOWN) for v in q]
        (x0, y0, d0), (x1, y1, d1), (x2, y2, d2) = P
        det = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(det) < 1e-6:
            continue
        w0 = ((y1 - y2) * (gx - x2) + (x2 - x1) * (gy - y2)) / det
        w1 = ((y2 - y0) * (gx - x2) + (x0 - x2) * (gy - y2)) / det
        w2 = 1 - w0 - w1
        nrm = np.cross(q[1] - q[0], q[2] - q[0])
        nrm = nrm / (np.linalg.norm(nrm) + 1e-9) * (1 if nrm[2] >= 0 else -1)
        put((w0 >= 0) & (w1 >= 0) & (w2 >= 0), w0 * d0 + w1 * d1 + w2 * d2, m,
            0.3 if m == "ember" else 0.1 + 0.75 * max(0.0, float(nrm @ LIGHT)) - 0.22 * (w0 > 0.72))
    for p, r, m in balls:
        q = turn(p)
        sx, sy, dp = q[0], q[1] * DOWN - q[2] * UP, q[1] * UP + q[2] * DOWN
        x0, y0 = (int((v + CELL / 2 - r) * SS) - 1 for v in (sx, sy))     # seulement le voisinage de la boule
        box = np.s_[max(0, y0):y0 + int(2 * r * SS) + 4, max(0, x0):x0 + int(2 * r * SS) + 4]
        u, v = (gx[box] - sx) / r, (gy[box] - sy) / r
        rr = u * u + v * v
        w = np.sqrt(np.clip(1 - rr, 0, 1))
        ny, nz = v * DOWN + w * UP, w * DOWN - v * UP
        put(rr <= 1, dp + w * r, m, 0.12 + 0.88 * np.clip(u * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2], 0, 1), box)
    # Réduction : la matière la plus présente du bloc (vide s'il est surtout vide), ton moyen de cette matière
    M = mat.reshape(CELL, SS, CELL, SS).transpose(0, 2, 1, 3).reshape(CELL, CELL, -1)
    L = lum.reshape(CELL, SS, CELL, SS).transpose(0, 2, 1, 3).reshape(CELL, CELL, -1)
    votes = np.stack([(M == k).sum(-1) for k in range(len(MATS))], -1)
    votes[..., MATS.index("ember")] = votes[..., MATS.index("ember")] * 2   # petits détails : ils survivent
    best = votes.argmax(-1)
    best[(M >= 0).sum(-1) < SS * SS * 0.45] = -1
    same = M == best[..., None]
    tone = np.where(best >= 0, (L * same).sum(-1) / np.maximum(same.sum(-1), 1), 0)
    return best, np.clip((tone * 4.3).astype(int), 0, 3)


def paint(best, tone, wing) -> np.ndarray:
    img = np.zeros((CELL, CELL, 4), np.uint8)
    for k, name in enumerate(MATS):
        pal = np.array(wing if name == "wing" else TONES[name], np.uint8)
        m = best == k
        img[m, :3] = pal[tone[m]]
        img[m, 3] = 255
    full = best >= 0
    edge = np.zeros_like(full)
    edge[1:] |= full[:-1]
    edge[:-1] |= full[1:]
    edge[:, 1:] |= full[:, :-1]
    edge[:, :-1] |= full[:, 1:]
    img[edge & ~full] = (*OUTLINE, 255)
    return img


def main() -> None:
    sheets = [np.zeros((8 * CELL, COLS * CELL, 4), np.uint8) for _ in range(2)]
    for d8 in range(8):
        for col in range(COLS):
            best, tone = render(d8, col)
            full = best >= 0
            assert not (full[0].any() or full[-1].any() or full[:, 0].any() or full[:, -1].any()), (d8, col, "déborde")
            for sheet, wing in zip(sheets, (TONES["wing"], WING_ALT)):
                sheet[d8 * CELL:(d8 + 1) * CELL, col * CELL:(col + 1) * CELL] = paint(best, tone, wing)
    for sheet, name in zip(sheets, ("Drake", "DrakeAlt")):
        Image.fromarray(sheet).save(OUT / f"{name}.png", optimize=True)
        print(name, sheet.shape, (OUT / f"{name}.png").stat().st_size)


if __name__ == "__main__":
    main()
