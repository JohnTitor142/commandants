"""Dessine les OUVRIERS des huit factions en pixel art (création originale du projet, CC0)
-> client/public/sprites/Worker<Nom>.png et Worker<Nom>Alt.png.

Agencement : cases de 16 px, 5 colonnes x 12 lignes ; directions bas / haut / droite / gauche (comme MiniWorld) :
lignes 0-3 marche (outil sur l'épaule), 4-7 travail (4 images : l'outil se lève puis frappe), 8-11 marche en PORTANT
une hotte pleine d'or. Des civils : pas d'armure ni d'arme, un chapeau ou un foulard, une salopette ou un tablier, une
pioche ou un marteau. La chemise (ou le foulard) est à la couleur d'équipe, que le client repeint.

    python tools/build_workers.py
"""
from pathlib import Path

from PIL import Image

from build_elves import outline, put

OUT = Path(__file__).resolve().parent.parent / "client" / "public" / "sprites"
KD = (30, 30, 34, 255)
WOOD, WOOD_D = (156, 108, 62, 255), (104, 70, 40, 255)
IRON, IRON_L = (176, 184, 196, 255), (228, 234, 240, 255)
SPARK = (255, 244, 170, 255)
ORE_L, ORE, ORE_D = (255, 246, 160, 255), (255, 206, 44, 255), (214, 142, 20, 255)
BONE, BONE_D = (236, 230, 206, 255), (172, 164, 138, 255)
STRAW, STRAW_D = (244, 212, 112, 255), (196, 152, 62, 255)
# équipe : (clair, normal, sombre), en rouge et en bleu
RED = ((232, 92, 84, 255), (200, 56, 56, 255), (150, 38, 42, 255))
BLUE = ((92, 124, 232, 255), (56, 84, 200, 255), (38, 58, 150, 255))
WALK = (0, 1, 0, -1, 0)

# peau, cheveux, coiffe, tablier / salopette (normal, sombre), jambes, bottes, haut ("shirt" : chemise d'équipe ;
# "bare" : torse nu et bretelle ; "bones" : côtes et foulard ; "tunic" : tunique claire à ceinture), outil, taille
SPECS = {
    "Peasant": dict(skin=(240, 196, 156, 255), hair=(120, 74, 40, 255), hat="straw", apron=((122, 86, 54, 255),
                    (88, 60, 38, 255)), legs=(98, 70, 46, 255), boots=(64, 44, 30, 255), top="shirt", tool="pick"),
    "Miner": dict(skin=(236, 184, 144, 255), hair=(214, 110, 40, 255), hat="lamp", apron=((108, 100, 104, 255),
                  (76, 70, 76, 255)), legs=(84, 64, 50, 255), boots=(50, 38, 32, 255), top="shirt", tool="pick",
                  beard=True, short=2, wide=1),
    "Gatherer": dict(skin=(246, 212, 176, 255), hair=(244, 226, 150, 255), hat="leaves", apron=((92, 158, 84, 255),
                     (60, 116, 62, 255)), legs=(206, 190, 148, 255), boots=(112, 84, 52, 255), top="shirt",
                     tool="pick", ears=True),
    "Sapper": dict(skin=(226, 180, 142, 255), hair=(70, 50, 36, 255), hat="hardhat", apron=((126, 128, 74, 255),
                   (90, 92, 52, 255)), legs=(104, 106, 62, 255), boots=(44, 40, 34, 255), top="shirt", tool="shovel"),
    "Peon": dict(skin=(126, 192, 84, 255), hair=(36, 36, 34, 255), hat="topknot", apron=((112, 176, 74, 255),
                 (78, 134, 54, 255)), legs=(112, 78, 48, 255), boots=(78, 134, 54, 255), top="bare", tool="pick",
                 tusks=True, wide=1),
    "Thrall": dict(skin=BONE, hair=BONE_D, hat="skull", apron=((112, 100, 84, 255), (74, 66, 56, 255)), legs=BONE_D,
                   boots=BONE_D, top="bones", tool="pick"),
    "Fabri": dict(skin=(234, 190, 148, 255), hair=(84, 52, 34, 255), hat="bare", apron=((240, 232, 214, 255),
                  (196, 184, 164, 255)), legs=(234, 190, 148, 255), boots=(140, 88, 48, 255), top="tunic",
                  tool="hammer"),
    "Nomad": dict(skin=(206, 150, 108, 255), hair=(40, 30, 28, 255), hat="turban", apron=((222, 206, 176, 255),
                  (170, 146, 112, 255)), legs=(112, 88, 72, 255), boots=(70, 46, 34, 255), top="shirt", tool="pick"),
}


def box(x0, x1, y0, y1):
    """Points du rectangle, bornes comprises."""
    return [(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]


# ---------------------------------------------------------------- outil : manche de (x0, y0) à la tête, orientée
def tool(p, kind, x0, y0, x1, y1, across):
    """Manche en ligne droite, puis la tête à son bout ; `across` = direction (dx, dy) en travers du manche."""
    n = max(abs(x1 - x0), abs(y1 - y0), 1)
    for i in range(n + 1):
        p[(round(x0 + (x1 - x0) * i / n), round(y0 + (y1 - y0) * i / n))] = WOOD if i % 3 else WOOD_D
    ax, ay = across
    ux, uy = (x1 - x0) / n, (y1 - y0) / n                       # vers la tête de l'outil
    if ax and ay:                                               # tête en biais : marches pleines, sans trous
        sx, sy = (1 if ux > 0 else -1), (1 if uy > 0 else -1)
        if kind == "pick":
            put(p, [(x1, y1), (x1 + sx, y1 - sy), (x1 + sx, y1), (x1 - sx, y1 + sy), (x1, y1 + sy)], IRON)
            put(p, [(x1 + sx, y1 - 2 * sy), (x1 - 2 * sx, y1 + sy)], IRON_L)
        else:
            put(p, [(x1 + sx * a, y1 + sy * b) for a in (0, 1) for b in (0, 1)] + [(x1 + sx, y1 - sy),
                (x1 - sx, y1 + sy)], IRON)
            p[(x1 + sx, y1 + sy)] = IRON_L
        return
    if kind == "pick":                                          # fer arqué : les pointes reviennent vers le manche
        for a in (-1, 0, 1):
            p[(x1 + ax * a, y1 + ay * a)] = IRON
        for a in (-2, 2):
            p[(round(x1 + ax * a - ux), round(y1 + ay * a - uy))] = IRON_L
    elif kind == "hammer":
        for a in (-1, 0, 1):
            put(p, [(x1 + ax * a, y1 + ay * a), (round(x1 + ax * a + ux), round(y1 + ay * a + uy))], IRON)
        p[(x1 - ax, y1 - ay)] = IRON_L
    else:                                                       # pelle : fer carré dans l'axe
        for a in (-1, 0, 1):
            put(p, [(x1 + ax * a, y1 + ay * a), (round(x1 + ax * a + ux), round(y1 + ay * a + uy))], IRON)
        p[(round(x1 + 2 * ux), round(y1 + 2 * uy))] = IRON_L


def spark(p, x, y, up):
    """Éclats du coup : posés APRÈS le contour, sans liseré noir (`up` = de quel côté ils sautent)."""
    put(p, [(x - 2, y), (x + 2, y), (x - 3, y - 2 * up), (x + 3, y - 2 * up)], SPARK)


# ---------------------------------------------------------------- coiffes (face et dos ; profil tourné à droite)
def hat_front(p, s, h, back, team):
    kind, hair = s["hat"], s["hair"]
    if kind == "straw":                                         # chapeau de paille à large bord
        put(p, box(6, 9, h - 1, h - 1), STRAW)
        put(p, box(5, 10, h, h), team[1])                       # ruban
        put(p, box(3, 12, h + 1, h + 1), STRAW)
        put(p, [(3, h + 1), (12, h + 1)], STRAW_D)
    elif kind == "lamp":                                        # calotte de cuir et sa lampe
        put(p, box(5, 10, h, h), (104, 72, 48, 255))
        put(p, box(6, 9, h - 1, h - 1), (134, 96, 64, 255))
        if not back:
            put(p, box(7, 8, h, h), SPARK)
    elif kind == "leaves":                                      # cheveux longs, couronne de feuilles
        put(p, box(6, 9, h - 1, h - 1) + box(5, 10, h, h), hair)
        put(p, [(5, h + y) for y in (1, 2, 3, 4)] + [(10, h + y) for y in (1, 2, 3, 4)], hair)
        put(p, box(5, 10, h, h), (74, 148, 66, 255))
        put(p, [(6, h), (9, h)], (150, 214, 110, 255))
    elif kind == "hardhat":                                     # casque de chantier orange
        put(p, box(6, 9, h - 1, h - 1), (255, 186, 84, 255))
        put(p, box(5, 10, h, h), (246, 146, 36, 255))
        put(p, box(4, 11, h + 1, h + 1), (206, 108, 22, 255))
        put(p, [(7, h - 1), (8, h - 1), (7, h), (8, h)], (255, 236, 200, 255))
    elif kind == "topknot":
        put(p, box(7, 8, h - 2, h - 1), hair)
        put(p, box(6, 9, h, h), s["skin"])
        if back:
            put(p, box(7, 8, h, h + 2), hair)
    elif kind == "skull":                                       # crâne et bandana d'équipe
        put(p, box(6, 9, h - 1, h - 1) + box(5, 10, h, h), team[1])
        put(p, [(6, h - 1), (7, h - 1)], team[0])
        if back:
            put(p, [(8, h + 1), (9, h + 2), (9, h + 1)], team[2])
    elif kind == "bare":                                        # tête nue, cheveux courts bouclés
        put(p, box(6, 9, h - 1, h - 1) + box(5, 10, h, h) + [(5, h + 1), (10, h + 1)], hair)
        put(p, [(6, h), (8, h - 1), (9, h)], (122, 80, 52, 255))
    elif kind == "turban":                                      # chèche clair, pan d'équipe
        put(p, box(6, 9, h - 1, h - 1) + box(5, 10, h, h + 1), (244, 236, 214, 255))
        put(p, [(6, h + 1), (7, h), (8, h), (9, h - 1)], (206, 190, 156, 255))
        put(p, [(4, h + 1), (11, h + 1)], (206, 190, 156, 255))
        p[(7, h - 1) if back else (8, h)] = team[1]


def head_front(p, s, h, back, team):
    """Tête de 4 px (6-9), rangées h à h + 4 ; h = première rangée du crâne."""
    skin, hair = s["skin"], s["hair"]
    put(p, box(6, 9, h, h + 4), hair if back and s["hat"] not in ("topknot", "skull") else skin)
    put(p, [(5, h + 2), (5, h + 3), (10, h + 2), (10, h + 3)], skin)
    if s.get("ears"):
        put(p, [(4, h + 2), (11, h + 2)], skin)
    if not back:
        eye = (200, 40, 40, 255) if s["hat"] == "skull" else KD
        put(p, [(6, h + 2), (9, h + 2)], eye)
        if s["hat"] == "skull":
            put(p, [(7, h + 4), (9, h + 4)], BONE_D)
        if s.get("tusks"):
            put(p, [(6, h + 4), (9, h + 4)], (255, 250, 230, 255))
    hat_front(p, s, h, back, team)


def head_side(p, s, h, team):
    skin, hair, kind = s["skin"], s["hair"], s["hat"]
    put(p, box(6, 9, h, h + 4), skin)
    p[(10, h + 3)] = skin                                       # nez
    p[(8, h + 2)] = (200, 40, 40, 255) if kind == "skull" else KD
    if kind not in ("topknot", "skull"):
        put(p, box(5, 6, h + 1, h + 3), hair)
    if s.get("ears"):
        put(p, [(6, h + 2), (5, h + 1)], skin)
    if s.get("tusks"):
        p[(9, h + 4)] = (255, 250, 230, 255)
    if kind == "straw":
        put(p, box(6, 8, h - 1, h - 1), STRAW)
        put(p, box(5, 9, h, h), team[1])
        put(p, box(3, 12, h + 1, h + 1), STRAW)
        put(p, [(3, h + 1), (12, h + 1)], STRAW_D)
    elif kind == "lamp":
        put(p, box(5, 9, h, h), (104, 72, 48, 255))
        put(p, box(6, 8, h - 1, h - 1), (134, 96, 64, 255))
        put(p, [(9, h), (10, h)], SPARK)
    elif kind == "leaves":
        put(p, box(6, 8, h - 1, h - 1), hair)
        put(p, box(4, 5, h + 1, h + 5), hair)
        put(p, box(5, 9, h, h), (74, 148, 66, 255))
        put(p, [(6, h), (8, h)], (150, 214, 110, 255))
    elif kind == "hardhat":
        put(p, box(6, 8, h - 1, h - 1), (255, 186, 84, 255))
        put(p, box(5, 9, h, h), (246, 146, 36, 255))
        put(p, box(5, 11, h + 1, h + 1), (206, 108, 22, 255))
        p[(7, h - 1)] = (255, 236, 200, 255)
    elif kind == "topknot":
        put(p, [(6, h - 1), (7, h - 1), (5, h - 2), (6, h - 2), (5, h - 1)], hair)
    elif kind == "skull":
        put(p, box(6, 8, h - 1, h - 1) + box(5, 9, h, h), team[1])
        put(p, [(4, h + 1), (3, h + 2), (5, h + 1)], team[2])
        p[(8, h + 4)] = BONE_D
    elif kind == "bare":
        put(p, box(6, 8, h - 1, h - 1) + box(5, 9, h, h), hair)
        put(p, [(6, h), (8, h - 1)], (122, 80, 52, 255))
    elif kind == "turban":
        put(p, box(6, 8, h - 1, h - 1) + box(5, 9, h, h + 1), (244, 236, 214, 255))
        put(p, [(6, h + 1), (7, h), (8, h - 1)], (206, 190, 156, 255))
        put(p, [(4, h + 1), (4, h + 2), (3, h + 3)], team[1])


# ---------------------------------------------------------------- hotte pleine d'or (portée sur le dos)
def ore_heap(p, x0, x1, y):
    """Tas d'or de x0 à x1, posé sur la rangée y : trois rangées, des pépites claires."""
    put(p, box(x0, x1, y - 1, y), ORE)
    put(p, box(x0 + 1, x1 - 1, y - 2, y - 2), ORE)
    for i, x in enumerate(range(x0, x1 + 1)):
        p[(x, y)] = ORE_D if i % 2 else ORE
    put(p, [(x, y - 1) for x in range(x0 + 1, x1, 3)], ORE_L)
    p[(x0 + 2, y - 2)] = ORE_L


# ---------------------------------------------------------------- personnage
def worker_front(s, frame, mode, team, back):
    p = {}
    wide, h = s.get("wide", 0), 2 + s.get("short", 0)
    x0, x1 = 5 - wide, 10 + wide
    t = h + 5                                                   # première rangée du torse
    apron, apron_d = s["apron"]
    leg = WALK[frame] if mode != "work" else 0
    if mode == "carry" and not back:                            # l'or dépasse derrière la tête
        ore_heap(p, 1, 14, t - 1)
        put(p, box(2, 13, t, t + 3), WOOD)
        put(p, box(2, 13, t + 1, t + 1), WOOD_D)
        put(p, box(4, 11, h + 1, t - 1), KD)                    # liseré : la tête se détache du tas
    # jambes : le pied avancé descend, l'autre se lève
    for x, up in ((6, leg < 0), (9, leg > 0)):
        put(p, box(x, x, t + 4, 12 if up else 13), s["legs"])
        p[(x, 13 if up else 14)] = s["boots"]
        if wide:
            p[(x + (-1 if x == 6 else 1), 13 if up else 14)] = s["boots"]
    # torse et manches
    cloth = {"shirt": team[1], "bare": (90, 150, 60, 255), "bones": BONE_D, "tunic": apron}[s["top"]]
    put(p, box(x0, x1, t, t + 4), cloth)
    put(p, box(x0, x1, t, t), {"shirt": team[0], "bare": s["skin"], "bones": BONE,
                               "tunic": (255, 250, 238, 255)}[s["top"]])
    if s["top"] == "shirt":                                     # tablier / salopette par-dessus la chemise
        put(p, box(6, 9, t + 1, t + 4) if not back else box(6, 9, t + 3, t + 4), apron)
        put(p, box(x0, x1, t + 4, t + 4), apron_d)
        put(p, [(6, t), (9, t)], apron)
        if back:
            put(p, [(6, t + 1), (9, t + 1), (7, t + 2), (8, t + 2)], apron)
    elif s["top"] == "bare":                                    # bretelle de cuir, pagne d'équipe
        put(p, [(x0 + i + (0 if back else 1), t + i) for i in range(4)], WOOD_D)
        put(p, box(x0, x1, t + 3, t + 3), WOOD_D)
        put(p, box(x0, x1, t + 4, t + 4) + box(7, 8, t + 5, t + 5), team[1])
    elif s["top"] == "bones":                                   # côtes, foulard d'équipe, haillon
        put(p, [(x, y) for y in (t + 1, t + 2) for x in range(6, 10) if (x + y) % 2], (74, 68, 60, 255))
        put(p, box(x0, x1, t, t), team[1])
        put(p, [(7, t + 1), (7, t + 2)] if not back else box(6, 9, t + 1, t + 1), team[2])
        put(p, box(x0, x1, t + 3, t + 4), apron)
        put(p, [(6, t + 5), (9, t + 4)], apron_d)
    else:                                                       # tunique claire, écharpe et ceinture d'équipe
        put(p, [(6 + i, t + i) if not back else (9 - i, t + i) for i in range(3)], team[1])
        put(p, box(x0, x1, t + 3, t + 3), team[1])
        put(p, box(x0, x1, t + 4, t + 4), apron_d)
        put(p, box(6, 9, t + 5, t + 5), apron)
    # bras
    arm = s["skin"] if s["top"] != "shirt" else team[2]
    if mode != "work":
        for x in (x0 - 1, x1 + 1):
            p[(x, t + 1)] = arm
            put(p, [(x, t + 2), (x, t + 3)], s["skin"])
    if mode == "carry" and back:                                # la hotte cache le dos
        put(p, box(4, 11, t - 1, t + 4), WOOD)
        for y in (t + 1, t + 3):
            put(p, box(4, 11, y, y), WOOD_D)
        put(p, [(4, t), (11, t), (4, t + 4), (11, t + 4)], team[1])
    head_front(p, s, h, back, team)
    if s.get("beard"):
        if not back:
            put(p, box(5, 10, h + 3, h + 5) + box(6, 9, h + 6, h + 7), s["hair"])
            put(p, [(7, h + 3), (8, h + 3)], s["skin"])
            put(p, [(7, h + 5), (8, h + 7)], (240, 150, 70, 255))
    if mode == "carry":
        if back:
            ore_heap(p, 3, 12, t - 1)
        else:                                                   # sangles de la hotte
            put(p, [(6, t), (6, t + 1), (9, t), (9, t + 1)] if not s.get("beard") else [(5, t), (10, t)], WOOD_D)
    side = -1 if back else 1                                    # l'outil est dans la main droite
    hx = x1 + 1 if side > 0 else x0 - 1
    if mode == "walk":
        tool(p, s["tool"], hx + side, t + 4, hx + side, h + 1, (1, 0))
        p[(hx, t + 2)] = s["skin"]
    elif mode == "work":
        # de face : levé au-dessus de l'épaule, puis abattu devant les pieds ; de dos : l'inverse (devant = en haut)
        poses = [(t + 1, h), (t, h - 1), (t + 2, 12), (t + 2, t + 3)] if not back else \
                [(t + 2, 12), (t + 2, t + 4), (t + 1, h), (t + 1, h + 2)]
        y0, y1 = poses[frame]
        x = hx if frame != 2 or back else hx - 1
        for q in (x0 - 1, x1 + 1):
            p[(q, t)] = arm
        put(p, [(hx, t + 1)], arm)
        tool(p, s["tool"], x, y0, x, y1, (1, 0))
        put(p, [(x, y0), (x - side, y0)], s["skin"])            # les deux mains sur le manche
    p = outline(p)
    if mode == "work" and frame == 2:
        spark(p, x, 14 if not back else h, 1 if not back else -1)
    return p


def worker_side(s, frame, mode, team):
    """Profil tourné vers la droite (la gauche est son miroir)."""
    p = {}
    wide, h = s.get("wide", 0), 2 + s.get("short", 0)
    t = h + 5
    x0, x1 = 6 - wide, 9 + wide
    apron, apron_d = s["apron"]
    leg = WALK[frame] if mode != "work" else 2
    if mode == "carry":                                         # hotte sur le dos, l'or déborde au-dessus
        e = 4 - wide
        put(p, box(1, e, t - 1, t + 4), WOOD)
        for y in (t + 1, t + 3):
            put(p, box(1, e, y, y), WOOD_D)
        put(p, [(1, t + 4), (1, t - 1)], team[1])
        ore_heap(p, 1, 4, t - 2)
        p[(3, t - 5)] = ORE
        put(p, box(e + 1, e + 1, h + 1, t + 4), KD)
    # jambes
    if leg > 0:                                                 # grand pas
        put(p, box(6, 7, t + 4, 12) + box(8, 9, t + 4, 12) + [(5, 13), (10, 13)], s["legs"])
        put(p, [(4, 13), (5, 14), (10, 14), (11, 14)], s["boots"])
    elif leg < 0:                                               # l'autre pied, plié derrière
        put(p, box(6, 8, t + 4, 12) + [(8, 13)], s["legs"])
        put(p, [(5, 12), (8, 14), (9, 14)], s["boots"])
    else:
        put(p, box(7, 8, t + 4, 13), s["legs"])
        put(p, [(7, 14), (8, 14), (9, 14)], s["boots"])
    # torse
    cloth = {"shirt": team[1], "bare": (90, 150, 60, 255), "bones": BONE_D, "tunic": apron}[s["top"]]
    put(p, box(x0, x1, t, t + 4), cloth)
    if s["top"] == "shirt":
        put(p, box(x0, x1, t, t), team[0])
        put(p, box(8, x1, t + 1, t + 4) + box(x0, x1, t + 3, t + 4), apron)
        put(p, box(x0, x1, t + 4, t + 4), apron_d)
    elif s["top"] == "bare":
        put(p, box(x0, x1, t, t), s["skin"])
        put(p, box(x0, x1, t + 3, t + 3), WOOD_D)
        put(p, box(x0, x1, t + 4, t + 4) + [(7, t + 5)], team[1])
    elif s["top"] == "bones":
        put(p, [(x, y) for y in (t + 1, t + 2) for x in range(x0, x1 + 1) if (x + y) % 2], (74, 68, 60, 255))
        put(p, box(x0, x1, t, t), team[1])
        put(p, box(x0, x1, t + 3, t + 4), apron)
        p[(6, t + 5)] = apron_d
    else:
        put(p, box(x0, x1, t, t), (255, 250, 238, 255))
        put(p, [(8, t), (7, t + 1), (6, t + 2)], team[1])
        put(p, box(x0, x1, t + 3, t + 3), team[1])
        put(p, box(x0, x1, t + 4, t + 4), apron_d)
        put(p, box(7, 8, t + 5, t + 5), apron)
    arm = s["skin"] if s["top"] != "shirt" else team[2]
    if mode == "walk":                                          # outil sur l'épaule, fer dans le dos
        behind = {}
        tool(behind, s["tool"], 9, t + 2, 3, t - 3, (1, -1))
        for q, c in behind.items():
            p.setdefault(q, c)
        p.update({q: c for q, c in behind.items() if q[0] < x0})
    head_side(p, s, h, team)
    if s.get("beard"):
        put(p, box(7, 10, h + 4, h + 5) + box(8, 10, h + 6, h + 7) + [(7, h + 3), (8, h + 3)], s["hair"])
        p[(9, h + 5)] = (240, 150, 70, 255)
    if mode == "carry":                                         # penché : la main tient la sangle
        put(p, [(6, t), (7, t + 1)], WOOD_D)
        put(p, [(7, t + 2), (8, t + 2)], arm)
        p[(9, t + 1)] = s["skin"]
    elif mode == "walk":
        put(p, [(7, t + 1), (8, t + 2)], arm)
        p[(9, t + 2)] = s["skin"]
    else:                                                       # levé derrière, au-dessus, abattu devant, remonté
        x, y, tx, ty, across = [
            (8, t, 3, max(h, 2), (1, -1)), (10, t, 11, h - 1, (1, 0)),
            (10, t + 2, 12, 12, (1, -1)), (10, t + 2, 13, t + 1, (0, 1))][frame]
        tool(p, s["tool"], x, y, tx, ty, across)
        put(p, [(8, t + 1), (9, t + 1 if frame > 1 else t)], arm)
        p[(x, y)] = s["skin"]
    p = outline(p)
    if mode == "work" and frame == 2:
        spark(p, 12, 15, 1)
    return p


def figure(s, d, frame, mode, team):
    if d in ("down", "up"):
        return worker_front(s, frame, mode, team, d == "up")
    p = worker_side(s, frame, mode, team)
    return p if d == "right" else {(15 - x, y): c for (x, y), c in p.items()}


def sheet(name, team):
    img = Image.new("RGBA", (80, 192), (0, 0, 0, 0))
    for block, mode in enumerate(("walk", "work", "carry")):
        for row, d in enumerate(("down", "up", "right", "left")):
            for col in range(4 if mode == "work" else 5):
                for (x, y), c in figure(SPECS[name], d, col, mode, team).items():
                    if 0 <= x < 16 and 0 <= y < 16:
                        img.putpixel((col * 16 + x, (block * 4 + row) * 16 + y), c)
    return img


if __name__ == "__main__":
    for name in SPECS:
        sheet(name, RED).save(OUT / f"Worker{name}.png")
        sheet(name, BLUE).save(OUT / f"Worker{name}Alt.png")
    print("ok")
