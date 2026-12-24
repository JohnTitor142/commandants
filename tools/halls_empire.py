"""Casernes de l'EMPIRE DU SOLEIL (lignes 12 et 13 de Halls.png), romaines : Castra (halle à portique et fronton,
puis étage et tour, puis temple derrière une cour fortifiée) et Champ de siège (cour ouverte où l'on règle les
balistes, puis tour de charpente et grue). Outils : `build_halls`."""
from build_halls import (BRICK, DARK, FELT, GOLD, IRON, MARBLE, PLASTER, STEEL, TILE, TIMBER, WOOD, Canvas, K, Paint,
                         awning, banner, battlement, blocks, boards, column, crate, door, gable_wall,
                         planks, posts, rgb, roof_front, roof_gable, shield, slit, sprite, stakes, steps,
                         target, wall, wheel, window)

SAND = rgb("#ecd8a4", "#d6bc84", "#b49662", "#86694a")           # sol battu de la cour
ASHLAR = Paint(MARBLE, blocks(7, 4, 3))                               # grand appareil clair
STUCCO = Paint(PLASTER)
OAK = Paint(TIMBER, planks(3))
SUN = (GOLD[0], [(3, 3), (3, 5), (2, 4), (4, 4), (3, 4), (3, 1), (3, 7), (1, 4), (5, 4), (1, 2), (5, 2), (1, 6),
                 (5, 6)])


def roman(u, v):
    """Tuiles romaines : canaux verticaux de 4 px, recouvrement tous les 5 px."""
    k = u % 4
    if v % 5 == 4:
        return 3 if k == 3 else 2
    return 0 if k == 0 else 2 if k == 3 else 1


TILES = Paint(TILE, roman)


def eagle(c, cx, y):
    """Aigle doré aux ailes levées, 13 x 7 px, centré en cx."""
    sprite(c, cx - 6, y, ("ab....a....bb", "aab..aab..bbc", ".aabb.bb.bbc.", "..aabbbbbbc..", "....abbbc....",
                          ".....abc.....", "....b.b.c...."),
           {"a": GOLD[0], "b": GOLD[1], "c": GOLD[2]})


def vexillum(c, x, top, base, team, w=7, h=9):
    """Enseigne de légion : hampe, traverse, étoffe carrée à disque solaire et franges d'or, pointe dorée."""
    with c.part() as p:
        p.rect(x, top, x, base, WOOD[1])
        p.dot(GOLD[0], (x, top), (x, top + 1), (x - 1, top + 1))
        p.dot(GOLD[1], (x + 1, top + 1))
    with c.part() as p:
        a = x - w // 2
        for i in range(w):
            for j in range(h):
                p.p[a + i, top + 4 + j] = team[0 if i == 0 or j == 1 else 2 if i == w - 1 else 1]
            p.p[a + i, top + 4 + h] = GOLD[1 if i % 2 else 2]
        p.rect(a - 1, top + 3, a + w, top + 3, WOOD[0])
        p.dot(GOLD[0], (x, top + 6), (x - 1, top + 7), (x + 1, top + 7), (x, top + 8), (x, top + 7))


def portico(c, team, x0, x1, eave, rise, base, n, doorway=(7, 12), depth=6):
    """Portique : fond à l'ombre, porte, tentures d'équipe entre les colonnes, entablement, fronton d'équipe."""
    cx = (x0 + x1) // 2
    with c.part() as p:
        wall(p, x0, x1, eave, base, Paint(PLASTER, shade=2), eave=6)
        door(p, cx, base, *doorway, OAK, Paint(MARBLE), double=True, arch=False)
        xs = [x0 + 2 + round(i * (x1 - x0 - 4) / (n - 1)) for i in range(n)]
        for a, b in zip(xs, xs[1:]):
            if not a < cx < b:                                          # tenture relevée entre deux colonnes
                for x in range(a + 2, b - 1 + (b - a < 7)):
                    for y in range(eave + 3, base - 4 - (x % 3 == 0)):
                        p.p[x, y] = team[2 if y < eave + 5 or x == b - 2 else 0 if x == a + 2 else 1]
        for x in xs:
            column(p, x, eave + 2, base)
    with c.part() as p:
        gable_wall(p, x0, x1, eave - 2, rise, Paint(team))
        p.rect(x0 - 1, eave - 2, x1 + 1, eave, MARBLE[1])
        p.rect(x0 - 1, eave - 2, x1 + 1, eave - 2, MARBLE[0])
        for x in range(x0, x1 + 1, 3):
            p.dot(MARBLE[2], (x, eave - 1))
        p.rect(x0 - 1, eave, x1 + 1, eave, MARBLE[2])
        roof_gable(p, x0, x1, eave - 3, rise, depth, TILES, Paint(MARBLE))
        p.dot(GOLD[1], (cx - 1, eave - 5), (cx + 1, eave - 5), (cx, eave - 6), (cx, eave - 4))
        p.dot(GOLD[0], (cx, eave - 5))
    with c.part() as p:
        steps(p, x0, x1, base + 1, 2, Paint(MARBLE))


def hall(c, cx, half, top, eave, base, ridge=None):
    """Corps de logis enduit à soubassement de brique, toit de tuiles."""
    with c.part() as p:
        wall(p, cx - half, cx + half, eave, base, STUCCO, eave=3)
        p.rect(cx - half, base - 4, cx + half, base, Paint(BRICK, blocks(5, 3, 2)))
    with c.part() as p:
        roof_front(p, cx, half - 3 if ridge is None else ridge, half + 3, top, eave, TILES, Paint(TILE, shade=-1))


def tower(c, team, x0, x1, top, base, roof, over=2):
    """Tour carrée d'angle : grand appareil, loge à baies cintrées, toit d'équipe en pavillon."""
    cx = (x0 + x1) // 2
    with c.part(corners=True) as p:
        wall(p, x0 + 1, x1 - 1, top + 9, base, ASHLAR, plinth=2)
    with c.part(corners=True) as p:
        wall(p, x0, x1, top, top + 9, ASHLAR, eave=2)
        for x in (x0 + 2, x1 - 4):
            p.rect(x, top + 3, x + 2, top + 7, DARK)
            p.dot(K, (x, top + 3), (x + 1, top + 3), (x + 2, top + 3))
        p.rect(x0, top + 9, x1, top + 9, MARBLE[3])
    with c.part() as p:
        roof_front(p, cx, (x1 - x0) // 4, (x1 - x0) // 2 + over, top - roof, top + 1, Paint(team, roman))
    c.dot(GOLD[1], (cx, top - roof - 1))
    c.dot(GOLD[0], (cx, top - roof - 2))
    c.dot(K, (cx - 1, top - roof - 2), (cx + 1, top - roof - 2), (cx, top - roof - 3))


# ---------------------------------------------------------------- ligne 12 : Castra
def castra(tier, team):
    c = Canvas()
    if tier == 1:
        hall(c, 36, 23, 33, 50, 66)
        for x in (15, 54):
            window(c, x, 55, 3, 4, lit=True, frame=Paint(MARBLE), arch=True)
        portico(c, team, 23, 49, 49, 9, 66, 4)
        vexillum(c, 6, 41, 68, team, 7, 9)
        vexillum(c, 65, 41, 68, team, 7, 9)
        return c
    if tier == 2:
        hall(c, 31, 17, 14, 30, 45)                                     # étage en retrait
        for x in (17, 24, 36, 43):
            window(c, x, 34, 3, 5, lit=True, frame=Paint(MARBLE), arch=True)
        hall(c, 31, 25, 39, 49, 66, ridge=21)
        tower(c, team, 51, 67, 22, 67, 8)
        window(c, 58, 39, 3, 6, lit=True, frame=Paint(MARBLE, shade=1), arch=True)
        window(c, 9, 54, 3, 4, lit=True, frame=Paint(MARBLE), arch=True)
        portico(c, team, 15, 43, 48, 11, 66, 4)
        banner(c, 56, 53, 7, 12, team, SUN)
        vexillum(c, 6, 36, 68, team, 7, 9)
        return c
    # T3 : le temple s'élève au fond d'une cour fortifiée à porte triomphale
    hall(c, 36, 23, 15, 29, 52)
    portico(c, team, 19, 53, 27, 13, 50, 6, (7, 14), 7)
    eagle(c, 36, 2)
    with c.part(corners=True) as p:                                     # mur de la cour
        wall(p, 8, 64, 52, 67, ASHLAR, plinth=2, eave=0)
        battlement(p, 8, 64, 51, ASHLAR, 4, 3)
    tower(c, team, 4, 17, 31, 68, 8)
    tower(c, team, 55, 68, 31, 68, 8)
    with c.part(corners=True) as p:                                     # porte triomphale
        wall(p, 25, 47, 47, 68, ASHLAR, plinth=1, eave=0)
        p.rect(24, 44, 48, 46, MARBLE[1])
        p.rect(24, 44, 48, 44, MARBLE[0])
        p.rect(24, 47, 48, 47, MARBLE[3])
    door(c, 36, 68, 11, 16, OAK, Paint(MARBLE, shade=1), double=True, studs=True)
    c.dot(GOLD[1], (36, 51), (35, 50), (37, 50), (36, 49))
    c.dot(GOLD[0], (36, 50))
    for x in (18, 49):
        banner(c, x, 54, 5, 11, team, (GOLD[1], [(2, 3), (1, 4), (3, 4), (2, 5), (2, 4)]))
    for x in (11, 62):
        slit(c, x, 48, 5)
        shield(c, x - 2, 56, Paint(team), GOLD[1])
    return c


# ---------------------------------------------------------------- ligne 13 : Champ de siège
def ballista(c, cx, base, big=False):
    """Baliste vue d'en haut, trait pointé vers le fond : ressorts bandés, bras cintrés, cordes, affût à roues."""
    w = 12 if big else 9
    y = base - (19 if big else 15)                                      # rangée du cadre
    for sx in (-1, 1):
        wheel(c, cx + sx * (5 if big else 4), base - 3, 3 if big else 2)
    for sx in (-1, 1):                                                  # cordes, puis bras cintrés
        with c.part() as p:
            p.line(cx + sx * w, y + 5, cx, base - 5, FELT[0])
    with c.part() as p:                                                 # fût
        p.rect(cx - 1, y, cx + 1, base, WOOD[1])
        p.rect(cx - 1, y, cx - 1, base, WOOD[0])
        p.rect(cx + 1, y, cx + 1, base, WOOD[2])
        p.rect(cx - 2, base - 1, cx + 2, base, TIMBER[1])
    for sx in (-1, 1):
        with c.part() as p:
            p.line(cx + sx * 3, y + 1, cx + sx * (w - 2), y + 2, WOOD[0 if sx < 0 else 1], 2)
            p.line(cx + sx * (w - 2), y + 2, cx + sx * w, y + 5, WOOD[1], 2)
    with c.part() as p:                                                 # cadre et ressorts
        p.rect(cx - 5, y - 1, cx + 5, y + 4, TIMBER[1])
        p.rect(cx - 5, y - 1, cx + 5, y - 1, TIMBER[0])
        for x in (cx - 4, cx + 2):
            p.rect(x, y - 2, x + 2, y + 4, FELT[1])
            p.rect(x, y - 2, x + 2, y - 2, IRON[1])
            p.rect(x + 2, y - 1, x + 2, y + 4, FELT[2])
            p.rect(x, y + 4, x + 2, y + 4, STEEL[1])
    with c.part() as p:                                                 # trait à pointe de fer
        p.rect(cx, y - 6, cx, base - 6, WOOD[0])
        p.dot(IRON[0], (cx, y - 7), (cx, y - 6), (cx - 1, y - 5), (cx, y - 5))
        p.dot(IRON[1], (cx + 1, y - 5), (cx, y - 4))


def yard(c, x0, x1, back, floor, front, base, stone, gate, cx):
    """Cour fermée vue de haut : mur du fond, sol battu, murs de côté, muret de devant ouvert (`gate` px) en cx."""
    with c.part(corners=stone) as p:
        if stone:
            wall(p, x0, x1, back, floor, ASHLAR.dim(), eave=0)
            battlement(p, x0, x1, back, ASHLAR, 4, 3)
        else:
            stakes(p, x0, x1, back - 1, floor, Paint(WOOD), 4, 2)
            p.rect(x0, floor - 3, x1, floor - 3, TIMBER[2])
        for y in range(floor + 1, base):
            for x in range(x0, x1 + 1):
                n = (x * 7 + y * 13 + x * y) % 29
                p.p[x, y] = SAND[2 if y == floor + 1 or n == 3 else 0 if n in (5, 6) else 1]
        for a in (x0, x1 - 3):                                          # murs de côté vus par la tranche
            for y in range(floor - 2, front + 1):
                for k in range(4):
                    m = MARBLE if stone else WOOD
                    p.p[a + k, y] = m[0 if k == 0 else 3 if k == 3 else 2 if y % 4 == 0 else 1]
    for a, b in ((x0, cx - gate // 2 - 1), (cx + gate // 2 + 1, x1)):
        with c.part(corners=stone) as p:
            if stone:
                wall(p, a, b, front, base, ASHLAR, eave=0)
                battlement(p, a, b, front, ASHLAR, 4, 3)
            else:
                stakes(p, a, b, front - 1, base, Paint(WOOD), 4, 5)
                p.rect(a, base - 4, b, base - 4, TIMBER[1])


def shed(c, team, x0, x1, top, base, drop=5):
    """Atelier adossé au mur du fond : toit de tuiles, auvent d'équipe, établi dans l'ombre."""
    with c.part() as p:
        wall(p, x0, x1, top + 9, base, Paint(TIMBER, planks(3), 1), eave=2)
        for x in range(x0 + 4, x1 - 2, 5):                              # traits rangés debout
            p.rect(x, base - 7, x, base - 2, WOOD[0])
            p.dot(IRON[0], (x, base - 8))
        posts(p, x0, x1, top + 9, base, max(2, (x1 - x0) // 12 + 1), Paint(WOOD))
    with c.part() as p:
        roof_front(p, (x0 + x1) // 2, (x1 - x0) // 2, (x1 - x0) // 2 + 1, top, top + 6, TILES)
    with c.part() as p:
        awning(p, x0, x1, top + 7, drop, team, 4)


def scaffold(c, team, cx, half, top, base, roof):
    """Tour de charpente : poteaux croisillonnés, plate-forme à garde-corps d'équipe, pavillon ou terrasse nue."""
    with c.part() as p:
        mid = (top + 12 + base) // 2
        for a, b in ((top + 12, mid), (mid, base)):
            p.line(cx - half + 1, b, cx + half - 1, a, TIMBER[1])
            p.line(cx + half - 1, b, cx - half + 1, a, TIMBER[2])
        p.rect(cx - half, mid, cx + half, mid + 1, WOOD[2])
        posts(p, cx - half, cx + half, top + 6, base, 2, Paint(WOOD), 3)
    if roof:
        with c.part() as p:
            p.rect(cx - half, top - 2, cx + half, top + 6, DARK)
            posts(p, cx - half, cx + half, top - 2, top + 6, 2, Paint(WOOD))
            p.dot(IRON[0], (cx, top + 1))
            p.rect(cx, top + 2, cx, top + 5, WOOD[0])
    with c.part() as p:
        if not roof:
            p.rect(cx - half - 1, top, cx + half + 1, top + 5, Paint(WOOD, boards(2)))
        p.rect(cx - half - 1, top + 6, cx + half + 1, top + 13, Paint(team, planks(5)))
        p.rect(cx - half - 1, top + 5, cx + half + 1, top + 5, WOOD[0])
        p.rect(cx - half - 1, top + 13, cx + half + 1, top + 13, WOOD[2])
        for d in (0, 1, -1):
            p.dot(GOLD[1], (cx + d, top + 9), (cx, top + 9 + d))
    if roof:
        with c.part() as p:
            roof_front(p, cx, 2, half + 3, top - 10, top - 1, TILES, sag=1)


def crane(c, x, base):
    """Grue de levage : mât étayé, flèche inclinée vers la gauche, palan et bloc de pierre."""
    with c.part() as p:
        p.line(x - 6, base, x, 16, TIMBER[1], 2)
        p.line(x + 6, base, x, 16, TIMBER[2], 2)
        p.rect(x - 4, base - 9, x + 5, base - 8, WOOD[1])
    with c.part() as p:
        p.rect(x - 18, 6, x - 18, 15, FELT[0])
    with c.part() as p:
        p.line(x + 6, 22, x - 19, 4, WOOD[1], 3)
        p.line(x + 6, 22, x - 19, 4, WOOD[0])
    wheel(c, x + 1, 20, 3)
    with c.part() as p:
        p.rect(x - 22, 14, x - 14, 20, ASHLAR)
        p.rect(x - 18, 14, x - 18, 20, WOOD[2])


def siege(tier, team):
    c = Canvas()
    emblem = (GOLD[0], [(4, 2), (3, 3), (4, 3), (5, 3), (4, 4)])
    if tier == 1:
        yard(c, 10, 62, 39, 47, 60, 67, False, 27, 45)
        shed(c, team, 13, 34, 23, 48, 8)
        ballista(c, 45, 66, True)
        target(c, 18, 60, team[1])
        crate(c, 25, 53)
        vexillum(c, 57, 26, 58, team, 9, 11)
        target(c, 6, 68, team[1])
        crate(c, 63, 62)
        return c
    if tier == 2:
        yard(c, 4, 66, 38, 46, 60, 67, True, 27, 38)
        shed(c, team, 8, 31, 20, 47)
        scaffold(c, team, 59, 7, 23, 58, True)
        ballista(c, 38, 67, True)
        target(c, 13, 57, team[1])
        for x in (8, 17):
            shield(c, x, 60, Paint(team), GOLD[1])
        banner(c, 55, 57, 9, 9, team, emblem)
        vexillum(c, 43, 25, 47, team, 7, 9)
        return c
    # T3 : cour de pierre, grue, atelier et tour qui porte sa propre baliste
    crane(c, 32, 46)
    yard(c, 2, 67, 39, 47, 60, 68, True, 27, 32)
    crane(c, 32, 50)
    shed(c, team, 5, 24, 24, 48, 8)
    with c.part(corners=True) as p:                                     # tour de pierre d'angle
        wall(p, 49, 67, 30, 68, ASHLAR, plinth=2)
    with c.part(corners=True) as p:
        p.rect(47, 21, 69, 30, Paint(WOOD, planks(3)))
        battlement(p, 47, 69, 22, ASHLAR.dim(), 4, 3)
    ballista(c, 58, 27)
    with c.part(corners=True) as p:
        p.rect(47, 27, 69, 31, ASHLAR)
        battlement(p, 47, 69, 27, ASHLAR, 4, 3)
        p.rect(47, 32, 69, 32, MARBLE[3])
    banner(c, 52, 35, 13, 21, team, (GOLD[0], [(x + 3, y + 4) for x, y in SUN[1]]))
    door(c, 58, 68, 7, 10, OAK, Paint(MARBLE, shade=1))
    ballista(c, 32, 68, True)
    target(c, 10, 58, team[1])
    for x in (4, 11):
        shield(c, x, 61, Paint(team), GOLD[1])
    return c


HALLS = {12: castra, 13: siege}
