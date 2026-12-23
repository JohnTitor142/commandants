"""Dessine les cavaliers des steppes du 23/12/2026 (création originale du projet, CC0) : éclaireur, chaman du vent, lanceur
de lasso et lancier léger, tous à cheval -> client/public/sprites/Steppe*.png et Steppe*Alt.png. Même moteur de monture
que build_factions.py et même planche que HorseArcher (cases de 32 px, 4 x 12 : bas, droite, gauche, haut ; pour chacun
arrêt, marche, attaque). Les armes sont dessinées ici.

    python tools/build_steppes.py [dossier des aperçus]
"""
import math
import sys
from pathlib import Path

from PIL import Image

import build_factions as bf
from build_elves import outline, put

K, STEEL, WOOD, WOOD_D = bf.KD, bf.STEEL, bf.WOOD, bf.WOOD_D
SKIN, EYE = (214, 160, 120, 255), (30, 28, 30, 255)
ROPE, ROPE_D = (240, 214, 150, 255), (196, 158, 92, 255)
STRING, WHITE = (240, 236, 200, 255), (246, 248, 252, 255)
CYAN, CYAN_D = (150, 226, 246, 255), (84, 170, 210, 255)


def horse(coat, light, dark, mane):
    return dict(coat=(*coat, 255), coat_l=(*light, 255), coat_d=(*dark, 255), mane=(*mane, 255), armor=None)


SPECS = {
    # petit cheval isabelle, tunique verte, capuche rabattue : le plus léger de la faction
    "SteppeScout": dict(mount=horse((206, 170, 112), (232, 204, 150), (150, 116, 70), (70, 48, 32)),
                        rider=dict(skin=SKIN, helm=("hood", (74, 104, 62, 255)), body=(96, 128, 74, 255)), weapon="shortbow"),
    # cheval blanc, robe bleu ciel, couronne de plumes, bâton à rubans
    "SteppeShaman": dict(mount=horse((214, 220, 228), (244, 247, 250), (156, 168, 184), (128, 196, 220)),
                         rider=dict(skin=SKIN, helm=("feathers", WHITE), body=(74, 140, 176, 255)), weapon="windstaff"),
    # cheval pie roux, bonnet de fourrure, corde qui tourne au-dessus de la tête
    "SteppeLasso": dict(mount=horse((160, 82, 48), (200, 116, 72), (112, 54, 32), (238, 226, 206)),
                        rider=dict(skin=SKIN, helm=("fur", (92, 66, 46, 255)), body=(150, 96, 48, 255)), weapon="lasso",
                        patches=True),
    # cheval gris, casque d'acier à plumet, longue lance
    "SteppeLancer": dict(mount=horse((128, 128, 138), (168, 168, 180), (84, 84, 96), (44, 44, 52)),
                         rider=dict(skin=SKIN, helm=("steel", STEEL), body=(56, 104, 134, 255)), weapon="spear"),
}


def headgear(p, style, c, x, y, w, side):
    """Coiffe : (x, y) = haut-gauche de la tête, w sa largeur ; `side` = de profil."""
    dark = tuple(int(v * 0.72) for v in c[:3]) + (255,)
    if style == "feathers":
        put(p, [(a, y) for a in range(x, x + w)], CYAN_D)
        for i, a in enumerate(range(x - 1, x + w + 1)):
            top = y - (2, 3, 4, 4, 3, 2)[i % 6] if not side else y - (4, 4, 3, 3, 2, 1)[i % 6]
            put(p, [(a, b) for b in range(top, y)], WHITE if i % 2 else CYAN)
    elif style == "fur":
        put(p, [(a, b) for a in range(x - 1, x + w + 1) for b in (y - 1, y)], c)
        put(p, [(a, y) for a in range(x - 1, x + w + 1)], dark)
        put(p, [(a, y - 2) for a in range(x, x + w)], c)
    elif style == "hood":
        put(p, [(a, y - 1) for a in range(x, x + w)] + [(a, y) for a in range(x - 1, x + w + 1)], c)
        put(p, [(x - 1, y + 1), (x - 1, y + 2)], dark)
        if not side:
            put(p, [(x + w, y + 1), (x + w, y + 2)], dark)
    else:
        put(p, [(a, y) for a in range(x, x + w)], dark)
        put(p, [(a, y - 1) for a in range(x, x + w)], c)
        put(p, [(x + w // 2, y - 2), (x + w // 2, y - 3)], (206, 60, 50, 255))
        put(p, [(x + w // 2 - 1, y - 4), (x + w // 2 - 1, y - 3)], (206, 60, 50, 255))


def loop(p, cx, cy, rx, ry, c):
    for i in range(28):
        a = i * math.tau / 28
        p[(round(cx + rx * math.cos(a)), round(cy + ry * math.sin(a)))] = c


def weapon_side(p, name, mode, frame):
    """De profil, tourné vers la droite : la main avant est vers (17, 11)."""
    act = mode == 2
    if name == "shortbow":
        x = 19
        for b in range(-4, 5):
            p[(x + (0 if abs(b) >= 3 else 1), 10 + b)] = WOOD_D if abs(b) == 4 else WOOD
        put(p, [(16, 11), (17, 11), (18, 10)], SKIN)
        if act:
            draw = (3, 4, 0, 1)[frame]                                    # corde tirée, puis lâchée
            put(p, [(x - draw, 10)], SKIN)
            put(p, [(a, 10) for a in range(x - draw, x + 4)] if draw > 1 else [(a, 10) for a in range(24, 29)], STRING)
            p[(x + 4 if draw > 1 else 29, 10)] = STEEL
    elif name == "spear":
        if act:
            push = (0, 2, 4, 2)[frame]
            put(p, [(a, 12) for a in range(8 + push, 26 + push)], WOOD)
            put(p, [(a, b) for a, b in ((26 + push, 12), (27 + push, 12), (26 + push, 11), (26 + push, 13))], STEEL)
        else:
            put(p, [(18, b) for b in range(1, 15)], WOOD)
            put(p, [(18, 0), (18, 1), (17, 2), (19, 2)], STEEL)
        put(p, [(17, 12), (18, 12)], SKIN)
    elif name == "windstaff":
        x = 19 if not act else (19, 21, 22, 21)[frame]
        put(p, [(x, b) for b in range(3, 16)], WOOD)
        put(p, [(x - 1, 2), (x, 1), (x + 1, 2), (x, 3)], CYAN)
        flow = (0, 1, 0, -1)[frame]
        put(p, [(x - 1, 4), (x - 2, 5 + flow), (x - 3, 5), (x - 4, 6 - flow)], WHITE)
        put(p, [(17, 11), (18, 11)], SKIN)
        if act:                                                             # rafale
            for i, (a, b) in enumerate(((24, 5), (25, 8), (24, 11))):
                put(p, [(a + (frame + i) % 3 + d, b) for d in range(3)], CYAN if i % 2 else WHITE)
    else:                                                                   # lasso
        if act and frame >= 2:                                              # lancé : la boucle file devant
            put(p, [(17, 10), (18, 9), (18, 8)], SKIN)
            put(p, [(a, 8 + (a % 3 == 0)) for a in range(19, 25)], ROPE)
            loop(p, 27, 9, 3, 2, ROPE)
        else:
            turn = frame if mode else 0                                     # tournoie derrière la tête
            put(p, [(12, 9), (11, 8), (11, 7)], SKIN)
            put(p, [(10, 6), (10, 5)], ROPE_D)
            loop(p, 7, 4, (5.4, 4, 5.4, 4)[turn], (2, 3.4, 2, 3.4)[turn], ROPE)


def weapon_front(p, name, mode, frame, back):
    s = 1 if not back else -1                                               # de dos, la main droite est à droite
    x = 21 if s > 0 else 10
    act = mode == 2
    if name == "shortbow":
        for b in range(-4, 5):
            p[(x + s * (0 if abs(b) >= 3 else 1), 9 + b)] = WOOD_D if abs(b) == 4 else WOOD
        put(p, [(x - s, 9)], SKIN)
        if act and not back:
            put(p, [(x - 2, 10 + (0, 0, 4, 6)[frame] + d) for d in range(4)], STRING)
        elif act:
            put(p, [(x + 2, 7 - (0, 0, 3, 5)[frame] + d) for d in range(4)], STRING)
    elif name == "spear":
        low = (0, 3, 6, 3)[frame] if act else 0
        put(p, [(x, b) for b in range(2 + low, 17 + low // 2)], WOOD)
        if act and not back:
            put(p, [(x, 17 + low // 2), (x, 18 + low // 2), (x - 1, 17 + low // 2), (x + 1, 17 + low // 2)], STEEL)
            p[(x, 1 + low)] = WOOD_D
        else:
            put(p, [(x, low), (x, 1 + low), (x - 1, 2 + low), (x + 1, 2 + low)] if not act else
                [(x, 0), (x, 1), (x - 1, 2), (x + 1, 2), (x, 2), (x, 3)], STEEL)
        put(p, [(x, 10), (x - s, 10)], SKIN)
    elif name == "windstaff":
        put(p, [(x, b) for b in range(3, 17)], WOOD)
        put(p, [(x - 1, 2), (x, 1), (x + 1, 2), (x, 3)], CYAN)
        flow = (0, 1, 0, -1)[frame]
        put(p, [(x + s, 4), (x + 2 * s, 5 + flow), (x + 3 * s, 6), (x + 3 * s, 7 - flow)], WHITE)
        put(p, [(x, 10), (x - s, 10)], SKIN)
        if act:
            y = 27 if not back else 1
            for i, a in enumerate((6, 13, 23)):
                put(p, [(a - 1 + (frame + i) % 3 + d, y - i % 2) for d in range(5)], CYAN if i % 2 else WHITE)
    else:
        put(p, [(x - s, 7), (x, 6), (x, 5)], SKIN)
        if act and frame >= 2:
            cy = 22 if not back else 2
            put(p, [(x, b) for b in (range(7, 20) if not back else range(4, 6))], ROPE)
            loop(p, x, cy, 3, 2, ROPE)
        else:
            turn = frame if mode else 0
            loop(p, x + 4 * s, 4, (4.4, 3, 4.4, 3)[turn], (2, 3.4, 2, 3.4)[turn], ROPE)


def patches(p, spec, d):
    """Robe pie : taches claires sur les pixels de robe seulement."""
    m = spec["mount"]
    spots = {(9, 16), (10, 16), (9, 17), (10, 17), (11, 17), (10, 18), (18, 18), (19, 18), (19, 19), (20, 18)} if d in (
        "right", "left") else {(11, 16), (12, 16), (12, 17), (19, 20), (20, 20), (20, 21), (11, 21)}
    for c in spots:
        if p.get(c) in (m["coat"], m["coat_d"]):
            p[c] = m["mane"]


def side(spec, mode, col, team):
    rd = spec["rider"]
    style, hc = rd["helm"]
    # moteur commun sans arme (nom inconnu) ; la coiffe commune est remplacée
    base = dict(spec, rider=dict(rd, helm=("none", rd["skin"]), cloak=False), weapon="none")
    p = bf.horse_right(col if mode == 1 else 0, 0, team, base)
    for c in [(x, 4) for x in range(13, 17)]:
        p.pop(c, None)
    if spec.get("patches"):
        patches(p, spec, "right")
    put(p, [(14, 14), (15, 14), (15, 15), (15, 16), (16, 17)], tuple(int(v * 0.7) for v in rd["body"][:3]) + (255,))   # jambe
    p[(16, 18)] = K
    headgear(p, style, hc, 13, 5, 4, True)
    p[(16, 6)] = EYE
    weapon_side(p, spec["weapon"], mode, col)
    return p


def front(spec, mode, col, team, back):
    rd = spec["rider"]
    style, hc = rd["helm"]
    base = dict(spec, rider=dict(rd, helm=("none", rd["skin"] if not back else hc)), weapon="none")
    p = bf.horse_front(col if mode == 1 else 0, 0, team, base, back=back)
    wx = 11 if back else 20                                               # arc du moteur commun : effacé
    for c in [(wx, y) for y in range(6, 12)] + [(wx + 1, 7), (wx + 1, 10)]:
        p.pop(c, None)
    if back:
        put(p, [(12, 7), (12, 10)], team)
        put(p, [(x, y) for x in range(14, 18) for y in range(3, 6)], hc if style == "hood" else (40, 32, 28, 255))
    if spec.get("patches"):
        patches(p, spec, "down")
    headgear(p, style, hc, 14, 2, 4, False)
    weapon_front(p, spec["weapon"], mode, col, back)
    return p


def sheet(name, team):
    spec = SPECS[name]
    img = Image.new("RGBA", (128, 384), (0, 0, 0, 0))
    for block, d in enumerate(("down", "right", "left", "up")):
        for mode in range(3):
            for col in range(4):
                p = side(spec, mode, col, team) if d in ("right", "left") else front(spec, mode, col, team, d == "up")
                if d == "left":
                    p = {(31 - x, y): c for (x, y), c in p.items()}
                dy = (1 if min(y for _, y in p) < 1 else 0)               # place pour le contour en haut
                p = outline({(x, y + dy): c for (x, y), c in p.items()}, 32)
                for (x, y), c in p.items():
                    if 0 <= x < 32 and 0 <= y < 32:
                        img.putpixel((col * 32 + x, (block * 3 + mode) * 32 + y), c)
    return img


def preview(name, ref, path):
    """Aperçu x 6 sur fond d'herbe : à gauche une unité déjà au jeu, à droite la nouvelle ; 4 images par animation."""
    z, gap = 6, 24
    old, new, alt = (Image.open(bf.OUT / f"{n}.png").convert("RGBA") for n in (ref, name, f"{name}Alt"))
    out = Image.new("RGBA", (3 * 128 * z + 4 * gap, 384 * z + 2 * gap), (104, 150, 74, 255))
    for i, im in enumerate((old, new, alt)):
        big = im.resize((im.width * z, im.height * z), Image.NEAREST)
        out.alpha_composite(big, (gap + i * (128 * z + gap), gap))
    out.convert("RGB").save(path)


if __name__ == "__main__":
    for name in SPECS:
        sheet(name, (200, 60, 60, 255)).save(bf.OUT / f"{name}.png")
        sheet(name, (60, 90, 200, 255)).save(bf.OUT / f"{name}Alt.png")
    if len(sys.argv) > 1:
        for name, unit in (("SteppeScout", "eclaireurs"), ("SteppeShaman", "chamans-du-vent"), ("SteppeLasso", "lanceurs-de-lasso"),
                           ("SteppeLancer", "lanciers-legers")):
            preview(name, "HorseArcher", Path(sys.argv[1]) / f"steppes-{unit}.png")
    print("ok")
