"""Héros vivant (étape H3) : un objet Python par commandant (4 au plus), HORS du chemin vectorisé de sim.py.

Il tient ce qui n'a pas sa place dans les tableaux numpy : niveau (1 à MAX_LEVEL), XP cumulée, points de talent non
dépensés (1 par niveau gagné), talents appris (étape H5 : rangs, bonus de statistiques, sorts modifiés),
modificateurs et statistiques résolues. La position, les PV actuels, la mort et la réapparition restent dans la
simulation (le héros y est un régiment d'un seul homme, étape H2). Quand les statistiques changent (montée de niveau,
talent), sim.py recopie l'effet dans ses tableaux par unité (`World._apply_hero_stats`).

Un héros neuf est créé à chaque partie (World.__init__, donc aussi restart()) : la progression repart de zéro.
"""
from __future__ import annotations

from dataclasses import replace

from .content.heroes import MAX_LEVEL, PALADIN, XP_LEVELS, HeroDef, level_for
from .content.spells import Damage, Play, Rally, SpellDef
from .content.stats import Modifiers, Stat, resolve
from .content.talents import SpellBonus, StatBonus, TalentNode


def improved(sp: SpellDef, bonuses: list[tuple[SpellBonus, int]]) -> SpellDef:
    """Le sort `sp` modifié par des bonus de talents (chacun avec son nombre de rangs). Bornes : recharge >= 1 s,
    coût >= 0, soin du cri <= 100 %."""
    b = {k: sum(getattr(x, k) * n for x, n in bonuses)
         for k in ("damage", "radius", "cooldown", "mana", "range", "morale", "heal")}
    if not any(b.values()):
        return sp
    effects = tuple(replace(e, amount=e.amount + b["damage"]) if isinstance(e, Damage)
                    else replace(e, morale=e.morale + b["morale"], heal=min(1.0, e.heal + b["heal"]))
                    if isinstance(e, Rally)
                    else replace(e, power=e.power + b["damage"])      # pour un mode : « damage » = puissance
                    if isinstance(e, Play)
                    else e for e in sp.effects)
    return replace(sp, radius=sp.radius + b["radius"], cooldown=max(1.0, sp.cooldown + b["cooldown"]),
                   mana=max(0.0, sp.mana + b["mana"]), range=sp.range + b["range"] if sp.range else 0.0,
                   effects=effects)


class Hero:
    def __init__(self, owner: int, defn: HeroDef = PALADIN) -> None:
        self.owner = owner
        self.defn = defn
        self.level = 1
        self.xp = 0.0
        self.points = 0                  # points de talent à dépenser (étape H5)
        self.ranks: dict[str, int] = {}  # talents appris : identifiant -> rang
        self.nodes: dict[str, TalentNode] = {n.id: n for n in defn.talents}
        self.spells: list[SpellDef] = list(defn.spells)   # sorts EFFECTIFS (modifiés par les talents)
        self.mods = Modifiers()
        self.stats: dict[Stat, float] = {}
        self.refresh()
        self.mana = self.mana_max                          # étape H4 : mana actuel et recharges des sorts (s)
        self.cooldowns = [0.0] * len(defn.spells)
        self.mechanic = defn.mechanic(self) if defn.mechanic else None   # étape H6 : mécanique spéciale du héros

    @property
    def mana_max(self) -> float:
        return self.stats.get(Stat.MANA, 0.0)

    def can_cast(self, slot: int) -> bool:
        """Sort `slot` lançable maintenant (niveau, recharge, mana) ; la position et la vie : World.cast."""
        if not 0 <= slot < len(self.defn.spells):
            return False
        sp = self.spells[slot]
        return self.level >= sp.level and self.cooldowns[slot] <= 0 and self.mana >= sp.mana

    def tick(self, dt: float, mana_bonus: float = 0.0) -> None:
        """Recharges et régénération du mana (`mana_bonus` : mana/s en plus, ex. près du QG)."""
        self.cooldowns = [max(0.0, c - dt) for c in self.cooldowns]
        self.mana = min(self.mana_max, self.mana + (self.stats.get(Stat.MANA_REGEN, 0.0) + mana_bonus) * dt)

    def refresh(self) -> None:
        """Recalcule les statistiques résolues (après un changement de niveau ou de modificateurs)."""
        self.stats = resolve(self.defn.stats, self.level, self.mods)

    def can_learn(self, node_id: str) -> bool:
        """Un point, le niveau requis, les prérequis appris, et un rang encore libre."""
        n = self.nodes.get(node_id)
        return (n is not None and self.points > 0 and self.level >= n.min_level
                and self.ranks.get(n.id, 0) < n.ranks and all(self.ranks.get(r, 0) > 0 for r in n.requires))

    def learn(self, node_id: str) -> bool:
        """Dépense un point dans ce talent (refusé : False). Les statistiques et les sorts sont recalculés ; le mana
        max gagné s'ajoute au mana actuel (les PV : World.learn_talent)."""
        if not self.can_learn(node_id):
            return False
        n = self.nodes[node_id]
        rank = self.ranks.get(n.id, 0) + 1
        self.ranks[n.id] = rank
        self.points -= 1
        source = f"talent:{n.id}"
        self.mods.remove(source)
        for e in n.effects:
            if isinstance(e, StatBonus):
                self.mods.add(source, e.stat, flat=e.flat * rank, mult=1.0 + e.mult * rank)
        before = self.mana_max
        self.refresh()
        self.mana += max(0.0, self.mana_max - before)
        self.spells = [improved(sp, [(e, self.ranks[t.id]) for t in self.nodes.values() if t.id in self.ranks
                                     for e in t.effects if isinstance(e, SpellBonus) and e.spell == sp.id])
                       for sp in self.defn.spells]
        return True

    def auto_learn(self) -> int:
        """Héros IA : dépense ses points en suivant `HeroDef.ai_talents` (la k-ième apparition d'un talent = son k-ième
        rang ; une étape pas encore permise, faute de niveau, est sautée et reprise plus tard), puis, l'ordre épuisé,
        dans le premier talent achetable de l'arbre. Renvoie le nombre de points dépensés."""
        spent = 0
        while self.points > 0:
            pick, count = None, {}
            for i in self.defn.ai_talents:
                count[i] = count.get(i, 0) + 1
                if self.ranks.get(i, 0) < count[i] and self.can_learn(i):
                    pick = i
                    break
            if pick is None:
                pick = next((n.id for n in self.defn.talents if self.can_learn(n.id)), None)
            if pick is None:
                break
            self.learn(pick)
            spent += 1
        return spent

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
            before = self.mana_max
            self.level = new
            self.points += gained
            self.refresh()
            self.mana += self.mana_max - before            # le mana max gagné s'ajoute au mana actuel
        return max(0, gained)

    def target_of(self, sp) -> tuple[str, float]:
        """Cible effective d'un sort ("none" / "point") et sa portée : la mécanique peut demander de viser un sort
        sans cible (HeroMechanic.aim)."""
        if sp.target != "point" and self.mechanic is not None and (rng := self.mechanic.aim(sp)) is not None:
            return "point", rng
        return sp.target, sp.range

    def private_state(self) -> dict:
        """Détail pour son propriétaire (message `me`, champ `hero`)."""
        return {"level": self.level, "xp": round(self.xp, 1),
                "xp_level": XP_LEVELS[self.level - 1],
                "xp_next": XP_LEVELS[self.level] if self.level < MAX_LEVEL else None,
                "points": self.points, "hero": self.defn.id, "talents": dict(self.ranks),
                "mech": self.mechanic.state_for_client() if self.mechanic else None,
                "mana": round(self.mana, 1), "mana_max": round(self.mana_max),
                "spells": [{"id": sp.id, "name": sp.name, "desc": sp.desc, "target": self.target_of(sp)[0],
                            "mana": sp.mana, "cd": sp.cooldown, "cd_left": round(c, 1), "range": self.target_of(sp)[1],
                            "radius": sp.radius,
                            "delay": sp.delay, "level": sp.level}
                           for sp, c in zip(self.spells, self.cooldowns, strict=True)],
                "stats": {s.value: round(v, 1) for s, v in self.stats.items() if s in self.defn.stats or v}}
