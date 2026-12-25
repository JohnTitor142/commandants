"""Champions de la horde (25/12/2026) : un MINI-BOSS entre les boss. C'est un monstre connu, plus gros, bien plus
dur à tuer, avec UN pouvoir visible (TRAITS) qui change la façon de recevoir la horde autour de lui.

- Quand : toutes les EVERY vagues, sauf celles d'un boss ; tirés pendant la pause (type, pouvoir, arrivée) et annoncés.
- Il sort au milieu de sa vague (quand un quart en est lâché) : son pouvoir profite à ceux qui l'entourent.
- Ce n'est PAS un boss : on peut le geler, le repousser, le provoquer. Il n'est jamais soigné.
- Tué : or et XP multipliés (`prize`), partagés comme ceux de n'importe quel monstre.

Un champion est reconnu par le tableau `trait` (numéro dans TRAITS, -1 = monstre ordinaire), remis à -1 dès que le
numéro de l'unité ressert (`World._spawn`, `_spawn_monsters`). Ajouter un pouvoir = une ligne de TRAITS + son effet ici.
Valeurs = premiers jets."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import endless as el
from .units import DPS, GOLD_BY_KIND, HP, IS_BOSS, KIND_INDEX

GOBLIN, ORC, TROLL, PAVISE, BOAR, DARK = (KIND_INDEX[k] for k in ("goblin", "orc", "troll", "pavise", "boar",
                                                                 "darkknight"))
EVERY = 3                          # vagues
COUNTS = ((1, 1), (9, 2), (18, 3))  # (à partir de la vague, nombre)
POOL = ((1, (GOBLIN, ORC)), (6, (ORC, PAVISE, BOAR)), (9, (ORC, TROLL, PAVISE, BOAR)),
        (12, (TROLL, PAVISE, BOAR, DARK)))    # (dès la vague, types)
LIFE, LIFE_WAVE = 700.0, 130.0     # PV (avant le réglage de la partie) : fixe, et en plus par vague
BLOW, BLOW_WAVE = 24.0, 1.0        # dégâts par seconde, idem
GOLD, GOLD_WAVE = 60.0, 10.0       # or du tué
TOLL = 15.0                        # PV du QG perdus s'il y arrive
OUT_AT = 0.75                      # il sort quand il ne reste plus que cette part de la vague à lâcher
HASTE, HASTE_R = 1.35, 260.0       # Véloce
ARMOR = 0.5                        # Cuirassé : dégâts reçus des tirs directs et des tours
HEAL, HEAL_R = 0.04, 220.0         # Guérisseur : part des PV max rendue par seconde


@dataclass(frozen=True)
class Trait:
    id: str
    name: str                      # suit le nom du monstre : « Orc véloce »
    tip: str
    r: float = 0.0                 # px : rayon de son effet sur la horde (0 : lui seul)


TRAITS = (
    Trait("fast", "véloce", "La horde autour de lui court : ralentissez-le, gelez-le, ou abattez-le loin de la ligne.",
          HASTE_R),
    Trait("armored", "cuirassé",
          "Flèches, balles et tours lui font moitié moins : envoyez la mêlée, la magie ou un héros."),
    Trait("healer", "guérisseur", "Il soigne la horde autour de lui : à tuer en premier.", HEAL_R),
)
FAST, ARMORED, HEALER = range(3)


def _at(table: tuple, wave: int):
    return [v for first, v in table if wave >= first][-1]


class Champions:
    def __init__(self, world) -> None:
        n = len(world.alive)
        self.w = world
        self.rng = np.random.default_rng(world.s.seed + 8087)
        self.trait = np.full(n, -1, dtype=np.int64)
        self.top = np.ones(n)                              # PV max
        self.prize = np.ones(n)                            # x or et XP de ce monstre
        self.any = False
        self.next: list[tuple[int, int, int]] = []         # prochaine vague : (type, pouvoir, arrivée)
        self.due: list[tuple[int, int, int]] = []          # vague en cours : pas encore sortis
        self.count = 0                                     # champions de la vague annoncée ou en cours
        self.size = 0                                      # monstres ordinaires de la vague en cours

    def reset(self, units) -> None:
        self.trait[units] = -1
        self.prize[units] = 1.0

    # --- vagues
    def draw(self, wave: int, share: np.ndarray) -> None:
        """Tire les champions de cette vague : pouvoirs différents, arrivée tirée comme pour les autres monstres."""
        w = self.w
        self.next, self.count = [], 0
        if not w.s.champions or wave % EVERY or w.boss_waves.get(wave):
            return
        traits = self.rng.permutation(len(TRAITS))[:_at(COUNTS, wave)]
        self.next = [(int(self.rng.choice(_at(POOL, wave))), int(t), int(self.rng.choice(len(share), p=share)))
                     for t in traits]
        self.count = len(self.next)

    def wave_start(self) -> None:
        self.due, self.next, self.size = self.next, [], self.w.wave_left

    def release(self) -> None:
        w = self.w
        if not self.due or w.wave_left > OUT_AT * self.size:
            return
        for c in list(self.due):
            free = np.flatnonzero(~w.alive)
            if not len(free):
                return
            w._spawn_monsters(0, [c[0]], c[2])
            self.crown(int(free[0]), c[1])
            self.due.remove(c)

    def crown(self, u: int, trait: int) -> None:
        """Ce monstre devient un champion."""
        w, kind, wave = self.w, int(self.w.kind[u]), max(1, self.w.wave)
        top = min(wave, el.TOP)                            # ensuite, la force des vagues continuées suffit
        self.trait[u] = trait
        self.top[u] = w.hp[u] = (LIFE + LIFE_WAVE * top) * w.mob_hp
        w.u_atk[u] = (BLOW + BLOW_WAVE * top) * w.mob_dps / w.ks[kind, DPS]
        self.prize[u] = (GOLD + GOLD_WAVE * wave) / GOLD_BY_KIND[kind]
        self.any = True
        self._fx("arrive", u)

    # --- à chaque pas
    def units(self) -> np.ndarray:
        if not self.any:
            return np.zeros(0, dtype=np.int64)
        return np.flatnonzero(self.w.alive & (self.w.team == 1) & (self.trait >= 0))

    def with_trait(self, trait: int) -> np.ndarray:
        u = self.units()
        return u[self.trait[u] == trait]

    def fallen(self, dead: np.ndarray) -> None:
        for u in np.flatnonzero(dead & (self.w.team == 1) & (self.trait >= 0)).tolist():
            self._fx("down", u, gold=round(float(GOLD_BY_KIND[self.w.kind[u]] * self.prize[u])))
        self.any = bool((self.w.alive & ~dead & (self.trait >= 0)).any())

    def pace(self, mons: np.ndarray) -> np.ndarray | float:
        """x vitesse : lui et la horde autour d'un champion véloce (jamais un boss)."""
        lead = self.with_trait(FAST)
        if not len(lead):
            return 1.0
        w = self.w
        on = np.zeros(len(mons), dtype=bool)
        for u in lead:
            on |= (w.x[mons] - w.x[u]) ** 2 + (w.y[mons] - w.y[u]) ** 2 <= HASTE_R ** 2
        return np.where(on & ~IS_BOSS[w.kind[mons]], HASTE, 1.0)

    def armor(self, targets: np.ndarray) -> np.ndarray:
        """x dégâts d'un tir direct (ou d'une tour) sur ces cibles."""
        return np.where(self.trait[targets] == ARMORED, ARMOR, 1.0)

    def toll(self, units: np.ndarray) -> float:
        """PV du QG retirés par les champions arrivés, en plus de ceux de leur type."""
        return TOLL * int((self.trait[units] >= 0).sum()) if self.any else 0.0

    def max_hp(self, units: np.ndarray) -> np.ndarray:
        return np.where(self.trait[units] >= 0, self.top[units], self.w.ks[self.w.kind[units], HP])

    # --- messages
    def _fx(self, stage: str, u: int, **more) -> None:
        w = self.w
        self.w.emit_fx({"t": "champion", "stage": stage, "u": u, "kind": int(w.kind[u]), "trait": int(self.trait[u]),
                        "x": round(float(w.x[u])), "y": round(float(w.y[u])),
                        "dir": w._dir_name(float(w.x[u]), float(w.y[u])), **more})

    def state(self) -> list[list[int]]:
        """Champions vivants : [unité, type, pouvoir, % de PV, x, y]."""
        w = self.w
        return [[u, int(w.kind[u]), int(self.trait[u]), max(1, int(np.ceil(100 * w.hp[u] / self.top[u]))),
                 round(float(w.x[u])), round(float(w.y[u]))] for u in self.units().tolist()]


def catalog() -> list[dict]:
    return [{"id": t.id, "name": t.name, "tip": t.tip, "r": t.r} for t in TRAITS]
