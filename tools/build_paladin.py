"""Ajoute un BOUCLIER au héros Arthax (MiniWorld, Shade, CC0) -> client/public/sprites/Paladin.png : le Paladin. Écu bleu
(la teinte que le client repeint à la couleur du commandant) à croix claire et bord doré, au bras gauche ; à l'attaque il
passe devant. Même agencement qu'Arthax : cases de 16 px, 5 colonnes x 8 lignes.

    python tools/build_paladin.py
"""
from pathlib import Path

from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "client" / "public" / "sprites"
PAL = {"K": (24, 20, 24, 255), "Y": (246, 206, 74, 255), "B": (0, 149, 233, 255), "D": (0, 80, 170, 255),
       "W": (246, 246, 236, 255)}
FRONT = ("KKKKKKK", "KYYYYYK", "KYBWBYK", "KYWWWYK", "KYBWBYK", "KKYWYKK", "..KKK..")
BACK = ("KKKK", "KYYK", "KYDK", "KYDK", "KYDK", "KYYK", ".KKK")           # vu de dos : on n'en voit que le bord
SIDE = ("KKKKK", "KYYYK", "KBWYK", "KWWYK", "KBWYK", "KKYKK", ".KKK.")
# Coin haut gauche de l'écu, par ligne de la planche (marche bas / haut / droite / gauche, puis attaque) et par image
AT = [(FRONT, [(9, 9), (9, 8), (9, 9), (9, 8), (9, 9)]),
      (BACK, [(0, 8), (0, 7), (0, 8), (0, 7), (0, 8)]),
      (SIDE, [(3, 9), (3, 8), (3, 9), (3, 8), (3, 9)]),
      (SIDE, [(8, 9), (8, 8), (8, 9), (8, 8), (8, 9)]),
      (FRONT, [(9, 8), (9, 8), (9, 8), (9, 9), (9, 8)]),
      (BACK, [(0, 8), (0, 8), (0, 8), (0, 8), (0, 8)]),
      (SIDE, [(1, 8), (1, 8), (2, 9), (2, 9), (2, 9)]),
      (SIDE, [(9, 8), (9, 8), (9, 9), (9, 9), (9, 9)])]


def main():
    img = Image.open(OUT / "Arthax.png").convert("RGBA")
    px = img.load()
    for row, (shape, spots) in enumerate(AT):
        for col, (x0, y0) in enumerate(spots):
            for j, line in enumerate(shape):
                for i, c in enumerate(line):
                    x, y = x0 + i, y0 + j
                    if c != "." and 0 <= x < 16 and 0 <= y < 16:
                        px[col * 16 + x, row * 16 + y] = PAL[c]
    img.save(OUT / "Paladin.png")


if __name__ == "__main__":
    main()
