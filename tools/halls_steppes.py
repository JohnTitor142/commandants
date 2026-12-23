"""Casernes des CLANS DES STEPPES (lignes 14 et 15 de Halls.png) : Écurie (grande yourte et son enclos à chevaux) et
Camp de chasse (tentes coniques serrées, séchoirs à peaux, longs rubans de vent). Outils : `build_halls`."""
import math

from build_halls import (BRASS, CRYSTAL, DARK, FELT, GOLD, HIDE, IRON, TIMBER, WOOD, Canvas, K, Paint, boards,
                         color, crystal, cylinder, door, fence, hay_bale, planks, rgb, skull, sprite, steps,
                         wall, weapon_rack)

BAY = rgb("#c08050", "#965a34", "#6a3c26", "#38221c")                  # robes de cheval : bai, isabelle, gris
DUN = rgb("#f0cc88", "#d4a45c", "#a4783e", "#4a3424")
GREY = rgb("#f2efe8", "#cfcac2", "#9c958e", "#4c4648")


# ---------------------------------------------------------------- yourtes
def yurt(c, team, cx, r, top, eave, base, n=9, cr=None, doorway=None, tall=False):
    """Yourte : mur rond de feutre à frise d'équipe, toit bombé aux pans alternés feutre / équipe, couronne de bois.
    `eave` = bas du toit ; `n` pans (impair) ; `cr` = demi-largeur de la couronne ; `doorway` = (largeur, hauteur)."""
    cr = cr or max(2, r // 5)
    with c.part() as p:                                                 # mur et cordes
        cylinder(p, cx, r, eave - 2, base, Paint(FELT), sag=3)
        for x in range(-r, r + 1):
            d = round(3 * math.sqrt(1 - (x / (r + .5)) ** 2)) - 3
            s = 0 if x < -r * .3 else 2 if x > r * .6 else 1
            for y in range(eave + 3, eave + 7):                         # frise : dents claires sur bande d'équipe
                tooth = (x + 60) % 6
                pale = (y - eave - 3) in ((1, 2) if tooth == 0 else (2,) if tooth in (1, 5) else ())
                p.p[cx + x, y + d] = FELT[0] if pale else team[s]
            p.p[cx + x, base - 2 + d] = color(Paint(HIDE), 0, 0, 1 if x > r * .3 else 0)
    with c.part() as p:                                                 # toit
        h = eave - top
        for y in range(top, eave + 4):
            t = min(1, (y - top) / h)
            w = cr + (r + 2 - cr) * (t ** (1.25 if tall else .8))
            for x in range(-math.floor(w + .5), math.floor(w + .5) + 1):
                a = max(-1, min(1, x / (w + .5)))
                if y > eave + round(3 * math.sqrt(1 - a * a)):
                    continue
                sector = min(n - 1, int((math.asin(a) / math.pi + .5) * n))
                s = -1 if a < -.35 and t < .85 else 1 if a > .4 else 0
                if y >= eave + round(3 * math.sqrt(1 - a * a)) - 1:
                    p.p[cx + x, y] = color(Paint(HIDE), 0, 0, 1 if a > .3 else -1 if (x + y) % 3 == 0 else 0)
                else:
                    p.p[cx + x, y] = color(Paint(team if sector % 2 else FELT), 0, 0, s)
    with c.part() as p:                                                 # couronne
        p.rect(cx - cr, top - 1, cx + cr, top + 1, WOOD[1])
        p.rect(cx - cr, top - 1, cx + cr, top - 1, WOOD[0])
        p.rect(cx - cr + 1, top - 1, cx + cr - 1, top - 1, DARK)
        p.rect(cx + cr, top, cx + cr, top + 1, WOOD[2])
    if doorway:
        with c.part() as p:
            door(p, cx, base, *doorway, Paint(TIMBER, planks(3)), Paint(BRASS), arch=False, double=True)


# Cheval de profil tourné vers la droite : a clair, b normal, c sombre, m crinière
HORSE = ("...........m.b..", "..........mabb..", ".........maakbb.", ".........maabbbb", "........mmab.bb.",
         ".......mmabb....", ".mbbbbbbaabb....", "mmaaaaaaaabb....", "mbabbbbbbbbb....", "mbbbbbbbbbbc....",
         "mmbbccccbbbc....", "m.bc......bc....", "m.bc......bc....", "..bc......bc....", "..mm......mm....")


def horse(c, x, y, coat, side=1, saddle=None):
    """Cheval de 16 x 15 px, coin haut gauche (x, y) ; `saddle` : tapis de selle d'équipe."""
    rows = [r if side == 1 else r[::-1] for r in HORSE]
    sprite(c, x, y, rows, {"a": coat[0], "b": coat[1], "c": coat[2], "m": coat[3], "k": K})
    if saddle:
        a = x + (4 if side == 1 else 8)
        c.rect(a, y + 6, a + 3, y + 9, saddle[1])
        c.rect(a, y + 6, a + 3, y + 6, saddle[0])
        c.rect(a, y + 9, a + 3, y + 9, GOLD[1])
        c.rect(a, y + 5, a + 3, y + 5, HIDE[3])


def tug(c, x, top, base, team, gold=True):
    """Étendard à crins : hampe, trident doré, disque et longue queue de crin, ruban d'équipe."""
    with c.part() as p:
        p.rect(x, top + 3, x, base, WOOD[1])
        p.dot(GOLD[1], (x, top), (x, top + 1), (x, top + 2), (x - 2, top), (x + 2, top), (x - 2, top + 1),
              (x + 2, top + 1), (x - 1, top + 2), (x + 1, top + 2))
    with c.part() as p:                                                 # crins : mèches de longueurs inégales
        for i, n in zip(range(-2, 3), (7, 10, 12, 9, 8)):
            for j in range(0 if abs(i) < 2 else 1, n):
                p.p[x + i, top + 4 + j] = team[2 if j == n - 1 or i == 2 else 0 if i in (-2, 0) and j < n - 3 else 1]
        p.rect(x - 1, top + 4, x + 1, top + 4, GOLD[1])


def stable(c, team, x0, x1, top, base):
    """Appentis ouvert : toit de peaux bordé d'équipe, poteaux, foin au fond."""
    with c.part() as p:
        wall(p, x0, x1, top + 7, base, Paint(TIMBER, planks(3), 1), eave=4)
        p.rect(x0, top + 7, x0 + 1, base, WOOD[1])
        p.rect(x1 - 1, top + 7, x1, base, WOOD[2])
    with c.part() as p:
        for y in range(top, top + 8):
            o = (y - top) // 3
            for x in range(x0 - o, x1 + o + 1):
                seam = (x - x0) % 8 == 7
                p.p[x, y] = team[0 if x % 5 == 0 else 1] if y >= top + 6 else HIDE[2 if seam else 0 if y < top + 2
                                                                                   else 1]


def ecurie(tier, team):
    c = Canvas()
    if tier == 1:
        yurt(c, team, 28, 19, 27, 44, 66, 7, doorway=(7, 13))
        tug(c, 54, 28, 62, team)
        horse(c, 51, 46, BAY)
        fence(c, 48, 69, 60, 67)
        hay_bale(c, 3, 63)
        return c
    if tier == 2:
        stable(c, team, 42, 67, 31, 60)
        yurt(c, team, 25, 21, 17, 37, 66, 7, doorway=(7, 15))
        horse(c, 53, 40, DUN)
        horse(c, 47, 47, BAY, -1, team)
        fence(c, 45, 69, 60, 67)
        tug(c, 60, 14, 31, team)
        tug(c, 47, 14, 31, team)
        return c
    # T3 : yourte du khan sur sa terrasse de bois, second toit et flèche dorée, deux yourtes de garde
    yurt(c, team, 13, 9, 29, 38, 57, 5, 2)
    yurt(c, team, 58, 9, 29, 38, 57, 5, 2)
    yurt(c, team, 36, 21, 16, 32, 58, 9, 8, (9, 15))
    with c.part() as p:                                                 # lanterne et second toit
        cylinder(p, 36, 8, 12, 19, Paint(WOOD, planks(3)))
        for x in (30, 34, 38, 42):
            p.rect(x, 15, x, 18, GOLD[1])
    with c.part() as p:
        for y in range(4, 14):
            w = round(1 + 10 * ((y - 4) / 9) ** 1.2)
            for x in range(-w, w + 1):
                s = 0 if x < -w * .3 else 2 if x > w * .4 else 1
                p.p[36 + x, y] = GOLD[1 if (x + 40) % 3 else 2] if y == 13 else team[s]
    with c.part() as p:
        p.rect(36, 2, 36, 4, GOLD[1])
        p.dot(GOLD[0], (35, 3), (36, 2))
    with c.part() as p:                                                 # terrasse
        p.rect(3, 56, 68, 58, Paint(WOOD, boards(3)))
        p.rect(3, 59, 68, 67, Paint(TIMBER, planks(4)))
        p.rect(3, 59, 68, 59, TIMBER[3])
        for x in range(6, 68, 8):
            p.rect(x, 63, x + 2, 65, TIMBER[3])
    with c.part() as p:
        steps(p, 31, 41, 59, 9, Paint(WOOD))
    horse(c, 3, 48, GREY, 1, team)
    horse(c, 53, 48, BAY, -1, team)
    fence(c, 2, 20, 62, 68)
    fence(c, 51, 69, 62, 68)
    for x in (24, 48):
        tug(c, x, 38, 65, team)
    return c


# ---------------------------------------------------------------- ligne 15 : Camp de chasse
def lodge(c, team, cx, half, top, base, mat=HIDE, seed=0, flap=True):
    """Tente conique de peaux cousues : perches en gerbe, coiffe et bande d'équipe, ourlet clair, entrée relevée."""
    with c.part() as p:
        for dx in (-3, 0, 3):
            p.line(cx + dx, top - 4, cx, top + 1, TIMBER[0 if dx < 1 else 1])
    with c.part() as p:
        for y in range(top, base + 1):
            t = (y - top) / (base - top)
            w = half * (.08 + .92 * t ** .85)
            wi = math.floor(w + .5)
            for x in range(-wi, wi + 1):
                a = x / (w + .5)
                low = base - 2 + round(2 * math.sqrt(1 - min(1, a * a)))
                if y > low:
                    continue
                s = -1 if a < -.3 else 1 if a > .35 else 0
                bow = y + round(1.5 * a * a)                            # les bandes épousent le cône
                q = (bow - top) / (base - top)
                if q < .26 or .60 < q < .74:
                    col = team[1 + s]
                    if .60 < q and (x + 60) % 5 == 2 and .63 < q < .71:
                        col = FELT[0]
                elif y >= low - 1:
                    col = color(Paint(FELT), 0, 0, s + 1)
                else:
                    seam = abs(a) > .1 and (int(a * 4 + 9 + seed) != int((x + 1) / (w + .5) * 4 + 9 + seed))
                    col = color(Paint(mat), 0, 0, s + (1 if seam else 0))
                p.p[cx + x, y] = col
        if flap:
            fh = round((base - top) * .44)
            for j in range(fh):
                w = round(j * .3)
                p.rect(cx - w, base - fh + 1 + j, cx + w, base - fh + 1 + j, K if j < 2 else DARK)
                p.dot(FELT[0], (cx - w - 1, base - fh + 1 + j))
                p.dot(FELT[2], (cx + w + 1, base - fh + 1 + j))


def drying(c, x0, x1, top, base, kinds="hm"):
    """Séchoir : deux fourches, une perche, et pendus : h peau tendue, m lanières de viande, f poissons."""
    with c.part() as p:
        for x in (x0, x1):
            p.rect(x, top - 2, x, base, TIMBER[1])
            p.dot(TIMBER[0], (x - 1, top - 3), (x + 1, top - 3), (x, top - 2))
        p.rect(x0 - 1, top, x1 + 1, top, WOOD[0])
    x = x0 + 2
    for k in kinds:
        if k == "h":
            sprite(c, x, top + 1, ("a.aaa.b", "aaaabbb", ".aabbb.", ".aabbc.", ".abbbc.", "aabbbcc", "b..b..c"),
                   {"a": HIDE[0], "b": HIDE[1], "c": HIDE[2]})
            x += 9
        elif k == "m":
            sprite(c, x, top + 1, ("a.a.a", "b.b.b", "b.b.b", "c.b.c", "..c.."),
                   {"a": BAY[0], "b": BAY[1], "c": BAY[2]})
            x += 7
        else:
            sprite(c, x, top + 1, ("c.c", "a.a", "b.b", "b.b", "c.c"), {"a": IRON[0], "b": IRON[1], "c": IRON[2]})
            x += 5


def streamer(c, x, top, base, team, n=14, side=1, phase=0, ring=True):
    """Bannière de vent : longue manche en forme de ruban qui ondule et s'effile, cerclée d'or à la hampe."""
    with c.part() as p:
        p.rect(x, top - 1, x, base, WOOD[1])
        p.dot(GOLD[1], (x, top - 2))
    with c.part() as p:
        for i in range(1, n + 1):
            y = top + round(1.6 * math.sin((i + phase) * .62)) + i // 6
            h = 4 if i < n * .45 else 3 if i < n * .75 else 2 if i < n else 1
            for j in range(h):
                p.p[x + side * i, y + j] = FELT[0] if i % 5 == 0 and i < n - 1 else team[0 if j == 0 else 2
                                                                                        if j == h - 1 else 1]
        if ring:
            p.rect(x + side, top - 1, x + side, top + 4, GOLD[1])


def wind_totem(c, team, cx, top, base):
    """Mât du chaman : moulinet à quatre ailes, cordage et plumes d'équipe."""
    with c.part() as p:
        p.rect(cx - 1, top + 4, cx, base, WOOD[1])
        p.rect(cx, top + 4, cx, base, WOOD[2])
    with c.part() as p:                                                 # moulinet
        for i in range(1, 6):
            for k in range(1 + (i > 2)):
                p.dot(team[0], (cx - i, top + 4 - i // 2 - k))
                p.dot(team[1], (cx + i // 2 + k, top + 4 - i))
                p.dot(team[2], (cx + i, top + 4 + i // 2 + k))
                p.dot(team[1], (cx - i // 2 - k, top + 4 + i))
        p.rect(cx - 1, top + 3, cx + 1, top + 5, GOLD[1])
        p.dot(GOLD[0], (cx, top + 4))
    with c.part() as p:                                                 # cordage et plumes d'équipe
        p.rect(cx - 2, top + 14, cx + 1, top + 15, FELT[1])
        for dx, n in ((-3, 5), (-1, 7), (1, 6)):
            p.rect(cx + dx, top + 16, cx + dx, top + 16 + n, team[0 if dx < 0 else 1])


def chasse(tier, team):
    c = Canvas()
    if tier == 1:
        streamer(c, 43, 26, 50, team, 16, 1)
        lodge(c, team, 53, 12, 40, 66, FELT, 1)
        lodge(c, team, 30, 17, 27, 66)
        drying(c, 3, 13, 56, 68, "h")
        weapon_rack(c, 61, 68, "ll")
        return c
    if tier == 2:
        lodge(c, team, 13, 11, 34, 62, FELT, 1)
        lodge(c, team, 57, 12, 32, 63, FELT, 2)
        lodge(c, team, 34, 19, 14, 66)
        streamer(c, 48, 12, 52, team, 17, 1)
        streamer(c, 18, 14, 48, team, 13, -1, 3)
        drying(c, 52, 68, 59, 68, "mf")
        drying(c, 3, 13, 57, 68, "h")
        return c
    # T3 : grande tente du chaman sur sa terrasse, moulinet, rubans et cristaux de vent
    streamer(c, 21, 6, 40, team, 17, -1, 2)
    streamer(c, 51, 6, 40, team, 17, 1)
    lodge(c, team, 13, 11, 29, 60, FELT, 1, flap=False)
    lodge(c, team, 58, 11, 29, 60, FELT, 2)
    lodge(c, team, 36, 22, 9, 60)
    with c.part() as p:
        p.rect(17, 59, 55, 61, Paint(WOOD, boards(3)))
        p.rect(17, 62, 55, 67, Paint(TIMBER, planks(4)))
        p.rect(17, 62, 55, 62, TIMBER[3])
    with c.part() as p:
        steps(p, 33, 39, 61, 7, Paint(WOOD))
    skull(c, 34, 40)
    for x in (23, 48):
        crystal(c, x, 61, 10, CRYSTAL, 2)
    wind_totem(c, team, 8, 41, 68)
    drying(c, 58, 68, 56, 68, "h")
    return c


HALLS = {14: ecurie, 15: chasse}
