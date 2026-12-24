"""Dessine le nid de monstres (création originale du projet, CC0) -> client/public/sprites/Nest.png : trois cases de
64 x 52 px, une par âge (content/nests.py) : butte de terre et de toile, ouverture sombre, œufs qui grossissent et
rougeoient, os autour. Il ne tourne pas et n'a pas d'animation : le client le fait palpiter.

    python tools/build_nest.py [dossier]        (Pillow)
"""
import math
import random
import sys
from pathlib import Path

from PIL import Image

W, H = 64, 52
INK = (28, 18, 26, 255)
EARTH = [(66, 46, 52, 255), (88, 62, 64, 255), (112, 82, 78, 255), (138, 106, 94, 255)]
WEB = (214, 208, 220, 255)
WEB_D = (158, 148, 170, 255)
HOLE = (18, 10, 20, 255)
EGG = [((150, 96, 140, 255), (198, 140, 178, 255), (240, 206, 226, 255)),
       ((178, 78, 104, 255), (226, 122, 126, 255), (255, 208, 186, 255)),
       ((206, 62, 50, 255), (250, 124, 62, 255), (255, 226, 140, 255))]
BONE, BONE_D = (226, 218, 194, 255), (168, 156, 130, 255)


def nest(age):
    rng = random.Random(7)
    p = {}
    rx, ry = 20 + 4 * age, 15 + 3.5 * age                     # la butte grandit
    cx, base = W // 2, H - 7
    lumps = [rng.uniform(0.86, 1.08) for _ in range(14)]
    for y in range(H):
        for x in range(W):
            dx, dy = (x + 0.5 - cx) / rx, (y + 0.5 - base) / (ry if y < base else 5)
            a = (math.atan2(dy, dx) + math.pi) / (2 * math.pi) * 14
            k = lumps[int(a) % 14] * (1 - a % 1) + lumps[(int(a) + 1) % 14] * (a % 1)
            r = math.hypot(dx, dy) / k
            if r <= 1:
                light = 1.9 - 1.3 * dy - 0.9 * dx - 1.1 * r + rng.uniform(-0.35, 0.35)
                p[(x, y)] = EARTH[max(0, min(3, int(light)))]
    # Toile : fils tendus du sommet vers le sol, et deux guirlandes
    top = base - ry
    for i in range(-3 - age, 4 + age):
        ex = cx + i * rx / (3.2 + age)
        for s in range(60):
            t = s / 59
            x, y = cx + (ex - cx) * t ** 0.8, top + (base - top) * t ** 1.4 + 1
            if (int(x), int(y)) in p and (i + s) % 7:
                p[(int(x), int(y))] = WEB if t < 0.6 else WEB_D
    for lvl in (0.4, 0.72):
        for s in range(120):
            a = math.pi * s / 119
            q = (int(cx + rx * 0.9 * lvl * math.cos(a)), int(base - ry * (1 - lvl) - 3 * math.sin(a * (5 + age)) ** 2))
            if q in p:
                p[q] = WEB_D
    # Ouverture
    for y in range(-8, 6):
        for x in range(-9, 10):
            if (x / 8.5) ** 2 + (y / (7 if y < 0 else 5)) ** 2 <= 1:
                p[(cx + x, base - 5 + y)] = HOLE
    for x in (-3, 2):                                         # deux yeux au fond
        p[(cx + x, base - 6)] = p[(cx + x + 1, base - 6)] = EGG[age][1]
    # Œufs
    spots = [(-0.62, 0.32), (0.6, 0.3), (-0.3, 0.72), (0.34, 0.7), (-0.85, 0.02), (0.86, 0.02), (0.02, 0.95)][:3 + 2 * age]
    for ox, oy in sorted(spots, key=lambda s: -s[1]):
        x0, y0, r = cx + ox * rx, base - oy * ry, 3.2 + age * 0.9
        for y in range(H):
            for x in range(W):
                d = math.hypot((x + 0.5 - x0) / r, (y + 0.5 - y0) / (r * 1.25))
                if d <= 1.25:
                    hi = math.hypot((x + 0.5 - x0 + r * 0.35) / r, (y + 0.5 - y0 + r * 0.45) / r)
                    p[(x, y)] = INK if d > 1 else EGG[age][2] if hi < 0.42 else EGG[age][1] if hi < 0.95 else EGG[age][0]
    # Os au pied
    for bx, by in [(-24, 3), (20, 5), (-12, 6), (9, 6)][:2 + age]:
        for i in range(5):
            p[(cx + bx + i, base + by - 2 + (i > 2))] = BONE if i % 4 else BONE_D
    edge = {(x + i, y + j) for x, y in p for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1))} - set(p)
    p.update({q: INK for q in edge})
    return p


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent.parent / "client/public/sprites")
    im = Image.new("RGBA", (3 * W, H))
    for age in range(3):
        for (x, y), c in nest(age).items():
            if 0 <= x < W and 0 <= y < H:
                im.putpixel((age * W + x, y), c)
    im.save(out / "Nest.png", optimize=True)
