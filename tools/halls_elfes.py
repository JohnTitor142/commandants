"""Casernes des ELFES (lignes 4 et 5 de Halls.png) : Salle des lames (nef de bois blanc à pignon en accolade, voiles
de soie tendues, toit de feuilles) et Pavillon des archers (plates-formes dans un grand arbre).
Outils : `build_halls`."""
import math

from build_halls import (BRASS, CRYSTAL, DARK, EMBER, GOLD, WHITEWOOD, Canvas, K, Paint, banner,
                         crystal, leaves, noise, planks, rgb, roof_cone, target, wall)

JADE = rgb("#a2dcae", "#54a684", "#347660", "#1e4c46")                  # feuilles d'argent, plus froides que l'herbe
CROWN = rgb("#92cc70", "#4c9456", "#2e6848", "#1c4238")                 # ramure du grand arbre
BARK = rgb("#d8c4a0", "#b09874", "#80694e", "#584636")                  # écorce pâle
PALE = Paint(WHITEWOOD, planks(4, 2))


def scales(w=5, h=4, seed=0):
    """Feuilles posées en écailles : pointe en bas, nervure claire, creux sombre entre deux pointes."""
    def f(u, v):
        row = v // h
        k = (u + (w // 2 + 1 if row % 2 else 0)) % w
        d = abs(k - w // 2)
        if v % h == h - 1:
            return 1 if d == 0 else 2
        if v % h == h - 2 and d == w // 2:
            return 2
        return 0 if d == 0 and v % h < 2 or noise((u - k), row, seed) < 40 else 1
    return f


LEAFROOF = Paint(JADE, scales(5, 4, 1))


def ogee(half, rise, lift=2):
    """Profil d'un pignon en accolade : f(x) = hauteur au-dessus de l'égout, pointe élancée, bords retroussés."""
    def f(x):
        a = min(1, abs(x) / half)
        return math.floor(rise * (1 - a) ** 1.55 + lift * max(0, (a - .7) / .3) ** 2 + .5)
    return f


def nave(c, cx, half, inner, eave, rise, depth, base, roof=LEAFROOF, lift=3):
    """Nef vue de face : façade de bois blanc (demi-largeur `inner`) sous un toit en accolade (`half`)."""
    f = ogee(half, rise, lift)
    with c.part() as p:
        wall(p, cx - inner, cx + inner, eave - 1, base, PALE, eave=2)
        for x in range(-inner, inner + 1):
            for y in range(eave - f(x), eave):
                p.p[cx + x, y] = PALE.at(x + inner, y + 60, 1 if x > inner - 2 else 0)
    with c.part() as p:                                                 # toit : même courbe décalée vers le fond
        for x in range(-half, half + 1):
            front, near = eave - f(x), eave - f(max(0, abs(x) - 1))
            s = -1 if x < 0 else 1
            for k in range(1, depth + 1):
                y = front - k
                p.p[cx + x, y] = roof.at(x + 100, k + 40, s if k < depth or x < 0 else 0)
            for y in range(min(front, near + 1), front + 1):            # rive de bois blanc
                p.p[cx + x, y] = WHITEWOOD[0 if x <= 0 else 1]
            p.p[cx + x, front + 1] = WHITEWOOD[2]
    top = eave - rise
    with c.part() as p:                                                 # épi de faîtage
        p.dot(GOLD[0], (cx, top - 5), (cx, top - 4), (cx - 1, top - 2))
        p.dot(GOLD[1], (cx, top - 3), (cx, top - 2), (cx, top - 1), (cx, top))
        p.dot(GOLD[2], (cx + 1, top - 2))


def lancet(c, cx, base, w, h, fill=None, frame=WHITEWOOD, split=False):
    """Ouverture en lancette de w x h px (w impair) ; `fill` = matière éclairée, planches (Paint) ou None = sombre."""
    r = w // 2

    def half(j):                                                        # demi-largeur à j px sous la pointe
        return min(r, math.floor(r * math.sin(min(1, j / (r * 1.7 + 1)) * math.pi / 2) + .5))
    for j in range(-1, h):
        n = half(j) if j >= 0 else -1
        for x in range(-n - 1, n + 2):
            c.p[cx + x, base - h + 1 + j] = frame[0 if x <= 0 else 2]
    for j in range(h):
        n = half(j)
        for x in range(-n, n + 1):
            y = base - h + 1 + j
            if fill is None:
                c.p[cx + x, y] = K if abs(x) == n else DARK
            elif isinstance(fill, Paint):
                c.p[cx + x, y] = fill.at(x + r, j)
            else:
                c.p[cx + x, y] = fill[0 if j < h * .35 and x <= 0 else 2 if j > h - 3 else 1]
    if split:
        c.rect(cx, base - h + 1, cx, base, K)


def sail(c, x0, y0, x1, y1, drop, team, belly=4):
    """Voile de soie tendue de la nef (x0, y0) jusqu'au mât (x1, y1) : bord haut creusé, bas en feston galonné d'or."""
    side = 1 if x1 > x0 else -1
    n = abs(x1 - x0)
    with c.part() as p:
        for i in range(n + 1):
            t = i / n
            top = round(y0 + (y1 - y0) * t + belly * math.sin(math.pi * t))
            low = top + round(drop * (1 - .55 * t)) + (0 if i % 6 in (0, 5) else 1)
            for y in range(top, low + 1):
                tone = 0 if y == top or i % 6 == 2 else 2 if i % 6 == 5 or side > 0 and i > n - 3 else 1
                p.p[x0 + side * i, y] = GOLD[1 if i % 6 not in (0, 5) else 2] if y == low else team[tone]


def mast(c, x, top, base):
    with c.part() as p:
        p.rect(x, top, x, base, WHITEWOOD[0])
        p.rect(x + 1, top, x + 1, base, WHITEWOOD[2])
        p.dot(GOLD[1], (x, top - 1), (x + 1, top - 1))


ANTLERS = ("#..#.......#..#", "#..#.......#..#", "##.#.#...#.#.##", ".###.#...#.###.", "..####...####..",
           "....##...##....", ".....#.#.#.....", "......###......", "......###......", ".......#.......")


def antlers(c, cx, y):
    """Tête de cerf aux grands bois d'or, sculptée au pignon ; y = haut de la ramure (15 x 10 px)."""
    with c.part(BRASS[3]) as p:
        for j, row in enumerate(ANTLERS):
            for i, ch in enumerate(row):
                if ch == "#":
                    p.p[cx - 7 + i, y + j] = GOLD[0 if i < 7 and j < 7 else 1 if i < 8 else 2]


def leaf_spire(c, cx, r, top, eave, base, roof, windows=2, lit=EMBER):
    """Tourelle élancée de bois blanc sous une flèche de feuilles effilée."""
    with c.part() as p:
        for y in range(eave - 1, base + 1):
            t = (y - eave) / (base - eave)
            w = r - 1 - round(1.2 * math.sin(math.pi * min(1, t * 1.05))) + (1 if y > base - 3 else 0)
            for x in range(-w, w + 1):
                a = x / (w + .5)
                p.p[cx + x, y] = PALE.at(x + 8, y, (0 if a < .3 else 1 if a < .75 else 2) + (1 if y < eave + 2 else 0))
    for i in range(windows):
        lancet(c, cx, eave + 10 + 13 * i, 3, 7, lit)
    with c.part() as p:
        roof_cone(p, cx, r + 2, top, eave + 1, roof, flare=.55, sag=3)
    with c.part() as p:
        p.dot(GOLD[0], (cx, top - 2), (cx, top - 1))
        p.dot(GOLD[1], (cx, top))


def aisle(c, x0, x1, top, base, windows, lit=EMBER):
    """Bas-côté de bois blanc à lancettes éclairées, au fond sous les voiles."""
    with c.part() as p:
        wall(p, x0, x1, top, base, PALE, eave=2)
    for x in windows:
        lancet(c, x, base - 4, 3, 8, lit)


GATE = Paint(rgb("#8cc8a4", "#4c9478", "#30685a", "#1e4640"), planks(3))


def side_gable(c, cx, half, eave, base, roof):
    """Chapelle latérale : petite nef à lancette éclairée."""
    nave(c, cx, half, half - 2, eave, 14, 10, base, roof)
    lancet(c, cx, base - 6, 5, 11, EMBER)


def salle_des_lames(tier, team):
    c = Canvas()
    if tier == 1:
        aisle(c, 13, 59, 49, 66, (17, 55))
        nave(c, 36, 17, 13, 50, 25, 7, 67, lift=1)
        for s in (-1, 1):
            sail(c, 36 + 14 * s, 46, 36 + 27 * s, 51, 10, team, 3)
        mast(c, 8, 48, 67)
        mast(c, 63, 48, 67)
        lancet(c, 36, 46, 5, 11, EMBER)
        lancet(c, 36, 67, 9, 14, GATE, split=True)
        for x in (25, 43):
            banner(c, x, 52, 5, 12, team, BLADE, "point")
        return c
    if tier == 2:
        leaf_spire(c, 61, 6, 9, 32, 67, LEAFROOF)
        aisle(c, 7, 53, 48, 66, (11, 49))
        nave(c, 30, 20, 16, 48, 29, 8, 67, lift=1)
        sail(c, 14, 42, 3, 50, 14, team, 3)
        sail(c, 46, 42, 57, 50, 14, team, 3)
        mast(c, 2, 47, 67)
        mast(c, 57, 47, 67)
        lancet(c, 30, 36, 5, 9, EMBER)
        antlers(c, 30, 39)
        lancet(c, 30, 67, 11, 16, GATE, split=True)
        for x in (16, 39):
            banner(c, x, 49, 6, 15, team, BLADE_L, "point")
        return c
    # T3 : haute nef entre deux flèches, chapelles latérales, rosace de cristal, grande ramure d'or
    for x in (17, 55):
        leaf_spire(c, x, 6, 6, 27, 60, LEAFROOF, 1)
    nave(c, 36, 21, 17, 44, 33, 7, 67, lift=1)
    for x in (13, 59):
        side_gable(c, x, 10, 52, 67, Paint(team, scales(5, 4, 3)))
    lancet(c, 36, 32, 5, 11, CRYSTAL)
    antlers(c, 36, 35)
    lancet(c, 36, 67, 13, 19, GATE, split=True)
    for x in (24, 43):
        banner(c, x, 49, 6, 17, team, BLADE_L, "point")
    return c


BLADE = (GOLD[1], [(2, 2), (2, 3), (2, 4), (2, 5), (1, 6), (2, 6), (3, 6), (2, 7)])     # emblème : une lame
BLADE_L = (GOLD[1], [(x, y) for x in (2, 3) for y in range(3, 10)] + [(1, 8), (4, 8)])


# ---------------------------------------------------------------- ligne 5 : Pavillon des archers
def deck(c, cx, y, r, rail=None):
    """Plate-forme ronde vue d'un peu haut : plancher, tranche, garde-corps ajouré devant (ou drap `rail` d'équipe)."""
    ry = max(2, r // 5)
    with c.part() as p:
        for x in range(-r, r + 1):
            d = round(ry * math.sqrt(1 - (x / (r + .5)) ** 2))
            for j in range(-d, d + 1):
                p.p[cx + x, y + j] = Paint(WHITEWOOD, planks(3)).at(x + r, 0, 1)
            for j in range(3):
                p.p[cx + x, y + d + j] = WHITEWOOD[0 if j == 0 else 1 if x < r * .5 else 2] if j < 2 else BRASS[2]


def railing(c, cx, y, r, team=None, cloth=None):
    """Garde-corps courbe de la plate-forme (mêmes cx, y, r) ; `cloth` = (x0, x1) tendu de drap d'équipe."""
    ry = max(2, r // 5)
    with c.part() as p:
        for x in range(-r, r + 1):
            d = round(ry * math.sqrt(1 - (x / (r + .5)) ** 2))
            p.p[cx + x, y + d - 5] = WHITEWOOD[0]
            draped = cloth and cloth[0] <= x <= cloth[1]
            if draped:
                for j in range(-4, 3):
                    p.p[cx + x, y + d + j] = GOLD[1] if j == 2 else team[0 if (x + 60) % 5 == 1 else 2
                                                                         if (x + 60) % 5 == 4 else 1]
            elif (x + r) % 4 == 0:
                p.rect(cx + x, y + d - 4, cx + x, y + d - 1, WHITEWOOD[1])


def pavilion(c, cx, floor, r, h, cone, roof, lit=None):
    """Kiosque : fond sombre, colonnettes blanches, chapeau effilé à bord retroussé, épi d'or."""
    with c.part() as p:
        p.rect(cx - r, floor - h, cx + r, floor, DARK)
        if lit:
            p.ellipse(cx, floor - h // 2, 1, 2, lit[1])
            p.dot(lit[0], (cx, floor - h // 2), (cx, floor - h // 2 - 1))
        for x in (cx - r, cx - r // 2, cx + r // 2, cx + r):
            p.rect(x, floor - h, x, floor, WHITEWOOD[0 if x < cx else 1])
    top = floor - h - cone
    with c.part() as p:
        roof_cone(p, cx, r + 4, top, floor - h + 2, roof, flare=.45, sag=3)
        for s in (-1, 1):
            p.dot(GOLD[1], (cx + s * (r + 4), floor - h - 2), (cx + s * (r + 5), floor - h - 3))
    with c.part() as p:
        p.rect(cx, top - 3, cx, top, GOLD[1])
        p.dot(GOLD[0], (cx, top - 3))


def great_trunk(c, cx, top, base, r, door_h):
    """Tronc noueux aux racines étalées, porte en lancette, lierre."""
    with c.part() as p:
        for y in range(top, base + 1):
            d = base - y
            w = r + round(9 * max(0, 1 - d / 9) ** 2) + (round((3 - (y - top)) * .8) if y - top < 3 else 0)
            for x in range(-w, w + 1):
                if d < 2 and noise((x + 40) // 3, 1, 3) > 150 and abs(x) > r:
                    continue
                a = x / (w + .5)
                s = (-1 if a < -.45 else 1 if a > .35 else 0) + (1 if noise(x + (y // 5) % 2, y // 7, 4) > 205 else 0)
                p.p[cx + x, y] = Paint(BARK).at(0, 0, s)
    lancet(c, cx, base, 7, door_h, GATE, split=False)
    c.dot(GOLD[0], (cx + 2, base - door_h // 2))


def stair(c, x0, y0, x1, y1):
    """Escalier volant : marches blanches portées par un limon, main courante."""
    n = max(1, abs(y1 - y0) // 3)
    with c.part() as p:
        p.line(x0 + 1, y0 + 2, x1 + 1, y1 + 2, BARK[1], 3)
    with c.part() as p:
        for i in range(n + 1):
            x, y = round(x0 + (x1 - x0) * i / n), round(y0 + (y1 - y0) * i / n)
            p.rect(x - 2, y, x + 2, y, WHITEWOOD[0])
            p.rect(x - 2, y + 1, x + 2, y + 1, WHITEWOOD[2])
            p.rect(x - 1, y + 2, x + 1, y + 2, BARK[2])


def lantern(c, x, y, mat=EMBER):
    """Lanterne pendue sous une plate-forme."""
    with c.part() as p:
        p.dot(BRASS[1], (x, y))
        p.dot(mat[0], (x, y + 1), (x, y + 2))
        p.dot(mat[1], (x - 1, y + 2), (x + 1, y + 2), (x, y + 3))


def pavillon_des_archers(tier, team):
    c = Canvas()
    silk = Paint(team, scales(5, 4, 3))
    if tier == 1:
        leaves(c, 22, 31, 11, 9, CROWN, 14)
        leaves(c, 50, 30, 11, 9, CROWN, 2)
        great_trunk(c, 36, 44, 67, 6, 12)
        deck(c, 36, 45, 22)
        pavilion(c, 36, 45, 11, 11, 15, silk)
        railing(c, 36, 45, 22, team, (-5, 5))
        leaves(c, 14, 40, 6, 4, CROWN, 3)
        leaves(c, 59, 41, 5, 4, CROWN, 5)
        stair(c, 58, 65, 50, 53)
        target(c, 17, 68, team[1])
        lantern(c, 47, 54)
        return c
    if tier == 2:
        leaves(c, 18, 26, 13, 12, CROWN, 1)
        leaves(c, 45, 18, 13, 10, CROWN, 2)
        leaves(c, 60, 30, 8, 8, CROWN, 9)
        great_trunk(c, 38, 38, 67, 7, 13)
        with c.part() as p:                                             # maîtresse branche du belvédère
            p.line(33, 57, 20, 51, BARK[1], 3)
        deck(c, 42, 39, 23)
        pavilion(c, 42, 39, 11, 11, 17, silk, EMBER)
        railing(c, 42, 39, 23, team, (-6, 6))
        deck(c, 14, 50, 12)
        pavilion(c, 14, 50, 6, 9, 11, LEAFROOF)
        railing(c, 14, 50, 12, team, (-3, 3))
        stair(c, 64, 65, 54, 48)
        target(c, 13, 68, team[1])
        lantern(c, 50, 49)
        return c
    # T3 : troisième étage et flèche de cristal, deux belvédères, porte et cristaux des arcanistes
    leaves(c, 17, 27, 14, 13, CROWN, 1)
    leaves(c, 55, 27, 14, 13, CROWN, 2)
    leaves(c, 36, 20, 16, 9, CROWN, 6)
    great_trunk(c, 36, 40, 67, 8, 15)
    with c.part() as p:
        p.line(30, 58, 18, 52, BARK[1], 3)
        p.line(42, 58, 54, 52, BARK[2], 3)
    pavilion(c, 36, 22, 6, 7, 9, silk, CRYSTAL)
    pavilion(c, 36, 40, 11, 13, 9, silk, CRYSTAL)
    deck(c, 36, 41, 21)
    railing(c, 36, 41, 21, team, (-6, 6))
    for x in (14, 58):
        deck(c, x, 51, 11)
        pavilion(c, x, 51, 6, 9, 11, LEAFROOF)
        railing(c, x, 51, 11, team, (-3, 3))
    for x, y in ((5, 24), (67, 24)):
        crystal(c, x, y, 9, CRYSTAL, 2)
    crystal(c, 50, 68, 9, CRYSTAL, 2)
    crystal(c, 55, 68, 6, CRYSTAL, 1)
    target(c, 15, 68, team[1])
    return c


HALLS = {4: salle_des_lames, 5: pavillon_des_archers}
