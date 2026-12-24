"""Casernes du ROYAUME (lignes 0 et 1 de Halls.png) : Caserne (halle de pierre et de colombage, puis tours) et
Archerie (longue halle de tir ouverte et ses cibles, puis tourelle de mage). Outils : `build_halls`."""
from build_halls import (ARCANE, DARK, GOLD, IRON, PLASTER, SLATE, STONE, THATCH, TIMBER, WOOD, Canvas,
                         Paint, awning, banner, barrel, blocks, boards, chimney, crate, crystal, cylinder, door,
                         flag, gable_wall, half_timber, hay_bale, pennant, planks, portcullis, posts, roof_cone,
                         roof_front, roof_gable, shield, shingles, slit, square_tower, straw,
                         target, wall, weapon_rack, window)

MASONRY = Paint(STONE, blocks(6, 4, 1))
SHINGLE = Paint(WOOD, shingles(4, 3, 2))
OAK = Paint(TIMBER, planks(3))


ARROW = (GOLD[1], [(3, 2), (2, 3), (4, 3), (3, 3), (3, 4), (3, 5), (3, 6), (3, 7)])      # emblème : une flèche


def team_roof(team):
    return Paint(team, shingles(4, 3, 6))


# ---------------------------------------------------------------- ligne 0 : Caserne
def porch(c, team, x0, x1, eave, rise, depth, floor, base=67):
    """Avant-corps à pignon : pierre en bas, colombage dans le pignon, toit d'équipe, porte à deux battants."""
    cx = (x0 + x1) // 2
    with c.part() as p:
        gable_wall(p, x0, x1, eave, rise, Paint(PLASTER))
        half_timber(p, x0, x1, eave, floor, step=(x1 - x0) // 2, braces=False)
        wall(p, x0, x1, floor + 1, base, MASONRY, eave=0)
        roof_gable(p, x0, x1, eave, rise, depth, team_roof(team))
    window(c, cx - 1, eave - 3, 3, 4, lit=True)


def caserne(tier, team):
    c = Canvas()
    if tier == 1:
        chimney(c, 54, 2, 25, 44, MASONRY, None, bands=False)
        with c.part() as p:                                             # corps de logis
            wall(p, 13, 59, 50, 66, MASONRY)
        with c.part() as p:
            roof_front(p, 36, 22, 25, 31, 51, SHINGLE)
        for x in (16, 53):
            window(c, x, 56, 3, 4, lit=True)
        porch(c, team, 27, 45, 47, 9, 14, 53)
        door(c, 36, 67, 7, 10, Paint(TIMBER, planks(3)), double=True)
        banner(c, 21, 54, 4, 10, team)
        banner(c, 47, 54, 4, 10, team)
        weapon_rack(c, 3, 68, "ll")
        crate(c, 59, 62)
        flag(c, 15, 21, 33, team, 8, 5)
        return c
    if tier == 2:
        chimney(c, 14, 2, 17, 34, MASONRY, None, bands=False)
        with c.part() as p:                                             # logis à étage
            half_timber(p, 7, 53, 42, 53, step=6)
            wall(p, 8, 52, 54, 66, MASONRY, eave=1)
        with c.part() as p:
            roof_front(p, 30, 23, 26, 23, 43, SHINGLE)
        for x in (15, 44):
            window(c, x, 57, 3, 4, lit=True)
        square_tower(c, 48, 66, 13, 67, MASONRY)                        # tour de guet
        slit(c, 57, 38, 5)
        banner(c, 53, 32, 9, 15, team, (GOLD[1], [(4, 3), (4, 4), (4, 5), (4, 6), (4, 7), (4, 8), (3, 5), (5, 5)]))
        window(c, 56, 55, 3, 4, lit=True)
        porch(c, team, 21, 40, 41, 10, 15, 51)
        door(c, 30, 67, 9, 12, Paint(TIMBER, planks(3)), double=True)
        shield(c, 16, 47, Paint(team), GOLD[1])
        shield(c, 41, 47, Paint(team), GOLD[1])
        weapon_rack(c, 2, 68, "lsl")
        crate(c, 62, 62)
        barrel(c, 54, 62)
        flag(c, 57, 4, 17, team, 9, 6)
        return c
    # T3 : la tour de guet est devenue un gros donjon carré ; tour ronde à gauche, châtelet à herse au milieu
    with c.part() as p:                                                 # logis à étage
        half_timber(p, 9, 48, 41, 52, step=6)
        wall(p, 10, 48, 53, 66, MASONRY)
    with c.part() as p:
        roof_front(p, 29, 21, 25, 19, 42, SHINGLE)
    chimney(c, 21, 2, 14, 23, MASONRY, None, bands=False)
    square_tower(c, 46, 69, 9, 68, MASONRY, deck=6, merlon=4)           # donjon
    for x in (50, 63):
        window(c, x, 28, 3, 5, lit=True, arch=True)
    banner(c, 53, 36, 10, 18, team, (GOLD[1], [(4, y) for y in range(4, 14)] + [(5, y) for y in range(4, 14)]
                                     + [(x, y) for x in (2, 3, 6, 7) for y in (7, 8)]))
    with c.part() as p:                                                 # tour ronde
        cylinder(p, 10, 6, 28, 68, MASONRY)
    with c.part() as p:
        cylinder(p, 10, 7, 26, 31, MASONRY.lit(), sag=2)
    with c.part() as p:
        roof_cone(p, 10, 8, 8, 28, team_roof(team), sag=3)
    slit(c, 9, 35, 5)
    window(c, 9, 46, 3, 5, lit=True)
    pennant(c, 10, 3, 8, team, 6)
    porch(c, team, 19, 43, 42, 13, 15, 50)
    portcullis(c, 31, 68, 11, 15, Paint(STONE))
    for x in (20, 39):
        banner(c, x, 53, 4, 11, team)
    flag(c, 58, 4, 14, team, 10, 6)
    door(c, 57, 68, 7, 10, OAK, Paint(STONE, shade=1))
    barrel(c, 63, 62)
    return c


# ---------------------------------------------------------------- ligne 1 : Archerie
def gallery(c, team, x0, x1, top, base, n):
    """Halle de tir ouverte : fond de planches dans l'ombre, arcs au mur, poteaux et auvent d'équipe."""
    with c.part() as p:
        wall(p, x0, x1, top, base, Paint(TIMBER, planks(3), 1), eave=4)
        for i, x in enumerate(range(x0 + 5, x1 - 3, 6)):                # arcs et carquois accrochés
            if i % 2 == 0:
                p.dot(WOOD[0], (x, base - 11), (x + 1, base - 10), (x + 1, base - 9), (x + 1, base - 8),
                      (x + 1, base - 7), (x, base - 6))
            else:
                p.rect(x, base - 9, x + 1, base - 6, WOOD[1])
                p.dot(IRON[0], (x, base - 10), (x + 1, base - 11))
        p.rect(x0, base - 3, x1, base, Paint(WOOD, boards(2)))          # comptoir de tir
        p.rect(x0, base - 4, x1, base - 4, WOOD[0])
        posts(p, x0, x1, top, base, n, Paint(WOOD))


def mage_turret(c, cx, r, top, base, cone, team):
    """Tourelle de mage : pierre, fenêtre violette, chapeau pointu d'ardoise ceint d'un bandeau d'équipe."""
    with c.part() as p:
        cylinder(p, cx, r, top, base, MASONRY)
    with c.part() as p:
        cylinder(p, cx, r + 1, top - 1, top + 4, Paint(team), sag=2)
        for x in range(cx - r, cx + r + 1, 3):
            p.dot(GOLD[1], (x, top + 2 + (0 if abs(x - cx) > r - 2 else 1)))
    with c.part() as p:
        roof_cone(p, cx, r + 2, top - cone, top + 1, Paint(SLATE, shingles(3, 3, 1)), flare=.35, sag=3)
    window(c, cx - 1, top + 9, 3, 6, lit=ARCANE, frame=Paint(STONE, shade=1), arch=True)
    crystal(c, cx, top - cone + 1, 6, ARCANE, 1)


def archerie(tier, team):
    c = Canvas()
    thatch = Paint(THATCH, straw(3))
    if tier == 1:
        gallery(c, team, 12, 60, 49, 66, 5)
        with c.part() as p:
            roof_front(p, 36, 21, 26, 30, 47, thatch, Paint(TIMBER))
        with c.part() as p:
            awning(p, 12, 60, 47, 4, team, 4)
        target(c, 15, 68, team[1])
        target(c, 28, 68, team[1])
        hay_bale(c, 50, 63)
        pennant(c, 13, 22, 34, team)
        pennant(c, 57, 22, 34, team)
        return c
    if tier == 2:
        gallery(c, team, 4, 50, 46, 66, 5)
        with c.part() as p:                                             # étage : grenier à flèches
            roof_front(p, 27, 21, 25, 25, 44, thatch, Paint(TIMBER))
        with c.part() as p:
            gable_wall(p, 19, 33, 38, 8, Paint(PLASTER))
            half_timber(p, 19, 33, 38, 43, step=7, braces=False)
            roof_gable(p, 19, 33, 38, 8, 10, thatch)
        window(c, 25, 36, 3, 4, lit=True)
        with c.part() as p:
            awning(p, 4, 50, 43, 6, team, 4)
        mage_turret(c, 57, 8, 33, 67, 22, team)
        target(c, 9, 68, team[1])
        target(c, 22, 68, team[1])
        hay_bale(c, 28, 63)
        banner(c, 39, 52, 7, 12, team, ARROW)
        pennant(c, 6, 17, 28, team)
        door(c, 57, 67, 5, 9, OAK)
        return c
    # T3 : halle à deux étages de galeries, mirador de tir et haute tourelle de mage
    with c.part() as p:                                                 # galerie haute, en retrait
        wall(p, 17, 51, 29, 46, Paint(TIMBER, planks(3), 1), eave=5)
        p.rect(17, 41, 51, 46, Paint(WOOD, boards(3)))
        posts(p, 17, 51, 29, 44, 4, Paint(WOOD))
    with c.part() as p:
        roof_front(p, 34, 17, 21, 12, 28, thatch, Paint(TIMBER))
    with c.part() as p:
        awning(p, 16, 52, 28, 4, team, 4)
    lookout(c, team, 10, 22, 52, thatch)
    gallery(c, team, 5, 51, 49, 66, 5)
    with c.part() as p:
        roof_front(p, 28, 24, 25, 41, 47, thatch)
    with c.part() as p:
        awning(p, 5, 51, 47, 4, team, 4)
    mage_turret(c, 59, 8, 30, 67, 24, team)
    window(c, 58, 51, 3, 5, lit=ARCANE, frame=Paint(STONE, shade=1), arch=True)
    for x, y in ((49, 15), (68, 20)):                                   # cristaux en orbite
        crystal(c, x, y, 6, ARCANE, 1)
    banner(c, 38, 53, 7, 12, team, ARROW)
    target(c, 9, 68, team[1])
    target(c, 21, 68, team[1])
    hay_bale(c, 29, 63)
    door(c, 59, 67, 5, 8, OAK)
    pennant(c, 34, 4, 14, team, 8)
    return c


def lookout(c, team, cx, top, base, thatch):
    """Mirador de bois : poteaux croisillonnés, garde-corps d'équipe, chapeau de chaume."""
    with c.part() as p:
        p.rect(cx - 5, top + 10, cx + 5, base, Paint(TIMBER, planks(3), 1))
        p.line(cx - 5, base, cx + 5, top + 14, TIMBER[0])
        p.line(cx + 5, base, cx - 5, top + 14, TIMBER[0])
        posts(p, cx - 6, cx + 6, top, base, 2, Paint(WOOD))
    with c.part() as p:
        p.rect(cx - 5, top - 4, cx + 5, top + 6, DARK)
        posts(p, cx - 6, cx + 6, top - 4, top + 8, 2, Paint(WOOD))
    with c.part() as p:
        p.rect(cx - 7, top + 5, cx + 7, top + 11, Paint(team, planks(5)))
        p.rect(cx - 7, top + 11, cx + 7, top + 11, WOOD[2])
        p.rect(cx - 7, top + 4, cx + 7, top + 4, WOOD[0])
    with c.part() as p:
        roof_cone(p, cx, 8, top - 16, top - 2, thatch, sag=3)


HALLS = {0: caserne, 1: archerie}
