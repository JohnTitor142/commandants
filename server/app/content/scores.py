"""Tableau des scores (24/12/2026) : qui fait quoi pendant la partie, par commandant et par type de troupe.

`Scores` = `World.scores`. Des tableaux [commandant, source] que sim.py remplit au fil des pas ; une source est un type
de soldat (units.py), HERO pour le héros (ses coups, ses sorts, ses vampires), ou TOWER_SRC pour les tours.

Règle des dégâts : on compte les PV vraiment retirés (rien pour ce qui dépasse la vie d'un mourant). Règle des tués : le
monstre est partagé entre ceux qui le blessaient au pas de sa mort, selon leur part de dégâts.

Le même relevé sert au JOURNAL : une ligne par vague et par commandant, écrite sur disque en fin de partie
(app/journal.py) pour régler le jeu sur de vraies parties."""
from __future__ import annotations

import numpy as np

from .units import HP, UNITS

NK = len(UNITS)
TOWER_SRC = NK
N_SRC = NK + 1


class Scores:
    def __init__(self, world, owners: int) -> None:
        self.w, self.n = world, owners
        self.kills, self.dmg, self.taken, self.lost, self.heal = (np.zeros((owners, N_SRC)) for _ in range(5))
        self.routs = np.zeros(owners, dtype=np.int64)
        self.given = np.zeros(owners, dtype=np.int64)
        self.time = 0.0                        # s de jeu, pauses comprises
        self.waves: list[dict] = []            # journal : un relevé cumulé à la fin de chaque vague
        self.seen: set[int] = set()            # commandants tenus par un joueur à un moment de la partie

    # ------------------------------------------------------------------ relevés (appelés par sim.py)
    def add(self, table: np.ndarray, owners, src, amount) -> None:
        """Ajoute `amount` (un par ligne, ou le même pour toutes) aux cases [commandant, source]."""
        cell = np.asarray(owners) * N_SRC + src
        table += np.bincount(cell, weights=np.broadcast_to(amount, cell.shape),
                             minlength=self.n * N_SRC).reshape(self.n, N_SRC)

    def hits(self, parts: list[tuple], loss: np.ndarray, hp: np.ndarray) -> None:
        """Dégâts d'un pas. `parts` : (monstres, commandants, sources, dégâts bruts), un élément par coup ; `loss` :
        PV retirés à chaque unité ; `hp` : ses PV après le coup."""
        parts = [p for p in parts if len(p[0])]
        if not parts:
            return
        t, o, s, raw = (np.concatenate([np.asarray(p[i]) for p in parts]) for i in range(4))
        mine = (self.w.team[t] == 1) & (raw > 0)
        t, o, s, raw = t[mine], o[mine], s[mine], raw[mine]
        if not len(t):
            return
        share = raw / np.bincount(t, weights=raw, minlength=len(loss))[t]
        real = np.maximum(0.0, np.minimum(loss, hp + loss))          # rien au-delà de la vie qu'il lui restait
        self.add(self.dmg, o, s, share * real[t])
        dead = hp[t] <= 0
        if dead.any():
            self.add(self.kills, o[dead], s[dead], share[dead])

    def suffered(self, sold: np.ndarray, loss: np.ndarray, hp: np.ndarray) -> None:
        """Dégâts encaissés par les soldats (et le héros)."""
        hurt = sold[loss[sold] > 0]
        if len(hurt):
            self.add(self.taken, self.w.reg_owner[self.w.reg[hurt]], self.w.kind[hurt],
                     np.maximum(0.0, np.minimum(loss[hurt], hp[hurt] + loss[hurt])))

    def fallen(self, sold: np.ndarray) -> None:
        """Soldats (ou héros) morts à ce pas."""
        self.add(self.lost, self.w.reg_owner[self.w.reg[sold]], self.w.kind[sold], 1.0)

    # ------------------------------------------------------------------ envoi
    def _army(self) -> np.ndarray:
        w = self.w
        s = np.flatnonzero(w.alive & (w.team == 0) & (w.reg >= 0))
        s = s[~w.reg_hero[w.reg[s]]]
        return np.bincount(w.reg_owner[w.reg[s]], minlength=self.n)

    def _row(self, o: int, army: np.ndarray) -> dict:
        w = self.w
        return {"owner": o, "kills": round(self.kills[o].sum(), 1), "dmg": round(self.dmg[o].sum()),
                "taken": round(self.taken[o].sum()), "heal": round(self.heal[o].sum()),
                "lost": round(self.lost[o].sum()), "routs": int(self.routs[o]),
                "saves": int(w.waver_saves[o].sum()), "gold": round(float(w.gold_earned[o])),
                "given": int(self.given[o]), "level": w.heroes[o].level, "army": int(army[o])}

    def _units(self, o: int) -> list[list]:
        """[source, tués, dégâts, encaissés, soignés, morts] de chaque source qui a servi."""
        used = np.flatnonzero(self.kills[o] + self.dmg[o] + self.taken[o] + self.lost[o] + self.heal[o] > 0)
        return [[int(s), round(self.kills[o, s], 1), round(self.dmg[o, s]), round(self.taken[o, s]),
                 round(self.heal[o, s]), round(self.lost[o, s])] for s in used]

    def state(self) -> dict:
        """Message commun `scores` (une fois par seconde)."""
        army = self._army()
        return {"t": "scores", "time": round(self.time), "wave": self.w.wave,
                "rows": [self._row(o, army) | {"units": self._units(o)} for o in range(self.n)]}

    # ------------------------------------------------------------------ journal
    def wave_done(self) -> None:
        """Relevé cumulé au moment où une vague se termine (ou bien la partie)."""
        w, army = self.w, self._army()
        self.seen |= set(w.humans)
        self.waves.append({"wave": w.wave, "time": round(self.time), "hq": round(w.base_hp), "leaks": w.leaks,
                           "rows": [self._row(o, army) | {"purse": round(float(w.gold[o]))} for o in range(self.n)]})

    def journal(self, end: str) -> dict:
        """La partie entière, sans aucun nom de joueur. `end` : won / lost / stopped."""
        w = self.w
        if not self.waves or self.waves[-1]["wave"] != w.wave:      # vague interrompue
            self.wave_done()
        return {"end": end, "wave": w.wave, "time": round(self.time), "map": w.map.id, "seed": w.s.seed,
                "params": w.params_values(), "factions": list(w.faction), "heroes": list(w.hero_pick),
                "humans": sorted(self.seen), "augments": {"own": w.aug.own, "team": w.aug.team},
                "leaks": {UNITS[k].id: int(n) for k, n in enumerate(w.leak_kinds) if n}, "waves": self.waves,
                "units": [[["tower" if u[0] == TOWER_SRC else UNITS[u[0]].id, *u[1:]] for u in self._units(o)]
                          for o in range(self.n)]}


def healed(world, units: np.ndarray, amount: np.ndarray, owners, src) -> None:
    """Rend ces PV à ces soldats, jamais au-delà de leur maximum, et compte ce qui a vraiment servi."""
    top = np.maximum(world.ks[world.kind[units], HP], world.hp[units])
    if world.forge.any:                                          # Discipline (forge) : soins reçus
        amount = amount * world.forge.heal[world.reg_owner[world.reg[units]]]
    new = np.minimum(top, world.hp[units] + amount)
    world.scores.add(world.scores.heal, np.broadcast_to(owners, units.shape), src, new - world.hp[units])
    world.hp[units] = new
