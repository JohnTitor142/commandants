"""Casernes des NAINS (lignes 2 et 3 de Halls.png) : Salle de guerre (halle trapue prise dans la roche, porte massive,
runes) et Arquebuserie (forge à poudre : cheminées, canons de laiton, tonnelets). Outils : `build_halls`."""
from build_halls import (BRASS, BRICK, EMBER, GOLD, GRANITE, SLATE, STEEL, TIMBER, WOOD, Canvas, Paint, awning, banner,
                         blocks, boards, boulder, brazier, bricks, cannon, chimney, door, flag, furnace, keg, planks,
                         roof_dome, roof_front, rune, shingles, square_tower, wall, weapon_rack)

HEWN = Paint(GRANITE, blocks(8, 5, 3))
ROOF = Paint(SLATE, shingles(5, 4, 4))
IRONBOUND = Paint(STEEL, planks(3))


def hammer(w):
    """Emblème : marteau centré sur une bannière de `w` px."""
    m = w // 2
    return GOLD[1], [(x, y) for y in (2, 3, 4) for x in range(max(1, m - 2), min(w - 1, m + 3))] + [
        (m, y) for y in range(5, 10)]


# ---------------------------------------------------------------- ligne 2 : Salle de guerre
def slab_front(c, cx, half, top, base, lean, paint):
    """Façade cyclopéenne à fruit : plus large au pied (`lean` px de chaque côté), corniche débordante."""
    n = base - top
    with c.part() as p:
        for y in range(top, base + 1):
            h = half + round(lean * (y - top) / n)
            for x in range(-h, h + 1):
                s = -1 if x <= -h + 1 else 1 if x >= h - 2 else 0
                p.p[cx + x, y] = paint.at(x + 80, y - top, s + (1 if y == top or y == base else 0))
    with c.part() as p:
        p.rect(cx - half - 2, top - 3, cx + half + 2, top, paint.lit())
        p.rect(cx - half - 2, top, cx + half + 2, top, GRANITE[2])


def great_door(c, cx, base, w, h, runes):
    """Porte de fer cloutée sous un linteau de granit gravé de runes rougeoyantes."""
    half = w // 2
    with c.part() as p:                                                 # jambages et linteau
        p.rect(cx - half - 4, base - h - 1, cx + half + 4, base, Paint(GRANITE, blocks(20, 5)))
        p.rect(cx - half - 6, base - h - 8, cx + half + 6, base - h - 1, Paint(GRANITE, shade=0))
        p.rect(cx - half - 6, base - h - 8, cx + half + 6, base - h - 8, GRANITE[0])
        p.rect(cx - half - 6, base - h - 1, cx + half + 6, base - h - 1, GRANITE[2])
    x = cx - (4 * runes - 1) // 2
    for i in range(runes):
        rune(c, x + 4 * i, base - h - 6, i, EMBER[1])
    door(c, cx, base, w, h, IRONBOUND, Paint(GRANITE, shade=1), arch=False, double=True, studs=True)
    for y in (base - 2, base - h + 4):                                  # pentures de laiton
        for x in range(cx - half, cx + half + 1):
            if x != cx:
                c.p[x, y] = BRASS[0 if (x - cx) % 3 == 0 else 1]
    for s in (-2, 2):                                                   # heurtoirs
        c.dot(GOLD[0], (cx + s, base - h // 2), (cx + s, base - h // 2 - 1))


def salle_de_guerre(tier, team):
    c = Canvas()
    tiles = Paint(team, shingles(5, 4, 2))
    if tier == 1:
        boulder(c, 17, 62, 11, 15, seed=1, moss=True)
        boulder(c, 57, 63, 9, 13, seed=2, moss=True)
        with c.part() as p:                                             # toit d'ardoise bas
            roof_front(p, 36, 16, 23, 30, 45, ROOF, Paint(GRANITE))
        with c.part() as p:
            roof_front(p, 36, 7, 9, 28, 45, tiles, Paint(GOLD))
        slab_front(c, 36, 20, 46, 67, 3, HEWN)
        great_door(c, 36, 67, 13, 12, 4)
        banner(c, 17, 48, 7, 15, team, hammer(7))
        banner(c, 49, 48, 7, 15, team, hammer(7))
        boulder(c, 9, 68, 4, 3, seed=5)
        boulder(c, 64, 68, 4, 3, seed=6)
        return c
    if tier == 2:
        boulder(c, 13, 62, 11, 20, seed=1, moss=True)
        boulder(c, 59, 63, 10, 18, seed=2, moss=True)
        boulder(c, 36, 50, 20, 18, seed=4, moss=True)
        with c.part() as p:
            roof_front(p, 36, 18, 27, 23, 41, ROOF, Paint(GRANITE))
        with c.part() as p:
            roof_front(p, 36, 9, 11, 21, 41, tiles, Paint(GOLD))
        slab_front(c, 36, 24, 42, 67, 3, HEWN)
        great_door(c, 36, 67, 15, 15, 5)
        for x in (12, 53):
            banner(c, x, 44, 7, 17, team, hammer(7))
        brazier(c, 4, 59)
        brazier(c, 61, 59)
        return c
    # T3 : la montagne elle-même, bastions, fronton au marteau d'or
    boulder(c, 36, 60, 31, 27, seed=4, moss=True, peak=2.1)
    with c.part() as p:
        roof_front(p, 36, 15, 22, 21, 36, ROOF, Paint(GRANITE))
    with c.part() as p:
        roof_front(p, 36, 9, 12, 19, 36, tiles, Paint(GOLD))
    slab_front(c, 36, 23, 37, 67, 2, HEWN)
    for x0 in (3, 54):                                                  # bastions
        square_tower(c, x0, x0 + 14, 29, 68, HEWN, Paint(GRANITE, shade=1), deck=4, merlon=4)
        banner(c, x0 + 3, 44, 9, 19, team, hammer(9))
        brazier(c, x0 + 4, 21)
    great_door(c, 36, 68, 17, 17, 6)
    sculpted_hammer(c, 36, 4)
    return c


def sculpted_hammer(c, cx, top):
    """Grand marteau d'or dressé au faîte."""
    with c.part() as p:
        p.rect(cx - 1, top + 6, cx + 1, top + 14, WOOD[2])
        p.rect(cx - 1, top + 6, cx - 1, top + 14, WOOD[1])
    with c.part() as p:
        p.rect(cx - 6, top, cx + 6, top + 6, GOLD[1])
        p.rect(cx - 6, top, cx + 6, top, GOLD[0])
        p.rect(cx - 6, top + 6, cx + 6, top + 6, GOLD[2])
        p.rect(cx + 6, top, cx + 6, top + 6, GOLD[2])
        p.rect(cx - 3, top, cx - 3, top + 6, GOLD[2])
        p.rect(cx + 3, top, cx + 3, top + 6, GOLD[2])


# ---------------------------------------------------------------- ligne 3 : Arquebuserie
def hood(c, x0, x1, y, team):
    """Hotte de tôle peinte aux couleurs d'équipe au-dessus de la bouche de forge."""
    with c.part() as p:
        for k in range(5):
            for x in range(x0 - k // 2, x1 + k // 2 + 1):
                p.p[x, y + k] = team[2 if k == 4 or x > x1 - 2 else 0 if k == 0 or x < x0 + 2 else 1]
        for x in range(x0 + 1, x1, 4):
            p.dot(BRASS[0], (x, y + 3))


def battery(c, x, y, n):
    """Canon d'enseigne en batterie sur une plate-forme de bois à corbeaux, accrochée au toit."""
    with c.part() as p:
        p.rect(x - n + 5, y + 6, x + 2, y + 7, Paint(WOOD, boards(2)))
        p.rect(x - n + 5, y + 6, x + 2, y + 6, WOOD[0])
        for k in (x - n + 6, x):
            p.rect(k, y + 8, k + 1, y + 9, TIMBER[1])
    cannon(c, x, y, n, -1)


def rivets(u, v):
    """Bande de fer rivetée."""
    return 0 if v == 0 and u % 4 == 1 else 2 if v else 1


def arquebuserie(tier, team):
    c = Canvas()
    stack = Paint(BRICK, bricks)
    if tier == 1:
        chimney(c, 51, 5, 25, 56, stack)
        with c.part() as p:
            wall(p, 13, 59, 49, 67, HEWN)
        with c.part() as p:
            roof_front(p, 33, 18, 23, 33, 50, ROOF, Paint(BRASS))
        with c.part() as p:
            wall(p, 45, 62, 46, 67, stack)
        furnace(c, 53, 67, 11, 12)
        hood(c, 48, 59, 50, team)
        door(c, 22, 67, 7, 10, Paint(TIMBER, planks(3)), Paint(GRANITE, shade=1))
        with c.part() as p:
            awning(p, 13, 40, 48, 7, team, 4)
        battery(c, 27, 40, 15)
        weapon_rack(c, 29, 68, "ggg")
        keg(c, 10, 62)
        keg(c, 2, 62)
        keg(c, 6, 54)
        flag(c, 38, 24, 35, team, 8, 6)
        return c
    if tier == 2:
        chimney(c, 58, 4, 13, 50, stack)
        chimney(c, 46, 5, 20, 50, stack)
        with c.part() as p:
            wall(p, 7, 45, 45, 67, HEWN)
        with c.part() as p:
            roof_front(p, 25, 17, 21, 27, 45, ROOF, Paint(BRASS))
        with c.part() as p:                                             # haut fourneau
            wall(p, 41, 65, 41, 67, stack)
            p.rect(41, 41, 65, 42, Paint(STEEL, rivets))
        furnace(c, 53, 67, 15, 15)
        hood(c, 46, 60, 46, team)
        door(c, 20, 67, 7, 11, Paint(TIMBER, planks(3)), Paint(GRANITE, shade=1))
        with c.part() as p:
            awning(p, 7, 37, 45, 8, team, 4)
        battery(c, 27, 36, 20)
        weapon_rack(c, 25, 68, "ggg")
        keg(c, 10, 62)
        keg(c, 2, 62)
        keg(c, 6, 54)
        flag(c, 33, 15, 29, team, 9, 7)
        return c
    # T3 : trois cheminées, haut fourneau à dôme de laiton, batterie sur le toit
    chimney(c, 44, 4, 11, 50, stack)
    chimney(c, 65, 3, 16, 50, stack)
    chimney(c, 55, 5, 5, 50, stack)
    with c.part() as p:
        wall(p, 4, 44, 41, 67, HEWN)
    with c.part() as p:
        roof_front(p, 24, 18, 22, 22, 41, ROOF, Paint(BRASS))
    with c.part() as p:
        roof_dome(p, 54, 13, 26, 41, Paint(BRASS), seams=3)
        p.rect(41, 39, 67, 40, Paint(STEEL, rivets))
    with c.part() as p:
        wall(p, 40, 68, 41, 68, stack)
        p.rect(40, 41, 68, 42, Paint(STEEL, rivets))
    furnace(c, 54, 68, 19, 17)
    hood(c, 45, 63, 45, team)
    door(c, 19, 67, 9, 13, IRONBOUND, Paint(GRANITE, shade=1), double=True)
    with c.part() as p:
        awning(p, 4, 37, 41, 9, team, 4)
    battery(c, 19, 32, 16)
    battery(c, 38, 32, 16)
    banner(c, 5, 53, 7, 13, team, hammer(7))
    weapon_rack(c, 26, 68, "ggg")
    keg(c, 11, 62)
    flag(c, 29, 5, 23, team, 10, 7)
    return c


HALLS = {2: salle_de_guerre, 3: arquebuserie}
