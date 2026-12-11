"""Héros vivant (étape H3) : un objet Python par commandant (4 au plus), HORS du chemin vectorisé de sim.py.

Il tient ce qui n'a pas sa place dans les tableaux numpy : niveau (1 à MAX_LEVEL), XP cumulée, points de talent non
dépensés (1 par niveau gagné ; leur dépense viendra à l'étape H5), modificateurs et statistiques résolues. La
position, les PV actuels, la mort et la réapparition restent dans la simulation (le héros y est un régiment d'un seul
homme, étape H2). Quand les statistiques changent (montée de niveau, modificateur), sim.py recopie l'effet dans ses
tableaux par unité (`World._apply_hero_stats`).

Un héros neuf est créé à chaque partie (World.__init__, donc aussi restart()) : la progression repart de zéro.
"""
from __future__ import annotations

from .content.heroes import MAX_LEVEL, SOCLE, XP_LEVELS, HeroDef, level_for
from .content.stats import Modifiers, Stat, resolve


class Hero:
    def __init__(self, owner: int, defn: HeroDef = SOCLE) -> None:
        self.owner = owner
        self.defn = defn
        self.level = 1
        self.xp = 0.0
        self.points = 0                  # points de talent à dépenser (étape H5)
        self.mods = Modifiers()
        self.stats: dict[Stat, float] = {}
        self.refresh()

    def refresh(self) -> None:
        """Recalcule les statistiques résolues (après un changement de niveau ou de modificateurs)."""
        self.stats = resolve(self.defn.stats, self.level, self.mods)

    def stat(self, s: Stat) -> float:
        return self.stats[s]

    @property
    def hp_max(self) -> float:
        return self.stats[Stat.HP]

    def gain_xp(self, amount: float) -> int:
        """Ajoute de l'XP ; renvoie le nombre de niveaux gagnés (0 le plus souvent). +1 point de talent par niveau."""
        if amount <= 0:
            return 0
        self.xp += amount
        new = level_for(self.xp)
        gained = new - self.level
        if gained > 0:
            self.level = new
            self.points += gained
            self.refresh()
        return max(0, gained)

    def private_state(self) -> dict:
        """Détail pour son propriétaire (message `me`, champ `hero`)."""
        return {"level": self.level, "xp": round(self.xp, 1),
                "xp_level": XP_LEVELS[self.level - 1],
                "xp_next": XP_LEVELS[self.level] if self.level < MAX_LEVEL else None,
                "points": self.points,
                "stats": {s.value: round(v, 1) for s, v in self.stats.items() if s in self.defn.stats or v}}
