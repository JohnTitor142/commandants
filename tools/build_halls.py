"""Dessine les CASERNES des huit factions en pixel art (création originale du projet, CC0)
-> client/public/sprites/Halls.png (équipe rouge) et HallsAlt.png (équipe bleue, le client repeint ce qui diffère).

    python tools/build_halls.py                          écrit les deux planches et contrôle chaque case
    python tools/build_halls.py --preview DOSSIER [0 1]  aperçus x4 (et x2, x1) sur herbe des lignes demandées

PLANCHE : 216 x 1152 px = 3 colonnes (T1, T2, T3) x 16 lignes (une par modèle), cases de 72 x 72 px. Centre de
l'emprise au sol en (CX, CY) = (36, 50), bas de la façade à y = BASE (67) ; 1 px de marge au bord de la case.
T1 : corps de ~50 x 44 px ; T3 : jusqu'à 68 x 64. Le bâtiment reste le MÊME et grandit.

MODULES : `tools/halls_<faction>.py` expose `HALLS = {ligne: dessin}` avec `dessin(tier, team) -> Canvas` (tier 1 à 3,
team = triple d'équipe clair / normal / sombre). Un module absent laisse ses lignes vides.

MÉTHODE (peintre : du fond vers l'avant) :
  - un `Canvas` = dictionnaire de pixels ; `with c.part() as p:` ouvre un VOLUME : ce qu'on y dessine reçoit un liseré
    noir de 1 px puis se pose par-dessus le reste. Un volume = un corps, un toit, un accessoire. C'est ce qui donne le
    contour net du projet et l'occlusion correcte ;
  - une matière (`Mat`) = 4 tons, du clair au plus sombre ; une `Paint` = matière + texture + décalage d'ombre. Une
    texture `f(u, v)` rend un TON (0 clair .. 3 très sombre), jamais une couleur : la même marche pour toute matière,
    y compris `team` (3 tons). Lumière en haut à gauche : à gauche -1 ton, à droite +1 ton (`paint.lit()`, `.dim()`) ;
  - partout où une primitive attend une peinture on peut passer une couleur simple (r, g, b, a).
Rien d'aléatoire (`noise` est un hachage), pas de transparence partielle, pas d'anticrénelage.
"""
import argparse
import importlib
import math
import sys
from contextlib import contextmanager
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "client" / "public" / "sprites"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
sys.modules.setdefault("build_halls", sys.modules[__name__])        # les modules l'importent : une seule copie

from build_workers import BLUE, RED                                 # noqa: E402 (triples d'équipe du projet)

FACTIONS = ("royaume", "nains", "elfes", "moderne", "orcs", "undead", "empire", "steppes")
CELL, COLS, ROWS = 72, 3, 16
CX, CY, BASE = 36, 50, 67


def rgb(*tones):
    """Matière à partir de tons « #rrggbb » du clair au sombre."""
    return tuple((int(t[1:3], 16), int(t[3:5], 16), int(t[5:7], 16), 255) for t in tones)


# ---------------------------------------------------------------- matières (clair, normal, sombre, très sombre)
K = (23, 23, 23, 255)                           # liseré (le même que Keep / Barracks)
INK = (55, 55, 55, 255)                         # creux gris : fond de porte, de meurtrière
DARK = (38, 30, 30, 255)                        # intérieur sombre et chaud
STONE = rgb("#dfe2e6", "#bcbfc4", "#9ea0a6", "#767880")             # pierre claire du donjon
GRANITE = rgb("#b4aca4", "#8e8680", "#6a6464", "#484448")           # pierre naine, plus chaude et plus sombre
ROCK = rgb("#a49c88", "#7e7868", "#5c584e", "#403e3a")              # rocher brut
MARBLE = rgb("#fbf6ea", "#e6dcc8", "#c2b49c", "#92846e")
OBSIDIAN = rgb("#74707e", "#524e5c", "#393642", "#26242e")          # pierre funèbre
WOOD = rgb("#e2ad6e", "#c89350", "#9a6b40", "#6c482e")              # bois clair (toits de Keep)
TIMBER = rgb("#a87448", "#865834", "#623e28", "#44291e")            # poutres
WHITEWOOD = rgb("#fffaea", "#ece0c0", "#c6b48e", "#94805e")         # bois blanc elfique
PLASTER = rgb("#f8ecce", "#e6d2a8", "#c4aa7e", "#967c58")           # torchis
THATCH = rgb("#f2d684", "#d8b05a", "#ac803e", "#785428")            # chaume
SLATE = rgb("#98a4ac", "#727e88", "#525c68", "#383f4a")             # ardoise (volontairement peu bleue)
TILE = rgb("#eca46c", "#cf7c48", "#a05a36", "#6c3a28")              # tuile romaine (orange, pas rouge)
BRICK = rgb("#cc9270", "#a87054", "#80503e", "#58362e")
IRON = rgb("#e4eaf0", "#b0b8c4", "#767e8c", "#484e5a")
STEEL = rgb("#9aa2a8", "#6e767c", "#4c5258", "#34383e")             # fer sombre
BRASS = rgb("#ffee9c", "#ecba48", "#b67e2c", "#744c20")
GOLD = rgb("#fff6a0", "#ffce2c", "#d68e14", "#8e5a12")
BONE = rgb("#faf6e2", "#dcd2b0", "#aca082", "#746a56")
HIDE = rgb("#d8aa78", "#b08052", "#825a3a", "#583a28")              # peaux tendues
FELT = rgb("#fcf4e0", "#e4d6b8", "#beaa88", "#8a765c")              # feutre de yourte
CANVAS_CLOTH = rgb("#cec69a", "#a8a074", "#7e7854", "#58543c")      # toile kaki
LEAF = rgb("#a4d468", "#66a848", "#40783c", "#28502e")
MOSS = rgb("#a2b45c", "#768c44", "#546a36", "#3a4a2a")
HAY = rgb("#ffe88c", "#e8c050", "#b48c34", "#7c5c24")
EMBER = rgb("#fff6b0", "#ffc040", "#f07c1c", "#a8460e")             # feu, braise, fenêtre éclairée
ARCANE = rgb("#f2dcff", "#c088f4", "#8450c4", "#50307e")            # magie violette
CRYSTAL = rgb("#e4ffff", "#7ce4e4", "#38a8b4", "#20686e")           # cristal turquoise
SPECTRE = rgb("#e6ffba", "#92ee5c", "#46a83c", "#245c2c")           # lueur verte des morts


def noise(x, y=0, seed=0):
    """Entier pseudo-aléatoire 0..255, toujours le même pour les mêmes arguments."""
    n = (int(x) * 374761393 + int(y) * 668265263 + seed * 982451653) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) >> 8) & 255


# ---------------------------------------------------------------- textures : (u, v) -> ton ; u en long, v vers le bas
def plain(u, v):
    return 1


def blocks(w=6, h=4, seed=0, rough=0):
    """Maçonnerie : assises de `h` px, pierres de `w` px en quinconce, joints discontinus (le mur respire).
    `rough` (0..255) : part de pierres nettement plus claires ou plus sombres."""
    def f(u, v):
        row = v // h
        uu = u + (w // 2 if row % 2 else 0)
        n = noise(uu // w, row, seed)
        if v % h == h - 1:
            return 2 if n < 190 else 1
        if uu % w == w - 1:
            return 2 if n < 215 else 1
        if n > 255 - rough:
            return 2
        if v % h == 0 and uu % w < w - 2:
            return 0
        return 0 if n < 45 + rough // 2 else 1
    return f


def bricks(u, v):
    """Petites briques 4 x 2, joints sombres un rang sur deux."""
    uu = u + (2 if (v // 2) % 2 else 0)
    n = noise(uu // 4, v // 2, 5)
    if uu % 4 == 3:
        return 2
    return 0 if n < 40 else 2 if n > 225 else 1


def planks(w=4, seed=0):
    """Planches VERTICALES de `w` px : arête claire, joint sombre, quelques nœuds."""
    def f(u, v):
        k = u % w
        if k == w - 1:
            return 2
        if noise(u, v, seed + 9) > 249:
            return 2
        return 0 if k == 0 and noise(u // w, v // 6, seed) < 190 else 1
    return f


def boards(h=3, seed=0):
    """Planches HORIZONTALES de `h` px, abouts décalés."""
    def f(u, v):
        row = v // h
        if v % h == h - 1:
            return 2
        if (u + 7 * row) % 13 == 0:
            return 2
        return 0 if v % h == 0 and noise((u + 7 * row) // 13, row, seed) < 150 else 1
    return f


def shingles(w=4, h=3, seed=0):
    """Bardeaux / tuiles plates : rangs de `h` px en quinconce, ombre sous chaque rang."""
    def f(u, v):
        row = v // h
        uu = u + (w // 2 if row % 2 else 0)
        n = noise(uu // w, row, seed)
        if v % h == h - 1:
            return 2
        if uu % w == w - 1 and v % h == h - 2:
            return 2
        return 0 if n < 60 else 1
    return f


def ribs(w=4):
    """Tuiles rondes / tôle ondulée : côtes dans le sens de la pente (clair, normal, sombre)."""
    def f(u, v):
        k = u % w
        return 0 if k == 0 else 2 if k == w - 1 else 1
    return f


def straw(seed=0, layer=6):
    """Chaume : brins verticaux, franges d'ombre tous les `layer` px."""
    def f(u, v):
        if v % layer == layer - 1 - noise(u, v // layer, seed) % 2:
            return 2
        n = noise(u, v // 3, seed + 3)
        return 0 if n < 70 else 2 if n > 232 else 1
    return f


def cloth(w=5):
    """Étoffe : plis larges et doux."""
    def f(u, v):
        k = u % w
        return 0 if k == 1 else 2 if k == w - 1 else 1
    return f


def stripes(w=3):
    """Rayures franches : tons 0 et 2 en alternance (auvents)."""
    def f(u, v):
        return 0 if (u // w) % 2 == 0 else 2
    return f


def craggy(seed=0):
    """Roche : facettes en biais."""
    def f(u, v):
        n = noise((u + v) // 5, (v * 2 - u) // 7, seed)
        if noise(u, v, seed + 1) > 244:
            return 2
        return 0 if n < 66 else 2 if n > 176 else 1
    return f


def foliage(seed=0):
    """Feuillage : touffes de 3 px, dessus clair."""
    def f(u, v):
        uu = u + (v // 3) % 2 * 2
        n = noise(uu // 4, v // 3, seed)
        if v % 3 == 2:
            return 2 if n > 110 else 1
        return 0 if n < 120 and 0 < uu % 4 < 3 else 1
    return f


class Paint:
    """Matière + texture + décalage d'ombre. `at(u, v, shade)` rend la couleur du pixel."""

    def __init__(self, mat, tex=plain, shade=0):
        self.mat, self.tex, self.shade = mat, tex, shade

    def at(self, u, v, shade=0):
        t = self.tex(int(u), int(v)) + self.shade + shade
        return self.mat[max(0, min(len(self.mat) - 1, t))]

    def dim(self, n=1):
        return Paint(self.mat, self.tex, self.shade + n)

    def lit(self, n=1):
        return self.dim(-n)


def color(paint, u=0, v=0, shade=0):
    """Couleur d'une peinture, d'une matière nue (= unie) ou d'une couleur simple."""
    if isinstance(paint, Paint):
        return paint.at(u, v, shade)
    return paint[max(0, min(len(paint) - 1, 1 + shade))] if isinstance(paint[0], tuple) else paint


# ---------------------------------------------------------------- toile et formes de base (bornes COMPRISES)
class Canvas:
    """Dictionnaire {(x, y): rgba}. Toutes les formes prennent des bornes comprises et une peinture ou une couleur."""

    def __init__(self):
        self.p = {}

    @contextmanager
    def part(self, line=K, corners=False):
        """Volume : dessiné à part, bordé de `line` (None = sans liseré) puis posé. `corners` : liseré aussi en
        diagonale (coins pleins, comme les tours du donjon)."""
        sub = Canvas()
        yield sub
        if line is not None:
            sub.outline(line, corners)
        self.p.update(sub.p)

    def outline(self, line=K, corners=False):
        near = [(1, 0), (-1, 0), (0, 1), (0, -1)] + ([(1, 1), (1, -1), (-1, 1), (-1, -1)] if corners else [])
        for x, y in list(self.p):
            for dx, dy in near:
                self.p.setdefault((x + dx, y + dy), line)

    def paste(self, other, dx=0, dy=0, flip=None):
        """Pose une autre toile ; `flip` = abscisse de l'axe de symétrie (attention : la lumière s'inverse aussi)."""
        for (x, y), col in other.p.items():
            self.p[((flip * 2 - x) if flip is not None else x) + dx, y + dy] = col

    def dot(self, col, *pts):
        for xy in pts:
            self.p[xy] = col

    def erase(self, x0, y0, x1, y1):
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                self.p.pop((x, y), None)

    def rect(self, x0, y0, x1, y1, paint):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.p[x, y] = color(paint, x - x0, y - y0)

    def line(self, x0, y0, x1, y1, col, thick=1):
        """Trait de Bresenham ; `thick` épaissit vers la droite et le bas."""
        n = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(n + 1):
            x, y = math.floor(x0 + (x1 - x0) * i / n + .5), math.floor(y0 + (y1 - y0) * i / n + .5)
            for t in range(thick):
                self.p[(x + t, y) if abs(y1 - y0) >= abs(x1 - x0) else (x, y + t)] = color(col, i, t)

    def poly(self, pts, paint):
        """Polygone plein (contour compris) ; texture calée sur le coin haut gauche de sa boîte."""
        ys = [y for _, y in pts]
        x0 = min(x for x, _ in pts)
        for y in range(min(ys), max(ys) + 1):
            xs = []
            for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
                if ay == by:
                    if ay == y:
                        xs += [ax, bx]
                elif min(ay, by) <= y <= max(ay, by):
                    xs.append(ax + (bx - ax) * (y - ay) / (by - ay))
            xs.sort()
            if xs:
                for x in range(math.floor(xs[0] + .5), math.floor(xs[-1] + .5) + 1):
                    self.p[x, y] = color(paint, x - x0, y - min(ys))

    def ellipse(self, cx, cy, rx, ry, paint, ball=False):
        """Ellipse pleine ; `ball` : ombrée comme une boule éclairée d'en haut à gauche."""
        for y in range(-ry, ry + 1):
            for x in range(-rx, rx + 1):
                a, b = x / (rx + .35), y / (ry + .35)
                if a * a + b * b <= 1:
                    lum = a * .7 + b * .8
                    s = (-1 if lum < -.45 else 1 if lum > .35 else 0) + (1 if lum > .82 else 0) if ball else 0
                    self.p[cx + x, cy + y] = color(paint, x + rx, y + ry, s)

    def shade_under(self, x0, x1, y):
        """Assombrit la rangée y d'un ton (ombre portée d'un toit) dans les matières connues."""
        for x in range(x0, x1 + 1):
            c = self.p.get((x, y))
            if c in DARKER:
                self.p[x, y] = DARKER[c]

    def image(self):
        im = Image.new("RGBA", (CELL, CELL))
        for (x, y), col in self.p.items():
            if 0 <= x < CELL and 0 <= y < CELL:
                im.putpixel((x, y), col)
        return im


DARKER = {}                                     # couleur -> un ton plus sombre, pour `shade_under`
for _m in [v for v in list(globals().values()) if isinstance(v, tuple) and len(v) == 4 and isinstance(v[0], tuple)]:
    for _a, _b in zip(_m, _m[1:]):
        DARKER.setdefault(_a, _b)


# ---------------------------------------------------------------- murs et tours
def wall(c, x0, x1, top, base, paint, plinth=1, eave=1):
    """Façade droite : bord gauche clair, bord droit sombre, `eave` rangées à l'ombre du toit, `plinth` rangées de
    soubassement sombre. À dessiner dans un `part`."""
    for y in range(top, base + 1):
        for x in range(x0, x1 + 1):
            s = (1 if y < top + eave else 0) + (1 if y > base - plinth else 0) + (1 if x >= x1 - 1 else 0)
            c.p[x, y] = color(paint, x - x0, y - top, s - (1 if x == x0 and not s else 0))


def cylinder(c, cx, r, top, base, paint, sag=2, foot=1):
    """Fût rond (tour, cheminée, cuve) : tons selon la courbure, bas arrondi de `sag` px ; r = demi-largeur."""
    for x in range(-r, r + 1):
        a = x / (r + .5)
        low = base - sag + round(sag * math.sqrt(1 - a * a))
        s = -1 if -.8 < a < -.35 else 1 if .3 < a <= .75 else 2 if a > .75 else 0
        for y in range(top, low + 1):
            c.p[cx + x, y] = color(paint, x + r, y - top, s + (1 if y > low - foot else 0))


def battlement(c, x0, x1, y, paint, merlon=3, gap=2, h=3):
    """Créneaux posés sur la rangée y : merlons répartis pour finir plein des deux côtés. Dans un `part`."""
    span = x1 - x0 + 1
    n = max(2, round((span + gap) / (merlon + gap)))
    for i in range(n):
        a = x0 + round(i * (span - merlon) / (n - 1))
        for x in range(a, a + merlon):
            for yy in range(y - h + 1, y + 1):
                c.p[x, yy] = color(paint, 1, 1, (-1 if yy == y - h + 1 or x == a else 0) + (1 if x == a + merlon - 1
                                                                                            else 0))


def square_tower(c, x0, x1, top, base, paint, floor=None, deck=5, merlon=3, gap=2):
    """Tour carrée à créneaux : plate-forme vue d'en haut (`deck` px de profondeur, peinture `floor`), parapets arrière
    et avant, encorbellement d'un px. `top` = haut des merlons du fond. Ouvre ses propres volumes."""
    floor = floor or Paint(WOOD, planks(3))
    with c.part(corners=True) as p:
        wall(p, x0 + 1, x1 - 1, top + deck + 5, base, paint)
    with c.part(corners=True) as p:
        battlement(p, x0, x1, top + 2, paint.dim(), merlon, gap)                       # parapet du fond
        p.rect(x0, top + 3, x1, top + deck + 4, paint)
        p.rect(x0 + 2, top + 3, x1 - 2, top + deck + 2, floor)
        p.rect(x0 + 2, top + 3, x1 - 2, top + 3, floor.dim() if isinstance(floor, Paint) else floor)
        p.rect(x0, top + deck + 3, x1, top + deck + 6, paint)
        battlement(p, x0, x1, top + deck + 4, paint, merlon, gap)
        p.rect(x0, top + deck + 6, x1, top + deck + 6, paint.dim())


def round_tower(c, cx, r, top, base, paint, floor=None, sag=2):
    """Tour ronde à créneaux et plate-forme elliptique ; `top` = haut des merlons du fond."""
    floor = floor or Paint(WOOD, planks(3))
    ry = max(2, r // 2)
    with c.part() as p:
        cylinder(p, cx, r - 1, top + ry + 3, base, paint, sag)
    cy = top + 2 + ry
    with c.part() as p:
        for x in range(-r, r + 1):
            a = x / (r + .5)
            d = round(ry * math.sqrt(1 - a * a))
            s = -1 if a < -.3 else 1 if a > .35 else 0
            up = 2 if (x + r) % 5 < 3 else 0                            # merlon ou créneau
            for y in range(cy - d - up, cy + d + 1):                    # intérieur : parapet du fond puis plancher
                p.p[cx + x, y] = color(paint, 1, 1, 1) if y < cy - d + 2 else color(floor, x + r, y - cy + ry)
            for y in range(cy + d - up, cy + d + 5):                    # parapet de devant
                p.p[cx + x, y] = color(paint, 1, 1, s + (1 if y == cy + d + 4 else -1 if y == cy + d - up else 0))


def half_timber(c, x0, x1, top, base, fill=None, beam=None, step=8, braces=True):
    """Colombage : torchis clair, poteaux tous les `step` px, sablières, écharpes en biais. Dans un `part`."""
    fill, beam = fill or Paint(PLASTER), beam or Paint(TIMBER)
    wall(c, x0, x1, top, base, fill, plinth=0)
    n = max(1, round((x1 - x0) / step))
    posts = [x0 + round(i * (x1 - x0) / n) for i in range(n + 1)]
    if braces:
        for i, (a, b) in enumerate(zip(posts, posts[1:])):
            if i % 2 == 0:
                c.line(a + 1, base, b - 1, top, color(beam))
            else:
                c.line(a + 1, top, b - 1, base, color(beam))
    for x in posts:
        c.rect(x, top, x, base, color(beam, 0, 0, 1 if x == x1 else 0))
    c.rect(x0, top, x1, top, color(beam, 0, 0, 1))
    c.rect(x0, base, x1, base, color(beam, 0, 0, 1))


def posts(c, x0, x1, top, base, n, paint=None, w=2):
    """`n` poteaux répartis de x0 à x1 (galerie ouverte, pilotis). Dans un `part`."""
    paint = paint or Paint(TIMBER)
    for i in range(n):
        x = x0 + round(i * (x1 - w + 1 - x0) / max(1, n - 1))
        for k in range(w):
            c.rect(x + k, top, x + k, base, color(paint, 0, 0, -1 if k == 0 else 1 if k == w - 1 and w > 1 else 0))


def column(c, cx, top, base, paint=None, r=1):
    """Colonne antique : fût cannelé, chapiteau et base débordants. Dans un `part`."""
    paint = paint or Paint(MARBLE)
    for x in range(-r, r + 1):
        c.rect(cx + x, top, cx + x, base, color(paint, 0, 0, -1 if x < 0 else 1 if x == r else 0))
    c.rect(cx - r - 1, top, cx + r + 1, top, color(paint, 0, 0, -1))
    c.rect(cx - r - 1, base, cx + r + 1, base, color(paint, 0, 0, 1))


def stakes(c, x0, x1, top, base, paint=None, w=3, seed=0):
    """Palissade de pieux taillés en pointe, hauteurs un peu inégales. Dans un `part`."""
    paint = paint or Paint(TIMBER)
    for i, x in enumerate(range(x0, x1 + 1, w)):
        t = top + noise(i, 0, seed) % 3
        for k in range(min(w, x1 - x + 1)):
            tip = t + (0 if k == w // 2 else 1)
            for y in range(tip, base + 1):
                c.p[x + k, y] = color(paint, 0, 0, -1 if y == tip or k == 0 else 1 if k == w - 1 else 0)


# ---------------------------------------------------------------- toits
def roof_front(c, cx, ridge, eave, top, base, paint, ridge_paint=None, sag=0):
    """Pan de toit vu de face (faîte horizontal) : demi-largeurs `ridge` au faîte (y = top) et `eave` à l'égout (y =
    base) ; ridge < eave = croupes, ridge = eave = pignons latéraux. `sag` : courbe (toit de pagode, de feuille)."""
    n = max(1, base - top)
    for y in range(top, base + 1):
        t = (y - top) / n
        h = ridge + (eave - ridge) * t - sag * math.sin(math.pi * t)
        h = math.floor(h + .5)
        for x in range(-h, h + 1):
            s = -1 if x <= -h + 1 and ridge < eave else 1 if x >= h - 1 else 0
            c.p[cx + x, y] = color(paint, x + 200, y - top, s + (1 if y == base else 0))
    rp = ridge_paint or paint
    for x in range(-ridge, ridge + 1):
        c.p[cx + x, top] = color(rp, 1, 0, -1 if x % 4 else 0)


def roof_gable(c, x0, x1, eave, rise, depth, paint, board=None, over=1):
    """Toit à pignon de FACE (faîte qui s'enfonce de `depth` px) : pan gauche éclairé, pan droit à l'ombre, planche de
    rive (`board`) le long du pignon. x0..x1 = largeur de la façade, `over` = débord. Dessine le toit SEUL : appeler
    `gable_wall` avant pour le triangle de façade."""
    x0, x1 = x0 - over, x1 + over
    mid, half = (x0 + x1) / 2, (x1 - x0) / 2
    for x in range(x0, x1 + 1):
        t = 1 - abs(x - mid) / half
        front = eave - math.floor(t * rise + .5)
        side = abs(x - mid)
        for k in range(1, depth + 1):
            s = (-1 if x < mid - .6 else 1 if x > mid + .6 else -1)
            if k == depth and s > -1:
                s -= 1
            c.p[x, front - k] = color(paint, k + 60, half - side if x < mid else side, s if x < mid else s)
        bd = board or Paint(TIMBER)
        c.p[x, front] = color(bd, 0, 0, -1 if x < mid else 0)
        c.p[x, front + 1] = color(bd, 0, 0, 1)


def gable_wall(c, x0, x1, eave, rise, paint):
    """Triangle de façade sous un `roof_gable` (mêmes x0, x1, eave, rise)."""
    mid, half = (x0 + x1) / 2, (x1 - x0) / 2 + 1
    for x in range(x0, x1 + 1):
        front = eave - math.floor((1 - abs(x - mid) / half) * rise + .5)
        for y in range(front, eave + 1):
            c.p[x, y] = color(paint, x - x0, y - eave + 60)


def roof_cone(c, cx, r, top, base, paint, flare=0.0, sag=2, tip=None):
    """Toit conique (ou flèche si haut) : base arrondie de `sag` px, rangs courbes, gauche claire et droite sombre.
    `flare` > 0 : pente creuse qui s'évase vers le bas (chapeau de mage)."""
    n = max(1, base - sag - top)
    for x in range(-r, r + 1):
        for y in range(top, base + 1):
            t = min(1, (y - top) / n)
            w = max(.5, r * (t ** (1 + flare)))
            if abs(x) > w + .2:
                continue
            a = x / (w + .5)
            if y > base - sag + round(sag * math.sqrt(max(0, 1 - (x / (r + .5)) ** 2))):
                continue
            s = -1 if a < -.3 else 1 if a > .3 else 0
            c.p[cx + x, y] = color(paint, round(a * r) + 60, y - top - round(sag * math.sqrt(1 - a * a) - sag), s)
    if tip:
        c.dot(color(tip, 0, 0, -1), (cx, top - 1))
        c.dot(color(tip), (cx, top - 2))


def roof_dome(c, cx, r, top, base, paint, seams=0):
    """Dôme (coupole, yourte, chaudière) ; `seams` > 0 : autant de nervures verticales."""
    h = base - top
    for x in range(-r, r + 1):
        a = x / (r + .5)
        t = base - round(h * math.sqrt(1 - a * a))
        for y in range(t, base + 1):
            lum = a * .75 + ((y - top) / max(1, h) - .5) * .7
            s = -1 if lum < -.4 else 0 if lum < .28 else 1 if lum < .7 else 2
            c.p[cx + x, y] = color(paint, x + r, y - top, s)
    for i in range(1, seams + 1):
        a = -1 + 2 * i / (seams + 1)
        for y in range(top + 1, base + 1):
            q = 1 - ((base - y) / (h + .5)) ** 2
            x = round(a * r * math.sqrt(max(0, q)))
            if (cx + x, y) in c.p:
                c.p[cx + x, y] = color(paint, x + r, y - top, 1)


def roof_vault(c, x0, x1, base, rise, depth, paint, rim=None):
    """Voûte en demi-cylindre vue de face (tôle, hangar) : arc de façade + `depth` px de toit derrière."""
    mid, half = (x0 + x1) / 2, (x1 - x0) / 2
    for x in range(x0, x1 + 1):
        a = (x - mid) / (half + .5)
        front = base - round(rise * math.sqrt(1 - a * a))
        s = -1 if a < -.35 else 1 if a > .4 else 0
        for k in range(1, depth + 1):
            c.p[x, front - k] = color(paint, k + 60, x - x0, s)
        if rim:
            c.p[x, front] = color(rim, 0, 0, -1 if a < 0 else 0)


def vault_wall(c, x0, x1, base, rise, paint):
    """Façade en demi-lune sous un `roof_vault`."""
    mid, half = (x0 + x1) / 2, (x1 - x0) / 2
    for x in range(x0, x1 + 1):
        front = base - round(rise * math.sqrt(1 - ((x - mid) / (half + .5)) ** 2))
        for y in range(front, base + 1):
            c.p[x, y] = color(paint, x - x0, y - base + 60)


def roof_saw(c, x0, x1, top, base, teeth, paint, glass=None):
    """Toit d'usine en dents de scie : `teeth` sheds, pente à gauche et verrière verticale à droite."""
    glass = glass or Paint(CRYSTAL)
    w = (x1 - x0 + 1) / teeth
    for x in range(x0, x1 + 1):
        t = ((x - x0) % w) / w
        y0 = base - round((base - top) * min(1, t * 1.15))
        for y in range(y0, base + 1):
            pane = t > .78 and y > y0 + 1
            c.p[x, y] = color(glass, 0, 0, 1 if (y - top) % 3 == 0 else 0) if pane else color(paint, x - x0, y - y0,
                                                                                             -1 if y == y0 else 0)


def awning(c, x0, x1, y, drop, paint, stripe=3, scallop=True):
    """Auvent de toile rayé, incliné vers l'avant (déborde d'un px par côté en bas), bord festonné."""
    for k in range(drop):
        o = 1 if k >= drop // 2 else 0
        for x in range(x0 - o, x1 + o + 1):
            b = (x - x0 + 300) // stripe
            c.p[x, y + k] = color(paint, 0, 0, (-1 if b % 2 else 0) + (1 if k == drop - 1 else 0))
    if scallop:
        for x in range(x0 - 1, x1 + 2):
            if (x - x0 + 300) % stripe != 0:
                c.p[x, y + drop] = color(paint, 0, 0, 1)


# ---------------------------------------------------------------- ouvertures
def door(c, cx, base, w, h, leaf=None, frame=None, arch=True, double=False, studs=False):
    """Porte de w x h px (ouverture) : arc ou linteau, encadrement d'1 px, planches, ferrures. `leaf` = None : baie
    ouverte et sombre. `w` impair = centrée sur cx."""
    x0 = cx - w // 2
    x1 = x0 + w - 1
    frame = frame or Paint(STONE)

    def top(x):
        if not arch:
            return base - h + 1
        a = (x - (x0 + x1) / 2) / (w / 2 + .3)
        return base - h + 1 + round((1 - math.sqrt(max(0, 1 - a * a))) * min(w / 2, h * .6))
    for x in range(x0 - 1, x1 + 2):
        t = top(max(x0, min(x1, x)))
        for y in range(t - 1, base + 1):
            c.p[x, y] = color(frame, 0, 0, -1 if x < x0 or (y == t - 1 and x < cx) else 1)
    for x in range(x0, x1 + 1):
        for y in range(top(x), base + 1):
            if leaf is None:
                c.p[x, y] = K if y < top(x) + 2 or x == x0 else DARK
            else:
                c.p[x, y] = color(leaf, x - x0, y - base + 60, 1 if y == top(x) else 0)
    if leaf is not None:
        if double:
            c.rect(cx, top(cx), cx, base, K)
        for y in (base - 2, base - h + 1 + max(2, h // 3)):
            for x in range(x0, x1 + 1):
                if studs or x in (x0, x0 + 1):
                    if y >= top(x) and not (double and x == cx):
                        c.p[x, y] = STEEL[1 if (x - x0) % 2 else 2]


def portcullis(c, cx, base, w, h, frame=None):
    """Grand porche voûté, herse à demi levée."""
    door(c, cx, base, w, h, None, frame)
    x0 = cx - w // 2
    for x in range(x0 + 1, x0 + w, 2):
        for y in range(base - h + 2, base - h // 3):
            if c.p.get((x, y)) in (K, DARK):
                c.p[x, y] = STEEL[1]


def window(c, x, y, w=3, h=4, lit=False, frame=None, arch=False, cross=False):
    """Fenêtre d'ouverture w x h, coin haut gauche (x, y) : `lit` = éclairée. Appui clair dessous."""
    frame = frame or Paint(TIMBER)
    c.rect(x - 1, y - 1, x + w, y + h, color(frame, 0, 0, 1))
    c.rect(x - 1, y + h, x + w, y + h, color(frame, 0, 0, -1))
    glass = Paint(EMBER) if lit is True else Paint(lit) if lit else None
    for i in range(w):
        for j in range(h):
            col = color(glass, 0, 0, -1 if j == 0 and i == 0 else 1 if j == h - 1 else 0) if glass else (K if j == 0
                                                                                                        else INK)
            c.p[x + i, y + j] = col
    if arch and w > 2:
        c.dot(color(frame, 0, 0, 1), (x, y), (x + w - 1, y))
    if cross:
        c.rect(x + w // 2, y, x + w // 2, y + h - 1, color(frame, 0, 0, 1))


def slit(c, x, y, h=4, col=K):
    """Meurtrière, arête éclairée à droite."""
    c.rect(x, y, x, y + h - 1, col)


def steps(c, x0, x1, y, n, paint=None):
    """Perron de n marches qui s'élargit vers le bas."""
    paint = paint or Paint(STONE)
    for i in range(n):
        c.rect(x0 - i, y + i, x1 + i, y + i, color(paint, 0, 0, -1 if i % 2 == 0 else 1))


# ---------------------------------------------------------------- équipe : bannières, drapeaux, écus
def banner(c, x, y, w, h, team, emblem=None, tail="v", rod=True):
    """Bannière pendue de w x h px, coin haut gauche (x, y). tail : "v" (queue d'aronde), "point", "flat".
    `emblem` = (matière, points relatifs) dessiné dessus. Ouvre son propre volume."""
    with c.part() as p:
        for i in range(w):
            d = abs(i - (w - 1) / 2) / max(1, (w - 1) / 2)
            cut = round(d * 2) - 2 if tail == "v" else -round(d * 2) if tail == "point" else 0
            for j in range(h + cut):
                p.p[x + i, y + j] = team[0 if i == 0 or (j == 1 and i < w - 1) else 2 if i == w - 1 else 1]
        if emblem:
            for dx, dy in emblem[1]:
                p.p[x + dx, y + dy] = emblem[0]
        if rod:
            p.rect(x - 1, y - 1, x + w, y - 1, TIMBER[0])


def flag(c, x, top, base, team, w=8, h=5, pole=None, wave=0, side=1):
    """Hampe de `top` à `base` et drapeau flottant (side : 1 à droite, -1 à gauche). Ouvre son propre volume."""
    pole = pole or Paint(TIMBER)
    with c.part() as p:
        p.rect(x, top, x, base, color(pole))
        p.dot(GOLD[1], (x, top - 1))
        for i in range(1, w + 1):
            dy = (0, 0, 1, 1, 0, 0, -1, -1)[(i + wave) % 8]
            cut = 1 if i == w and h > 3 else 0
            for j in range(cut, h - cut):
                p.p[x + side * i, top + j + dy] = team[0 if j == 0 else 2 if j == h - 1 or dy == 1 and i % 4 == 3
                                                      else 1]


def pennant(c, x, top, base, team, w=7, side=1, pole=None):
    """Fanion triangulaire au bout d'une hampe. Ouvre son propre volume."""
    with c.part() as p:
        p.rect(x, top, x, base, color(pole or Paint(TIMBER)))
        for i in range(1, w + 1):
            h = max(1, round(4 * (1 - i / (w + 1))))
            for j in range(h):
                p.p[x + side * i, top + j + (1 if i > w // 2 else 0)] = team[0 if j == 0 else 2 if i > w - 2 else 1]


def shield(c, x, y, paint, boss=None):
    """Écu 5 x 6 px, coin haut gauche (x, y). Dans un `part` ou à même le mur."""
    for j, row in enumerate(("#####", "#####", "#####", "#####", ".###.", "..#..")):
        for i, ch in enumerate(row):
            if ch == "#":
                c.p[x + i, y + j] = color(paint, 0, 0, -1 if i < 2 and j < 4 else 1 if i == 4 else 0)
    if boss:
        c.dot(boss, (x + 2, y + 1), (x + 1, y + 2), (x + 2, y + 2), (x + 3, y + 2), (x + 2, y + 3))


# ---------------------------------------------------------------- accessoires (chacun ouvre son propre volume)
def sprite(c, x, y, rows, pal, line=K):
    """Petit dessin en texte : `rows` = lignes, `pal` = {caractère: couleur}, « . » = vide ; coin haut gauche."""
    with c.part(line) as p:
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch in pal:
                    p.p[x + i, y + j] = pal[ch]


def barrel(c, x, y, mat=WOOD, hoop=STEEL):
    """Tonneau debout de 6 x 7 px, coin haut gauche."""
    sprite(c, x, y, (".aab..", "haabbh", "HHHHHH", "aabbcc", "aabbcc", "HHHHHH", ".abbc."),
           {"a": mat[0], "b": mat[1], "c": mat[2], "h": hoop[1], "H": hoop[2]})


def keg(c, x, y, mat=WOOD, hoop=STEEL):
    """Tonnelet COUCHÉ (fond rond de douves, bonde au milieu) de 7 x 7 px."""
    sprite(c, x, y, ("..HHH..", ".HabcH.", "HaabbcH", "HaakbcH", "HabbbcH", ".HbbcH.", "..HHH.."),
           {"a": mat[0], "b": mat[1], "c": mat[2], "H": hoop[2], "k": K})


def crate(c, x, y, w=7, h=6, mat=WOOD):
    with c.part() as p:
        p.rect(x, y, x + w - 1, y + h - 1, mat[1])
        p.line(x, y + h - 1, x + w - 1, y, mat[2])
        p.rect(x, y, x + w - 1, y, mat[0])
        p.rect(x, y, x, y + h - 1, mat[0])
        p.rect(x + w - 1, y, x + w - 1, y + h - 1, mat[2])
        p.rect(x, y + h - 1, x + w - 1, y + h - 1, mat[2])


def sack(c, x, y, mat=HIDE):
    sprite(c, x, y, ("..a..", ".cbc.", ".aab.", "aabbc", "abbbc", ".bcc."), {"a": mat[0], "b": mat[1], "c": mat[2]})


def hay_bale(c, x, y, w=8, h=5):
    with c.part() as p:
        p.rect(x, y, x + w - 1, y + h - 1, Paint(HAY, straw(2, 4)))
        p.rect(x + 2, y, x + 2, y + h - 1, HAY[3])
        p.rect(x + w - 3, y, x + w - 3, y + h - 1, HAY[3])


def target(c, cx, base, ring, r=4):
    """Cible de paille sur chevalet, anneaux `ring` (ex. team[1]), une flèche plantée. `base` = pied du chevalet."""
    with c.part() as p:
        p.line(cx - r + 1, base, cx, base - 2 * r, TIMBER[1])
        p.line(cx + r - 1, base, cx, base - 2 * r, TIMBER[2])
    with c.part() as p:
        cy = base - r - 3
        p.ellipse(cx, cy, r, r, HAY[1])
        p.ellipse(cx, cy, r - 1, r - 1, FELT[0])
        p.ellipse(cx, cy, r - 2, r - 2, ring)
        p.dot(HAY[0], (cx, cy))


def weapon_rack(c, x, base, kinds="slsa", mat=TIMBER):
    """Râtelier de 4 px par arme (+ 1) ; s épée, l lance, a hache, h hallebarde, b arc, g arquebuse, p pioche."""
    w = 4 * len(kinds)
    for i, k in enumerate(kinds):
        ax = x + 2 + 4 * i
        with c.part() as p:
            if k == "s":
                p.rect(ax, base - 9, ax, base - 3, IRON[0])
                p.dot(BRASS[1], (ax - 1, base - 3), (ax, base - 3), (ax + 1, base - 3), (ax, base - 2))
            elif k == "g":
                p.rect(ax, base - 11, ax, base - 5, BRASS[1])
                p.rect(ax, base - 11, ax, base - 11, BRASS[0])
                p.rect(ax, base - 4, ax, base - 1, WOOD[2])
            elif k == "b":
                p.dot(WOOD[1], (ax, base - 10), (ax + 1, base - 9), (ax + 1, base - 8), (ax + 1, base - 7),
                      (ax + 1, base - 6), (ax + 1, base - 5), (ax + 1, base - 4), (ax, base - 3))
                p.rect(ax - 1, base - 9, ax - 1, base - 4, FELT[1])
            else:
                p.rect(ax, base - 11, ax, base - 1, WOOD[1])
                p.dot(IRON[0], (ax, base - 12), (ax, base - 11))
                if k in "ah":
                    p.dot(IRON[1], (ax + 1, base - 11), (ax + 1, base - 10), (ax + 1, base - 9), (ax - 1, base - 10))
                    p.dot(IRON[0], (ax + 1, base - 11))
    with c.part() as p:
        p.rect(x, base - 4, x + w, base - 4, mat[0])
        p.rect(x, base - 3, x, base, mat[1])
        p.rect(x + w, base - 3, x + w, base, mat[2])


def torch(c, x, y, fire=EMBER, pole=5):
    """Torche ou brasero sur pied : flamme de 3 px de large, `y` = pointe de la flamme."""
    sprite(c, x - 1, y, (".b.", ".ab", "bab", ".c."), {"a": fire[0], "b": fire[1], "c": fire[2]})
    if pole:
        with c.part() as p:
            p.rect(x - 1, y + 4, x + 1, y + 4, STEEL[1])
            p.rect(x, y + 5, x, y + 4 + pole, STEEL[2])


def brazier(c, x, y, fire=EMBER, mat=STEEL):
    """Vasque de fer sur trépied, 7 px de large ; (x, y) = coin haut gauche, 10 px de haut."""
    sprite(c, x, y, ("...b...", "..bab..", ".bbaab.", ".caabc.", "IIIIIII", ".iiiii.", "..iii..", "..i.i..", ".i...i."),
           {"a": fire[0], "b": fire[1], "c": fire[2], "I": mat[0], "i": mat[2]})


def chimney(c, cx, r, top, base, paint, glow=EMBER, bands=True):
    """Cheminée ronde : fût, couronne débordante, foyer rougeoyant au sommet. Ouvre ses volumes."""
    with c.part() as p:
        cylinder(p, cx, r, top + 2, base, paint, sag=1, foot=0)
        if bands:
            for y in range(top + 7, base - 2, 7):
                p.rect(cx - r, y, cx + r, y, STEEL[2])
                p.dot(STEEL[0], (cx - r + 1, y))
    with c.part() as p:
        p.rect(cx - r - 1, top, cx + r + 1, top + 2, paint)
        p.rect(cx - r - 1, top, cx + r + 1, top, color(paint, 1, 1, -1))
        p.rect(cx + r, top + 1, cx + r + 1, top + 2, color(paint, 1, 1, 1))
        if glow:
            p.rect(cx - r + 1, top, cx + r - 1, top, glow[2])
            p.rect(cx - r + 1, top, cx, top, glow[1])
        else:
            p.rect(cx - r + 1, top, cx + r - 1, top, K)


def furnace(c, cx, base, w, h, fire=EMBER, frame=None, anvil=True):
    """Bouche de forge voûtée de w x h px, feu qui la remplit à moitié, enclume devant. Ouvre son volume."""
    with c.part() as p:
        door(p, cx, base, w, h, None, frame or Paint(BRICK, plain, -1))
        half = w // 2
        for x in range(-half + 1, half):
            tall = h * .62 * (1 - (abs(x) / half) ** 2) + noise(x, h, 8) % 3
            for j in range(max(1, round(tall))):
                t = j / max(1, tall)
                q = (cx + x, base - j)
                if p.p.get(q) == DARK:
                    p.p[q] = fire[0 if t < .35 and abs(x) < half * .5 else 1 if t < .7 else 2]
    if anvil:
        sprite(c, cx - 3, base - 4, ("iIIIIII", ".iiIIi.", "..ddd..", ".ddddd."),
               {"I": STEEL[0], "i": STEEL[1], "d": STEEL[2]})


def cannon(c, x, y, n, side=1, mat=BRASS, slope=.34, cart=True):
    """Canon de `n` px de long, culasse en (x, y), pointé vers `side` et un peu vers le haut ; `cart` : roue d'affût."""
    with c.part() as p:
        for i in range(-1, n):
            a, b = x + side * i, y - round(i * slope)
            r = 1 if i == -1 else 3 if i < n * .3 or i >= n - 2 else 2
            for k in range(-r, r + 1):
                ring = i in (round(n * .3), round(n * .6)) or i == n - 3
                p.p[a, b + k] = mat[(0 if k == -r else 2 if k == r else 1) + (1 if ring else 0)]
        b = y - round((n - 1) * slope)
        p.rect(x + side * (n - 1), b - 1, x + side * (n - 1), b + 1, K)
    if cart:
        wheel(c, x + side * round(n * .3), y + 2, 3)


def smoke(c, x, y, mat=FELT):
    """Volute de fumée stylisée, opaque, qui monte vers la droite depuis (x, y) ; ~8 px de haut."""
    with c.part(mat[2]) as p:
        p.ellipse(x, y - 1, 1, 1, mat[0])
        p.ellipse(x + 2, y - 4, 2, 1, mat[0])
        p.dot(mat[1], (x + 1, y), (x + 3, y - 3), (x + 4, y - 4))


def boulder(c, cx, base, rx, ry, mat=ROCK, seed=0, moss=False, peak=2.4):
    """Rocher à facettes posé sur `base`, irrégulier ; `moss` : dessus moussu ;
    `peak` : forme, 1 = pic pointu, 2.4 = dos rond. Hauteur ~ 2 x ry."""
    with c.part() as p:
        for x in range(-rx, rx + 1):
            a = x / (rx + .5)
            h = round(2 * ry * (1 - abs(a) ** peak)) - noise((x + rx) // 3, 7, seed) % 3
            for j in range(max(1, h)):
                t = j / max(1, 2 * ry)
                lum = a * .8 - t + .5
                s = -1 if lum < -.45 else 1 if lum > .35 else 0
                m = MOSS if moss and j >= h - 2 else mat
                p.p[cx + x, base - j] = Paint(m, craggy(seed)).at(x + rx, j, s)


def crystal(c, cx, base, h, mat=CRYSTAL, w=2):
    """Cristal taillé, pointe en haut : facette gauche claire, droite sombre ; demi-largeur w."""
    with c.part() as p:
        for j in range(h):
            r = min(w, j) if j < h * .5 else min(w, h - 1 - j + w // 2)
            for x in range(-r, r + 1):
                p.p[cx + x, base - h + 1 + j] = mat[0 if x < 0 else 1 if x == 0 else 2]


def skull(c, x, y, mat=BONE, eyes=K):
    """Crâne 5 x 5 px."""
    sprite(c, x, y, (".aab.", "aaabb", "aeeeb".replace("eee", "e" + "a" + "e"), "abkbc", ".b.b."),
           {"a": mat[0], "b": mat[1], "c": mat[2], "e": eyes, "k": K})


def tusk(c, x, base, h, side=1, mat=BONE):
    """Défense courbe plantée en (x, base), pointe recourbée vers `side`."""
    with c.part() as p:
        for j in range(h):
            t = j / max(1, h - 1)
            bend = round(-side * 1.6 * math.sin(math.pi * min(1, t * 1.1)) + side * t * t * 3)
            w = 2 if t < .35 else 1 if t < .75 else 0
            for i in range(w + 1):
                p.p[x + bend + i, base - j] = mat[0 if i == 0 else 1 if i == 1 else 2]


def rune(c, x, y, k=0, col=EMBER[1]):
    """Rune gravée 3 x 5 px, 6 dessins ; à même le mur."""
    glyph = (("#.#", "##.", "#..", "##.", "#.#"), (".#.", "###", "#.#", ".#.", ".#."), ("##.", "#.#", "##.", "#..",
             "#.."), ("#.#", "#.#", ".#.", "#.#", "#.#"), ("..#", ".##", "#.#", "##.", "#.."), (".#.", "#.#", ".#.",
             "#.#", ".#."))
    for j, row in enumerate(glyph[k % 6]):
        for i, ch in enumerate(row):
            if ch == "#":
                c.p[x + i, y + j] = col


def sandbags(c, x0, x1, base, rows=2, mat=CANVAS_CLOTH):
    """Mur de sacs de sable de 6 x 3 px en quinconce."""
    with c.part() as p:
        for r in range(rows):
            y = base - 3 * r - 2
            for x in range(x0 + (3 if r % 2 else 0), x1 - 4 - (2 if r % 2 else 0), 6):
                p.rect(x, y, x + 5, y + 2, mat[1])
                p.rect(x + 1, y, x + 4, y, mat[0])
                p.rect(x, y + 2, x + 5, y + 2, mat[2])
                p.rect(x + 5, y, x + 5, y + 2, mat[2])


def fence(c, x0, x1, top, base, mat=TIMBER, step=6):
    """Clôture à deux lisses."""
    with c.part() as p:
        for y in (top + 2, (top + base) // 2 + 1):
            p.rect(x0, y, x1, y, mat[0])
        for x in range(x0, x1 + 1, step):
            p.rect(x, top, x, base, mat[1])
            p.dot(mat[0], (x, top))


def wheel(c, cx, cy, r, mat=TIMBER):
    """Roue à rayons."""
    with c.part() as p:
        for x in range(-r, r + 1):
            for y in range(-r, r + 1):
                d = math.hypot(x, y)
                if d <= r + .3:
                    p.p[cx + x, cy + y] = mat[0 if x + y < 0 else 1] if d > r - 1 else (
                        mat[1] if x == 0 or y == 0 else DARK)
        p.dot(IRON[1], (cx, cy))


def tent(c, cx, half, top, base, paint, flap=True, poles=True):
    """Tente conique ou en A : pan gauche clair, droit sombre, entrée sombre, perches croisées."""
    if poles:
        with c.part() as p:
            p.line(cx - 2, top - 3, cx + 1, top + 1, TIMBER[0])
            p.line(cx + 2, top - 3, cx - 1, top + 1, TIMBER[1])
    with c.part() as p:
        for y in range(top, base + 1):
            h = round(half * ((y - top) / max(1, base - top)) ** .9)
            for x in range(-h, h + 1):
                s = -1 if x < -h * .25 else 1 if x > h * .45 else 0
                p.p[cx + x, y] = color(paint, x + 60, y - top, s)
        if flap:
            fh = (base - top) // 2
            for j in range(fh):
                w = round(j * .35)
                p.rect(cx - w, base - fh + 1 + j, cx + w, base - fh + 1 + j, K if j < 2 else DARK)


def trunk(c, cx, top, base, r, mat=TIMBER, flare=2):
    """Tronc d'arbre évasé au pied, écorce en stries."""
    with c.part() as p:
        for y in range(top, base + 1):
            w = r + (flare - (base - y) if base - y < flare else 0)
            for x in range(-w, w + 1):
                s = -1 if x < -w * .4 else 1 if x > w * .4 else 0
                p.p[cx + x, y] = Paint(mat).at(0, 0, s + (1 if noise(x, y // 4, 4) > 215 else 0))


def leaves(c, cx, cy, rx, ry, mat=LEAF, seed=0):
    """Touffe de feuillage ombrée en boule."""
    with c.part() as p:
        p.ellipse(cx, cy, rx, ry, Paint(mat, foliage(seed)), ball=True)
        for x, y in list(p.p):                                          # bord dentelé
            if noise(x // 2, y // 2, seed) > 200 and sum(q in p.p for q in ((x + 1, y), (x - 1, y), (x, y + 1),
                                                                          (x, y - 1))) < 4:
                del p.p[x, y]


# ---------------------------------------------------------------- planches, contrôles, aperçus
def registry(strict=True):
    """{ligne: dessin} de tous les modules présents ; un module ABSENT est ignoré. Une erreur dans un module remonte,
    ou est seulement signalée si `strict` est faux (aperçus : le module d'un autre, en chantier, ne gêne pas)."""
    halls = {}
    for f in FACTIONS:
        if (HERE / f"halls_{f}.py").exists():
            try:
                found = importlib.import_module(f"halls_{f}").HALLS
            except Exception as e:
                if strict:
                    raise
                print(f"halls_{f} ignoré : {e!r}")
                continue
            for row, draw in found.items():
                assert 0 <= row < ROWS and row not in halls, f"ligne {row} ({f})"
                halls[row] = draw
    return halls


def render(draw, tier, team):
    got = draw(tier, team)
    if isinstance(got, dict):
        c = Canvas()
        c.p = got
        got = c
    return got.image() if isinstance(got, Canvas) else got


def check(row, tier, red, blue):
    """Une ligne de contrôle : boîte du dessin, part d'équipe, défauts éventuels."""
    box = red.getbbox()
    pr, pb = ([im.getpixel((x, y)) for y in range(CELL) for x in range(CELL)] for im in (red, blue))
    solid = sum(1 for a in pr if a[3])
    diff = [(a, b) for a, b in zip(pr, pb) if a != b]
    share = 100 * len(diff) / max(1, solid)
    bad = []
    if any(a[3] not in (0, 255) for a in pr):
        bad.append("transparence partielle")
    if any(a not in RED or b not in BLUE for a, b in diff):
        bad.append("pixels d'équipe hors des triples")
    if any(a == b and (a in RED or a in BLUE) for a, b in zip(pr, pb)):
        bad.append("couleur d'équipe figée")
    if not box or box[0] < 1 or box[1] < 1 or box[2] > CELL - 1 or box[3] > CELL - 1:
        bad.append("touche le bord")
    elif not 67 <= box[3] <= 70:
        bad.append("pied hors de 66-69")
    if not 12 <= share <= 25:
        bad.append("part d'équipe hors de 12-25 %")
    size = f"{box[2] - box[0]}x{box[3] - box[1]}" if box else "vide"
    return f"ligne {row:2} T{tier} : {size:6} équipe {share:4.1f} %  {' ; '.join(bad)}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", metavar="DOSSIER")
    ap.add_argument("rows", nargs="*", type=int)
    args = ap.parse_args()
    halls = registry(strict=not args.preview)
    if args.rows and not args.preview:
        ap.error("des lignes seules : seulement avec --preview (sinon les planches seraient incomplètes)")
    sheets = [Image.new("RGBA", (CELL * COLS, CELL * ROWS)) for _ in range(2)]
    for row, draw in sorted(halls.items()):
        if args.rows and row not in args.rows:
            continue
        for tier in (1, 2, 3):
            pair = [render(draw, tier, team) for team in (RED, BLUE)]
            for sheet, im in zip(sheets, pair):
                sheet.paste(im, (CELL * (tier - 1), CELL * row))
            print(check(row, tier, *pair))
    if args.preview:                                                    # n'écrit PAS les planches du jeu
        out = Path(args.preview)
        out.mkdir(parents=True, exist_ok=True)
        for row in args.rows or sorted(halls):
            red, blue = (s.crop((0, CELL * row, CELL * COLS, CELL * (row + 1))) for s in sheets)
            page = Image.new("RGBA", (CELL * COLS * 4 + 8, CELL * 6 + 8), (106, 153, 78, 255))
            for im, k, x, y in ((red, 4, 4, 4), (blue, 2, 4, CELL * 4 + 4), (red, 1, CELL * COLS * 2 + 40,
                                                                             CELL * 4 + 30)):
                im = im.resize((im.width * k, im.height * k), Image.NEAREST)
                page.paste(im, (x, y), im)
            page.save(out / f"hall_{row:02}.png")
        return
    for sheet, name in zip(sheets, ("Halls.png", "HallsAlt.png")):
        sheet.save(OUT / name)
        print(OUT / name, sheet.size)


if __name__ == "__main__":
    main()
