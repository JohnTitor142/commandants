"""Dessine la nature de la carte (arbres, fleurs, champignons, cristaux, ruines, petits animaux) en pixel art.

Création originale du projet (CC0). Écrit `client/public/sprites/Nature.png` et `client/src/nature.json`
(nom -> [x, y, largeur, hauteur] dans la planche). Tirages à graine fixe : relancer donne la même image.

    python tools/build_nature.py [--preview apercu.png]        (demande Pillow)
"""
import json
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT_PNG = ROOT / "client/public/sprites/Nature.png"
OUT_JSON = ROOT / "client/src/nature.json"

# Palettes de l'ombre vers la lumière (l'ombre tire vers le bleu, la lumière vers le jaune : usage du pixel art)
PINE = ["#16332b", "#1f4a35", "#2d6340", "#43804a", "#649c55"]
PINE_BLUE = ["#15303a", "#1d4649", "#2a5f5b", "#3e7d6d", "#62a083"]
OAK = ["#1f3d22", "#2f5a2a", "#447634", "#629341", "#8bb255"]
OAK_WARM = ["#33431d", "#4d6326", "#6c8130", "#8f9f3d", "#b5bd57"]
AUTUMN = ["#4f2718", "#7c3d1d", "#a95a25", "#cd8136", "#e8b057"]
BLOSSOM = ["#5a2f52", "#8a4a75", "#b96d97", "#dc98b6", "#f5c9d6"]
ARCANE = ["#1d2c5c", "#29488a", "#3a72b4", "#58a8d3", "#a3e4ec"]
BARK = ["#2b1c17", "#46301f", "#64462b", "#86623b"]
STONE = ["#30343a", "#4b5157", "#6b7276", "#8f9691", "#b6bbb0"]
MOSS = ["#38502a", "#567036", "#7a9246"]
CYAN = ["#174a63", "#2284a0", "#45bfd0", "#92ecea", "#e6ffff"]
VIOLET = ["#35205f", "#5a3695", "#8a5cc8", "#bd95ea", "#f0dcff"]
OUTLINE = (20, 22, 24, 255)

SPRITES: dict[str, Image.Image] = {}


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)) + (255,)


def new(w, h):
    return Image.new("RGBA", (w, h), (0, 0, 0, 0))


def px(im, x, y, c):
    if 0 <= x < im.width and 0 <= y < im.height:
        im.putpixel((int(x), int(y)), rgb(c) if isinstance(c, str) else c)


def outline(im, color=OUTLINE):
    """Contour sombre d'un pixel autour des formes (4 voisins)."""
    src = im.copy()
    for y in range(im.height):
        for x in range(im.width):
            if src.getpixel((x, y))[3]:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                a, b = x + dx, y + dy
                if 0 <= a < im.width and 0 <= b < im.height and src.getpixel((a, b))[3] == 255:
                    im.putpixel((x, y), color)
                    break
    return im


def shadow(im, cx, y, rx, ry):
    """Ombre portée translucide au sol, DERRIÈRE le dessin."""
    s = new(im.width, im.height)
    ImageDraw.Draw(s).ellipse([cx - rx, y - ry, cx + rx, y + ry], fill=(12, 20, 14, 95))
    s.alpha_composite(im)
    return s


def blobs(im, parts, ramp, rnd, noise=0.16):
    """Feuillage : boules (x, y, r) éclairées d'en haut à gauche, chacune posée devant les précédentes."""
    for bx, by, r in parts:
        for y in range(int(by - r), int(by + r) + 1):
            for x in range(int(bx - r), int(bx + r) + 1):
                d = math.hypot(x - bx, y - by) / r
                if d > 1 or (d > 0.86 and rnd.random() < 0.35):
                    continue
                light = 0.52 - 0.34 * (x - bx) / r - 0.42 * (y - by) / r + rnd.uniform(-noise, noise)
                if d > 0.82 and y > by:
                    light -= 0.22
                px(im, x, y, ramp[max(0, min(len(ramp) - 1, int(light * len(ramp))))])


def trunk(im, cx, top, bottom, w):
    for y in range(top, bottom + 1):
        ww = w + (1 if y >= bottom - 1 else 0)
        for x in range(cx - ww // 2, cx - ww // 2 + ww):
            k = (x - (cx - ww // 2)) / max(1, ww - 1)
            px(im, x, y, BARK[3 if k < 0.3 else 2 if k < 0.65 else 1])


def tree(name, ramp, seed, w=36, h=44, dots=None):
    rnd = random.Random(seed)
    im = new(w, h)
    cx = w // 2
    trunk(im, cx, h - 16, h - 5, 5)
    r = w * 0.27
    parts = [(cx - r * 0.75, h - 21, r * 0.8), (cx + r * 0.8, h - 21, r * 0.78), (cx, h - 19, r * 0.8),
             (cx - r * 0.5, h - 29, r * 0.85), (cx + r * 0.6, h - 28, r * 0.8), (cx, h - 33, r * 0.78)]
    parts = [(x + rnd.uniform(-1.5, 1.5), y + rnd.uniform(-1, 1), q) for x, y, q in parts]
    blobs(im, parts, ramp, rnd)
    if dots:
        for _ in range(16):
            x, y = rnd.randrange(w), rnd.randrange(h - 14)
            if im.getpixel((x, y))[3] == 255:
                px(im, x, y, rnd.choice(dots))
    SPRITES[name] = shadow(outline(im), cx, h - 5, w * 0.32, 4)


def pine(name, ramp, seed, w=28, h=46, tiers=4):
    rnd = random.Random(seed)
    im = new(w, h)
    cx = w // 2
    trunk(im, cx, h - 11, h - 5, 4)
    for t in range(tiers):                                # du bas (large) vers le haut (étroit)
        base = h - 10 - t * (h - 22) / tiers
        half = (w / 2 - 2) * (1 - t / (tiers + 0.7))
        height = (h - 16) / tiers + 5
        for y in range(int(base - height), int(base) + 1):
            k = 1 - (base - y) / height
            hw = half * k
            for x in range(int(cx - hw), int(cx + hw) + 1):
                if y == int(base) and (x + t) % 3 == 0:
                    continue                              # bas des branches dentelé
                light = 0.62 - 0.42 * (x - cx) / max(1, half) - 0.45 * (k - 0.4) + rnd.uniform(-0.14, 0.14)
                px(im, x, y, ramp[max(0, min(4, int(light * 5)))])
    SPRITES[name] = shadow(outline(im), cx, h - 5, w * 0.36, 4)


def dead_tree(name, seed):
    im = new(32, 40)
    d = ImageDraw.Draw(im)
    for a, b, w, c in [((16, 34), (15, 16), 4, 1), ((15, 22), (7, 12), 2, 1), ((16, 18), (24, 8), 2, 1),
                       ((7, 12), (4, 7), 1, 2), ((7, 12), (10, 6), 1, 2), ((24, 8), (28, 5), 1, 2),
                       ((22, 11), (27, 13), 1, 2), ((15, 16), (16, 5), 2, 2), ((15, 34), (14, 17), 1, 3)]:
        d.line([a, b], fill=rgb(BARK[c]), width=w)
    SPRITES[name] = shadow(outline(im), 16, 34, 9, 3)


def rock(name, seed, w, h, moss=False):
    """Rocher : polygone à facettes, clair en haut à gauche, mousse sur le dessus."""
    rnd = random.Random(seed)
    im = new(w, h)
    cx, cy = w / 2, h / 2
    pts = [(cx + math.cos(a) * (w / 2 - 2) * rnd.uniform(0.8, 1), cy + math.sin(a) * (h / 2 - 2) * rnd.uniform(0.8, 1))
           for a in [i * math.tau / 9 for i in range(9)]]
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    seeds = [(rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(-0.12, 0.12)) for _ in range(6)]
    for y in range(h):
        for x in range(w):
            if not mask.getpixel((x, y)):
                continue
            f = min(seeds, key=lambda s: math.hypot(x - s[0], y - s[1]))
            light = 0.6 - 0.35 * (x - cx) / cx - 0.55 * (y - cy) / cy + f[2]
            c = STONE[max(0, min(4, int(light * 5)))]
            if moss and y < cy * (0.75 + 0.2 * math.sin(x * 1.3)):
                c = MOSS[2 if light > 0.95 else 1 if light > 0.7 else 0]
            px(im, x, y, c)
    SPRITES[name] = shadow(outline(im), w // 2, h - 3, w * 0.45, 2)


def crystal(name, ramp, seed):
    im = new(28, 32)
    for bx, top, hw, base in [(8, 13, 3, 27), (20, 11, 3, 27), (14, 2, 4, 28), (11, 19, 2, 29), (18, 20, 2, 29)]:
        lean = (bx - 14) * 0.25
        for y in range(top, base + 1):
            k = min(1, (y - top + 1) / (hw * 1.6))
            sx = bx + lean * (1 - (y - top) / (base - top))
            for x in range(round(sx - hw * k), round(sx + hw * k) + 1):
                side = (x - sx) / hw
                c = 3 if side < -0.4 else 4 if side < 0 and y < top + 9 else 2 if side < 0.45 else 1
                px(im, x, y, ramp[c if y < base - 3 else max(0, c - 1)])
    SPRITES[name] = shadow(outline(im, rgb(ramp[0])), 14, 28, 11, 3)


def giant_shroom(name, cap, spots, seed, w=30, h=34):
    rnd = random.Random(seed)
    im = new(w, h)
    cx = w // 2
    for y in range(h // 2 - 2, h - 4):                    # pied clair
        for x in range(cx - 3, cx + 4):
            px(im, x, y, "#d8ccb0" if x < cx else "#a8977c" if x < cx + 2 else "#7c6c5b")
    for y in range(2, h // 2 + 2):                        # chapeau en dôme
        hw = (w / 2 - 2) * math.sqrt(max(0, 1 - ((h / 2 - y) / (h / 2 - 1)) ** 2))
        for x in range(int(cx - hw), int(cx + hw) + 1):
            light = 0.85 - 0.4 * (x - cx) / (w / 2) - 0.6 * (y / (h / 2)) + rnd.uniform(-0.05, 0.05)
            px(im, x, y, cap[max(0, min(4, int(light * 5)))])
    for x, y, r in [(cx - 6, 9, 1.6), (cx + 2, 6, 2), (cx + 8, 12, 1.5), (cx - 1, 13, 1.3), (cx - 10, 14, 1)]:
        for yy in range(int(y - r), int(y + r) + 1):
            for xx in range(int(x - r), int(x + r) + 1):
                if math.hypot(xx - x, yy - y) <= r:
                    px(im, xx, yy, spots)
    SPRITES[name] = shadow(outline(im), cx, h - 4, 9, 3)


RUNES = [[(0, 0), (0, 1), (0, 2), (0, 3), (1, 1), (2, 0)], [(0, 0), (1, 1), (2, 2), (2, 0), (0, 2), (1, 3)],
         [(1, 0), (0, 1), (2, 1), (1, 2), (1, 3)]]


def menhir(name, seed, h=38):
    """Pierre levée gravée ; les runes lumineuses sont un sprite à part (`<nom>_glow`), que le jeu fait pulser."""
    rnd = random.Random(seed)
    w = 20
    im, glow = new(w, h), new(w, h)
    for y in range(3, h - 4):
        hw = 6 if y > 8 else 3 + (y - 3) * 0.6
        lean = (seed % 3 - 1) * (h - y) / 16
        for x in range(round(10 - hw + lean), round(10 + hw + lean)):
            side = (x - 10 - lean) / 6
            light = 0.62 - 0.42 * side - 0.25 * y / h + rnd.uniform(-0.1, 0.1)
            c = STONE[max(0, min(4, int(light * 5)))]
            if y > h - 9 and rnd.random() < 0.55:
                c = rnd.choice(MOSS)
            px(im, x, y, c)
    for i, rune in enumerate([RUNES[seed % 3], RUNES[(seed + 1) % 3]]):
        for dx, dy in rune:
            lean = (seed % 3 - 1) * (h - 10 - i * 8) / 16
            px(im, 8 + dx + lean, 10 + i * 8 + dy, CYAN[1])
            px(glow, 8 + dx + lean, 10 + i * 8 + dy, CYAN[3])
    SPRITES[name] = shadow(outline(im), 10, h - 4, 8, 3)
    SPRITES[name + "_glow"] = glow


def column(name, h, seed):
    rnd = random.Random(seed)
    im = new(20, h)
    broken = [3 + rnd.randrange(3) + x // 4 for x in range(20)]    # sommet cassé en biais
    for y in range(3, h - 7):
        for x in range(5, 15):
            if y < broken[x]:
                continue
            c = 4 if x in (6, 7) else 3 if x < 10 else 2 if x < 13 else 1
            px(im, x, y, STONE[c - (1 if x % 3 == 2 else 0)])
    for y in range(h - 7, h - 3):
        for x in range(3, 17):
            px(im, x, y, STONE[4 if y == h - 7 else 3 if x < 10 else 2])
    for _ in range(9):
        px(im, rnd.randrange(4, 16), rnd.randrange(h - 14, h - 4), rnd.choice(MOSS))
    SPRITES[name] = shadow(outline(im), 10, h - 3, 9, 2)


def arch(name):
    rnd = random.Random(4)
    im = new(48, 44)
    for y in range(3, 40):
        for x in range(4, 44):
            d = math.hypot(x - 24, (y - 20) * 1.05)
            leg = y >= 20 and (4 <= x < 13 or 35 <= x < 44)
            ring = y < 20 and 11 <= d < 20
            if not (leg or ring) or (x > 34 and y < 12 + rnd.randrange(3)):
                continue                                  # coin droit écroulé
            joint = (y % 6 == 0) or (x + (y // 6) * 3) % 7 == 0
            light = 3 if x % 30 < 9 else 2
            c = STONE[light - (1 if joint else 0)]
            if rnd.random() < (0.35 if y > 34 else 0.12 if x < 16 else 0.03):
                c = rnd.choice(MOSS)
            px(im, x, y, c)
    SPRITES[name] = shadow(outline(im), 24, 39, 21, 3)


def text(name, rows, colors, line=False):
    """Petit sprite écrit en texte (un caractère = un pixel, '.' = vide)."""
    im = new(max(map(len, rows)) + (2 if line else 0), len(rows) + (2 if line else 0))
    o = 1 if line else 0
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != ".":
                px(im, x + o, y + o, colors[ch])
    SPRITES[name] = outline(im) if line else im


def tufts():
    greens = {"a": "#3f6b2c", "b": "#5c8a38", "c": "#7fa84a", "d": "#a5c463"}
    text("tuft1", ["...c....", ".b.c..c.", ".bab.bc.", "..aabba.", "..aaaa.."], greens)
    text("tuft2", ["..c...", "b.c.c.", "ba.bc.", ".aaba."], greens)
    text("tuft3", ["....d.....", ".c..c..d..", ".cb.b.cc..", "..b.abb.c.", "..aababbb.", "...aaaaa.."], greens)
    text("tall1", ["...d..d...", ".d.c..c.d.", ".c.c.dc.c.", ".cbb.cb.c.", ".bbb.bbbb.", "..babbabb.",
                   "..aababa..", "...aaaaa.."], greens)
    text("tall2", ["..y...y...", "..y.y.y.y.", ".yc.y.c.y.", ".cc.c.cc..", ".cbbcbb.c.", "..bbabbb..",
                   "..ababba..", "...aaaa..."], {**greens, "y": "#d6c878"})
    text("fern", ["....c.....", ".c..c..c..", "..c.b.c.cc", "cc.bbbc.b.", ".bcbabbb..", "..bbabb.cc", ".b.aaabbb.",
                  "....a....."], {"a": "#24513a", "b": "#37724a", "c": "#5b985a"})


def flowers():
    leaf = {"g": "#3f6b2c", "h": "#5f8d3a"}
    for name, light, dark, heart in [("red", "#e8604c", "#ac3340", "#f7d35e"), ("blue", "#7db2f0", "#4a72c4", "#f4eebb"),
                                     ("white", "#f6f3e6", "#c2c6c4", "#f0c544"), ("gold", "#fbd95b", "#d79a32", "#a55a24"),
                                     ("violet", "#c99af0", "#8456c0", "#fbe58a")]:
        col = {**leaf, "l": light, "d": dark, "o": heart}
        text(f"flower_{name}1", [".l......", "lol..l..", ".d..lol.", ".g.l.d..", "hgloldgh", ".ggdgg.."], col)
        text(f"flower_{name}2", ["......l...", "..l..lol..", ".lol..d.l.", "..d.h.glol", "l.g.g.g.d.", "ol.gghggg.",
                                 "dg.ggg...."], col)
    text("bells", ["..aaa...", ".a...a..", ".b...ba.", "bcb.bcba", ".l.l.lbc", ".g.gg..l", "hg.gh.h.", ".gggggg."],
         {**leaf, "a": "#4d7a44", "b": "#58a8d3", "c": "#a3e4ec", "l": "#e6ffff"})


def small():
    text("shroom_red", ["..rrr...", ".rwrrr..", "rrrrwrr.", "drrdddd.", "..ww..r.", "..wv.rwr", "..wv..w."],
         {"r": "#d5453b", "d": "#8f2733", "w": "#f3ead2", "v": "#b8a98d"}, True)
    text("shroom_glow", ["...bb.....", "..bccb....", ".bcddcb.b.", ".abbbbabcb", "...ww..aba", ".b.wv...w.",
                         "bcb.v...w.", ".w..v..vw."],
         {"a": "#1f6f8c", "b": "#35aebd", "c": "#7fe5e2", "d": "#e0fffb", "w": "#c9e2d8", "v": "#84a7a5"})
    text("pebbles1", [".cc......", "cbba..cb.", "abaa..ba."], {"a": "#4b5157", "b": "#777e7f", "c": "#a4aaa2"})
    text("pebbles2", ["..cb..", ".cbba.", ".bbaa.", "c.....", "ba...."], {"a": "#4b5157", "b": "#777e7f", "c": "#a4aaa2"})
    text("twig", [".....cb..", "..cbb..b.", "cbb..b...", ".....b..."], {"b": "#64462b", "c": "#86623b"})
    text("leaves", ["..b....a.", "a...c....", "...a..b..", ".c.....c.", "....b...."],
         {"a": "#a95a25", "b": "#cd8136", "c": "#8f6a2c"})
    text("bones", ["ww.....ww..", "wwwwwwwww..", ".w.....w...", "..wvwvw..ww", "...v.v..wwv", "........wvw"],
         {"w": "#d9d2ba", "v": "#a39a82"})
    for name, ramp, dots, seed in [("bush1", OAK, None, 3), ("bush2", OAK_WARM, None, 5),
                                   ("bush_berry", OAK, ["#d5453b", "#ee7d62"], 7),
                                   ("bush_rose", OAK, ["#f5c9d6", "#dc98b6", "#fff0f3"], 9)]:
        rnd = random.Random(seed)
        im = new(22, 18)
        blobs(im, [(7, 10, 5.2), (15, 10, 5), (11, 7.5, 5.5), (11, 12, 4.6)], ramp, rnd)
        for _ in range(26 if dots else 0):
            x, y = rnd.randrange(22), rnd.randrange(16)
            if im.getpixel((x, y))[3] == 255:
                px(im, x, y, rnd.choice(dots))
        SPRITES[name] = shadow(outline(im), 11, 15, 9, 2)
    im = new(18, 16)
    trunk(im, 9, 6, 12, 8)
    d = ImageDraw.Draw(im)
    d.ellipse([4, 2, 13, 7], fill=rgb("#c79a62"))
    d.ellipse([6, 3, 11, 6], fill=rgb("#a87a48"))
    SPRITES["stump"] = shadow(outline(im), 9, 13, 8, 2)
    im = new(36, 16)
    d = ImageDraw.Draw(im)
    for i, c in enumerate([3, 3, 2, 2, 2, 1, 1]):
        d.line([(5, 4 + i), (30, 4 + i)], fill=rgb(BARK[c]))
    d.ellipse([27, 4, 32, 10], fill=rgb("#c79a62"))
    for x, y in [(8, 3), (9, 3), (10, 4), (11, 3), (12, 4), (16, 3), (17, 3), (18, 4), (13, 3)]:
        px(im, x, y, MOSS[2 if y == 3 else 1])
    SPRITES["log"] = shadow(outline(im), 18, 12, 15, 2)


def animals():
    fur = {"a": "#6d5641", "b": "#97795a", "c": "#c2a47e", "w": "#f3ead2", "e": "#17120f"}
    text("rabbit0", ["....b.b.", "....b.b.", "....bbc.", ".bbbbec.", "wbbbbbc.", ".babba.."], fur, True)
    text("rabbit1", ["........", "...bb...", ".....bbc", ".bbbbbec", "wbbbbbc.", "b.....a."], fur, True)
    deer = {**fur, "h": "#d9d2ba"}
    head = ["............h.h.", "...........h.hh.", "............bb..", "............bebb", "............bcc.",
            "..bbbbbbbbbbbc..", ".wbbcbbcbbbbb...", ".wbbbbbbbbbbb...", "..bbccccccbb...."]
    text("deer0", head + ["..b.b....b.b....", "..a.a....a.a....", "..a.a....a.a...."], deer, True)
    text("deer1", head + [".b..b....b..b...", "a..a......a..a..", "...a......a....."], deer, True)
    for name, l, d in [("gold", "#fbd95b", "#d79a32"), ("blue", "#a3d4ff", "#4a72c4"), ("pink", "#ffc4dc", "#cf6fa0")]:
        text(f"fly_{name}0", ["l...l", "ll.ll", ".lel.", ".d.d."], {"l": l, "d": d, "e": "#2a2320"})
        text(f"fly_{name}1", [".l.l.", ".lel.", ".lel.", "..d.."], {"l": l, "d": d, "e": "#2a2320"})
    bird = {"w": "#f4f4ec", "g": "#b9c0c4", "o": "#e0a040"}
    text("bird0", ["w.......w", ".ww...ww.", "..gwwwg..", "...www...", "....o...."], bird)
    text("bird1", ["...www...", ".wwwwwww.", "ww.gwg.ww", "w...o...w"], bird)


def build():
    pine("pine1", PINE, 1)
    pine("pine2", PINE_BLUE, 2, 26, 42)
    pine("pine3", PINE, 3, 24, 36, 3)
    tree("oak1", OAK, 4)
    tree("oak2", OAK, 5, 40, 44)
    tree("oak3", OAK_WARM, 6, 34, 40)
    tree("autumn", AUTUMN, 7)
    tree("blossom", BLOSSOM, 8, 38, 44, ["#fff0f3"])
    tree("arcane", ARCANE, 9, 46, 54, ["#e6ffff", "#d6c8ff"])
    dead_tree("dead", 1)
    rock("rock1", 2, 24, 18)
    rock("rock2", 5, 18, 14)
    rock("rock_moss1", 9, 28, 22, True)
    rock("rock_moss2", 12, 20, 18, True)
    crystal("crystal_cyan", CYAN, 1)
    crystal("crystal_violet", VIOLET, 2)
    giant_shroom("giant_red", ["#5b1a2c", "#8f2733", "#bb3a38", "#d95a45", "#ee8a63"], "#f3ead2", 1)
    giant_shroom("giant_violet", VIOLET, "#a3f0ea", 2, 26, 30)
    for i in range(3):
        menhir(f"menhir{i + 1}", i + 3, 38 - 4 * i)
    column("column1", 38, 1)
    column("column2", 24, 2)
    arch("arch")
    tufts()
    flowers()
    small()
    animals()


def pack(width=256):
    """Rangement en étagères, des plus hauts aux plus bas, avec 2 px de marge (pas de bavure entre voisins)."""
    x = y = row = 0
    index = {}
    for name, im in sorted(SPRITES.items(), key=lambda kv: (-kv[1].height, kv[0])):
        if x + im.width > width:
            x, y, row = 0, y + row + 2, 0
        index[name] = [x, y, im.width, im.height]
        x += im.width + 2
        row = max(row, im.height)
    sheet = new(width, y + row)
    for name, (a, b, _, _) in index.items():
        sheet.paste(SPRITES[name], (a, b))
    return sheet, index


if __name__ == "__main__":
    build()
    sheet, index = pack()
    sheet.save(OUT_PNG, optimize=True)
    OUT_JSON.write_text(json.dumps(index, separators=(",", ":")).replace('],"', '],\n"') + "\n", encoding="utf-8")
    print(len(index), "sprites,", sheet.size, OUT_PNG.stat().st_size, "octets")
    if "--preview" in sys.argv:
        bg = Image.new("RGBA", sheet.size, rgb("#5c7d33"))
        bg.alpha_composite(sheet)
        bg.resize((sheet.width * 5, sheet.height * 5), 0).save(sys.argv[sys.argv.index("--preview") + 1])
