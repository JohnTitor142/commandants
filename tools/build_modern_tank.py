"""Dessine le char de l'armée moderne (création originale du projet, CC0) -> client/public/sprites/ModernTank.png et
ModernTankAlt.png : cases de 32 px, 7 colonnes x 8 lignes. Remplace le char vu de dessus de build_tank.py.

Le char est décrit une fois, en petits volumes convexes (coque, glacis, chenilles, tourelle, canon…), puis chaque image est
« photographiée » de trois quarts, comme les soldats : un rayon par pixel, une couleur PLATE par face (aucun dégradé), un
contour sombre. C'est ce qui rend les huit directions cohérentes.

Lignes = directions dans l'ordre des planches Puny : bas, bas-droite, droite, haut-droite, haut, haut-gauche, gauche,
bas-gauche. Colonnes : 0-2 chenilles qui défilent, 3 coup de canon (recul, flamme), 4 fumée, 5 retour en place, 6 épave.

    python tools/build_modern_tank.py
"""
import math
from pathlib import Path

from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "client" / "public" / "sprites"
CELL = 32
K = (24, 24, 22, 255)                                   # contour
SHADE = {                                               # du plus éclairé au plus sombre, palette de build_moderns.py
    "hull": ((128, 141, 86), (102, 114, 68), (78, 89, 51), (56, 65, 38)),
    "turret": ((158, 168, 112), (128, 140, 88), (100, 112, 68), (72, 82, 48)),
    "dark": ((92, 96, 88), (70, 74, 68), (52, 54, 50), (38, 40, 38)),
    "gun": ((150, 156, 150), (112, 118, 114), (78, 83, 81), (54, 57, 57)),
    "track": ((86, 82, 74), (66, 62, 56), (50, 47, 42), (38, 36, 32)),
    "link": ((116, 110, 98), (92, 86, 76), (70, 66, 58), (52, 48, 42)),
    "wheel": ((132, 132, 118), (108, 108, 96), (92, 94, 82), (74, 76, 66)),
    "wood": ((158, 116, 70), (128, 92, 54), (100, 70, 42), (76, 54, 34)),
    "tan": ((196, 178, 128), (166, 148, 102), (134, 118, 80), (102, 90, 62)),
    "team": ((226, 76, 72), (198, 56, 56), (160, 42, 44), (122, 32, 36)),
    "teamAlt": ((76, 112, 226), (56, 88, 198), (42, 68, 160), (32, 50, 122)),
    "burnt": ((82, 74, 66), (62, 56, 50), (46, 42, 38), (34, 31, 28)),
    "ember": ((255, 190, 80), (240, 130, 50), (200, 80, 36), (140, 50, 30)),
}
FLASH, FLASH2, FLASH3 = (255, 246, 190, 255), (255, 200, 84, 255), (240, 130, 50, 255)
SMOKE, SMOKE_D = (222, 218, 204, 255), (170, 166, 154, 255)
SIN, COS = 0.66, 0.75                                   # sol aplati, hauteur : même vue de trois quarts que les soldats
ZOOM = 0.94                                             # px par unité de longueur : le canon tient dans la case
SUN = (-0.45, 0.25, 0.86)                               # lumière en haut à gauche de l'écran


# --- volumes convexes : liste de demi-espaces (nx, ny, nz, d), un point est dedans si n.p <= d
def box(x0, x1, y0, y1, z0, z1):
    return [(1, 0, 0, x1), (-1, 0, 0, -x0), (0, 1, 0, y1), (0, -1, 0, -y0), (0, 0, 1, z1), (0, 0, -1, -z0)]


def cut(planes, *extra):
    """Ajoute des pans coupés : (normale, un point du plan)."""
    out = list(planes)
    for (nx, ny, nz), (px, py, pz) in extra:
        n = math.sqrt(nx * nx + ny * ny + nz * nz)
        out.append((nx / n, ny / n, nz / n, (nx * px + ny * py + nz * pz) / n))
    return out


def tube(x0, x1, y, z, r):
    """Cylindre à 8 pans le long de x."""
    out = [(1, 0, 0, x1), (-1, 0, 0, -x0)]
    for i in range(8):
        a = i * math.pi / 4
        out.append((0, math.cos(a), math.sin(a), y * math.cos(a) + z * math.sin(a) + r))
    return out


def tank(recoil, wreck):
    """[(volume, matière)] ; x vers l'avant, y vers la droite du char, z vers le haut."""
    r = recoil
    parts = []
    for s in (-1, 1):
        y0, y1 = sorted((s * 4.6, s * 8.4))
        parts.append((cut(box(-10.5, 10.5, y0, y1, 0, 6.6), ((1, 0, 1), (10.5, 0, 4.4)), ((-1, 0, 1), (-10.5, 0, 4.4)),
                          ((1, 0, -1.2), (10.5, 0, 2.2)), ((-1, 0, -1.2), (-10.5, 0, 2.2))), "track"))
        y0, y1 = sorted((s * 4.4, s * 8.6))
        parts.append((box(-9.0, 5.0, y0, y1, 6.6, 7.4), "hull"))                          # garde-boue
    parts.append((cut(box(-10, 9.6, -4.8, 4.8, 1.6, 8.2), ((1, 0, 1.3), (9.6, 0, 3.4)), ((-1, 0, 0.5), (-10, 0, 5.5))),
                  "hull"))
    parts.append((box(-9.4, -5.8, -3.6, 3.6, 8.1, 8.8), "dark"))                          # grille du moteur
    parts.append((box(-7, -3, 5.0, 8.2, 7.3, 8.8), "tan"))                                # caisse, toile roulée
    parts.append((tube(-8.5, -2.5, -6.6, 8.3, 1.0), "wood"))
    tz = 0.0 if not wreck else -0.8
    parts.append((cut(box(-6, 5, -5, 5, 8.2 + tz, 13 + tz), ((1, 1, 0.4), (3.4, 4.0, 10.5)), ((1, -1, 0.4), (3.4, -4.0, 10.5)),
                      ((-1, 1, 0.3), (-5, 4.2, 10.5)), ((-1, -1, 0.3), (-5, -4.2, 10.5)), ((1, 0, 0.7), (5, 0, 10.8))), "turret"))
    parts.append((box(-5.0, -1.6, -3.6, 3.6, 12.9 + tz, 13.5 + tz), "team"))              # plaque d'équipe sur le toit
    parts.append((box(-7.6, -5.6, -3.4, 3.4, 9.2 + tz, 12.2 + tz), "team"))               # coffre arrière, même couleur
    if not wreck:
        parts.append((tube(-0.6, 2.6, 2.0, 13.2, 1.5), "turret"))                         # tourelleau
        parts.append((box(0.0, 1.6, 1.3, 2.7, 14.2, 15.0), "dark"))
    gz = 10.6 if not wreck else 9.4
    parts.append((box(4 - r, 6.6 - r, -1.9, 1.9, gz - 1.7, gz + 1.7), "turret"))          # masque du canon
    parts.append((tube(5 - r, 14 - r, 0, gz, 1.5), "gun"))
    parts.append((tube(12.6 - r, 15.2 - r, 0, gz, 2.1), "gun"))                          # frein de bouche
    return parts


def level(n):
    """Face -> ton de la palette (0 = le plus clair)."""
    v = n[0] * SUN[0] + n[1] * SUN[1] + n[2] * SUN[2]
    return 0 if v > 0.72 else 1 if v > 0.36 else 2 if v > -0.12 else 3


def paint(mat, p, n, lv, phase, wreck):
    """Matière (et ton) au point p de la face de normale n, en repère du char : chenilles et galets."""
    x, y, z = p
    if mat == "track":
        if abs(n[1]) > 0.7:                              # flanc : galets sous le garde-boue
            if any((x - cx) ** 2 + (z - 3.2) ** 2 < 3.6 for cx in (-7.2, -2.4, 2.4, 7.2)):
                return "wheel", 1 if z > 3.2 else 2
            return ("link", 1) if z < 1.4 and int(math.floor(x + phase + 40)) % 3 == 0 else ("track", 3)
        return ("link", 1) if int(math.floor((x - z if n[0] > 0 else -x - z) / 1.6 - phase * 0.7 + 60)) % 2 == 0 else ("track", 2)
    if mat == "dark" and n[2] > 0.7:
        return "dark", 1 if int(math.floor(y + 40)) % 2 == 0 else 3
    if wreck:
        if mat in ("hull", "turret", "tan", "wood"):
            if n[2] > 0.7 and (x + 4) ** 2 + (y - 2) ** 2 < 2.6:
                return "ember", 1
            big = math.sin(x * 0.9 + 1.0) + math.sin(y * 1.1 + 0.4)      # la peinture tient encore par plaques
            return ("hull", max(lv, 2)) if big > 1.0 else ("burnt", lv)
        if mat == "team":
            return "burnt", lv
    return mat, lv


def shoot(ang, recoil=0.0, phase=0.0, wreck=False, alt=False):
    """Une image : {(x, y): (couleur, profondeur, pièce)}."""
    ca, sa = math.cos(ang), math.sin(ang)
    parts = []
    for i, (planes, mat) in enumerate(tank(recoil, wreck)):
        parts.append((i, [(nx * ca - ny * sa, nx * sa + ny * ca, nz, d) for nx, ny, nz, d in planes], planes, mat))
    ox, oy = 16.0, 22.0                                  # centre du char au sol dans la case
    img = {}
    for py in range(CELL):
        for px in range(CELL):
            wx, wy = (px + 0.5 - ox) / ZOOM, (py + 0.5 - oy) / SIN / ZOOM      # point du sol sous le pixel ; le rayon monte vers nous
            best = None
            for i, planes, local, mat in parts:
                lo, hi, face = -200.0, 200.0, -1
                for j, (nx, ny, nz, d) in enumerate(planes):
                    a = ny * COS + nz * SIN
                    b = d - nx * wx - ny * wy
                    if abs(a) < 1e-9:
                        if b < 0:
                            break
                    elif a > 0:
                        if b / a < hi:
                            hi, face = b / a, j
                    else:
                        lo = max(lo, b / a)
                else:
                    if hi >= lo and (best is None or hi > best[0]):
                        best = (hi, i, face, planes, local, mat)
            if best is None:
                continue
            t, i, face, planes, local, mat = best
            x, y, z = wx, wy + t * COS, t * SIN
            m, lv = paint(mat, (x * ca + y * sa, -x * sa + y * ca, z), local[face][:3], level(planes[face][:3]), phase, wreck)
            if alt and m == "team":
                m = "teamAlt"
            img[(px, py)] = (SHADE[m][lv] + (255,), t, i)
    return img


def group(i, n):
    """Ensemble auquel appartient la pièce n° i de `tank` : 0 chenille, 1 coque, 2 tourelle, 3 canon."""
    return 0 if i in (0, 2) else 1 if i < 8 else 3 if i >= n - 2 else 2


def ink(img, n):
    """Contour extérieur sombre, et arête assombrie là où une pièce passe devant une autre (relief)."""
    out = {}
    for (x, y), (c, t, i) in img.items():
        for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
            q = img.get((x + dx, y + dy))
            if q and group(q[2], n) > group(i, n) and q[1] > t:       # la tourelle sur la coque, la coque sur les chenilles
                front = group(q[2], n)
                c = K if front == 3 else tuple(int(v * (0.42 if front == 2 else 0.6)) for v in c[:3]) + (255,)
                break
        out[(x, y)] = c
    for (x, y) in img:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = (x + dx, y + dy)
            if q not in img and 0 <= q[0] < CELL and 0 <= q[1] < CELL:
                out[q] = K
    return out


def muzzle(ang, recoil):
    x = 15.0 - recoil
    return 16 + ZOOM * x * math.cos(ang), 22 + ZOOM * (x * math.sin(ang) * SIN - 10.6 * COS)


def front_gun(p, recoil):
    """Canon vu de face, posé à la main : le rayon le raccourcit trop. Fût cerné de noir, puis bouche en anneau clair."""
    a, b, c, d = (v + (255,) for v in SHADE["gun"])
    end = 26 - round(recoil)                             # dernière ligne de la bouche
    for y in range(13, end - 5):
        for x, col in zip(range(13, 19), (K, a, b, b, c, K)):
            p[(x, y)] = col
    for j, row in enumerate((".KKKK.", "KaaaaK", "Ka##bK", "Kb##cK", "KbbccK", ".KKKK.")):
        for i, ch in enumerate(row):
            if ch != ".":
                p[(13 + i, end - 5 + j)] = {"K": K, "#": (10, 10, 10, 255), "a": a, "b": b, "c": c}[ch]


def disc(p, cx, cy, r, c):
    for y in range(CELL):
        for x in range(CELL):
            if (x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2 <= r * r:
                p[(x, y)] = c


def frame(row, col, alt):
    ang = math.pi / 2 - row * math.pi / 4                # ligne 0 = bas (y vers le bas), puis sens inverse des aiguilles
    recoil = {3: 2.4, 4: 1.2}.get(col, 0.0)
    p = ink(shoot(ang, recoil, col if col < 3 else 0, col == 6, alt), len(tank(recoil, col == 6)))
    if row == 0:
        front_gun(p, recoil)
    mx, my = muzzle(ang, recoil)
    ux, uy = math.cos(ang), math.sin(ang) * SIN
    if col == 3:
        for r, c, k in ((3.3, FLASH3, 0.6), (2.5, FLASH2, 0.9), (1.5, FLASH, 0.9)):
            disc(p, mx + ux * k, my + uy * k, r, c)
        for a in (-1, 1):                                # flammes latérales du frein de bouche
            for k, c in ((2, FLASH2), (3, FLASH2), (4, FLASH3)):
                q = (int(mx - uy * a * k), int(my + ux * a * k))
                if 0 <= q[0] < CELL and 0 <= q[1] < CELL:
                    p[q] = c
    elif col == 4:
        disc(p, mx + ux, my + uy - 1, 2.7, SMOKE_D)
        disc(p, mx + ux - 0.6, my + uy - 1.8, 1.7, SMOKE)
    elif col == 6:
        for cx, cy, r, c in ((17, 8, 3.2, (54, 50, 46, 255)), (15, 5, 2.6, (74, 70, 64, 255)), (18, 3, 1.8, (98, 94, 86, 255)),
                             (17, 11, 1.8, FLASH3), (16.6, 11.4, 1.0, FLASH2)):
            disc(p, cx, cy, r, c)
    return p


def sheet(alt):
    img = Image.new("RGBA", (7 * CELL, 8 * CELL), (0, 0, 0, 0))
    for row in range(8):
        for col in range(7):
            for (x, y), c in frame(row, col, alt).items():
                img.putpixel((col * CELL + x, row * CELL + y), c)
    return img


if __name__ == "__main__":
    sheet(False).save(OUT / "ModernTank.png")
    sheet(True).save(OUT / "ModernTankAlt.png")
    print("ok")
