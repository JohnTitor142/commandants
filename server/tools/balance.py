"""Tableau d'équilibrage : des parties entre IA, puis un bilan par faction et par troupe.

    python -m tools.balance --factions royaume,nains,elfes,moderne --seed 1      # joue UNE partie, écrit son journal
    python -m tools.balance --report                                             # bilan de toutes les parties jouées

Chaque partie écrit data/balance/<nom>.json (même contenu que le journal des vraies parties, app/content/scores.py).
Une partie = un processus : on peut en lancer plusieurs à la fois. Dégâts « pour 100 or » = dégâts infligés par une
troupe / or des soldats de ce type perdus ou encore en vie à la fin (ce qu'elle a coûté)."""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from app.content.units import KIND_INDEX, UNITS
from app.sim import FACTIONS, OWNERS, TICK_RATE, Settings, World

from .diag import low_priority

OUT = Path("data/balance")


def play(a: argparse.Namespace) -> None:
    low_priority()
    f = tuple(a.factions.split(",")) if "," in a.factions else (a.factions,) * OWNERS
    w = World(Settings(monsters=a.monsters, seed=a.seed, waves=20, map=a.map, factions=f))
    for _ in range(int(a.seconds * TICK_RATE)):
        w.step(1 / TICK_RATE)
        if w.phase in ("won", "lost"):
            break
    game = w.scores.journal(w.phase if w.phase in ("won", "lost") else "stopped")
    game["left"] = [np.bincount(w.kind[w.alive & (w.team == 0) & (w.reg >= 0) & (w.reg_owner[w.reg] == o)],
                                minlength=len(UNITS)).tolist() for o in range(OWNERS)]
    game["helped"] = w.support.sent if hasattr(w, "support") else 0
    OUT.mkdir(parents=True, exist_ok=True)
    name = a.name or f"{'-'.join(dict.fromkeys(f))}_{a.seed}"
    (OUT / f"{name}.json").write_text(json.dumps(game), encoding="utf-8")
    print(f"{name} : {game['end']} vague {game['wave']} à {game['time']} s ; régiments en renfort {game['helped']}")


def report(folder: Path) -> None:
    games = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))}
    print(f"{'partie':<38} {'fin':<8} {'vague':>5} {'durée':>6}  tués par commandant")
    for name, g in games.items():
        last = g["waves"][-1]["rows"]
        kills = " / ".join(str(round(r["kills"])) for r in last)
        print(f"{name:<38} {g['end']:<8} {g['wave']:>5} {g['time']:>5}s  {kills}")
    # par troupe : [tués, dégâts, encaissés, soins, morts, or]
    tot: dict[tuple[str, str], np.ndarray] = defaultdict(lambda: np.zeros(6))
    by_faction: dict[str, float] = defaultdict(float)
    for g in games.values():
        for o in range(OWNERS):
            for k, kills, dmg, taken, heal, lost in g["units"][o]:
                cost = 0.0
                if k in KIND_INDEX:
                    u = UNITS[KIND_INDEX[k]]
                    cost = (lost + g["left"][o][KIND_INDEX[k]]) * (u.cost or 0) / u.size
                tot[g["factions"][o], k] += (kills, dmg, taken, heal, lost, cost)
                by_faction[g["factions"][o]] += dmg
    print(f"\n{'faction':<9} {'troupe':<12} {'dégâts %':>8} {'tués':>7} {'encaissés':>10} {'soins':>8} {'morts':>6} "
          f"{'dégâts/100 or':>13}")
    for f in FACTIONS:
        for (ff, k), v in sorted(tot.items(), key=lambda kv: -kv[1][1]):
            if ff == f:
                per = f"{100 * v[1] / v[5]:.0f}" if v[5] else "-"
                print(f"{f:<9} {k:<12} {100 * v[1] / max(1, by_faction[f]):>7.1f}% {v[0]:>7.0f} {v[2]:>10.0f} "
                      f"{v[3]:>8.0f} {v[4]:>6.0f} {per:>13}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--factions", default="royaume,nains,elfes,moderne", help="une seule = la même pour les 4")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--seconds", type=float, default=1800, help="durée de jeu au plus")
    p.add_argument("--monsters", type=int, default=4000)
    p.add_argument("--map", default="grand-carrefour")
    p.add_argument("--name", default="")
    p.add_argument("--report", nargs="?", const=str(OUT), help="bilan des parties d'un dossier")
    a = p.parse_args()
    if a.report:
        report(Path(a.report))
    else:
        play(a)


if __name__ == "__main__":
    main()
