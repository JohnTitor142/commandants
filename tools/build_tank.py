"""Dessine le char de l'armée moderne en pixel art (création originale du projet, CC0) -> client/public/sprites/Tank.png
et TankAlt.png. Même agencement que les soldats MiniWorld (cases de 16 px, 4 colonnes x 8 lignes) : lignes 0-3 marche
(bas, haut, droite, gauche), lignes 4-7 attaque (éclair de bouche) ; colonnes 0-1 = 2 images. Les deux fichiers ne
diffèrent que par la bande d'équipe (le client la repeint à la couleur du commandant, comme pour les autres soldats).

    python tools/build_tank.py
"""
from pathlib import Path

from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "client" / "public" / "sprites"
K = (20, 20, 22, 255)        # contour
TRACK, TRACK2 = (58, 58, 62, 255), (88, 88, 94, 255)
HULL, HULL_L, HULL_D = (96, 112, 62, 255), (126, 144, 84, 255), (70, 84, 44, 255)
TURRET, TURRET_L = (112, 130, 74, 255), (148, 166, 100, 255)
BARREL = (44, 46, 50, 255)
FLASH, FLASH2 = (255, 226, 120, 255), (255, 150, 60, 255)


def tank_right(frame: int, fire: bool, team):
    """Char vu de dessus, canon vers la droite, sur une grille 16 x 16 (dict (x, y) -> couleur)."""
    p = {}
    for y in (2, 3, 4, 11, 12, 13):                        # chenilles (haut et bas), motif qui défile d'une image à l'autre
        for x in range(1, 13):
            p[(x, y)] = TRACK2 if (x + frame) % 3 == 0 else TRACK
    for x in range(1, 13):
        p[(x, 2)] = p[(x, 13)] = K
    for y in range(5, 11):                                  # coque
        for x in range(2, 12):
            p[(x, y)] = HULL
    for x in range(2, 12):
        p[(x, 5)] = HULL_L
        p[(x, 10)] = HULL_D
    for y in range(5, 11):                                  # bande d'équipe à l'arrière
        for x in (2, 3):
            p[(x, y)] = team
    for y in range(5, 11):                                  # tourelle (disque de rayon ~3)
        for x in range(5, 11):
            if (x - 7.5) ** 2 + (y - 7.5) ** 2 <= 9.5:
                p[(x, y)] = TURRET_L if (x + y) % 5 == 0 else TURRET
    for x in range(10, 16):                                 # canon
        p[(x, 7)] = p[(x, 8)] = BARREL
    if fire:
        for (x, y) in ((15, 6), (15, 9), (14, 6), (14, 9)):
            p[(x, y)] = FLASH
        p[(15, 7)] = p[(15, 8)] = FLASH2
    return p


def rotate(p, direction):
    """direction : 'right', 'left', 'down', 'up' (rotation de la grille 16 x 16 par quarts de tour)."""
    out = {}
    for (x, y), c in p.items():
        out[{"right": (x, y), "left": (15 - x, y), "down": (y, x), "up": (y, 15 - x)}[direction]] = c
    return out


def sheet(team):
    img = Image.new("RGBA", (64, 128), (0, 0, 0, 0))
    dirs = ["down", "up", "right", "left"]
    for attack in (False, True):
        for row, d in enumerate(dirs):
            for col in range(2):
                grid = rotate(tank_right(col, attack and col == 1, team), d)
                for (x, y), c in grid.items():
                    if 0 <= x < 16 and 0 <= y < 16:
                        img.putpixel((col * 16 + x, (row + (4 if attack else 0)) * 16 + y), c)
    return img


if __name__ == "__main__":
    sheet((200, 60, 60, 255)).save(OUT / "Tank.png")
    sheet((60, 90, 200, 255)).save(OUT / "TankAlt.png")
    print("ok")
