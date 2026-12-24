"""Casernes des MORTS-VIVANTS (lignes 10 et 11 de Halls.png) : Ossuaire (halle basse sous une cage thoracique géante,
porte en gueule de crâne) et Crypte (mausolée gothique, flèches, lueur verte). Outils : `build_halls`."""
import math

from build_halls import (BONE, DARK, IRON, K, SPECTRE, STEEL, Canvas, Paint, banner, blocks, brazier,
                         color, cylinder, gable_wall, rgb, roof_cone, roof_front, roof_gable, shingles,
                         skull, sprite, wall)
from halls_orcs import horn

ASH = rgb("#b2b0a4", "#8c8a80", "#66645e", "#464442")                   # pierre grise et poudreuse de l'ossuaire
GRAVE = rgb("#8e8a9c", "#6a6678", "#4a4658", "#322e3e")                 # pierre funèbre de la crypte
LEAD = rgb("#6c7470", "#4e5654", "#363c3c", "#262a2c")                  # toits de plomb

OLD = Paint(ASH, blocks(7, 4, 2, 20))
CRYPT = Paint(GRAVE, blocks(6, 4, 7, 16))
PLOMB = Paint(LEAD, shingles(4, 3, 3))


# ---------------------------------------------------------------- ligne 10 : Ossuaire
GATE = ("....#######", "..#########", ".##########", "###########", "###########", "##dkkkd####", "#dkkggkd###",
        "##kkggkk###", "##dkkkkd#kk", ".###kkd##kk", "..#########", "..##d##d##d", "..#dk##k##k", "..##kk.k..k",
        "..##kkkkkkk")


def skull_gate(c, cx, top, base, horns=0, glow=SPECTRE):
    """Porte en crâne géant de 21 px : orbites luisantes, dents en guise de herse, mâchoire en jambages."""
    if horns:
        for s in (-1, 1):
            horn(c, (cx + s * 8, top + 5), (cx + s * (13 + horns), top + 5), (cx + s * (9 + horns), top - 6), 5)
    with c.part() as p:
        for j in range(base - top + 1):
            row = GATE[min(j, len(GATE) - 1)]
            for i in range(-10, 11):
                ch = row[10 - abs(i)]
                if ch == ".":
                    if j >= 12 and abs(i) < 8:
                        p.p[cx + i, top + j] = K
                    continue
                a = (i / 10) * .8 + (j - 5) / 18
                s = -1 if a < -.05 else 0 if a < .5 else 1
                p.p[cx + i, top + j] = {"k": K, "g": glow[1], "d": BONE[2]}.get(ch) or color(BONE, 0, 0, s)
        for y in range(top + 15, base + 1):                             # gueule : couloir verdâtre au fond
            for x in range(cx - 6, cx + 7):
                p.p[x, y] = K if y < top + 16 else DARK
        for x in (cx - 5, cx - 1, cx + 3):                              # crocs du bas
            p.dot(BONE[1], (x, base), (x + 1, base), (x, base - 1))


def spine(c, x0, x1, y):
    """Faîte en vertèbres : corps clairs, apophyses dressées."""
    with c.part() as p:
        for x in range(x0, x1 + 1):
            k = (x - x0) % 4
            if k != 3:
                p.rect(x, y, x, y + 2, BONE[(0, 0, 1)[k]])
            else:
                p.dot(BONE[2], (x, y + 1))
            if k == 1:
                p.rect(x, y - 2, x, y - 1, BONE[0])


def ribcage(c, cx, half, spread, top, base, n):
    """Côtes géantes : `n` paires d'arcs du faîte (`half`) jusque sous l'égout (`spread`)."""
    for i in range(n):
        t = (i + 1) / n
        a, b = round(3 + (half - 3) * t), round(5 + (spread - 5) * t)
        for s in (-1, 1):
            horn(c, (cx + s * a, top), (cx + s * (b + 4), top + 2 + (base - top) // 3), (cx + s * b, base), 3)


def niche(c, x, y, n):
    """Alcôve du mur : rangée de `n` crânes de 5 px sur fond noir."""
    c.rect(x, y, x + 6 * n, y + 5, K)
    c.rect(x, y + 6, x + 6 * n, y + 6, ASH[0])
    for i in range(n):
        for j, row in enumerate((".aab.", "aaabb", "akakb", ".aab.", ".b.b.")):
            for k, ch in enumerate(row):
                if ch != ".":
                    c.p[x + 1 + 6 * i + k, y + 1 + j] = {"a": BONE[0], "b": BONE[1], "k": K}[ch]


def bone_pile(c, x, base):
    """Tas d'ossements et crâne."""
    sprite(c, x, base - 4, ("...aa....", "aa.bba.aa", ".abab.bb.", "abbcabbca", "bcabbcabb"),
           {"a": BONE[0], "b": BONE[1], "c": BONE[2]})
    skull(c, x + 2, base - 9)


def bone_tower(c, cx, r, top, base, team):
    """Tour d'ossements : assises de crânes entre des bandeaux de pierre, couronne de griffes, feu vert."""
    with c.part() as p:
        cylinder(p, cx, r, top + 8, base, OLD, sag=1)
    niche(c, cx - 3, top + 13, 1)
    for s in (-1, 1):
        horn(c, (cx + s * (r - 1), top + 11), (cx + s * (r + 3), top + 4), (cx + s * (r - 3), top), 4)
    with c.part() as p:
        p.rect(cx - r - 1, top + 8, cx + r + 1, top + 11, OLD.lit())
        p.rect(cx - r - 1, top + 11, cx + r + 1, top + 11, ASH[2])
    brazier(c, cx - 3, top - 2, SPECTRE)
    banner(c, cx - 3, top + 23, 7, 15, team, SKULL_MARK)


SKULL_MARK = (BONE[0], [(2, 3), (3, 3), (4, 3), (1, 4), (3, 4), (5, 4), (1, 5), (2, 5), (3, 5), (4, 5),
                         (5, 5), (2, 6), (4, 6)])


def ossuaire(tier, team):
    c = Canvas()
    tiles = Paint(team, shingles(4, 3, 9))
    if tier == 1:
        with c.part() as p:
            wall(p, 13, 59, 47, 67, OLD)
        niche(c, 14, 58, 2)
        niche(c, 46, 58, 2)
        with c.part() as p:
            roof_front(p, 36, 18, 25, 30, 48, tiles, sag=-2)
        ribcage(c, 36, 17, 23, 30, 52, 2)
        spine(c, 18, 54, 28)
        skull_gate(c, 36, 41, 67)
        bone_pile(c, 3, 67)
        return c
    if tier == 2:
        with c.part() as p:
            wall(p, 9, 63, 42, 67, OLD)
        for x in (12, 48):
            niche(c, x, 51, 2)
            niche(c, x, 59, 2)
        with c.part() as p:
            roof_front(p, 36, 22, 30, 21, 43, tiles, sag=-3)
        ribcage(c, 36, 21, 28, 21, 49, 3)
        spine(c, 14, 58, 19)
        skull_gate(c, 36, 36, 67, horns=3)
        bone_pile(c, 2, 67)
        bone_pile(c, 61, 67)
        return c
    with c.part() as p:
        cylinder(p, 36, 9, 14, 40, OLD)
    for x in (30, 36, 42):
        lancet(c, x - 1, 17, 2, 4)
    with c.part() as p:
        roof_cone(p, 36, 12, 4, 15, tiles, sag=2)
    for s in (-1, 1):                                                   # griffes autour du donjon
        horn(c, (36 + s * 13, 27), (36 + s * 20, 14), (36 + s * 13, 4), 4)
    skull(c, 34, 2)
    with c.part() as p:
        wall(p, 10, 62, 38, 67, OLD)
    with c.part() as p:
        roof_front(p, 36, 19, 26, 24, 39, tiles, sag=-2)
    ribcage(c, 36, 17, 23, 20, 46, 2)
    bone_tower(c, 11, 6, 17, 68, team)
    bone_tower(c, 61, 6, 17, 68, team)
    skull_gate(c, 36, 38, 68)
    niche(c, 19, 58, 1)
    niche(c, 47, 58, 1)
    return c


# ---------------------------------------------------------------- ligne 11 : Crypte
def lancet(c, x, y, w, h, glow=SPECTRE):
    """Fenêtre en ogive à lueur verte, meneau et encadrement de pierre claire."""
    for j in range(-1, h + 1):
        for i in range(-1, w + 1):
            d = abs(i - (w - 1) / 2)
            if j < d - (w - 1) / 2 + (w // 2) - (1 if i in (-1, w) else 0):
                continue
            edge = i in (-1, w) or j in (-1, h) or j < d - (w - 1) / 2 + w // 2
            c.p[x + i, y + j] = GRAVE[0] if edge else glow[0 if j < h * .35 else 1 if j < h * .75 else 2]
    if w >= 5:
        c.rect(x + w // 2, y + 1, x + w // 2, y + h - 1, GRAVE[3])


def ogive(c, cx, base, w, h):
    """Portail gothique : deux voussures, vantaux de fer entrouverts sur la lueur verte."""
    half = w // 2
    with c.part() as p:
        for j in range(h + 3):
            y = base - h - 2 + j
            k = min(half, round((half + 1) * min(1, j / (h * .55)) ** .65))
            p.rect(cx - k - 2, y, cx + k + 2, y, GRAVE[0])
            p.rect(cx + k + 1, y, cx + k + 2, y, GRAVE[2])
            if j > 2:
                q = min(half, round((half + 1) * min(1, (j - 2) / (h * .55)) ** .65)) - (1 if j < 5 else 0)
                for x in range(-q, q + 1):
                    p.p[cx + x, y] = K if abs(x) == q else SPECTRE[1 if j > h * .7 else 2] if abs(x) <= 1 else (
                        STEEL[2 if x < 0 else 3])
                if j % 5 == 0:
                    for x in range(-q + 1, q):
                        if abs(x) > 1:
                            p.p[cx + x, y] = STEEL[1]


def finial(c, x, y, mat=IRON):
    """Griffe de fer en tête de flèche, 5 x 5 px."""
    sprite(c, x - 2, y, ("a...b", "a.a.b", ".aab.", "..b..", "..b.."), {"a": mat[0], "b": mat[1]})


def pinnacle(c, cx, top, base, r=2, cap=9):
    """Contrefort surmonté d'un clocheton."""
    with c.part() as p:
        wall(p, cx - r, cx + r, top + cap, base, CRYPT, eave=0)
        p.rect(cx - r, base - 7, cx + r, base - 7, GRAVE[0])
    with c.part() as p:
        roof_cone(p, cx, r + 1, top, top + cap, Paint(LEAD), sag=1)


def steeple(c, cx, r, top, eave, base, paint, bell=True):
    """Clocher carré à flèche ; baie en ogive verte."""
    with c.part() as p:
        wall(p, cx - r, cx + r, eave, base, CRYPT)
    with c.part() as p:
        roof_cone(p, cx, r + 2, top + 5, eave + 1, paint, sag=1)
    finial(c, cx, top)
    if bell:
        lancet(c, cx - 1, eave + 4, 3, 8)


def tomb(c, x, base, kind=0):
    """Pierre tombale : 0 arrondie, 1 croix."""
    rows = (((".aaa.", "aabbc", "abkbc", "akkkc", "abkbc", "abkbc", "abbbc"),
             ("..a..", "..b..", "aabbc", "..b..", "..b..", ".abc.", "aabbc")))[kind]
    sprite(c, x, base - 6, rows, {"a": GRAVE[0], "b": GRAVE[1], "c": GRAVE[2], "k": GRAVE[3]})


def dead_tree(c, x, base):
    """Arbre mort aux branches crochues, ~34 px de haut."""
    bark = rgb("#7a6a58", "#5a4c40", "#3e342e", "#2c2624")
    for a, b, d, w in (((x + 1, base - 16), (x + 6, base - 20), (x + 5, base - 29), 2),
                       ((x, base - 20), (x - 6, base - 24), (x - 4, base - 31), 2),
                       ((x, base), (x + 3, base - 18), (x - 1, base - 34), 4)):
        horn(c, a, b, d, w, bark)


def nave(c, team, x0, x1, eave, rise, depth, base):
    """Nef vue de pignon, très pentue, toit d'équipe."""
    with c.part() as p:
        gable_wall(p, x0, x1, eave, rise, CRYPT)
        wall(p, x0, x1, eave, base, CRYPT, eave=0)
        roof_gable(p, x0, x1, eave, rise, depth, Paint(team, shingles(4, 3, 4)), board=Paint(GRAVE, shade=-1))


def rose(c, cx, cy, r, glow=SPECTRE):
    """Rosace à lueur verte."""
    for y in range(-r - 1, r + 2):
        for x in range(-r - 1, r + 2):
            d = math.hypot(x, y)
            if d <= r + 1.3:
                c.p[cx + x, cy + y] = GRAVE[0] if d > r + .3 else GRAVE[3] if (x == 0 or y == 0 or abs(x) == abs(y)) \
                    and d > 1 else glow[0 if d < 2 else 1]


def aisle(c, x0, x1, top, eave, base, glass):
    """Bas-côté à toit de plomb et lancettes."""
    cx, half = (x0 + x1) // 2, (x1 - x0) // 2
    with c.part() as p:
        wall(p, x0, x1, eave, base, CRYPT)
    with c.part() as p:
        roof_front(p, cx, half - 4, half + 2, top, eave + 1, PLOMB)
    for x in glass:
        lancet(c, x, eave + 5, 3, 9)


def crypte(tier, team):
    c = Canvas()
    if tier == 1:
        dead_tree(c, 63, 65)
        aisle(c, 14, 58, 36, 47, 67, (18, 51))
        nave(c, team, 26, 46, 45, 16, 13, 67)
        finial(c, 36, 11)
        lancet(c, 35, 36, 3, 7)
        ogive(c, 36, 67, 9, 14)
        tomb(c, 4, 67, 0)
        return c
    if tier == 2:
        steeple(c, 36, 6, 2, 25, 40, PLOMB, bell=False)
        aisle(c, 9, 63, 32, 43, 67, ())
        pinnacle(c, 9, 32, 67)
        pinnacle(c, 63, 32, 67)
        nave(c, team, 24, 48, 43, 18, 11, 67)
        for x in (14, 52):
            banner(c, x, 48, 7, 15, team, SKULL_MARK)
        rose(c, 36, 38, 3)
        ogive(c, 36, 67, 11, 17)
        tomb(c, 2, 68, 0)
        tomb(c, 65, 68, 1)
        return c
    steeple(c, 36, 7, 2, 24, 44, PLOMB, bell=False)
    aisle(c, 10, 62, 34, 44, 67, ())
    for cx in (11, 61):
        steeple(c, cx, 6, 11, 34, 68, PLOMB)
        banner(c, cx - 3, 51, 7, 14, team, SKULL_MARK)
    nave(c, team, 23, 49, 43, 19, 12, 68)
    rose(c, 36, 38, 4)
    for x in (24, 44):
        lancet(c, x + 1, 50, 3, 10)
    ogive(c, 36, 68, 11, 19)
    pinnacle(c, 21, 36, 68)
    pinnacle(c, 51, 36, 68)
    return c


HALLS = {10: ossuaire, 11: crypte}
