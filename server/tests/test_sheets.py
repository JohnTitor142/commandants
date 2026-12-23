"""Fiches du menu : l'extrait de `hello` lu par client/test/codex.test.mjs suit les registres. Après un changement de
faction, de troupe, de compétence ou de héros : `python -m tests.test_sheets` (depuis server/) le régénère."""
from __future__ import annotations

import json
from pathlib import Path

from app.sim import Settings, World

FILE = Path(__file__).parents[2] / "client" / "test" / "codex.json"
KEYS = ("factions", "halls", "troops", "abilities", "heroes", "squads", "reg_sizes", "costs")


def extract() -> dict:
    info = World(Settings(lobby=True)).static_info()
    return json.loads(json.dumps({k: info[k] for k in KEYS}))         # clés en texte, comme le client les reçoit


def _ids(d: dict) -> tuple:
    """Ce qui oblige à écrire ou corriger un texte de fiche : quelles troupes, quels sorts, quels héros (pas les
    chiffres, que le client lit en direct)."""
    return (d["factions"], [(h["faction"], h["tiers"]) for h in d["halls"]],
            [[a["id"] for a in x] for x in d["abilities"]],
            [(h["id"], [s["id"] for s in h["kit"]]) for h in d["heroes"]],
            [t is None for t in d["troops"]],
            list(d["squads"]))


def test_client_extract_is_up_to_date():
    assert _ids(json.loads(FILE.read_text(encoding="utf-8"))) == _ids(extract())


if __name__ == "__main__":
    FILE.write_text(json.dumps(extract(), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
