"""Casernes des ORCS (lignes 8 et 9 de Halls.png) : Fosse de guerre (arène ronde de pieux devant la grande hutte de
peaux, porche de défenses) et Hutte des chasseurs (tentes de peau sur pilotis, totem). Outils : `build_halls`."""
import math

from build_halls import (BONE, DARK, EMBER, HAY, HIDE, K, MOSS, SPECTRE, STEEL, THATCH, TIMBER,
                         WOOD, Canvas, Paint, boards, brazier, color, noise, pennant, planks, posts, rgb,
                         skull, sprite, weapon_rack)

PELT = rgb("#c49a6c", "#9c7048", "#724e34", "#4c3424")                  # peau tannée, plus sombre que HIDE
SAND = rgb("#d8bc84", "#bc9c66", "#94784c", "#6c5638")                  # sable battu de l'arène


# ---------------------------------------------------------------- outils propres aux orcs
def horn(c, a, b, d, w, mat=BONE):
    """Défense, corne ou côte : courbe de Bézier de a (racine) à d (pointe) tirée vers b, effilée depuis w px."""
    n = 60
    mid = []
    for i in range(n + 1):
        t = i / n
        mid.append(((1 - t) ** 2 * a[0] + 2 * t * (1 - t) * b[0] + t * t * d[0],
                    (1 - t) ** 2 * a[1] + 2 * t * (1 - t) * b[1] + t * t * d[1], w / 2 * (1 - t) ** .7 + .35))
    xs, ys = [m[0] for m in mid], [m[1] for m in mid]
    with c.part() as p:
        for y in range(math.floor(min(ys) - w), math.ceil(max(ys) + w) + 1):
            for x in range(math.floor(min(xs) - w), math.ceil(max(xs) + w) + 1):
                q, dx, dy, r = min((math.hypot(x - mx, y - my) - r, x - mx, y - my, r) for mx, my, r in mid)
                if q <= 0:
                    s = (dx + dy * .6) / max(1, r)
                    p.p[x, y] = color(mat, 0, 0, -1 if s < .05 else 0 if s < .6 else 1)


def patches(seed):
    """Peaux cousues : grandes pièces de tons différents, coutures pointillées."""
    def f(u, v):
        row = v // 8
        k = (u + row * 5) % 11
        if v % 8 == 7:
            return 2 if u % 2 else 1
        if k == 10:
            return 2 if v % 2 else 1
        n = noise((u + row * 5) // 11, row, seed)
        return 0 if n < 80 else 1
    return f


def hut(c, cx, r, top, base, team, cap, belt=True):
    """Grande hutte de peaux en dôme ventru ; `cap` px de calotte teinte aux couleurs du clan, bord en dents."""
    h = base - top
    hide = Paint(HIDE, patches(3))
    cloak = Paint(team, patches(5))
    with c.part() as p:
        for y in range(top, base + 1):
            t = (y - top) / h
            w = round(r * (1 - (1 - t) ** 2.1) ** .62)
            for x in range(-w, w + 1):
                a = x / (w + .5)
                s = -1 if a < -.45 else 1 if a > .45 else 0
                if a > .8 and y > top + 4:
                    s = 2
                edge = top + cap + (3 - abs((x + 60) % 8 - 4))
                if y < edge:
                    p.p[cx + x, y] = cloak.at(x + 60, y - top, s)
                elif y == edge:
                    p.p[cx + x, y] = K
                else:
                    p.p[cx + x, y] = hide.at(x + 60, y - top, s + (1 if y < edge + 2 else 0))
        if belt:
            for x in range(-r, r + 1):
                if (cx + x, base - 3) in p.p:
                    p.p[cx + x, base - 3] = TIMBER[1 if x < 0 else 2]


def hide_door(c, cx, base, w, h):
    """Entrée de hutte : ogive sombre bordée de bois, rideau de peau relevé à gauche."""
    half = w // 2
    for j in range(h + 1):
        k = round(half * min(1, (j / h) * 1.5) ** .6) if j else 0
        y = base - h + j
        c.rect(cx - k - 1, y, cx + k + 1, y, TIMBER[0])
        if j:
            c.rect(cx - k, y, cx + k, y, K if j < 3 else DARK)


def poles(c, cx, y, n, spread=3):
    """Bouquet de perches croisées au sommet d'une hutte."""
    for i in range(n):
        s = i - (n - 1) / 2
        with c.part() as p:
            p.line(round(cx - s), y + 2, round(cx + s * spread), y - 5 + abs(round(s)), WOOD[1 if s < 0 else 2])


def ring(c, cx, cy, rx, ry, h, front, gap=0, w=3):
    """Demi-couronne de pieux : arrière (`front` faux) ou avant, `gap` = demi-ouverture laissée au milieu."""
    with c.part() as p:
        n = round((2 * rx + 1) / w)
        for i in range(n):
            x = cx - rx + i * w
            m = x + w // 2 - cx
            if front and abs(m) <= gap:
                continue
            y = cy + (1 if front else -1) * round(ry * math.sqrt(max(0, 1 - (m / rx) ** 2)))
            top = y - h - noise(i, 3, 5 + front) % 3
            for k in range(w):
                for yy in range(top + (0 if k == w // 2 else 1), y + 1):
                    s = -1 if k == 0 else 1 if k == w - 1 else 0
                    p.p[x + k, yy] = color(WOOD if yy < top + 2 else TIMBER, 0, 0,
                                           s + (1 if m > rx * .55 or not front else 0))
            for k in range(w):                                          # lien de corde
                p.p[x + k, y - h + 4] = HAY[2] if front else TIMBER[3]


def floor(c, cx, cy, rx, ry):
    """Sable de l'arène, ombre au pied des pieux du fond."""
    with c.part() as p:
        for y in range(-ry, ry + 1):
            for x in range(-rx, rx + 1):
                if (x / (rx + .3)) ** 2 + (y / (ry + .3)) ** 2 <= 1:
                    n = noise(cx + x, cy + y, 2)
                    p.p[cx + x, cy + y] = SAND[2 if y < -ry + 5 or n > 236 else 0 if n < 16 else 1]


BEAST = (".hh.........hh.", "hh...aaaaa...hh", "hhhaaaaaaabbhhh", ".hhaaaaaaabbhh.", "...akkaaakkb...",
         "...akekakekb...", "...aakaaakbb...", "....aaakabb....", "....aakakbb....", "....akakakb....",
         ".....a.b.b.....")


def beast_skull(c, cx, y, eyes=None):
    """Crâne de bête à cornes, 15 x 11 px."""
    sprite(c, cx - 7, y, BEAST, {"a": BONE[0], "b": BONE[1], "h": BONE[2], "k": K, "e": eyes or K})


def watch(c, cx, top, base, team, half=6, side=1):
    """Mirador : quatre pieds, nacelle de pieux, chapeau de peau teinte."""
    with c.part() as p:
        posts(p, cx - half + 1, cx + half - 1, top + 20, base, 2, w=3)
        p.line(cx - half + 3, base - 2, cx + half - 3, top + 23, TIMBER[1])
        p.line(cx - half + 3, top + 23, cx + half - 3, base - 2, TIMBER[2])
    with c.part() as p:
        p.rect(cx - half + 2, top + 8, cx + half - 2, top + 13, DARK)
        posts(p, cx - half + 1, cx + half - 1, top + 8, top + 14, 2, w=1)
    with c.part() as p:
        for i, x in enumerate(range(cx - half, cx + half + 1, 3)):
            for k in range(3):
                if x + k <= cx + half:
                    p.rect(x + k, top + 13 + (k != 1), x + k, top + 21, TIMBER[(0, 1, 2)[k]])
        p.rect(cx - half, top + 18, cx + half, top + 18, HAY[2])
    hat(c, cx, half + 2, top, top + 9, team)


def hat(c, cx, half, top, base, team):
    """Petit toit conique de peau teinte."""
    with c.part() as p:
        for y in range(top, base + 1):
            w = round(half * ((y - top) / (base - top)) ** 1.15)
            for x in range(-w, w + 1):
                p.p[cx + x, y] = team[0 if x < -w * .25 else 2 if x > w * .4 or y == base else 1]


# ---------------------------------------------------------------- ligne 8 : Fosse de guerre
def gate(c, half, top, lean, w, base=66):
    """Porche de la fosse : deux défenses géantes qui se rejoignent presque, plantées de part et d'autre du passage."""
    for s in (-1, 1):
        horn(c, (36 + s * half, base), (36 + s * (half + lean), top + 6), (36 + s * 4, top), w)


def fosse(tier, team):
    c = Canvas()
    if tier == 1:
        ring(c, 36, 55, 26, 11, 12, False)
        floor(c, 36, 55, 25, 10)
        poles(c, 36, 23, 3)
        hut(c, 36, 15, 22, 47, team, 14)
        hide_door(c, 36, 47, 7, 10)
        ring(c, 36, 55, 26, 11, 7, True, gap=6)
        gate(c, 8, 49, 5, 4)
        pennant(c, 58, 28, 52, team, 9)
        weapon_rack(c, 2, 68, "aa")
        skull(c, 14, 52)
        return c
    if tier == 2:
        ring(c, 36, 55, 29, 11, 13, False)
        watch(c, 58, 13, 57, team, 7)
        floor(c, 36, 55, 28, 10)
        poles(c, 32, 12, 3, 4)
        hut(c, 32, 20, 11, 48, team, 15)
        for s in (-1, 1):
            horn(c, (32 + s * 20, 47), (32 + s * 27, 30), (32 + s * 14, 23), 4)
        beast_skull(c, 32, 26)
        hide_door(c, 32, 48, 9, 9)
        ring(c, 36, 55, 29, 11, 8, True, gap=9)
        gate(c, 10, 47, 7, 5)
        weapon_rack(c, 2, 68, "aa")
        return c
    ring(c, 36, 55, 31, 11, 13, False)
    floor(c, 36, 55, 30, 10)
    hut(c, 36, 24, 15, 49, team, 16)
    for s in (-1, 1):                                                   # cornes dressées au-dessus des deux dômes
        horn(c, (36 + s * 15, 25), (36 + s * 26, 17), (36 + s * 17, 4), 5)
    poles(c, 36, 8, 3, 3)
    hut(c, 36, 12, 7, 22, team, 10, belt=False)
    watch(c, 10, 23, 62, team)
    watch(c, 61, 23, 62, team)
    beast_skull(c, 36, 25, EMBER[1])
    hide_door(c, 36, 49, 11, 11)
    ring(c, 36, 55, 31, 11, 8, True, gap=11)
    gate(c, 12, 44, 9, 6, 65)
    brazier(c, 12, 58)
    brazier(c, 53, 58)
    return c


# ---------------------------------------------------------------- ligne 9 : Hutte des chasseurs
def stilts(c, x0, x1, deck, base, n):
    """Plate-forme de rondins sur pilotis croisillonnés."""
    with c.part() as p:
        p.line(x0 + 3, base - 1, x1 - 3, deck + 4, TIMBER[2])
        p.line(x0 + 3, deck + 4, x1 - 3, base - 1, TIMBER[1])
    with c.part() as p:
        posts(p, x0 + 1, x1 - 1, deck + 2, base, n, w=3)
    with c.part() as p:
        p.rect(x0, deck, x1, deck + 1, Paint(WOOD, planks(3), -1))
        p.rect(x0, deck + 2, x1, deck + 4, Paint(TIMBER, boards(3)))
        for x in range(x0 + 2, x1, 5):
            p.p[x, deck + 3] = HAY[1]


def ladder(c, x, top, base, w=5):
    with c.part() as p:
        for y in range(top + 1, base, 3):
            p.rect(x, y, x + w - 1, y, WOOD[1])
        p.rect(x, top, x, base, WOOD[0])
        p.rect(x + w - 1, top, x + w - 1, base, WOOD[2])


def hide_tent(c, cx, half, top, base, team, share=.55, door=True):
    """Tente conique de chasseur : haut teint aux couleurs du clan (bord en zigzag), bas de peaux cousues."""
    poles(c, cx, top, 3, 3)
    hide = Paint(HIDE, patches(7))
    h = base - top
    with c.part() as p:
        for y in range(top, base + 1):
            t = (y - top) / h
            w = round(1 + (half - 1) * t ** 1.12)
            for x in range(-w, w + 1):
                a = x / (w + .5)
                s = -1 if a < -.3 else 1 if a > .35 else 0
                edge = top + round(h * share) + abs((x + 63) % 6 - 3)
                if y < edge - 1:
                    p.p[cx + x, y] = team[max(0, min(2, 1 + s))]
                elif y <= edge:
                    p.p[cx + x, y] = BONE[1 if a < .35 else 2]
                else:
                    p.p[cx + x, y] = hide.at(x + 60, y - top, s + (1 if y == base else 0))
        if door:
            hide_door(p, cx, base, max(5, half // 2), round(h * .42))


FACES = {
    "bear": ("aaabbbc", "aeebeec", "akebkec", "abbbbbc", "aTkkkTc", "abkkkbc", "ccccccc"),
    "bird": ("babbbab", "aeebeec", "akeYkec", "abYYYbc", "abbYbbc", "abbbbbc", "ccccccc"),
    "wolf": ("a.bbb.c", "aabbbcc", "akkbkkc", "abbbbbc", "abkkkbc", "aTkTkTc", "ccccccc"),
}


def totem(c, x, base, faces, team=None):
    """Totem de têtes sculptées de 7 x 7 px (de bas en haut) ; `team` : ailes de plumes teintes sous la tête."""
    mats = (WOOD, MOSS, HAY)
    y = base + 1
    for i, name in enumerate(faces):
        y -= 7
        m = mats[i % 3]
        if team and i == len(faces) - 1:
            wing(c, x - 1, y + 1, -1, team)
            wing(c, x + 7, y + 1, 1, team)
        sprite(c, x, y, FACES[name], {"a": m[0], "b": m[1], "c": m[2], "e": BONE[0], "k": K, "T": BONE[0],
                                      "Y": EMBER[1]})
    return y


def wing(c, x, y, side, team):
    """Aile de plumes de bois peint, 8 px d'envergure."""
    with c.part() as p:
        for i in range(8):
            for j in range(2 + i % 2 + (7 - i) // 2):
                p.p[x + side * i, y - i // 3 + j] = team[0 if j == 0 else 2 if i % 3 == 2 else 1]


def drying(c, x0, x1, top, base):
    """Séchoir : perche et pièces de viande et de peau pendues."""
    with c.part() as p:
        p.rect(x0, top, x0, base, TIMBER[0])
        p.rect(x1, top, x1, base, TIMBER[2])
        p.rect(x0 - 1, top + 1, x1 + 1, top + 1, WOOD[1])
        for i, x in enumerate(range(x0 + 2, x1 - 1, 3)):
            m = (PELT, HIDE, THATCH)[i % 3]
            p.rect(x, top + 2, x, top + 6 + i % 2, m[0])
            p.rect(x + 1, top + 2, x + 1, top + 5 + i % 2, m[2])


def cauldron(c, cx, base, fire=SPECTRE):
    """Chaudron de chaman et sa vapeur verte."""
    sprite(c, cx - 5, base - 12, ("...b...a...", "..ab..bb...", "...bb.ab...", ".aababbaab.", "IIIIIIIIIII",
                                  ".iIiiiiiid.", ".iIiiiiidd.", "..iiiiidd..", "...ddddd...", "..f.ff.f...",
                                  ".FfFfFfFf.."),
           {"a": fire[0], "b": fire[1], "I": STEEL[0], "i": STEEL[2], "d": STEEL[3], "f": EMBER[1], "F": TIMBER[1]})


def chasseurs(tier, team):
    c = Canvas()
    if tier == 1:
        stilts(c, 13, 45, 50, 67, 3)
        hide_tent(c, 29, 15, 24, 50, team)
        ladder(c, 27, 52, 67)
        totem(c, 50, 67, ("bear", "bird"), team)
        weapon_rack(c, 2, 68, "ll")
        return c
    if tier == 2:
        stilts(c, 37, 64, 38, 67, 3)
        hide_tent(c, 50, 13, 13, 38, team)
        stilts(c, 5, 36, 50, 67, 3)
        hide_tent(c, 20, 15, 23, 50, team)
        ladder(c, 18, 52, 67)
        drying(c, 46, 58, 55, 67)
        totem(c, 36, 67, ("bear", "wolf", "bird"), team)
        return c
    stilts(c, 20, 52, 33, 67, 3)
    hide_tent(c, 36, 16, 7, 33, team, .5)
    stilts(c, 3, 25, 47, 67, 3)
    stilts(c, 47, 69, 47, 67, 3)
    hide_tent(c, 13, 11, 25, 47, team, .5)
    hide_tent(c, 58, 11, 25, 47, team, .5)
    ladder(c, 11, 49, 67)
    totem(c, 33, 67, ("bear", "wolf", "bird"), team)
    cauldron(c, 50, 68)
    drying(c, 58, 67, 57, 67)
    return c


HALLS = {8: fosse, 9: chasseurs}
