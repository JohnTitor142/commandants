"""Reliques (24/12/2026, docs/PLAN.md § 10, S6) : des objets pour les HÉROS, lâchés par les boss (et parfois un nid).

Une relique tombe par terre là où son porteur meurt et y reste. Le héros d'un JOUEUR qui passe dessus la ramasse s'il a
un emplacement libre (SLOTS). Il peut la poser où il veut, ou, au château, la donner à n'importe quel commandant. Les
héros IA n'en ramassent jamais d'eux-mêmes (ils ne volent pas les joueurs), mais gardent celles qu'on leur donne. Un
héros mort garde les siennes. Chaque relique n'existe qu'une fois par partie.

`RELICS` : le catalogue. `Relics` : la partie en cours (`World.relics`), appelée par sim.py. Ajouter une relique = une
ligne à la FIN du catalogue + son effet : des `stats` (le résolveur s'en charge) ou quelques lignes ici, et une icône
côté client (icons.js, `relic_<id>`). Valeurs = premiers jets, à régler en jouant."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .stats import Stat
from .units import HP, IS_BOSS, KIND_INDEX

QUEEN, LICH = KIND_INDEX["queen"], KIND_INDEX["lich"]
SLOTS = 2
PICK_R, LEAVE_R = 45.0, 90.0       # px : ramasser ; celui qui vient de la poser doit s'éloigner d'autant
CASTLE_R = 500.0              # px : assez près du château pour donner (= REFILL_R de sim.py)
BOSS_DROP = 2                      # reliques par boss...
LICH_DROP = 4                      # ... sauf le Roi-liche, qui remplace les deux boss de la vague 15
NEST_CHANCE = 0.25                 # chance qu'un nid rasé en lâche une
PULSE = 0.5                        # s entre deux effets des auras

EMBER_R, EMBER_DPS = 130.0, (5.0, 0.6)     # dégâts par seconde : niveau 1, puis par niveau
FROST_R, FROST_SLOW = 170.0, 0.7
CROWN_R, CROWN_ATK, CROWN_MORALE = 260.0, 1.12, 0.75
SEED_R, SEED_PART = 260.0, 0.006           # part des PV rendue par seconde
HORN_R, HORN_MORALE = 320.0, 5.0
CHALICE_PART = 0.004                       # part des PV max par monstre tué
PURSE_GOLD = 1.5                           # or par seconde
BLADE_PART, BLADE_DMG = 0.35, 1.6
ECHO_EVERY = 4


@dataclass(frozen=True)
class Relic:
    id: str
    name: str
    desc: str
    stats: tuple[tuple[Stat, float, float], ...] = ()      # (statistique, bonus fixe, multiplicateur)


RELICS = (
    Relic("ember", "Cœur de braise", "Les monstres proches du héros prennent feu."),
    Relic("frost", "Éclat de givre", "Les monstres proches du héros sont ralentis de 30 %."),
    Relic("crown", "Couronne du chef de guerre",
          "Les régiments proches du héros, alliés compris, font 12 % de dégâts en plus et perdent 25 % de moral en "
          "moins."),
    Relic("seed", "Graine du monde", "Les soldats proches du héros, alliés compris, se soignent peu à peu."),
    Relic("horn", "Cor des anciens", "Chaque sort lancé rend 5 de moral aux régiments proches, alliés compris."),
    Relic("chalice", "Calice de sang", "Chaque monstre tué par le héros lui rend 0,4 % de ses PV."),
    Relic("purse", "Bourse sans fond", "Rapporte 1,5 or par seconde tant que le héros est en vie."),
    Relic("blade", "Lame du bourreau",
          "Coups et sorts du héros : 60 % de dégâts en plus contre les monstres (sauf les boss) à moins de "
          "35 % de vie."),
    Relic("echo", "Sceptre des échos", "Un sort sur quatre (sauf l'ultime) ne coûte ni mana ni recharge."),
    Relic("hourglass", "Sablier fêlé", "Lancer l'ultime recharge aussitôt les trois autres sorts."),
    Relic("boots", "Bottes de sept lieues", "Le héros se déplace 30 % plus vite.", ((Stat.MOVE_SPEED, 0.0, 1.30),)),
    Relic("giant", "Écaille de colosse", "+30 % de PV et +25 d'armure.",
          ((Stat.HP, 0.0, 1.30), (Stat.ARMOR, 25.0, 1.0))),
)
BY_ID = {r.id: r for r in RELICS}


def info() -> dict:
    return {r.id: {"name": r.name, "desc": r.desc} for r in RELICS}


class Relics:
    def __init__(self, w) -> None:
        self.w = w
        self.own: list[list[str]] = [[] for _ in w.heroes]
        self.ground: list[dict] = []           # {id, x, y, off} ; off = celui qui vient de la poser, -1 sinon
        self.rng = np.random.default_rng([w.s.seed, 6])      # tirages à part : ne change pas ceux de la partie
        self.t = 0.0
        self.casts = [0] * len(w.heroes)       # sorts lancés avec le Sceptre

    def has(self, owner: int, relic: str) -> bool:
        return relic in self.own[owner]

    def _bearers(self, relic: str) -> list[tuple[int, float, float]]:
        """(commandant, x, y) du héros VIVANT qui porte cette relique (0 ou 1)."""
        return [(o, *p) for o in range(len(self.own)) if self.has(o, relic)
                and (p := self.w.hero_position(o)) is not None]

    # --- tomber, ramasser, poser, donner
    def drop(self, x: float, y: float, n: int = 1) -> None:
        """`n` reliques encore jamais vues tombent ici, côte à côte."""
        seen = {g["id"] for g in self.ground} | {r for own in self.own for r in own}
        pool = [r.id for r in RELICS if r.id not in seen]
        ids = [str(r) for r in self.rng.permutation(pool)[:n]]
        for i, relic in enumerate(ids):
            self._lay(relic, x + 150.0 * (i - (len(ids) - 1) / 2), y, -1)
            self._fx("drop", relic, -1, self.ground[-1])

    def _lay(self, relic: str, x: float, y: float, off: int) -> None:
        w = self.w
        x, y = min(max(x, 40.0), w.w - 40.0), min(max(y, 40.0), w.h - 40.0)
        if w.over_perch(x, y):
            x, y = w.nearest_ground(x, y)
        self.ground.append({"id": relic, "x": x, "y": y, "off": off})

    def boss_down(self, units: np.ndarray) -> None:
        """La reine d'un nid n'en a pas : laisser éclore un nid ne doit jamais rapporter plus que le raser."""
        for u in units[self.w.kind[units] != QUEEN].tolist():
            self.drop(float(self.w.x[u]), float(self.w.y[u]),
                      LICH_DROP if self.w.kind[u] == LICH else BOSS_DROP)

    def nest_razed(self, x: float, y: float) -> None:
        if self.rng.random() < NEST_CHANCE:
            self.drop(x, y)

    def _pick_up(self) -> None:
        w = self.w
        for g in list(self.ground):
            best = None
            for o in sorted(w.humans):
                if (p := w.hero_position(o)) is None:
                    continue
                d = float(np.hypot(p[0] - g["x"], p[1] - g["y"]))
                if g["off"] == o:
                    if d > LEAVE_R:
                        g["off"] = -1
                elif d <= PICK_R and len(self.own[o]) < SLOTS and (best is None or d < best[0]):
                    best = (d, o)
            if best is not None:
                self.ground.remove(g)
                self._gain(best[1], g["id"])
                self._fx("pick", g["id"], best[1], g)

    def put(self, owner: int, relic: str) -> bool:
        """Le héros (vivant) pose cette relique à ses pieds : un autre peut la prendre."""
        p = self.w.hero_position(owner)
        if p is None or not self.has(owner, relic):
            return False
        self._lose(owner, relic)
        self._lay(relic, *p, owner)
        self._fx("put", relic, owner, self.ground[-1])
        return True

    def give(self, owner: int, to: int, relic: str) -> bool:
        """Au château, il la donne à un autre commandant (joueur ou IA), où que soit le héros de celui-ci."""
        w = self.w
        p = w.hero_position(owner)
        if (p is None or not self.has(owner, relic) or to == owner or not 0 <= to < len(self.own)
                or len(self.own[to]) >= SLOTS or np.hypot(p[0] - w.bx, p[1] - w.by) > CASTLE_R):
            return False
        self._lose(owner, relic)
        self._gain(to, relic)
        self._fx("give", relic, owner, {"x": p[0], "y": p[1]}, to=to)
        return True

    def _gain(self, owner: int, relic: str) -> None:
        self.own[owner].append(relic)
        for stat, flat, mult in BY_ID[relic].stats:
            self.w.heroes[owner].mods.add(f"relic:{relic}", stat, flat=flat, mult=mult)
        self._refresh(owner, relic)

    def _lose(self, owner: int, relic: str) -> None:
        self.own[owner].remove(relic)
        self.w.heroes[owner].mods.remove(f"relic:{relic}")
        self._refresh(owner, relic)

    def _refresh(self, owner: int, relic: str) -> None:
        """Statistiques recalculées ; les PV actuels gardent leur proportion (poser et reprendre ne soigne pas)."""
        if BY_ID[relic].stats:
            before = self.w.heroes[owner].hp_max
            self.w.heroes[owner].refresh()
            self.w.refresh_hero(owner, self.w.heroes[owner].hp_max / before)

    # --- effets, appelés par sim.py
    def step(self, dt: float) -> None:
        """À chaque pas, après les dégâts."""
        w = self.w
        if self.ground:
            self._pick_up()
        for o, _, _ in self._bearers("purse"):
            w.grant_gold(o, PURSE_GOLD * dt)
        self.t += dt
        if self.t < PULSE:
            return
        self.t -= PULSE
        for o, x, y in self._bearers("ember"):
            base, more = EMBER_DPS
            w.ignite_units(o, w.monsters_near(x, y, EMBER_R), base + more * (w.heroes[o].level - 1), 2 * PULSE)
        for _, x, y in self._bearers("frost"):
            w.slow_units(w.monsters_near(x, y, FROST_R), FROST_SLOW, 2 * PULSE)
        for o, x, y in self._bearers("seed"):
            near = np.isin(w.reg, w.regs_in_zone(x, y, SEED_R)) & w.alive & (w.team == 0)
            w.mend_units(o, np.flatnonzero(near), SEED_PART * PULSE)

    def factors(self) -> None:
        w = self.w
        for _, x, y in self._bearers("crown"):
            regs = w.regs_in_zone(x, y, CROWN_R)
            w.f_atk[regs] *= CROWN_ATK
            w.f_morale[regs] *= CROWN_MORALE

    def cast(self, owner: int, slot: int, mana: float) -> None:
        """Le héros vient de lancer son sort `slot` (mana et recharge déjà payés)."""
        w, h = self.w, self.w.heroes[owner]
        if self.has(owner, "horn"):
            w.lift_regs(w.regs_in_zone(*w.hero_position(owner), HORN_R), HORN_MORALE)
        last = slot == len(h.spells) - 1
        if last and self.has(owner, "hourglass"):
            h.cooldowns = [0.0] * slot + h.cooldowns[slot:]
        if not last and self.has(owner, "echo"):
            self.casts[owner] += 1
            if self.casts[owner] % ECHO_EVERY == 0:
                h.mana, h.cooldowns[slot] = min(h.mana_max, h.mana + mana), 0.0

    def kills(self, owner: int, n: int) -> None:
        if n and self.has(owner, "chalice"):
            self.w.heal_hero(owner, CHALICE_PART * n * self.w.heroes[owner].hp_max)

    def blade(self, owner: np.ndarray, units: np.ndarray) -> np.ndarray:
        """Multiplicateur des dégâts de héros de ces commandants contre ces monstres."""
        w = self.w
        got = np.array([self.has(o, "blade") for o in range(len(self.own))])
        if not got.any():
            return np.ones(len(units))
        full = w.ks[w.kind[units], HP]
        return np.where(got[owner] & ~IS_BOSS[w.kind[units]] & (w.hp[units] < BLADE_PART * full), BLADE_DMG, 1.0)

    # --- messages
    def _fx(self, stage: str, relic: str, owner: int, at: dict, **more) -> None:
        self.w.emit_fx({"t": "relic", "stage": stage, "id": relic, "owner": owner,
                        "x": round(at["x"]), "y": round(at["y"]), **more})

    def state(self) -> dict:
        """Commun à tous (`game.relics`)."""
        return {"own": self.own, "ground": [{"id": g["id"], "x": round(g["x"]), "y": round(g["y"])}
                                             for g in self.ground]}
