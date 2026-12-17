"""Formations des régiments : géométrie PURE (testée : tests/test_formations.py), jumelle de client/src/formations.js.

Un régiment est repéré par le centre de son PREMIER rang (cx, cy) et son orientation `face` ; `files` est la largeur
demandée par le joueur (soldats par rang, donnée par la longueur du tracé). Chaque soldat a un numéro de place `slot`
(0..n-1, renuméroté quand des soldats tombent). Une formation dit où est chaque place, dans le repère du régiment :
`lx` vers l'avant (0 = premier rang, négatif = derrière), `ly` sur le côté.

- LIGNE : rangs de `files` soldats (la formation d'origine).
- COIN : triangle pointé vers l'avant (1 soldat, puis 2, 3…) jusqu'à `files` de large, puis des rangs pleins.
  Cavalerie de choc.
- COLONNE : rangs de COLUMN_FILES soldats, quelle que soit la largeur demandée : étroite et profonde.
- CARRÉ : deux anneaux carrés (extérieur puis intérieur), soldats répartis régulièrement : face de tous les côtés.
- TORTUE (17/12/2026, identité de l'Empire) : rangs pleins comme la ligne, boucliers levés : aucun tir reçu de face,
  moins de dégâts au corps à corps, mais lente et frappe peu. Réservée à l'infanterie lourde de l'Empire.

Tout est vectorisé (numpy) : la simulation calcule la place de tous les soldats d'un coup à chaque pas.
"""
from __future__ import annotations

import numpy as np

LINE, WEDGE, COLUMN, SQUARE, TESTUDO = 0, 1, 2, 3, 4
NAMES = ("line", "wedge", "column", "square", "testudo")   # identifiants (contenu, messages, client)
LABELS = ("Ligne", "Coin", "Colonne", "Carré", "Tortue")   # (protocole : 3 bits, 8 formations au plus)
# Effets en combat (premiers jets, à régler en jouant), une valeur par formation, dans l'ordre LINE, WEDGE, COLUMN,
# SQUARE, TESTUDO. Lus par sim.py dans le chemin vectorisé : FORM_xxx[reg_form[reg]].
FORM_ATTACK = np.array([1.0, 1.0, 0.8, 0.9, 0.6])     # dégâts infligés (la colonne ne frappe que de sa tête)
FORM_CHARGE = np.array([1.0, 1.4, 0.7, 0.0, 0.0])     # part du bonus de charge gardée (coin : charge x 1,4 ; carré et
                                                      # tortue : pas de charge, ni dégâts ni moral)
FORM_FLANK = np.array([1.0, 1.5, 1.5, 0.0, 0.5])      # moral perdu aux coups de flanc / de dos (carré : face partout)
FORM_SPEED = np.array([1.0, 1.0, 1.25, 0.5, 0.4])     # vitesse de marche du bloc
FORM_TAKEN = np.array([1.0, 1.0, 1.0, 1.0, 0.6])      # dégâts reçus des coups de MÊLÉE des monstres
FORM_SHOT_FRONT = np.array([1.0, 1.0, 1.0, 1.0, 0.0])  # dégâts reçus des TIRS venus de face (moins de 90° de la face)
FORM_SHOT_BACK = np.array([1.0, 1.0, 1.0, 1.0, 0.5])   # ... et des tirs venus des côtés ou de l'arrière
DESCS = (
    "Rangs pleins : la formation de base, équilibrée.",
    "Pointe vers l'avant : charge x 1,4 ; flancs fragiles (moral x 1,5 de flanc et de dos).",
    "Étroite et profonde : marche x 1,25 ; frappe x 0,8, charge x 0,7, flancs fragiles (x 1,5).",
    "Face de tous les côtés : aucun moral perdu de flanc ni de dos ; marche x 0,5, frappe x 0,9, pas de charge.",
    "Boucliers levés : aucun tir reçu de face (x 0,5 ailleurs), coups reçus x 0,6, moral de flanc x 0,5 ; "
    "marche x 0,4, frappe x 0,6, pas de charge.",
)
COLUMN_FILES = 4               # largeur d'une colonne
WEDGE_ROW = 0.87               # profondeur d'un rang du coin (x SPACING) : rangs décalés d'une demi-place
SQUARE_MIN = 4                 # côté minimal du carré (en places)


def square_side(n):
    """Côté (en places) du carré de n soldats : anneau extérieur 4 (m - 1) + intérieur 4 (m - 3) >= n."""
    return np.maximum(SQUARE_MIN, np.ceil((np.asarray(n, dtype=np.float64) + 16.0) / 8.0)).astype(np.int64)


def _ring(p, a):
    """Place p (0..4(a-1)-1) sur le pourtour d'un carré de côté a : (rang, colonne) depuis l'avant-gauche, dans le
    sens avant -> droite -> arrière -> gauche."""
    a1 = np.maximum(a - 1, 1)
    side = np.minimum(p // a1, 3)
    q = p - side * a1
    row = np.select([side == 0, side == 1, side == 2], [0 * q, q, a1], a1 - q)
    col = np.select([side == 0, side == 1, side == 2], [q, a1, a1 - q], 0 * q)
    return row, col


def slot_offsets(form, files, n, slot, spacing):
    """Place de chaque soldat dans le repère de son régiment : (lx vers l'avant, ly sur le côté), en px.
    `form`, `files`, `n` (soldats du régiment) et `slot` sont des tableaux de même forme (ou des scalaires)."""
    form, files, n, slot = np.broadcast_arrays(*(np.asarray(v, dtype=np.int64) for v in (form, files, n, slot)))
    shape = form.shape
    form, files, n, slot = form.ravel(), files.ravel(), n.ravel(), slot.ravel()
    # Ligne et colonne : des rangs pleins (calculés pour tous ; coin et carré ne sont refaits que pour les leurs)
    f = np.where(form == COLUMN, np.minimum(COLUMN_FILES, files), files)
    f = np.maximum(1, np.minimum(f, n))                  # moins de soldats que la largeur : un seul rang, centré
    lx = (-(slot // f) * spacing).astype(np.float64)
    ly = (slot % f - (f - 1) / 2.0) * spacing
    i = np.flatnonzero(form == WEDGE)
    if len(i):
        # Coin : rang k du triangle = k + 1 soldats, jusqu'à c de large ; puis des rangs de c
        sl, c = slot[i], np.maximum(2, files[i])
        tri_n = c * (c + 1) // 2
        k_tri = np.floor((np.sqrt(8.0 * sl + 1.0) - 1.0) / 2.0 + 1e-9).astype(np.int64)
        body = sl >= tri_n
        k = np.where(body, c + (sl - tri_n) // c, k_tri)
        j = np.where(body, (sl - tri_n) % c, sl - k_tri * (k_tri + 1) // 2)
        w = np.where(body, c, k_tri + 1)
        lx[i] = -k * spacing * WEDGE_ROW
        ly[i] = (j - (w - 1) / 2.0) * spacing
    i = np.flatnonzero(form == SQUARE)
    if len(i):
        # Carré : anneau extérieur (côté m), puis anneau intérieur (côté m - 2), soldats répartis régulièrement
        sl, nn = slot[i], n[i]
        m = square_side(nn)
        cap_out = 4 * (m - 1)
        n_out = np.minimum(nn, cap_out)
        inner = sl >= n_out
        cap_in = np.maximum(4 * (m - 3), 1)
        ro, co = _ring((sl * cap_out) // np.maximum(n_out, 1), m)
        ri, ci = _ring(((sl - n_out) * cap_in) // np.maximum(nn - n_out, 1), m - 2)
        lx[i] = -np.where(inner, ri + 1, ro) * spacing
        ly[i] = (np.where(inner, ci + 1, co) - (m - 1) / 2.0) * spacing
    return lx.reshape(shape), ly.reshape(shape)


def extent(form: int, files: int, n: int, spacing: float) -> tuple[float, float, float]:
    """Encombrement d'un régiment de n soldats : (largeur, profondeur, profondeur de la pointe) en px, d'axe en axe
    (sans marge). La pointe n'existe que pour le coin : profondeur sur laquelle il s'élargit jusqu'à sa largeur."""
    n = max(1, int(n))
    files = max(1, int(files))
    if form == SQUARE:
        side = (int(square_side(n)) - 1) * spacing
        return side, side, 0.0
    if form == WEDGE:
        c = max(2, files)
        tri_n = c * (c + 1) // 2
        if n <= tri_n:
            rows = int((np.sqrt(8.0 * (n - 1) + 1.0) - 1.0) / 2.0 + 1e-9) + 1
            wide = rows
        else:
            rows = c + -(-(n - tri_n) // c)
            wide = c
        point = (min(rows, c) - 1) * spacing * WEDGE_ROW
        return (wide - 1) * spacing, (rows - 1) * spacing * WEDGE_ROW, point
    f = min(COLUMN_FILES, files) if form == COLUMN else files
    f = max(1, min(f, n))
    ranks = -(-n // f)
    return (f - 1) * spacing, (ranks - 1) * spacing, 0.0
