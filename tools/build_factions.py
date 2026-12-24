"""Dessine les morts-vivants, l'Empire du Soleil et les Clans des steppes en pixel art (création originale du projet,
CC0) -> client/public/sprites/<Nom>.png et <Nom>Alt.png. Une fiche de style (`SPECS`) par type ; un moteur commun pour
les fantassins (cases de 16 px, 5 x 8 : marche bas / haut / droite / gauche, puis attaque) et les cavaliers (cases de
32 px, 4 x 12 : repos / marche / charge pour bas, droite, gauche, haut). La couleur d'équipe (cape, bouclier, bannière)
est repeinte par le client.

    python tools/build_factions.py
"""
from pathlib import Path

from PIL import Image

from build_elves import outline, put

OUT = Path(__file__).resolve().parent.parent / "client" / "public" / "sprites"
KD = (30, 30, 34, 255)
STEEL, STEEL_D = (196, 204, 212, 255), (128, 136, 148, 255)
WOOD, WOOD_D = (140, 98, 56, 255), (96, 66, 38, 255)
BONE, BONE_D = (232, 226, 200, 255), (170, 162, 136, 255)
GOLD = (232, 190, 70, 255)
LEATHER = (118, 80, 50, 255)
PURPLE, PURPLE_L = (150, 80, 210, 255), (220, 170, 255, 255)
CYAN, CYAN_L = (90, 210, 240, 255), (220, 250, 255, 255)
WALK = (0, 1, 0, -1, 0)

# style : peau, cheveux, coiffe (style, couleur), corps (clair, normal, sombre), jambes, bottes, rôle de la couleur d'équipe,
# arme, silhouette
SPECS = {
    # --- morts-vivants
    "Skeleton": dict(skin=BONE, hair=None, helm=("skull", BONE), body=((190, 184, 160, 255), (120, 118, 108, 255),
                     (80, 78, 72, 255)), legs=BONE_D, boots=BONE_D, team="rags", weapon="rustsword", eyes=(240, 60, 60, 255)),
    "BoneSpear": dict(skin=BONE, hair=None, helm=("skullhelm", (110, 110, 118, 255)), body=((190, 184, 160, 255),
                      (120, 118, 108, 255), (80, 78, 72, 255)), legs=BONE_D, boots=BONE_D, team="rags", weapon="spear",
                      eyes=(240, 60, 60, 255)),
    "BoneArcher": dict(skin=BONE, hair=None, helm=("hood", (84, 80, 66, 255)), body=((190, 184, 160, 255),
                       (120, 118, 108, 255), (80, 78, 72, 255)), legs=BONE_D, boots=BONE_D, team="sash", weapon="bow",
                       eyes=(240, 60, 60, 255)),
    "Ghoul": dict(skin=(150, 170, 150, 255), hair=(40, 44, 40, 255), helm=("none", None), body=((150, 170, 150, 255),
                  (104, 128, 108, 255), (70, 92, 76, 255)), legs=(70, 92, 76, 255), boots=(50, 60, 50, 255),
                  team="rags", weapon="claws", eyes=(255, 220, 60, 255), hunch=True),
    "Revenant": dict(skin=(120, 150, 170, 255), hair=None, helm=("greathelm", (90, 100, 120, 255)),
                     body=((140, 150, 170, 255), (90, 100, 124, 255), (58, 66, 86, 255)), legs=(58, 66, 86, 255),
                     boots=(40, 46, 60, 255), team="cape", weapon="greatsword", eyes=(110, 230, 255, 255), big=True),
    "Necromancer": dict(skin=BONE, hair=None, helm=("hood", (58, 40, 84, 255)), body=((92, 64, 130, 255),
                        (62, 42, 92, 255), (40, 28, 62, 255)), legs=(40, 28, 62, 255), boots=KD, team="sash",
                        weapon="necrostaff", eyes=(150, 255, 120, 255), robe=True),
    # --- empire
    "Legionary": dict(skin=(232, 190, 150, 255), hair=None, helm=("crest", (200, 170, 70, 255)), body=((200, 70, 60, 255),
                      (166, 50, 44, 255), (120, 34, 32, 255)), legs=(232, 190, 150, 255), boots=LEATHER, team="shield",
                      weapon="gladius", armor=STEEL),
    "Auxiliary": dict(skin=(226, 180, 140, 255), hair=(80, 52, 30, 255), helm=("cap", (140, 110, 70, 255)),
                      body=((170, 150, 110, 255), (140, 120, 86, 255), (100, 84, 60, 255)), legs=(100, 84, 60, 255),
                      boots=LEATHER, team="sash", weapon="bow"),
    "Ballista": dict(skin=(226, 180, 140, 255), hair=(80, 52, 30, 255), helm=("helm", STEEL_D), body=((190, 160, 90, 255),
                     (160, 130, 70, 255), (110, 90, 50, 255)), legs=(110, 90, 50, 255), boots=LEATHER, team="sash",
                     weapon="ballista", big=True),
    "Praetorian": dict(skin=(232, 190, 150, 255), hair=None, helm=("plume", GOLD), body=((236, 214, 120, 255),
                       (210, 176, 80, 255), (150, 120, 50, 255)), legs=(232, 190, 150, 255), boots=(60, 40, 30, 255),
                       team="cape", weapon="gladius", armor=GOLD, shield_gold=True),
    # --- steppes
    "Hunter": dict(skin=(214, 160, 120, 255), hair=(30, 24, 22, 255), helm=("fur", (110, 84, 60, 255)),
                   body=((140, 100, 60, 255), (110, 78, 46, 255), (80, 56, 34, 255)), legs=(80, 56, 34, 255),
                   boots=KD, team="sash", weapon="bow"),
    "LightLancer": dict(skin=(214, 160, 120, 255), hair=(30, 24, 22, 255), helm=("fur", (150, 150, 160, 255)),
                        body=((70, 120, 150, 255), (50, 92, 120, 255), (34, 64, 86, 255)), legs=(34, 64, 86, 255),
                        boots=KD, team="sash", weapon="spear"),
    "WindShaman": dict(skin=(214, 160, 120, 255), hair=(30, 24, 22, 255), helm=("feathers", (240, 240, 250, 255)),
                       body=((90, 160, 190, 255), (60, 122, 156, 255), (40, 86, 112, 255)), legs=(40, 86, 112, 255),
                       boots=KD, team="sash", weapon="windstaff", robe=True),
    # cavaliers : (monture, cavalier, arme)
    "Cataphract": dict(mount=dict(coat=(200, 200, 206, 255), coat_l=(240, 240, 244, 255), coat_d=(140, 140, 150, 255),
                                  mane=(40, 40, 44, 255), armor=STEEL), rider=dict(skin=(232, 190, 150, 255),
                       helm=("crest", GOLD), body=STEEL_D, cloak=True), weapon="lance"),
    "HorseArcher": dict(mount=dict(coat=(150, 100, 60, 255), coat_l=(190, 138, 84, 255), coat_d=(104, 66, 40, 255),
                                   mane=(40, 28, 22, 255), armor=None), rider=dict(skin=(214, 160, 120, 255),
                        helm=("fur", (110, 84, 60, 255)), body=(110, 78, 46, 255), cloak=False), weapon="bow"),
    "Kheshig": dict(mount=dict(coat=(40, 40, 46, 255), coat_l=(80, 80, 90, 255), coat_d=(24, 24, 28, 255),
                               mane=(210, 210, 214, 255), armor=None), rider=dict(skin=(214, 160, 120, 255),
                    helm=("fur", (196, 60, 50, 255)), body=(60, 100, 130, 255), cloak=True), weapon="lance"),
}


# ---------------------------------------------------------------- fantassins
def head_down(p, spec, back):
    sk, hair = spec["skin"], spec.get("hair")
    style, hc = spec["helm"]
    eyes = spec.get("eyes", (30, 28, 30, 255))
    face = [(x, y) for x in range(6, 10) for y in (3, 4, 5)]
    put(p, face, sk if not back else (hair or hc or sk))
    if not back:
        put(p, [(6, 4), (9, 4)], eyes)
    if style == "skull":
        put(p, [(6, 5), (9, 5)], BONE_D)
        put(p, [(7, 5), (8, 5)], KD)
    elif style == "skullhelm":
        put(p, [(x, 2) for x in range(6, 10)], hc)
        put(p, [(x, 3) for x in range(6, 10)], hc)
        put(p, [(7, 5), (8, 5)], KD)
    elif style == "greathelm":
        put(p, [(x, y) for x in range(5, 11) for y in (2, 3, 4, 5)], hc)
        put(p, [(6, 4), (9, 4)] if not back else [], eyes)
        put(p, [(7, 1), (8, 1)], hc)
    elif style == "hood":
        put(p, [(x, y) for x in range(5, 11) for y in (2, 3, 4, 5)], hc)
        if not back:
            put(p, [(7, 4), (8, 4), (7, 5), (8, 5)], sk)
            put(p, [(7, 4), (8, 4)], eyes)
        put(p, [(7, 1), (8, 1)], hc)
    elif style in ("helm", "cap", "crest", "plume"):
        put(p, [(x, 2) for x in range(6, 10)], hc)
        put(p, [(x, 3) for x in range(5, 11)], hc)
        if style == "crest":
            put(p, [(x, 1) for x in range(5, 11)], (200, 50, 46, 255))
        if style == "plume":
            put(p, [(x, 1) for x in range(6, 10)], (200, 50, 46, 255))
            put(p, [(5, 2), (10, 2)], (200, 50, 46, 255))
        if style == "cap":
            put(p, [(6, 4), (9, 4)], hair or hc)
    elif style == "fur":
        put(p, [(x, 2) for x in range(5, 11)], hc)
        put(p, [(x, 3) for x in range(5, 11)], hc)
        put(p, [(5, 4), (10, 4)], hc)
    elif style == "feathers":
        put(p, [(x, 2) for x in range(6, 10)], (60, 120, 150, 255))
        put(p, [(5, 1), (6, 0), (9, 0), (10, 1), (7, 0), (8, 0)], hc)
    elif hair:
        put(p, [(x, 2) for x in range(6, 10)], hair)
        if spec.get("hunch"):
            put(p, [(6, 3), (9, 3)], hair)


def side_head(p, spec, c, sg):
    sk, hair = spec["skin"], spec.get("hair")
    style, hc = spec["helm"]
    eyes = spec.get("eyes", (30, 28, 30, 255))
    put(p, [(c - 1, y) for y in (3, 4)] + [(c, y) for y in (3, 4, 5)] + [(c + 1, y) for y in (3, 4, 5)] +
        [(c + 2, 4)], sk)
    p[(c + 2, 4)] = eyes
    if style in ("helm", "cap", "crest", "plume", "greathelm", "skullhelm", "fur", "hood", "feathers"):
        put(p, [(c - 1, 2), (c, 2), (c + 1, 2), (c - 1, 3), (c, 3), (c + 1, 3)], hc if style != "feathers" else
            (60, 120, 150, 255))
        if style in ("greathelm", "hood"):
            put(p, [(c - 1, 4), (c - 1, 5), (c, 4)], hc)
        if style == "crest":
            put(p, [(c - 1, 1), (c, 1), (c + 1, 1)], (200, 50, 46, 255))
        if style == "plume":
            put(p, [(c - 1, 1), (c, 1), (c - 2, 2), (c - 2, 3)], (200, 50, 46, 255))
        if style == "feathers":
            put(p, [(c - 2, 1), (c - 1, 0), (c, 0)], hc)
    elif style == "skull":
        put(p, [(c - 1, 2), (c, 2), (c + 1, 2)], BONE)
    elif hair:
        put(p, [(c - 1, 2), (c, 2), (c + 1, 2), (c - 1, 3)], hair)


def weapon_infantry(p, spec, d, frame, attack):
    kind = spec["weapon"]
    hx, hy, fx, fy = {"right": (10, 8, 1, 0), "left": (5, 8, -1, 0), "down": (12, 8, 0, 1), "up": (3, 7, 0, -1)}[d]
    sx, sy = fy, fx

    def at(a, b):
        return (hx + fx * a + sx * b, hy + fy * a + sy * b)
    act = attack and frame in (1, 2)
    if kind in ("gladius", "rustsword"):
        col = STEEL if kind == "gladius" else (150, 120, 90, 255)
        if act:
            for b in range(-2, 3):
                p[at(2, b)] = col
        else:
            for a in range(1, 4):
                p[at(a, 0)] = col
            p[at(0, 0)] = WOOD
    elif kind == "greatsword":
        for a in range(0, 6):
            p[at(a - (1 if act else 0), 0)] = STEEL_D
        if act:
            for b in range(-2, 3):
                p[at(3, b)] = STEEL
    elif kind == "spear":
        for a in range(-1, 6 + (2 if act else 0)):
            p[at(a, 0)] = WOOD
        p[at(6 + (2 if act else 0), 0)] = STEEL
    elif kind == "claws":
        put(p, [at(0, 0), at(1 + (1 if act else 0), 0), at(1 + (1 if act else 0), 1), at(1 + (1 if act else 0), -1)],
            BONE)
    elif kind == "bow":
        for b in range(-2, 3):
            p[at(1 + (0 if abs(b) == 2 else 1), b)] = WOOD
        if act:
            for a in range(0, 4):
                p[at(a, 0)] = (240, 236, 200, 255)
            p[at(4, 0)] = STEEL
    elif kind == "ballista":
        for b in range(-3, 4):
            p[at(1 + (0 if abs(b) >= 3 else 1), b)] = WOOD
        for a in range(0, 5 + (2 if act else 0)):
            p[at(a, 0)] = WOOD_D
        if act:
            p[at(7, 0)] = STEEL
    else:                                           # bâtons : nécromancien, chaman du vent
        necro = kind == "necrostaff"
        bx = hx + (1 if d == "right" else 0)
        for y in range(hy - 3, hy + 4):
            p[(bx, y)] = WOOD_D if necro else WOOD
        if necro:
            put(p, [(bx, hy - 5), (bx + 1, hy - 5), (bx, hy - 4), (bx + 1, hy - 4)], BONE)
            p[(bx, hy - 6)] = PURPLE_L if act else PURPLE
            if act:
                put(p, [(bx - 1, hy - 6), (bx + 1, hy - 6), (bx, hy - 7)], PURPLE)
        else:
            put(p, [(bx, hy - 4), (bx + 1, hy - 4), (bx - 1, hy - 5)], (240, 240, 250, 255))
            p[(bx, hy - 5)] = CYAN_L if act else CYAN
            if act:
                put(p, [(bx - 1, hy - 6), (bx + 1, hy - 6), (bx, hy - 7)], CYAN)


def humanoid(spec, d, frame, attack, team):
    p = {}
    leg = WALK[frame] if not attack else 0
    light, base, dark = spec["body"]
    big = 1 if spec.get("big") else 0
    robe = spec.get("robe")
    mode = spec["team"]
    if d in ("down", "up"):
        x0, x1 = 5 - big, 10 + big
        for y in range(11, 14):
            put(p, [(6, y), (9, y)], spec["legs"] if not robe else base)
        if robe:
            for y in (11, 12, 13):
                put(p, [(x, y) for x in range(5, 11)], base)
        put(p, [(6, 13), (9, 13)], spec["boots"])
        if leg:
            p[(6 if leg > 0 else 9, 14)] = spec["boots"]
        for y in range(6, 11):
            put(p, [(x, y) for x in range(x0, x1 + 1)], base if y < 9 else dark)
        put(p, [(x, 6) for x in range(x0, x1 + 1)], light)
        put(p, [(x0 - 1, 7), (x0 - 1, 8), (x1 + 1, 7), (x1 + 1, 8)], spec["skin"] if spec["skin"] != BONE else BONE_D)
        if spec.get("armor"):
            put(p, [(x, y) for x in range(x0 + 1, x1) for y in (6, 7)], spec["armor"])
        if d == "down":
            if mode == "sash":
                put(p, [(6, 7), (7, 8), (8, 9), (9, 10)], team)
            elif mode == "rags":
                put(p, [(6, 10), (7, 10), (7, 11)], team)
            elif mode == "cape":
                put(p, [(x0 - 1, 6), (x0 - 1, 7), (x1 + 1, 6), (x1 + 1, 7)], team)
            elif mode == "shield":
                put(p, [(x, y) for x in (3, 4) for y in range(6, 11)], team)
                put(p, [(3, 8), (4, 8)], GOLD)
            if spec.get("shield_gold"):
                put(p, [(3, y) for y in range(6, 10)], GOLD)
            head_down(p, spec, False)
        else:
            if mode in ("cape", "sash", "rags"):
                for y in range(6, 12):
                    put(p, [(x, y) for x in range(x0, x1 + 1)], team)
            elif mode == "shield":
                put(p, [(x, y) for x in range(6, 10) for y in range(6, 11)], team)
            head_down(p, spec, True)
    else:
        sg = 1 if d == "right" else -1
        c = 7 if d == "right" else 8
        put(p, [(c, 11), (c, 12), (c, 13), (c + sg, 11), (c + sg, 12)], spec["legs"] if not robe else base)
        if robe:
            put(p, [(x, y) for x in (c - 1, c, c + 1, c + 2) for y in (11, 12, 13)], base)
        p[(c - sg * leg, 13)] = spec["boots"]
        p[(c + sg + sg * leg, 13)] = spec["boots"]
        for y in range(6, 11):
            put(p, [(c - 1, y), (c, y), (c + 1, y), (c + 2, y)], base if y < 9 else dark)
        put(p, [(c - 1, 6), (c, 6), (c + 1, 6), (c + 2, 6)], light)
        if spec.get("armor"):
            put(p, [(c, 6), (c + 1, 6), (c, 7), (c + 1, 7)], spec["armor"])
        if mode in ("cape", "sash", "rags"):
            for y in range(6, 12 if mode != "rags" else 10):
                put(p, [(c - sg * 2, y)] + ([(c - sg * 3, y + (1 if frame % 2 else 0))] if mode == "cape" else []), team)
        elif mode == "shield":
            put(p, [(c + sg * 2, y) for y in range(6, 11)] + [(c + sg * 3, y) for y in range(7, 10)], team)
            p[(c + sg * 2, 8)] = GOLD
        side_head(p, spec, c, sg)
    weapon_infantry(p, spec, d, frame, attack)
    if spec.get("hunch") and d in ("right", "left"):
        p[(c + sg * 2, 6)] = spec["body"][1]
    return outline(p)


def infantry_sheet(name, team):
    spec = SPECS[name]
    img = Image.new("RGBA", (80, 128), (0, 0, 0, 0))
    for attack in (False, True):
        for row, d in enumerate(("down", "up", "right", "left")):
            for col in range(4 if attack else 5):
                for (x, y), c in humanoid(spec, d, col, attack, team).items():
                    if 0 <= x < 16 and 0 <= y < 16:
                        img.putpixel((col * 16 + x, (row + (4 if attack else 0)) * 16 + y), c)
    return img


# ---------------------------------------------------------------- cavaliers (32 px)
def rider(p, r, ox, oy, team, weapon, mode, facing_right=True):
    """Cavalier de côté, tourné vers la droite ; (ox, oy) = haut-gauche du torse."""
    put(p, [(x, y) for x in range(ox, ox + 4) for y in range(oy, oy + 6)], r["body"])
    put(p, [(x, oy) for x in range(ox, ox + 4)], tuple(min(255, v + 30) for v in r["body"][:3]) + (255,))
    put(p, [(x, y) for x in range(ox - 2, ox) for y in range(oy - 1, oy + 7)], team)               # cape / bannière
    put(p, [(x, y) for x in range(ox + 1, ox + 4) for y in range(oy - 4, oy)], r["skin"])
    style, hc = r["helm"]
    put(p, [(x, oy - 5) for x in range(ox, ox + 4)] + [(ox, oy - 4), (ox, oy - 3)], hc)
    if style == "crest":
        put(p, [(x, oy - 6) for x in range(ox, ox + 4)], (200, 50, 46, 255))
    p[(ox + 3, oy - 3)] = (30, 28, 30, 255)
    if weapon == "lance":
        if mode == 2:
            put(p, [(x, oy + 3) for x in range(ox + 3, ox + 15)], WOOD)
            put(p, [(ox + 15, oy + 3), (ox + 14, oy + 2), (ox + 14, oy + 4)], STEEL)
        else:
            put(p, [(ox + 4, y) for y in range(oy - 11, oy + 3)], WOOD)
            put(p, [(ox + 3, oy - 11), (ox + 4, oy - 11), (ox + 5, oy - 11), (ox + 4, oy - 12)], STEEL)
    elif weapon == "bow":
        for b in range(-3, 4):
            p[(ox + 5 + (0 if abs(b) == 3 else 1), oy + 2 + b)] = WOOD
        if mode == 2:
            put(p, [(x, oy + 2) for x in range(ox + 3, ox + 10)], (240, 236, 200, 255))


def horse_right(frame, mode, team, spec):
    m, rd = spec["mount"], spec["rider"]
    p = {}
    ph = (0, 1, 0, -1)[frame]
    put(p, [(x, y) for x in range(8, 22) for y in range(15, 21)], m["coat"])
    put(p, [(x, 15) for x in range(8, 22)], m["coat_l"])
    put(p, [(x, 20) for x in range(8, 22)], m["coat_d"])
    put(p, [(x, y) for x in range(20, 24) for y in range(9, 16)], m["coat"])                # cou
    put(p, [(x, y) for x in range(23, 29) for y in range(9, 13)], m["coat_l"])              # tête
    put(p, [(x, y) for x in range(27, 30) for y in range(11, 14)], m["coat"])
    p[(25, 10)] = KD
    put(p, [(22, 7), (23, 7), (22, 8), (23, 8)], m["coat_d"])                                # oreilles
    put(p, [(x, y) for x in range(18, 21) for y in range(8, 15)], m["mane"])                 # crinière
    put(p, [(6, 15), (7, 15), (5, 16), (6, 16), (6, 17), (5, 18)], m["mane"])                # queue
    if m.get("armor"):
        put(p, [(x, y) for x in range(10, 20) for y in range(16, 20)], m["armor"])
        put(p, [(x, 17) for x in range(10, 20)], STEEL_D)
        put(p, [(x, y) for x in range(23, 27) for y in range(9, 11)], m["armor"])
    for x, off in ((9, ph), (11, -ph), (19, -ph), (21, ph)):
        for y in range(21, 28):
            p[(x, y)] = m["coat_d"] if y % 2 else m["coat"]
        p[(x + (1 if off > 0 else 0), 28)] = KD
        if off:
            p[(x + off, 27)] = m["coat_d"]
    put(p, [(x, 16) for x in range(14, 18)], team)                                          # tapis de selle
    rider(p, rd, 13, 9, team, spec["weapon"], mode)
    return p


def horse_front(frame, mode, team, spec, back=False):
    m, rd = spec["mount"], spec["rider"]
    p = {}
    ph = (0, 1, 0, -1)[frame]
    put(p, [(x, y) for x in range(11, 21) for y in range(13, 24)], m["coat"])
    put(p, [(x, 13) for x in range(11, 21)], m["coat_l"])
    for x, off in ((12, ph), (14, -ph), (17, ph), (19, -ph)):
        put(p, [(x, y) for y in range(24, 29)], m["coat_d"])
        p[(x, 29 + (1 if off > 0 else 0))] = KD
    put(p, [(x, 15) for x in range(13, 19)], team)
    if m.get("armor"):
        put(p, [(x, y) for x in range(12, 20) for y in range(16, 21)], m["armor"])
    if not back:
        put(p, [(x, y) for x in range(14, 18) for y in range(18, 25)], m["coat_l"])
        put(p, [(14, 20), (17, 20)], KD)
        put(p, [(15, 24), (16, 24)], m["coat_d"])
        put(p, [(14, 17), (17, 17)], m["coat_d"])
        put(p, [(x, 17) for x in range(15, 17)], m["mane"])
    else:
        put(p, [(14, 22), (15, 22), (16, 22), (17, 22), (15, 23), (16, 23), (15, 24), (16, 24)], m["mane"])
    # cavalier de face / de dos
    put(p, [(x, y) for x in range(13, 19) for y in range(6, 14)], rd["body"])
    style, hc = rd["helm"]
    if back:
        put(p, [(x, y) for x in range(12, 20) for y in range(6, 14)], team)
        put(p, [(x, y) for x in range(14, 18) for y in range(2, 6)], hc)
    else:
        put(p, [(12, 7), (12, 8), (19, 7), (19, 8)], team)
        put(p, [(x, y) for x in range(14, 18) for y in range(2, 6)], rd["skin"])
        put(p, [(x, 2) for x in range(14, 18)], hc)
        put(p, [(14, 3), (17, 3)], hc)
        if style == "crest":
            put(p, [(x, 1) for x in range(14, 18)], (200, 50, 46, 255))
        put(p, [(14, 4), (17, 4)], (30, 28, 30, 255))
    wx = 20 if not back else 11
    if spec["weapon"] == "lance":
        top = 0 if mode != 2 else 5
        put(p, [(wx, y) for y in range(top, 13)], WOOD)
        put(p, [(wx - 1, top), (wx, top), (wx + 1, top)], STEEL)
    else:
        put(p, [(wx, y) for y in range(6, 12)], WOOD)
        put(p, [(wx + 1, 7), (wx + 1, 10), (wx, 6)], WOOD)
    return p


def mounted_sheet(name, team):
    spec = SPECS[name]
    img = Image.new("RGBA", (128, 384), (0, 0, 0, 0))
    for block, d in enumerate(("down", "right", "left", "up")):
        for mode in range(3):
            for col in range(4):
                if d == "down":
                    g = horse_front(col, mode, team, spec)
                elif d == "up":
                    g = horse_front(col, mode, team, spec, back=True)
                else:
                    g = horse_right(col, mode, team, spec)
                    if d == "left":
                        g = {(31 - x, y): c for (x, y), c in g.items()}
                g = outline(g, 32)
                for (x, y), c in g.items():
                    if 0 <= x < 32 and 0 <= y < 32:
                        img.putpixel((col * 32 + x, (block * 3 + mode) * 32 + y), c)
    return img


if __name__ == "__main__":
    for name, spec in SPECS.items():
        make = mounted_sheet if "mount" in spec else infantry_sheet
        make(name, (200, 60, 60, 255)).save(OUT / f"{name}.png")
        make(name, (60, 90, 200, 255)).save(OUT / f"{name}Alt.png")
    print("ok")
