"""Prépare les animations d'effets du client (client/public/vfx/) à partir des deux packs CC0 téléchargés :
  - PVFX Foundry 1.3.0 (nerijs, itch.io, CC0) : <dossier>/foundry/effects/<famille>/<effet>/strict/grid/
  - Free Pixel Effects (cs5475, itch.io, CC0) : <dossier>/pixfx/free-pixel-effects/<dossier>/<nom>.png + .json
Usage : python tools/build_vfx.py <dossier des packs extraits>   (ex. .../vfxdl, contenant foundry/x et pixfx/x)
Écrit les feuilles d'images + index.json : {id: {image, w, h, px, py, frames: [[x, y, ms], ...], loop}} où (px, py) est
le point d'ancrage dans la case. Ajouter une animation = une ligne dans FOUNDRY ou PIXFX, puis relancer."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

FOUNDRY = ["status/haste", "status/power-up-aura", "status/berserk", "status/blessed", "holy/shield-bubble",
           "holy/barrier-block", "holy/holy-smite", "holy/holy-nova", "holy/regen-aura", "holy/holy-heal",
           "melee/spin-slash", "melee/shield-bash", "arcane/blink-dash", "arcane/arcane-cast",
           "arcane/mana-shield", "impacts/shockwave-ring", "impacts/ground-slam", "impacts/crit-hit"]
PIXFX = ["explosions/explosion-fire-48-a", "explosions/explosion-fire-64-a", "explosions/explosion-frost-48",
         "explosions/explosion-gold-48", "explosions/explosion-toxic-48", "hit-sparks/hit-spark-fire-24",
         "hit-sparks/hit-spark-frost-32", "hit-sparks/hit-spark-arcane-32", "hit-sparks/hit-spark-white-32"]


def main(src: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    index = {}
    for eid in FOUNDRY:
        d = src / "foundry" / "x" / "effects" / eid / "strict" / "grid"
        m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        name = eid.replace("/", "-")
        shutil.copy(d / "sprite-sheet.png", out / f"{name}.png")
        w, h = m["source_size"]
        index[eid] = {"image": f"{name}.png", "w": w, "h": h, "px": m["pivot"][0], "py": m["pivot"][1],
                      "loop": m["loop_mode"] == "loop",
                      "frames": [[f["sheet"]["x"], f["sheet"]["y"], round(f["duration"]["numerator_ms"]
                                  / f["duration"]["denominator"])] for f in m["frames"]]}
    for eid in PIXFX:
        base = src / "pixfx" / "x" / "free-pixel-effects" / eid
        m = json.loads(base.with_suffix(".json").read_text(encoding="utf-8"))
        name = "px-" + eid.split("/")[1]
        shutil.copy(base.with_suffix(".png"), out / f"{name}.png")
        w, h = m["frame_width"], m["frame_height"]
        index["px/" + eid.split("/")[1]] = {
            "image": f"{name}.png", "w": w, "h": h, "px": w // 2, "py": h // 2, "loop": False,
            "frames": [[f["x"], f["y"], f["duration_ms"]] for f in m["frames"]]}
    old = out / "index.json"          # garde les effets pixelfx (tools/build_pixelfx.mjs)
    if old.exists():
        index.update({k: v for k, v in json.loads(old.read_text(encoding="utf-8")).items() if k.startswith(("pfx/", "cdx/"))})
    old.write_text(json.dumps(index, separators=(",", ":")), encoding="utf-8")
    print(len(index), "animations ->", out)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(__file__).resolve().parent.parent / "client" / "public" / "vfx")
