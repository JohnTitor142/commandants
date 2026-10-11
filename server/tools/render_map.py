"""Aperçu d'une carte en PNG, sans lancer le jeu : sols, zones infranchissables, obstacles, QG, rayon de
construction de départ, repères de couloirs de l'IA.

    python tools/render_map.py vallee                 # -> vallee.png
    python tools/render_map.py vallee --nav out.png   # + cases infranchissables pour les unités (en rouge)

Sert à relire une carte avant de la jouer.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # console Windows : pas de plantage sur un accent
from app.game import BUILD_RADIUS, Settings, World  # noqa: E402

GROUND = {"grass": (38, 58, 30), "road": (96, 80, 56), "dirt": (78, 62, 40), "base": (70, 70, 66),
          "sand": (120, 108, 70), "stone": (66, 66, 62)}
BLOCKER = {"forest": (16, 40, 18), "rock": (88, 86, 80), "water": (30, 60, 100)}
OBSTACLE = {"tree": (20, 52, 22), "rock": (110, 106, 98)}
TEAM = {0: (70, 130, 255), 1: (230, 70, 70)}


def render(name: str, out: Path, nav: bool, width: int = 1800) -> Path:
    w = World(Settings(map=name, fill_to=0), seed=7)
    m = w.map
    k = width / m.w
    img = Image.new("RGB", (width, int(m.h * k)), GROUND.get(m.base, (40, 40, 40)))
    d = ImageDraw.Draw(img, "RGBA")
    P = lambda x, y: (x * k, y * k)

    for a in m.areas:
        d.polygon([P(*p) for p in a.poly], fill=GROUND.get(a.ground, (120, 0, 120)))
    for bl in m.blockers:
        d.polygon([P(*p) for p in bl.poly], fill=BLOCKER.get(bl.kind, (200, 0, 200)), outline=(0, 0, 0))
    for ob in m.obstacles:
        x, y = P(ob.x, ob.y)
        d.ellipse([x - ob.r * k, y - ob.r * k, x + ob.r * k, y + ob.r * k], fill=OBSTACLE.get(ob.kind, (200, 0, 200)))
    if nav:
        c = w.nav.cell * k
        for i, j in zip(*w.nav.blocked.nonzero(), strict=True):
            d.rectangle([i * c, j * c, (i + 1) * c, (j + 1) * c], fill=(255, 0, 0, 60))
    for team, lanes in w.lanes.items():
        for pts in lanes.values():
            d.line([P(*p) for p in pts], fill=(*TEAM[team], 120), width=2)
    for b in w.buildings.values():
        x0, y0, x1, y1 = b.rect
        d.rectangle([*P(x0, y0), *P(x1, y1)], fill=TEAM[b.team], outline=(0, 0, 0))
        r = BUILD_RADIUS * k
        x, y = P(b.x, b.y)
        d.ellipse([x - r, y - r, x + r, y + r], outline=(*TEAM[b.team], 160), width=2)
    img.save(out)
    print(f"{out} : {m.w:.0f} x {m.h:.0f}, {len(m.areas)} zones, {len(m.blockers)} zones infranchissables, "
          f"{len(m.obstacles)} obstacles, {int(w.nav.blocked.mean() * 100)} % de cases bloquées")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("map")
    ap.add_argument("out", nargs="?")
    ap.add_argument("--nav", action="store_true", help="affiche la grille de navigation")
    ap.add_argument("--width", type=int, default=1800)
    args = ap.parse_args()
    render(args.map, Path(args.out or f"{args.map}.png"), args.nav, args.width)
