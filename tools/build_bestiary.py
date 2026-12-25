"""Dessine les nouveaux monstres de la horde (création originale du projet, CC0) -> client/public/sprites/Mob*.png :
porte-pavois (MobPavise), sanglier de guerre (MobBoar), troll des marais (MobSwampTroll), sapeur gobelin (MobSapper),
rôdeur (MobProwler), baliste orque (MobBallista), spectre (MobSpectre), chevalier noir (MobDarkKnight). Même méthode que le Colosse
(build_colossus.py : un petit modèle 3D de volumes convexes rendu en pixel art, donc 8 directions cohérentes).

Cases de 32 px (baliste : 48) ; lignes = direction du serveur (0 est, 2 sud… 7 nord-est) ; colonnes : 0 repos, 1-4 marche, 5-7 attaque,
8-9 il tombe.

    python3 tools/build_bestiary.py [dossier]        (Pillow et numpy)
"""
import math
import sys
from pathlib import Path

import build_colossus as bc
import numpy as np
from build_colossus import limb, rock, turn
from PIL import Image

CELL, GROUND, COLS = 32, 26, 10
FLAT = np.eye(3)
BALL = rock(77, 60)
BOX = (np.r_[FLAT, -FLAT], np.ones(6))
SKIN = [(34, 58, 30), (52, 84, 40), (76, 116, 52), (102, 148, 66), (134, 180, 86), (170, 208, 116)]
IRON = [(34, 38, 48), (56, 62, 74), (86, 94, 106), (124, 132, 142), (168, 176, 182), (216, 222, 222)]
WOOD = [(48, 28, 20), (76, 46, 28), (108, 68, 38), (140, 92, 52), (172, 120, 72), (204, 156, 100)]
RED = [(66, 16, 20), (100, 24, 26), (140, 36, 32), (178, 52, 40), (210, 80, 56), (236, 124, 88)]
HIDE = [(40, 26, 24), (62, 40, 34), (90, 60, 46), (118, 82, 60), (146, 106, 78), (178, 138, 104)]
MANE = [(18, 14, 18), (30, 24, 28), (44, 36, 38), (62, 52, 52), (84, 72, 68), (108, 94, 86)]
TUSK = [(150, 136, 112), (180, 166, 138), (206, 194, 164), (228, 218, 190), (242, 236, 212), (252, 248, 232)]
BOG = [(24, 44, 46), (36, 64, 60), (52, 88, 76), (74, 114, 92), (102, 142, 110), (136, 172, 132)]
MOSS = [(38, 56, 20), (58, 82, 26), (84, 112, 32), (116, 144, 42), (152, 176, 58), (190, 206, 86)]

LIME = [(40, 60, 20), (62, 90, 26), (90, 124, 34), (122, 158, 46), (158, 190, 66), (194, 218, 100)]
RAG = [(46, 32, 44), (66, 46, 60), (90, 64, 78), (116, 86, 96), (142, 110, 114), (170, 138, 136)]
NIGHT = [(14, 12, 24), (24, 20, 38), (36, 32, 56), (52, 48, 78), (74, 70, 104), (102, 98, 132)]
BONE = [(96, 86, 96), (124, 112, 118), (152, 140, 140), (180, 168, 162), (206, 196, 186), (230, 222, 210)]
FIRE = [(200, 70, 20), (232, 110, 28), (250, 156, 40), (255, 200, 70), (255, 232, 130), (255, 250, 210)]
PALE = [(48, 74, 104), (72, 106, 134), (104, 142, 164), (144, 182, 194), (186, 216, 220), (226, 242, 240)]
SHROUD = [(40, 62, 90), (58, 86, 114), (80, 112, 138), (106, 140, 160), (134, 168, 182), (164, 196, 204)]
VOID = [(8, 12, 22), (10, 14, 26), (12, 18, 32), (16, 22, 38), (20, 28, 46), (26, 36, 56)]
STEEL = [(14, 14, 20), (24, 24, 34), (38, 40, 52), (58, 60, 76), (86, 90, 108), (128, 134, 152)]
CAPE = [(48, 10, 20), (76, 14, 26), (108, 20, 32), (142, 30, 38), (176, 48, 48), (206, 76, 66)]
_A = np.arange(12) * math.pi / 6
BARREL = (np.r_[np.c_[np.cos(_A), np.sin(_A), 0.28 * np.ones(12)], np.c_[np.cos(_A), np.sin(_A), -0.28 * np.ones(12)],
                [[0, 0, 1], [0, 0, -1]]], np.r_[np.ones(24), 1, 1])
WHEEL = (np.r_[np.c_[np.cos(_A), np.zeros(12), np.sin(_A)], [[0, 1, 0], [0, -1, 0]]], np.ones(14))


def at(p, e, pal, f=BALL, m=FLAT):
    return np.array(p, float), m, e, f, pal


def legs(k, wide, hip, r, pal, foot, step=3.0):
    out = []
    for s in (1, -1):
        sw = math.sin(k * 2 * math.pi) * s if k is not None else 0.0
        lift = max(0.0, sw) * 1.6
        out.append(limb((0, wide * s, hip), (sw * step, wide * s, 2 + lift), r, 10 + s, pal))
        out.append(at((sw * step + 1, wide * s, 1.4 + lift), (r * 1.3, r * 1.05, 1.5), foot))
    return out


def pavise(k=None, hit=0.0):
    """Orc trapu, casqué, derrière un pavois plus large que lui. hit : 0 garde, 1 il pousse avec le bouclier."""
    bob = abs(math.sin(k * 2 * math.pi)) * 0.8 if k is not None else 0.0
    out = legs(k, 3.0, 6, 2.2, HIDE, MANE)
    out += [at((-0.5, 0, 10 + bob), (4.6, 6.2, 5.2), SKIN), at((-0.8, 0, 7.5 + bob), (4.2, 5.4, 2.0), HIDE),
            at((0.8, 0, 17.2 + bob), (3.5, 3.6, 3.3), SKIN), at((0.4, 0, 18.8 + bob), (4.0, 4.1, 2.7), IRON),
            at((-0.6, 0, 21.4 + bob), (3.0, 0.9, 1.7), RED)]
    for s in (1, -1):
        out += [at((-0.5, 6.4 * s, 13 + bob), (3.0, 2.8, 2.6), IRON),
                limb((0, 6.6 * s, 12 + bob), (4.5 + 3 * hit, 5.4 * s, 9 + bob), 1.7, 30 + s, SKIN),
                at((3.6, 1.6 * s, 15.6 + bob), (0.8, 0.7, 1.4), TUSK)]
    m, x = turn(2, 0.01) @ turn(1, -0.10 + 0.22 * hit), 7.0 + 3.6 * hit                  # (jamais pile parallèle au regard : le rendu diviserait par zéro)
    z = 9.4 + bob * 0.5
    out.append(at((x, 0, z), (0.9, 7.6, 9.0), IRON, BOX, m))                       # cadre de fer
    for i in range(4):                                                             # planches
        out.append(at((x + 0.7, -4.8 + 3.2 * i, z), (0.8, 1.35, 8.0), RED if i in (1, 2) else WOOD, BOX, m))
    out += [at((x + 1.8, 0, z + 0.5), (1.5, 2.3, 2.3), IRON)]
    return out, (4.1, 1.5, 17.0 + bob)


def boar(k=None, low=0.0):
    """Sanglier cuirassé. low : tête baissée (0 à 1)."""
    ph = k * 2 * math.pi if k is not None else 0.0
    bob = abs(math.sin(ph)) * 1.0 if k is not None else 0.0
    out = []
    for i, (x, s) in enumerate(((5, 1), (5, -1), (-6, 1), (-6, -1))):
        sw = math.sin(ph + (0 if i in (0, 3) else math.pi)) if k is not None else 0.0
        out.append(limb((x, 3.0 * s, 6), (x + 3.0 * sw, 3.2 * s, 1.3 + max(0, sw) * 1.4), 1.5, 40 + i, HIDE if i > 1 else MANE))
    z = 9 + bob
    out += [at((-4.5, 0, z), (6.2, 4.9, 4.8), HIDE), at((2.5, 0, z + 1.2), (6.2, 5.6, 6.0), HIDE)]
    for i in range(5):                                                             # crinière
        out.append(at((5 - 3.4 * i, 0, z + 7.0 - 0.75 * i), (2.2, 1.2, 2.3 - 0.2 * i), MANE))
    for s in (1, -1):                                                              # plaques clouées sur les flancs
        out += [at((2.6, 4.6 * s, z + 2.0), (3.6, 1.6, 3.6), IRON), at((-4.0, 4.0 * s, z + 1.2), (2.8, 1.4, 3.0), IRON)]
    hz = z + 0.6 - 3.0 * low
    hx = 9.0 + 0.8 * low
    out += [at((hx, 0, hz), (4.2, 3.7, 3.7), HIDE), at((hx + 4.4, 0, hz - 1.4), (2.8, 2.1, 2.0), HIDE),
            at((hx + 7.0, 0, hz - 1.4), (0.8, 1.7, 1.5), RED), at((hx + 0.6, 0, hz + 2.7), (3.0, 2.6, 1.5), IRON)]
    for s in (1, -1):
        out += [limb((hx + 4.6, 2.0 * s, hz - 2.4), (hx + 7.2, 3.6 * s, hz + 1.9), 0.75, 50 + s, TUSK),
                at((hx - 1.4, 3.0 * s, hz + 3.6), (0.9, 1.1, 1.9), HIDE)]
    out.append(limb((-10, 0, z + 1), (-12.5, 0, z + 3 + bob), 0.6, 55, MANE))
    return out, (hx + 3.3, 2.4, hz + 0.9)


def troll(k=None, arm=0.0):
    """Troll des marais : voûté, bras traînants, dos couvert de mousse. arm : -1 bras levés, 1 bras abattus."""
    ph = k * 2 * math.pi if k is not None else 0.0
    sw, bob = (math.sin(ph), abs(math.sin(ph)) * 0.8) if k is not None else (0.0, 0.0)
    out = legs(k, 3.4, 7, 2.3, BOG, BOG, 2.6)
    out += [at((0, 0, 8.6 + bob), (4.0, 5.0, 3.4), BOG), at((1.0, 0, 14 + bob), (5.2, 6.8, 5.6), BOG),
            at((3.6, 0, 12.4 + bob), (3.0, 4.6, 3.8), SKIN),                                          # ventre clair
            at((-2.4, 0, 18.2 + bob), (4.6, 6.6, 3.0), MOSS), at((-4.4, 1.2, 14 + bob), (2.6, 4.6, 4.4), MOSS)]
    hx, hz = 6.0 + max(0, arm), 18.6 + bob - max(0, arm)
    out += [at((hx, 0, hz), (3.3, 3.2, 3.2), BOG), at((hx + 2.8, 0, hz - 0.8), (2.0, 0.95, 0.95), BOG),   # long nez
            at((hx - 1.4, 0, hz + 2.6), (2.6, 2.8, 1.3), MOSS)]
    for s in (1, -1):
        sh = np.array([1.0, 7.0 * s, 17 + bob])
        if arm < 0:
            hand = np.array([4.0, 7.0 * s, 23.5])
        elif arm > 0:
            hand = np.array([12.0, 3.4 * s, 3.0])
        else:
            hand = np.array([4.0 - 3.6 * sw * s, 9.0 * s, 4.4 + bob])
        el = (sh + hand) / 2 + np.array([-1.0, 2.0 * s, 0])
        out += [limb(sh, el, 1.9, 60 + s, BOG), limb(el, hand, 2.2, 64 + s, BOG), at(hand, (2.8, 2.6, 2.4), BOG),
                at(sh + [-0.6, 0, 1.6], (2.8, 2.4, 1.8), MOSS),
                limb((hx - 0.6, 2.6 * s, hz + 0.6), (hx - 2.0, 5.2 * s, hz + 1.6), 0.7, 68 + s, BOG),        # oreille
                limb(el + [0, 0.6 * s, 0], el + [-0.6, 1.0 * s, -3.4], 0.7, 70 + s, MOSS)]                 # lianes
    return out, (hx + 2.6, 1.4, hz + 0.9)


def sapper(k=None, lit=0.0):
    """Petit gobelin maigre sous un baril de poudre plus gros que lui. lit : penché en avant, mèche allumée."""
    ph = k * 2 * math.pi if k is not None else 0.0
    bob = abs(math.sin(ph)) * 1.0 if k is not None else 0.0
    out = legs(k, 2.4, 5, 1.6, LIME, HIDE, 3.4)
    lean = 1.6 + 1.6 * lit
    out += [at((lean * 0.3, 0, 7.6 + bob), (2.9, 3.4, 3.4), RAG), at((lean * 0.3, 0, 6.0 + bob), (3.1, 3.6, 1.1), HIDE)]
    hx, hz = lean + 1.6, 11.6 + bob - 1.4 * lit
    out += [at((hx, 0, hz), (3.0, 3.2, 2.8), LIME), limb((hx + 1.6, 0, hz - 0.3), (hx + 4.6, 0, hz - 1.0), 0.7, 84, LIME)]
    for s in (1, -1):
        out.append(limb((hx - 0.4, 2.4 * s, hz + 0.5), (hx - 1.6, 6.4 * s, hz + 2.0), 0.85, 80 + s, LIME))     # oreille
        out.append(limb((lean, 3.2 * s, 9.4 + bob), (lean - 3.4, 5.0 * s, 13.0 + bob), 1.1, 82 + s, LIME))    # bras
    tilt = turn(1, 0.30 + 0.35 * lit)                      # le baril, debout sur son dos
    c = np.array([-3.4 + 1.4 * lit, 0, 14.6 + bob - 0.6 * lit])
    out.append((c, tilt, (5.0, 5.0, 6.0), BARREL, WOOD))
    for z in (-3.6, 3.6):
        out.append((c + tilt @ [0, 0, z], tilt, (5.15, 5.15, 0.75), BARREL, IRON))
    out.append((c + tilt @ [0, 0, 0], tilt, (5.3, 5.3, 1.3), BARREL, RED))
    top = c + tilt @ [0, 0, 6]
    out.append(limb(top, top + [-0.6, 0, 2.2], 0.6, 88, TUSK))                                               # mèche
    out.append(at(top + [-0.8, 0, 3.0], (1.0, 1.0, 1.0) if not lit else (1.9, 1.9, 1.9), FIRE))
    return out, (hx + 2.2, 1.4, hz + 0.6)


def prowler(k=None, jump=0.0, claw=0.0):
    """Bête maigre, presque noire, aux bras démesurés. jump : bras tendus devant (bond) ; claw : coup de griffes."""
    ph = k * 2 * math.pi if k is not None else 0.0
    sw, bob = (math.sin(ph), abs(math.sin(ph)) * 1.0) if k is not None else (0.0, 0.0)
    out = []
    up = 3.0 * jump
    for s in (1, -1):                                      # jambes repliées, longues pattes arrière
        st = 3.4 * sw * s - 5.0 * jump
        hip, knee, foot = np.array([-3.6, 2.6 * s, 7.5 + bob + up]), np.array([-1.0 + st * 0.6 - 2 * jump, 4.0 * s, 5.2 + up]), \
            np.array([-5.0 + st, 3.4 * s, 1.0 + up + max(0, sw * s) * 1.4])
        out += [limb(hip, knee, 1.5, 90 + s, NIGHT), limb(knee, foot, 1.1, 92 + s, NIGHT)]
    z = 10.5 + bob + up
    out += [at((-2.6, 0, z - 1.0), (3.4, 2.9, 2.6), NIGHT), at((1.6, 0, z + 1.4), (3.8, 3.7, 3.2), NIGHT)]
    for i in range(4):                                     # échine hérissée
        out.append(at((2.6 - 2.3 * i, 0, z + 4.4 - 0.8 * i), (1.0, 0.7, 1.7 - 0.2 * i), BONE))
    hx, hz = 6.2, z + 2.4
    out += [at((hx, 0, hz), (2.9, 2.2, 2.2), NIGHT), at((hx + 2.8, 0, hz - 0.7), (1.8, 1.3, 1.1), NIGHT),
            at((hx + 3.0, 0, hz - 1.7), (1.5, 1.2, 0.6), TUSK)]
    for s in (1, -1):
        sh = np.array([2.4, 3.6 * s, z + 2.4])
        if jump:
            hand = np.array([12.5, 4.6 * s, z + 2.0])
        elif claw:
            hand = np.array([10.5, 2.0 * s, 4.0]) if s > 0 else np.array([6.0, 8.0 * s, z + 6.0])
        else:
            hand = np.array([6.0 - 4.2 * sw * s, 6.4 * s, 1.6 + max(0, -sw * s) * 1.4])
        el = (sh + hand) / 2 + np.array([-0.8, 2.6 * s, 1.0 if not jump else 0.0])
        out += [limb(sh, el, 1.15, 94 + s, NIGHT), limb(el, hand, 1.2, 96 + s, NIGHT)]
        for j in (-1, 0, 1):
            out.append(limb(hand, hand + [2.2, 1.0 * j, -0.8 if not jump else 0.3], 0.42, 98 + j, TUSK))
        out.append(limb((hx - 0.8, 1.4 * s, hz + 1.2), (hx - 3.4, 2.4 * s, hz + 3.2), 0.6, 100 + s, NIGHT))   # oreille
    return out, (hx + 2.0, 1.1, hz + 0.5)


def hauler(x, y, k, side):
    """Orc qui tire la machine."""
    ph = (k * 2 * math.pi + side) if k is not None else 0.0
    sw = math.sin(ph) if k is not None else 0.0
    out = []
    for s in (1, -1):
        out.append(limb((x, y + 1.6 * s, 5), (x + 2.4 * sw * s, y + 1.6 * s, 1.2), 1.5, 110 + s, HIDE))
        out.append(limb((x, y + 3.2 * s, 10.5), (x - 2.6, y + 2.6 * s, 7.0), 1.2, 112 + s, SKIN))
    return [*out, at((x, y, 8.6), (3.0, 3.8, 3.8), SKIN), at((x - 0.4, y, 7.0), (2.9, 3.6, 1.4), RED),
            at((x + 1.0, y, 13.0), (2.4, 2.4, 2.3), SKIN), at((x + 0.6, y, 14.2), (2.7, 2.7, 1.6), IRON)]


def orcballista(k=None, pull=0.45):
    """Grande arbalète sur roues tirée par deux orcs. pull : corde tendue (1) ou relâchée (0)."""
    out = [*hauler(15.5, 5.4, k, 0.0), *hauler(15.5, -5.4, k, math.pi / 2)]
    for s in (1, -1):                                      # roues (elles tournent), essieu
        spin = -(k or 0) * math.pi / 2
        off = turn(2, 0.03) @ turn(0, 0.03)
        hub = np.array([-4.0, 8.4 * s, 6.0])
        out += [(hub, off, (6.2, 0.9, 6.2), WHEEL, WOOD), (hub + [0, 0.5 * s, 0], off, (4.7, 0.9, 4.7), WHEEL, MANE),
                (hub + [0, 1.1 * s, 0], off @ turn(1, spin), (5.4, 0.5, 0.8), BOX, WOOD),
                (hub + [0, 1.1 * s, 0], off @ turn(1, spin + math.pi / 2), (5.4, 0.5, 0.8), BOX, WOOD),
                at(hub + [0, 1.6 * s, 0], (1.4, 0.8, 1.4), IRON)]
        out.append(limb((-2, 3.0 * s, 6.5), (15, 1.8 * s, 7.6), 0.8, 120 + s, WOOD))                          # brancards
    m = turn(2, 0.03) @ turn(1, -0.16)                     # affût incliné vers le ciel
    c = np.array([-3.0, 0, 12.6])
    def p(x, y, z):
        return c + m @ np.array([x, y, z], float)
    out += [(c, m, (12.5, 1.9, 1.5), BOX, WOOD), (p(-9, 0, -1.0), m, (3.0, 2.6, 2.2), BOX, IRON),
            (p(7.0, 0, 0.6), m, (2.0, 3.6, 2.2), BOX, IRON), (p(-1, 0, -2.6), m, (3.0, 3.4, 2.4), BOX, WOOD)]
    back = 7.0 - 12.0 * pull
    for s in (1, -1):                                      # bras de l'arc, corde
        tip = p(4.6 - 4.6 * pull, 15.5 * s, 1.4)
        out += [limb(p(7.4, 3 * s, 1.0), p(8.8 - 1.6 * pull, 9.4 * s, 1.3), 1.7, 124 + s, RED),
                limb(p(8.8 - 1.6 * pull, 9.4 * s, 1.3), tip, 1.4, 126 + s, RED), at(tip, (1.3, 1.3, 1.6), TUSK),
                limb(tip, p(back, 0, 2.0), 0.4, 128 + s, TUSK)]
    if pull > 0.1:                                         # carreau à pointe de fer
        out += [limb(p(back, 0, 2.4), p(13.0, 0, 2.4), 0.8, 130, WOOD), at(p(14.4, 0, 2.4), (2.6, 1.3, 1.3), IRON)]
    out += [limb(p(-10, 0, 1), p(-10, 0, 8.5), 0.5, 134, WOOD), (p(-11.6, 0.1, 7.0), m, (1.8, 0.4, 1.7), BOX, RED)]   # fanion
    return out, None


def spectre(k=None, grab=0.0):
    """Suaire en lambeaux sans jambes, capuche creuse, longs bras d'os. grab : bras tendus (1) ou refermés (0,4)."""
    ph = k * 2 * math.pi if k is not None else 0.6
    z = 14.0 + 1.2 * math.sin(ph)
    out = [at((-0.4, 0, z + 2.6), (2.7, 4.6, 2.4), PALE), at((-0.6, 0, z - 0.8), (2.4, 3.2, 3.6), PALE)]
    for i in range(7):                                     # le suaire : des pans qui pendent, de longueurs inégales
        a = i * 2 * math.pi / 7 + 0.3
        w = math.sin(ph + 1.9 * i)
        top = np.array([-0.6 + 1.7 * math.cos(a), 2.4 * math.sin(a), z - 2.4])
        low = np.array([-1.8 + 2.8 * math.cos(a) - 0.7 * w, 3.7 * math.sin(a) + 0.7 * w, z - 7.0 - 2.4 * (i % 3) / 2])
        out += [limb(top, low, 1.35, 140 + i, PALE), limb(low, low + [-2.0, 0.5 * w, -2.0], 0.65, 148 + i, SHROUD)]
    hx, hz = 1.4 + 1.2 * grab, z + 7.6 - 0.8 * grab
    out += [at((hx - 1.0, 0, hz + 0.2), (3.1, 3.1, 3.7), PALE), at((hx - 2.6, 0, hz + 3.0), (1.7, 1.3, 1.9), PALE),   # capuche pointue
            at((hx + 1.5, 0, hz - 0.5), (1.8, 2.2, 2.8), VOID)]                                                      # et rien dedans
    for s in (1, -1):
        sh = np.array([0.2, 4.4 * s, z + 3.0])
        hand = np.array([11.5, 3.6 * s, z + 3.4 + s]) if grab > 0.6 else np.array([8.0, 1.8 * s, z - 0.5]) if grab else \
            np.array([5.6, 5.4 * s, z - 2.6 + 0.7 * math.sin(ph + s)])
        el = (sh + hand) / 2 + np.array([-1.0, 1.8 * s, -0.4])
        out += [limb(sh, el, 1.6, 156 + s, PALE), limb(el, el + [0.2, 0.2 * s, -3.4], 0.8, 170 + s, SHROUD),            # manche déchirée
                limb(el, hand, 0.75, 158 + s, BONE)]
        for j in (-1, 0, 1):
            out.append(limb(hand, hand + [2.3, 1.1 * j, -0.8], 0.42, 161 + j, BONE))
    return out, (hx + 3.0, 1.1, hz - 0.1)


def darkknight(k=None, sword=0.0):
    """Chevalier en armure noire : heaume cornu, écu, cape rouge, longue épée. sword : 0 dressée, 1 levée, -1 abattue."""
    ph = k * 2 * math.pi if k is not None else 0.0
    bob = abs(math.sin(ph)) * 0.8 if k is not None else 0.0
    out = legs(k, 2.5, 6.5, 1.9, STEEL, STEEL, 2.8)
    out += [at((0, 0, 11.4 + bob), (3.5, 4.5, 4.4), STEEL), at((0, 0, 7.6 + bob), (3.4, 4.2, 1.8), CAPE),
            at((-3.6, 0, 9.8 + bob), (1.5, 4.6, 6.6), CAPE), at((-4.6, 0, 5.4 + bob), (1.4, 4.0, 3.4), CAPE)]
    hz = 18.2 + bob
    out += [at((0.4, 0, hz), (2.9, 2.9, 3.2), STEEL), at((2.6, 0, hz - 0.4), (1.0, 2.0, 0.7), VOID)]
    for s in (1, -1):
        out += [at((0, 4.8 * s, 14.4 + bob), (2.7, 2.4, 2.2), STEEL),
                limb((0, 2.4 * s, hz + 1.6), (0.6, 4.6 * s, hz + 3.0), 0.8, 160 + s, BONE),
                limb((0.6, 4.6 * s, hz + 3.0), (1.2, 4.9 * s, hz + 5.6), 0.55, 162 + s, BONE)]
    # bras d'épée (à droite)
    if sword > 0:
        hand, tip = np.array([1.0, 6.4, 19.5]), np.array([-6.5, 6.8, 28.0])
    elif sword < 0:
        hand, tip = np.array([6.6, 4.6, 9.0]), np.array([17.5, 3.2, 4.4])
    else:
        hand, tip = np.array([4.8, 5.8, 10.4 + bob]), np.array([7.4, 6.4, 22.5 + bob])
    d = (tip - hand) / np.linalg.norm(tip - hand)
    out += [limb((0, 5.0, 14 + bob), hand, 1.6, 164, STEEL), limb(hand + d * 1.2, tip, 0.95, 166, IRON),
            limb(hand - d * 1.6, hand + d * 0.8, 0.8, 167, HIDE), limb(hand + d * 1.0 + [0, -2.0, 0], hand + d * 1.0 + [0, 2.0, 0], 0.7, 168, BONE)]
    # écu, tenu devant lui à gauche
    m = turn(2, -0.35) @ turn(1, -0.08)
    c = np.array([4.6, -4.4, 10.4 + bob])
    out += [limb((0, -5.0, 14 + bob), c, 1.5, 165, STEEL), (c + m @ [0, 0, 1.2], m, (0.9, 3.5, 3.8), BOX, STEEL),
            (c + m @ [0, 0, -2.4], m @ turn(0, math.pi / 4), (0.85, 2.5, 2.5), BOX, STEEL),
            (c + m @ [0.7, 0, 0.8], m, (0.7, 0.8, 3.6), BOX, CAPE), (c + m @ [0.7, 0, 1.8], m, (0.7, 2.6, 0.8), BOX, CAPE)]
    return out, (3.7, 1.1, hz - 0.3)


def wreck(parts, k):
    """La machine se disloque : tout tombe et s'écarte."""
    r = np.random.default_rng(5)
    out = []
    for c, m, e, f, p in parts:
        a, d = r.uniform(0, 2 * math.pi), 5.0 * k * r.uniform(0.4, 1)
        out.append((np.array([c[0] * (1 - 0.15 * k) + math.cos(a) * d, c[1] + math.sin(a) * d,
                              max(1.0, c[2] * (1 - 0.8 * k))]), m @ turn(0, r.uniform(-0.8, 0.8) * k), e, f, p))
    return out


def fall(parts, k):
    """Il bascule sur le côté et s'affaisse."""
    m = turn(0, 1.35 * k)
    mid = 9.0 * math.sin(1.35 * k)                        # il reste au milieu de sa case
    return [(np.array([c[0], mid, 2.0 * k]) + m @ np.array([0, c[1], c[2]]) * [1, 1, 1 - 0.15 * k], m @ r, e, f, p)
            for c, r, e, f, p in parts]


def render(parts, d8, eye, color, cell=CELL, ground=GROUND):
    bc.CELL, bc.GROUND = cell, ground
    pic = bc.render(parts, d8)
    if eye is not None:
        a = d8 * math.pi / 4
        for s in (1, -1):
            x, y, z = eye[0], eye[1] * s, eye[2]
            wx, wy = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
            if wy < -1.0 or (d8 in (0, 4) and wy < 0):
                continue                                                           # de dos, ou caché par la tête
            px, py = int(wx + cell / 2), int(bc.TILT * wy - bc.UP * z + ground)
            pic[py, px] = (*color, 255)
    return pic


MODELS = {
    "MobPavise": (pavise, (255, 214, 64), (dict(hit=0.0), dict(hit=1.0), dict(hit=0.5))),
    "MobBoar": (boar, (255, 84, 48), (dict(low=1.0), dict(low=0.2), dict(low=0.6))),
    "MobSwampTroll": (troll, (255, 226, 96), (dict(arm=-1.0), dict(arm=1.0), dict(arm=0.5))),
    "MobSapper": (sapper, (255, 226, 96), (dict(lit=1.0), dict(lit=0.6), dict(lit=1.0))),
    "MobProwler": (prowler, (255, 72, 72), (dict(jump=1.0), dict(claw=1.0), dict(claw=0.0))),
    "MobBallista": (orcballista, None, (dict(pull=1.0), dict(pull=0.0), dict(pull=0.2))),
    "MobSpectre": (spectre, (150, 255, 236), (dict(grab=1.0), dict(grab=0.4), dict(grab=1.0))),
    "MobDarkKnight": (darkknight, (255, 64, 56), (dict(sword=1.0), dict(sword=-1.0), dict(sword=-1.0))),
}
PHASE = dict.fromkeys(("MobPavise", "MobBoar", "MobSwampTroll"), 0.125)       # (planches du 25/12, inchangées)
BIG = {"MobBallista": (48, 32)}                            # taille de case, ligne du sol


def sheet(name):
    model, color, blows = MODELS[name]
    poses = [model(), *(model(k / 4 + PHASE.get(name, 0.0)) for k in range(4)), *(model(**b) for b in blows)]
    idle = model()[0]
    cell, ground = BIG.get(name, (CELL, GROUND))
    down = wreck if name in BIG else fall
    poses += [(down(idle, 0.55), None), (down(idle, 1.0), None)]
    out = np.zeros((8 * cell, COLS * cell, 4), np.uint8)
    for c, (parts, eye) in enumerate(poses):
        for d in range(8):
            out[d * cell:(d + 1) * cell, c * cell:(c + 1) * cell] = render(parts, d, eye, color, cell, ground)
    return Image.fromarray(out)


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent.parent / "client/public/sprites")
    for name in MODELS:
        sheet(name).save(out / f"{name}.png", optimize=True)


if __name__ == "__main__":
    main()
