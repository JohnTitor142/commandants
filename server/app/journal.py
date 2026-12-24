"""Journal des parties (24/12/2026) : un fichier JSON par partie dans DATA_DIR/games, pour régler le jeu sur de vraies
parties. Aucun nom de joueur ni de compte : seulement les couleurs tenues par un humain. Contenu : content/scores.py."""
from __future__ import annotations

import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path

MAX_GAMES = 300                     # les plus vieilles sont effacées (~20 Ko chacune)
ID = re.compile(r"\d{8}-\d{6}(-\d+)?")


def folder() -> Path:
    return Path(os.environ.get("DATA_DIR", "data")) / "games"


def save(game: dict, now: datetime | None = None) -> str:
    """Écrit la partie ; renvoie son identifiant (date et heure UTC)."""
    d = folder()
    d.mkdir(parents=True, exist_ok=True)
    now = now or datetime.now(UTC)
    base = gid = now.strftime("%Y%m%d-%H%M%S")
    n = 1
    while (d / f"{gid}.json").exists():                       # deux salons finissent à la même seconde
        n += 1
        gid = f"{base}-{n}"
    text = json.dumps({"id": gid, "commit": os.environ.get("SOURCE_COMMIT", "")[:7], **game}, separators=(",", ":"))
    tmp = d / f"{gid}.tmp"
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(d / f"{gid}.json")
    for old in sorted(d.glob("*.json"))[:-MAX_GAMES]:
        old.unlink(missing_ok=True)
    return gid


def load(gid: str) -> dict | None:
    if not ID.fullmatch(gid):
        return None
    try:
        return json.loads((folder() / f"{gid}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def recent(n: int = 30) -> list[dict]:
    """Résumés des dernières parties, la plus récente d'abord."""
    out = []
    for p in sorted(folder().glob("*.json"), reverse=True)[:n]:
        if (g := load(p.stem)) is not None:
            out.append({k: g.get(k) for k in ("id", "end", "wave", "time", "map", "factions", "humans", "commit")})
    return out
