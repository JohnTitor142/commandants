"""Casernes de l'ARMÉE MODERNE (lignes 6 et 7 de Halls.png) : Quartier d'infanterie (baraquement de tôle en demi-lune,
brique et sacs de sable, années 1910) et Usine de guerre (sheds, porte roulante, cheminées). Outils : `build_halls`."""
import math

from build_halls import (BRICK, DARK, EMBER, GOLD, IRON, K, SLATE, STEEL, WOOD, Canvas, Paint,
                         banner, bricks, chimney, crate, cylinder, door, flag, noise, planks, rgb, roof_cone,
                         roof_saw, sandbags, vault_wall, wall, weapon_rack, window)

CONCRETE = rgb("#dcd8cc", "#b6b0a4", "#8a857c", "#5e5a56")
TIN = rgb("#ccd2ca", "#a0a8a2", "#747e7a", "#4c5654")                   # tôle ondulée
OLIVE = rgb("#a8ac70", "#7e8650", "#596139", "#3a4028")                 # kaki des blindés
PANE = rgb("#eaf4e4", "#b4d0c4", "#7ca098", "#4c6a68")                  # verrière
RED_BRICK = Paint(BRICK, bricks)
DOOR = Paint(OLIVE, planks(3))


def corrugated(k, x):
    """Tôle ondulée : une onde de 3 px le long du faîtage, joints de plaques."""
    return 0 if k % 3 == 0 else 2 if k % 3 == 2 and noise(k, x // 6, 4) < 215 else 1


# ---------------------------------------------------------------- ligne 6 : Quartier d'infanterie
def hangar(c, x0, x1, eave, rise, depth, base, team, band=(4, 10)):
    """Baraquement en demi-cylindre vu de face : pignon de brique cintré, tôle ondulée derrière, bande d'équipe."""
    mid, half = (x0 + x1) / 2, (x1 - x0) / 2

    def front(x):
        return eave - round(rise * math.sqrt(1 - ((x - mid) / (half + .5)) ** 2))
    with c.part() as p:
        for x in range(x0, x1 + 1):
            a = (x - mid) / (half + .5)
            s = -1 if a < -.4 else 1 if a > .35 else 0
            for k in range(depth, 0, -1):
                m = team if band[0] <= k <= band[1] else TIN
                p.p[x, front(x) - k] = Paint(m, corrugated).at(k, x, s)
        for x in (x0, x1):                                              # flancs de tôle jusqu'au sol
            p.rect(x, eave - 2, x, base, TIN[0 if x == x0 else 3])
    with c.part() as p:
        vault_wall(p, x0 + 1, x1 - 1, eave, rise - 1, RED_BRICK)
        wall(p, x0 + 1, x1 - 1, eave, base, RED_BRICK, eave=0)
        for x in range(x0, x1 + 1):                                     # rive de béton
            y = front(x)
            for j in range(max(2, min(5, front(x + (1 if x < mid else -1) * -1) - y + 1)) if x0 < x < x1 else 2):
                p.p[x, y + j] = CONCRETE[0 if x < mid + half * .3 else 1]
        p.rect(x0 + 1, base - 2, x1 - 1, base, Paint(CONCRETE, shade=1))
        p.rect(x0 + 1, base - 2, x1 - 1, base - 2, CONCRETE[1])


def machine_gun(c, x, y, side=1):
    """Mitrailleuse posée sur les sacs : bouclier kaki, manchon refroidi, bouche ; (x, y) = bas du bouclier."""
    with c.part() as p:                                                 # caisse de culasse et poignée
        p.rect(min(x - 4 * side, x - side), y - 3, max(x - 4 * side, x - side), y - 2, STEEL[1])
        p.dot(WOOD[1], (x - 4 * side, y - 1), (x - 4 * side, y))
    with c.part() as p:
        for i in range(2, 8):
            p.rect(x + side * i, y - 4, x + side * i, y - 2, STEEL[2 if i % 2 else 1])
            p.p[x + side * i, y - 4] = STEEL[0]
        p.rect(min(x + 8 * side, x + 9 * side), y - 3, max(x + 8 * side, x + 9 * side), y - 3, STEEL[0])
    with c.part() as p:
        p.rect(x, y - 6, x + 1, y, OLIVE[1])
        p.rect(x, y - 6, x, y, OLIVE[0])


def stovepipe(c, x, top, base):
    with c.part() as p:
        p.rect(x, top, x + 1, base, STEEL[1])
        p.rect(x, top, x, base, STEEL[0])
        p.rect(x - 1, top - 1, x + 2, top - 1, STEEL[2])


def brick_tower(c, x0, x1, top, base, nest=True):
    """Tour de brique à chaînages de béton ; `nest` : poste de tir en sacs de sable au sommet."""
    with c.part() as p:
        wall(p, x0, x1, top, base, RED_BRICK, eave=1)
        for y in range(top + 2, base - 2):
            if (y // 3) % 2:
                p.rect(x0, y, x0 + 1, y, CONCRETE[0])
                p.rect(x1 - 1, y, x1, y, CONCRETE[2])
        p.rect(x0, base - 2, x1, base, Paint(CONCRETE, shade=1))
    with c.part() as p:
        p.rect(x0 - 1, top - 2, x1 + 1, top, CONCRETE[1])
        p.rect(x0 - 1, top - 2, x1 + 1, top - 2, CONCRETE[0])
        p.rect(x0 - 1, top, x1 + 1, top, CONCRETE[2])
    if nest:
        sandbags(c, x0 - 1, x1 + 2, top - 3, 2)


def searchlight(c, x, y, side=-1):
    """Projecteur orientable sur son étrier."""
    with c.part() as p:
        p.rect(x - 1, y + 3, x + 1, y + 6, STEEL[2])
        p.ellipse(x, y, 3, 3, STEEL[1])
        p.ellipse(x + side, y, 2, 2, EMBER[0])
        p.dot(EMBER[1], (x + side + 1, y + 1), (x + side, y + 2))
        p.dot(STEEL[0], (x - side, y - 2), (x - side * 2, y - 1))


STAR = [(2, 3), (2, 4), (1, 4), (3, 4), (0, 4), (4, 4), (2, 5), (1, 5), (3, 5), (1, 6), (3, 6)]


def star(w):
    """Emblème : étoile de laiton centrée sur une bannière de `w` px."""
    return GOLD[1], [(x + (w - 5) // 2, y) for x, y in STAR]


def quartier(tier, team):
    c = Canvas()
    if tier == 1:
        stovepipe(c, 48, 25, 42)
        hangar(c, 14, 58, 57, 18, 12, 67, team, (3, 9))
        door(c, 36, 67, 9, 13, DOOR, Paint(CONCRETE), arch=False, double=True)
        for x in (22, 45):
            window(c, x, 53, 5, 5, lit=True, frame=Paint(CONCRETE, shade=1), cross=True)
        with c.part() as p:                                             # plaque de l'unité
            p.rect(33, 46, 39, 49, team[1])
            p.rect(33, 46, 39, 46, team[0])
            p.dot(GOLD[1], (35, 48), (36, 48), (37, 48), (36, 47))
        sandbags(c, 5, 24, 68, 2)
        sandbags(c, 48, 67, 68, 2)
        machine_gun(c, 55, 61)
        flag(c, 12, 28, 58, team, 9, 6)
        return c
    if tier == 2:
        stovepipe(c, 14, 20, 40)
        brick_tower(c, 48, 65, 28, 67)
        machine_gun(c, 54, 19)
        hangar(c, 5, 47, 55, 19, 15, 67, team, (4, 11))
        door(c, 26, 67, 11, 14, DOOR, Paint(CONCRETE), arch=False, double=True)
        for x in (12, 35):
            window(c, x, 51, 5, 5, lit=True, frame=Paint(CONCRETE, shade=1), cross=True)
        window(c, 24, 42, 5, 5, lit=True, frame=Paint(CONCRETE, shade=1), cross=True)
        banner(c, 53, 34, 8, 14, team, star(8))
        window(c, 55, 53, 4, 5, lit=True, frame=Paint(CONCRETE, shade=1))
        sandbags(c, 2, 19, 68, 2)
        sandbags(c, 34, 52, 68, 2)
        weapon_rack(c, 54, 68, "gg")
        flag(c, 34, 8, 23, team, 10, 6)
        return c
    # T3 : état-major de brique à étages entre deux baraquements, projecteur, mitrailleuses
    hangar(c, 2, 32, 54, 15, 16, 67, team, (4, 11))
    hangar(c, 40, 69, 54, 15, 16, 67, team, (4, 11))
    brick_tower(c, 24, 48, 20, 67)
    searchlight(c, 43, 7, 1)
    machine_gun(c, 32, 11, -1)
    for x in (27, 41):
        window(c, x, 25, 5, 5, lit=True, frame=Paint(CONCRETE, shade=1), cross=True)
        window(c, x, 37, 5, 5, lit=True, frame=Paint(CONCRETE, shade=1), cross=True)
    banner(c, 32, 33, 9, 16, team, star(9))
    door(c, 36, 67, 11, 14, DOOR, Paint(CONCRETE), arch=False, double=True)
    for x in (10, 57):
        window(c, x, 46, 5, 5, lit=True, frame=Paint(CONCRETE, shade=1), cross=True)
    sandbags(c, 2, 28, 68, 3)
    sandbags(c, 45, 71, 68, 3)
    machine_gun(c, 14, 58, -1)
    machine_gun(c, 56, 58)
    return c


# ---------------------------------------------------------------- ligne 7 : Usine de guerre
def tank_front(c, cx, base, w=17):
    """Char vu de face : chenilles, caisse rivetée, tourelle et canon court."""
    r = w // 2
    with c.part() as p:                                                 # chenilles
        for x0 in (cx - r, cx + r - 3):
            for y in range(base - 9, base + 1):
                p.rect(x0, y, x0 + 3, y, STEEL[1 if y % 2 else 3])
    with c.part() as p:
        p.rect(cx - r + 4, base - 8, cx + r - 4, base - 2, OLIVE[1])
        p.rect(cx - r + 4, base - 8, cx + r - 4, base - 7, OLIVE[0])
        p.rect(cx - r + 4, base - 2, cx + r - 4, base - 2, OLIVE[2])
        for x in range(cx - r + 5, cx + r - 4, 2):
            p.dot(OLIVE[2], (x, base - 4))
    with c.part() as p:
        p.rect(cx - 3, base - 13, cx + 3, base - 9, OLIVE[1])
        p.rect(cx - 2, base - 14, cx + 2, base - 14, OLIVE[0])
        p.rect(cx + 2, base - 13, cx + 3, base - 9, OLIVE[2])
    with c.part() as p:
        p.rect(cx - 1, base - 12, cx + 1, base - 10, STEEL[1])
        p.dot(K, (cx, base - 11))


def tank_side(c, x, base, side=-1, n=25):
    """Char de profil : chenille en losange allongé, galets, caisse, tourelle, canon vers `side`."""
    def at(i):
        return x + i if side > 0 else x + n - 1 - i
    with c.part() as p:                                                 # canon et tourelle
        for i in range(17, n + 3):
            p.p[at(i), base - 14] = STEEL[0]
            p.p[at(i), base - 13] = STEEL[2]
        for j, (a, b) in enumerate(((9, 14), (8, 17), (7, 18), (7, 18), (7, 18))):
            for i in range(a, b + 1):
                p.p[at(i), base - 16 + j] = OLIVE[0 if j == 0 or i == a else 2 if j == 4 else 1]
        p.dot(GOLD[1], (at(12), base - 14), (at(11), base - 13), (at(12), base - 13), (at(13), base - 13))
    with c.part() as p:
        for j, (a, b) in enumerate(((4, 20), (3, 22), (2, 23))):        # caisse
            for i in range(a, b + 1):
                p.p[at(i), base - 11 + j] = OLIVE[0 if j == 0 else 2 if i % 5 == 2 and j == 1 else 1]
    with c.part() as p:
        for j, (a, b) in enumerate(((2, 22), (1, 23), (0, 24), (0, 24), (0, 24), (1, 23), (2, 21), (3, 20))):
            for i in range(a, b + 1):
                rim = j in (0, 7) or i in (a, b)
                p.p[at(i), base - 7 + j] = STEEL[(1 if i % 2 else 3) if rim else 3]
        for i in (4, 8, 12, 16, 20):
            for dx, dy, t in ((0, 0, 0), (1, 0, 1), (0, 1, 1), (1, 1, 2)):
                p.p[at(i + dx), base - 4 + dy] = OLIVE[t]


def saw_hall(c, x0, x1, top, eave, base, teeth, team):
    """Corps d'usine : brique à pilastres, corniche de béton, sheds vitrés."""
    with c.part() as p:
        roof_saw(p, x0, x1, top, eave, teeth, Paint(SLATE, corrugated), Paint(PANE))
    with c.part() as p:
        wall(p, x0, x1, eave, base, RED_BRICK, eave=3)
        for x in range(x0, x1 - 2, max(8, (x1 - x0 - 2) // teeth)):
            p.rect(x, eave + 3, x + 2, base, Paint(BRICK, bricks, -1))
        p.rect(x0, base - 2, x1, base, Paint(CONCRETE, shade=1))
    with c.part() as p:
        p.rect(x0 - 1, eave - 1, x1 + 1, eave + 3, CONCRETE[1])
        p.rect(x0 - 1, eave - 1, x1 + 1, eave - 1, CONCRETE[0])
        p.rect(x0 - 1, eave, x1 + 1, eave + 2, team[1])                 # bandeau peint
        p.rect(x0 - 1, eave, x1 + 1, eave, team[0])
        p.rect(x0 - 1, eave + 3, x1 + 1, eave + 3, CONCRETE[2])


def tower_tank(c, cx, top, base, r):
    """Château d'eau : cuve rivetée à chapeau conique sur quatre pieds d'acier."""
    with c.part() as p:
        for y in range(top + 14, base + 1):
            p.dot(STEEL[1], (cx - r + 1, y))
            p.dot(STEEL[2], (cx + r - 1, y))
        p.line(cx - r + 1, top + 14, cx + r - 1, base, STEEL[2])
        p.line(cx + r - 1, top + 14, cx - r + 1, base, STEEL[1])
    with c.part() as p:
        cylinder(p, cx, r, top + 4, top + 14, Paint(TIN, corrugated))
        p.rect(cx - r, top + 9, cx + r, top + 9, STEEL[1])
    with c.part() as p:
        roof_cone(p, cx, r + 1, top, top + 5, Paint(SLATE), sag=2)


def roller_door(c, cx, base, w, h, team, up=0):
    """Porte roulante peinte aux couleurs d'équipe ; `up` = px relevés (intérieur sombre dessous). Rayures de garde."""
    x0, x1 = cx - w // 2, cx + w // 2
    with c.part() as p:
        p.rect(x0 - 2, base - h - 2, x1 + 2, base, CONCRETE[1])
        p.rect(x0 - 2, base - h - 2, x1 + 2, base - h - 2, CONCRETE[0])
        p.rect(x1 + 2, base - h - 1, x1 + 2, base, CONCRETE[2])
        p.rect(x0, base - h + 1, x1, base, DARK)
        for y in range(base - h + 1, base - up + 1):
            j = y - (base - h + 1)
            p.rect(x0, y, x1, y, team[0 if j % 4 == 0 else 2 if j % 4 == 3 else 1])
        for x in range(x0, x1 + 1):                                     # bord bas rayé jaune et noir
            for k in (0, 1):
                p.p[x, base - up - k] = GOLD[1] if (x + k) % 4 < 2 else K
        if not up:                                                      # portillon et poignée
            p.rect(cx - 1, base - 6, cx + 1, base - 5, IRON[0])


def factory_window(c, x, y, w, h):
    """Grande verrière d'atelier à petits carreaux."""
    c.rect(x - 1, y - 1, x + w, y + h, CONCRETE[2])
    c.rect(x - 1, y + h, x + w, y + h, CONCRETE[0])
    for i in range(w):
        for j in range(h):
            c.p[x + i, y + j] = STEEL[2] if i % 3 == 2 or j % 3 == 2 else EMBER[0 if i + j < w * .6 else 1]


def shells(c, x, base, n):
    """Rangée d'obus de laiton debout."""
    for i in range(n):
        with c.part() as p:
            p.rect(x + 4 * i, base - 5, x + 4 * i, base, GOLD[0])
            p.rect(x + 4 * i + 1, base - 5, x + 4 * i + 1, base, GOLD[2])
            p.dot(STEEL[0], (x + 4 * i, base - 7), (x + 4 * i, base - 6))
            p.dot(STEEL[2], (x + 4 * i + 1, base - 6))


def crane(c, x, top, base, reach, drop):
    """Potence de levage : mât treillissé, flèche vers la gauche, chaîne et crochet."""
    with c.part() as p:
        for y in range(top, base + 1):
            k = (y - top) % 6
            p.dot(GOLD[2], (x, y), (x + 4, y))
            p.dot(GOLD[1], (x + (k if k < 5 else 0), y))
    with c.part() as p:
        p.rect(x - reach, top, x + 7, top + 2, GOLD[1])
        p.rect(x - reach, top, x + 7, top, GOLD[0])
        for i in range(x - reach + 1, x + 7, 3):
            p.dot(K, (i, top + 1))
        p.rect(x + 5, top, x + 8, top + 5, STEEL[1])                    # contrepoids
    with c.part() as p:
        p.rect(x - reach + 2, top + 3, x - reach + 2, top + drop, STEEL[0])
        p.dot(STEEL[1], (x - reach + 1, top + drop + 1), (x - reach + 2, top + drop + 1), (x - reach + 3, top + drop),
              (x - reach, top + drop))


def usine(tier, team):
    c = Canvas()
    if tier == 1:
        chimney(c, 52, 4, 23, 48, RED_BRICK)
        saw_hall(c, 11, 59, 31, 44, 67, 3, team)
        roller_door(c, 27, 67, 19, 15, team)
        factory_window(c, 44, 52, 11, 8)
        shells(c, 46, 68, 4)
        crate(c, 60, 63)
        crate(c, 4, 63)
        return c
    if tier == 2:
        chimney(c, 61, 4, 6, 40, RED_BRICK)
        chimney(c, 48, 4, 13, 40, RED_BRICK)
        saw_hall(c, 6, 65, 25, 39, 67, 4, team)
        roller_door(c, 24, 67, 23, 20, team, up=11)
        tank_front(c, 24, 68, 19)
        factory_window(c, 42, 47, 8, 8)
        factory_window(c, 54, 47, 8, 8)
        shells(c, 42, 68, 4)
        crate(c, 60, 63)
        flag(c, 9, 10, 36, team, 10, 7)
        return c
    # T3 : deuxième nef plus haute, trois cheminées, château d'eau, potence, char terminé devant la porte
    tower_tank(c, 9, 10, 44, 6)
    chimney(c, 41, 3, 9, 40, RED_BRICK)
    chimney(c, 52, 4, 3, 40, RED_BRICK)
    chimney(c, 64, 3, 9, 40, RED_BRICK)
    saw_hall(c, 42, 68, 21, 33, 67, 3, team)
    saw_hall(c, 3, 40, 29, 41, 67, 3, team)
    roller_door(c, 20, 67, 23, 19, team, up=12)
    roller_door(c, 55, 67, 17, 20, team)
    factory_window(c, 37, 46, 5, 8)
    tank_side(c, 6, 68, 1)
    shells(c, 37, 68, 2)
    return c


HALLS = {6: quartier, 7: usine}
