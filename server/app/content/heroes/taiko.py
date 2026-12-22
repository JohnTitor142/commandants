"""Le Taiko (étape H6) : un héros polyvalent dont la mécanique est un mini-jeu de rythme (tambour japonais).

Idée de l'utilisateur (docs/heroes/idees.md) : un tambour dépliable en haut de l'écran ; plus le score est bon, plus
l'effet est fort. Chaque sort du Taiko est un MODE : le lancer ouvre une partition à jouer sur deux touches (J = «
don », centre du tambour ; K = « ka », bord ; réglables). Selon le mode, les bonnes notes tirent des projectiles sur
les monstres, rapportent de l'or ou redonnent du moral aux régiments proches. L'ULTIME est une partition très rapide
qui fait les trois à la fois, plus une onde de choc si elle est jouée (presque) sans faute.

Qui juge quoi : le CLIENT juge chaque note (horloge locale : « parfait » / « bon » / raté) et envoie un résumé
toutes les ~0,5 s ; le SERVEUR plafonne (il connaît la partition : il l'a fixée) et applique les effets. Un client
truqué ne peut donc pas dépasser la partition ni sa cadence, au pire il joue « parfaitement » (acceptable :
coopératif, pas de classement). Une partie = 5 s, 8 notes au plus, calées sur un tempo : le serveur choisit la
partition (`taiko_chart`) et l'ENVOIE au client, qui joue une vraie musique (synthétisée) sur ces temps.

Message client : `{"t": "hero_input", "data": {"sid": n° de partie, "n": notes jouées depuis le dernier envoi,
"p": dont parfaites, "c": meilleure série en cours}}`.
"""
from __future__ import annotations

from bisect import bisect_right

from ..mechanics import HeroMechanic
from ..spells import Play, SpellDef
from ..stats import Stat, Stats
from ..talents import SpellBonus, StatBonus, TalentNode
from .base import HeroDef

GRACE = 1.5           # s après la dernière note : le dernier résumé du client doit encore pouvoir arriver
EARLY = 0.4           # s : une note jouée un peu avant son heure compte (jeu à l'avance, latence)
SHOT_POINTS = 2.0     # points de jeu par projectile du mode « dégâts »
SHOT_RANGE = 520.0    # px : portée des projectiles autour du héros
SHOCK_PERFECT = 0.85  # part de notes parfaites exigée pour l'onde de choc de l'ultime (7 notes sur 8)
MORALE_RADIUS = 320.0
MAX_NOTES = 8         # une partition a 8 notes au plus
COMBO_CAP = 8         # la série multiplie jusqu'à x2 avec 8 notes d'affilée (toute la partition)

# mode -> (tempo en battements par minute, nombre de battements). 5 s chacun : 96 bpm x 8 temps, 144 bpm x 12 temps.
# La partie commence par 4 temps de décompte (`lead`), la musique du client est calée sur ces temps.
PLAN = {"damage": (96, 8), "gold": (96, 8), "morale": (96, 8), "ultimate": (144, 12)}
DURATION = 5.0
# mode -> deux variantes de partition ; une note = (case en DEMI-temps depuis le début, 0 « don » / 1 « ka »)
CHARTS = {
    "damage": (((0, 0), (2, 0), (4, 1), (6, 0), (8, 0), (10, 1), (12, 0), (14, 1)),
               ((0, 0), (3, 1), (4, 0), (6, 1), (8, 0), (11, 1), (12, 0), (14, 0))),
    "gold": (((0, 0), (2, 1), (4, 0), (6, 1), (8, 0), (10, 1), (12, 0), (14, 1)),
             ((0, 0), (2, 1), (3, 0), (6, 1), (8, 0), (10, 1), (11, 0), (14, 1))),
    "morale": (((0, 0), (2, 0), (4, 0), (6, 1), (8, 0), (10, 0), (12, 1), (14, 0)),
               ((0, 0), (2, 0), (4, 1), (8, 0), (10, 1), (12, 0), (13, 1), (14, 0))),
    "ultimate": (((0, 0), (3, 1), (6, 0), (9, 1), (12, 0), (15, 1), (18, 0), (21, 1)),
                 ((0, 0), (2, 1), (4, 0), (8, 1), (12, 0), (16, 1), (20, 0), (22, 1))),
}
# valeur d'UN point de jeu (base, gain par niveau du héros) avant multiplicateur de puissance et de série
BASE = {"damage": (160.0, 12.0), "gold": (4.0, 0.08), "morale": (2.0, 0.04)}   # dégâts / projectile ; or ; moral
SHOCK = (500.0, 30.0)                   # dégâts de l'onde de choc (base, par niveau)


def lead_of(mode: str) -> float:
    """s entre le lancement du sort et la première note : 4 temps de décompte au tempo du mode."""
    return 4 * 60.0 / PLAN[mode][0]


def taiko_chart(mode: str, variant: int) -> list[tuple[float, int]]:
    """Partition : liste (instant en s depuis la première note, touche 0 = « don » / 1 = « ka »), 8 notes au plus,
    toutes sur les demi-temps du tempo du mode (le client les joue sur sa musique). Envoyée telle quelle au client."""
    half = 60.0 / PLAN[mode][0] / 2
    out = [(round(i * half, 3), k) for i, k in CHARTS[mode][variant % len(CHARTS[mode])]]
    assert len(out) <= MAX_NOTES and out[-1][0] < DURATION
    return out


class TaikoMechanic(HeroMechanic):
    def __init__(self, hero) -> None:
        super().__init__(hero)
        self.sid = 0                       # numéro de la partie de tambour (le client repère ainsi la nouvelle)
        self.mode: str | None = None       # None = pas de partie en cours
        self.power = 1.0
        self.level = 1
        self.radius = 0.0
        self.chart: list[tuple[float, int]] = []
        self.lead = 0.0
        self.elapsed = 0.0
        self.times: list[float] = []       # instants des notes (depuis la fin du décompte)
        self.n = 0                         # notes acceptées dans cette partie
        self.perfect = 0
        self.pool = 0.0                    # points de jeu pas encore convertis en projectiles
        self.last: dict | None = None      # bilan de la dernière partie

    # ---- crochets
    def on_cast(self, world, owner: int, sp: SpellDef, play: Play, level: int, x: float = 0.0,
                y: float = 0.0) -> None:
        if play.mode not in PLAN:
            return
        if self.mode is not None:
            self._finish(world, owner)
        self.sid += 1
        self.mode, self.power, self.level, self.radius = play.mode, play.power, level, sp.radius
        variant = (world.s.seed * 7919 + owner * 104729 + self.sid * 1299709) % 2
        self.chart = taiko_chart(play.mode, variant)
        self.times = [t for t, _ in self.chart]
        self.lead = lead_of(play.mode)
        self.elapsed, self.n, self.perfect, self.pool = 0.0, 0, 0, 0.0

    def on_tick(self, world, owner: int, dt: float, alive: bool) -> None:
        if self.mode is None:
            return
        self.elapsed += dt
        if self.elapsed >= self.lead + DURATION + GRACE:
            self._finish(world, owner)

    def on_death(self, world, owner: int) -> None:
        if self.mode is not None:
            self._finish(world, owner, shock=False)

    def on_input(self, world, owner: int, data: dict[str, int]) -> bool:
        if self.mode is None or data.get("sid") != self.sid:
            return False
        # Plafond : jamais plus de notes que la partition n'en contient AU MOMENT présent (+ EARLY)
        due = bisect_right(self.times, self.elapsed - self.lead + EARLY)
        n = max(0, min(int(data.get("n", 0)), due - self.n))
        p = max(0, min(int(data.get("p", 0)), n))
        if not n:
            return True
        self.n += n
        self.perfect += p
        combo = min(max(0, int(data.get("c", 0))), self.n)
        self._apply(world, owner, n, p, combo)
        return True

    def state_for_client(self) -> dict:
        bpm, beats = PLAN[self.mode] if self.mode else (0, 0)
        return {"kind": "taiko", "sid": self.sid, "mode": self.mode, "chart": [list(n) for n in self.chart],
                "bpm": bpm, "beats": beats, "duration": DURATION, "lead": self.lead,
                "elapsed": round(self.elapsed, 2), "notes": len(self.times), "hits": self.n, "last": self.last}

    # ---- effets
    def _value(self, mode: str) -> float:
        base, per_level = BASE[mode]
        return (base + per_level * (self.level - 1)) * self.power

    def _apply(self, world, owner: int, n: int, p: int, combo: int) -> None:
        points = (n - p) + 1.5 * p                       # un « parfait » vaut 1,5
        amount = points * (1.0 + min(combo, COMBO_CAP) / COMBO_CAP)   # série : jusqu'à x2
        modes = ("damage", "gold", "morale") if self.mode == "ultimate" else (self.mode,)
        pos = world.hero_position(owner)
        if "gold" in modes:
            world.grant_gold(owner, amount * self._value("gold"))
        if pos is None:
            return
        if "morale" in modes:
            radius = self.radius if self.mode == "morale" else MORALE_RADIUS
            world.rally_zone(owner, pos[0], pos[1], radius, amount * self._value("morale"))
        if "damage" in modes:
            self.pool += amount
            while self.pool >= SHOT_POINTS:
                self.pool -= SHOT_POINTS
                target = world.nearest_monster(pos[0], pos[1], SHOT_RANGE)
                if target is None:
                    self.pool = min(self.pool, SHOT_POINTS)   # personne à portée : on garde au plus un tir en réserve
                    break
                world.zone_damage(owner, target[0], target[1], 45.0, self._value("damage"))
                world.emit_fx({"t": "fx", "spell": "taiko_shot", "owner": owner, "x": round(target[0]),
                               "y": round(target[1]), "from": [round(pos[0]), round(pos[1])], "r": 45.0, "delay": 0})

    def _finish(self, world, owner: int, shock: bool = True) -> None:
        total = len(self.times)
        boom = False
        if self.mode == "ultimate" and shock and total and self.perfect >= SHOCK_PERFECT * total:
            pos = world.hero_position(owner)
            if pos is not None:
                boom = True
                base, per_level = SHOCK
                dmg = (base + per_level * (self.level - 1)) * self.power
                world.zone_damage(owner, pos[0], pos[1], self.radius, dmg)
                at = [round(pos[0]), round(pos[1])]
                world.emit_fx({"t": "fx", "spell": "taiko_shock", "owner": owner, "x": at[0], "y": at[1],
                               "from": at, "r": self.radius, "delay": 0})
        self.last = {"sid": self.sid, "mode": self.mode, "n": self.n, "perfect": self.perfect, "total": total,
                     "shock": boom}
        self.mode = None


# ---- le héros
def _spell(id: str, name: str, desc: str, mode: str, mana: float, cooldown: float, radius: float,
           level: int = 1, power: float = 1.0) -> SpellDef:
    return SpellDef(id, name, desc, "none", mana, cooldown, radius, level=level, effects=(Play(mode, power),))


TAIKO_SPELLS = (
    _spell("taiko_shot", "Roulement de guerre",
           "5 s, 8 notes : les bonnes notes tirent des projectiles sur les monstres proches.",
           "damage", mana=40, cooldown=24, radius=45),
    _spell("taiko_gold", "Tambour des marchands",
           "5 s, 8 notes : les bonnes notes rapportent de l'or.", "gold", mana=30, cooldown=24, radius=45),
    _spell("taiko_morale", "Chant de cadence",
           "5 s, 8 notes : les bonnes notes redonnent du moral aux régiments proches.",
           "morale", mana=40, cooldown=24, radius=MORALE_RADIUS),
    _spell("taiko_ultimate", "Grand Taiko",
           "5 s au tempo rapide : dégâts, or et moral en même temps, et une onde de choc géante si elle est quasi "
           "parfaite.", "ultimate", mana=120, cooldown=90, radius=450, level=6, power=1.5),
)

P, M, C = "Percussion", "Marchand", "Chef de guerre"
TAIKO_TALENTS = (
    # Percussion : le tambour qui frappe (puissance = +10 % d'effet du mode par rang)
    TalentNode("baguettes", "Baguettes lourdes", "Roulement de guerre : +10 % de dégâts.", P, 2,
               (SpellBonus("taiko_shot", damage=0.10),), ranks=3),
    TalentNode("poignets", "Poignets d'acier", "+6 d'armure.", P, 2, (StatBonus(Stat.ARMOR, flat=6),), ranks=3),
    TalentNode("rafale", "Rafale", "Roulement de guerre : 1,5 s de recharge en moins, +20 % de dégâts.", P, 5,
               (SpellBonus("taiko_shot", cooldown=-1.5, damage=0.20),), ranks=2, requires=("baguettes",)),
    TalentNode("peau", "Peau de tambour", "+10 % de PV max.", P, 9, (StatBonus(Stat.HP, mult=0.10),), ranks=2,
               requires=("poignets",)),
    TalentNode("crescendo", "Crescendo", "Roulement de guerre : +40 % de dégâts, 3 s de recharge en moins.", P, 13,
               (SpellBonus("taiko_shot", damage=0.40, cooldown=-3),), requires=("rafale",)),
    TalentNode("finale", "Finale", "Grand Taiko : +30 % d'effet, 15 s de recharge en moins, 20 mana en moins.", P, 17,
               (SpellBonus("taiko_ultimate", damage=0.30, cooldown=-15, mana=-20),), requires=("crescendo", "peau")),
    # Marchand : le tambour qui rapporte
    TalentNode("pieces", "Pièces sonnantes", "Tambour des marchands : +12 % d'or.", M, 2,
               (SpellBonus("taiko_gold", damage=0.12),), ranks=3),
    TalentNode("bourse", "Bourse bien remplie", "+40 de mana max.", M, 2, (StatBonus(Stat.MANA, flat=40),), ranks=3),
    TalentNode("negoce", "Négoce", "Tambour des marchands : 2 s de recharge en moins, 5 mana en moins.", M, 5,
               (SpellBonus("taiko_gold", cooldown=-2, mana=-5),), ranks=2, requires=("pieces",)),
    TalentNode("souffle", "Souffle long", "+1,5 mana régénéré par seconde.", M, 9,
               (StatBonus(Stat.MANA_REGEN, flat=1.5),), ranks=2, requires=("bourse",)),
    TalentNode("fortune", "Fortune", "Tambour des marchands : +50 % d'or.", M, 13,
               (SpellBonus("taiko_gold", damage=0.50),), requires=("negoce",)),
    TalentNode("roi", "Roi des marchands", "Tambour des marchands : +50 % d'or, 4 s de recharge en moins.", M, 17,
               (SpellBonus("taiko_gold", damage=0.50, cooldown=-4),), requires=("fortune", "souffle")),
    # Chef de guerre : le tambour qui motive
    TalentNode("cadence", "Cadence", "Chant de cadence : +12 % de moral rendu.", C, 2,
               (SpellBonus("taiko_morale", damage=0.12),), ranks=3),
    TalentNode("pas", "Pas cadencé", "+6 % de vitesse de déplacement.", C, 2,
               (StatBonus(Stat.MOVE_SPEED, mult=0.06),), ranks=2),
    TalentNode("ralliement", "Ralliement", "Chant de cadence : +40 px de zone, 2 s de recharge en moins.", C, 5,
               (SpellBonus("taiko_morale", radius=40, cooldown=-2),), ranks=2, requires=("cadence",)),
    TalentNode("voix", "Souffle de guerre", "+2 PV régénérés par seconde.", C, 9,
               (StatBonus(Stat.HP_REGEN, flat=2),), ranks=2, requires=("pas",)),
    TalentNode("hymne", "Hymne", "Chant de cadence : +50 % de moral rendu.", C, 13,
               (SpellBonus("taiko_morale", damage=0.50),), requires=("ralliement",)),
    TalentNode("marche", "Marche triomphale", "Chant de cadence : +50 % de moral rendu, +60 px de zone.", C, 17,
               (SpellBonus("taiko_morale", damage=0.50, radius=60),), requires=("hymne", "voix")),
)

TAIKO = HeroDef("taiko", "Taiko", Stats({
    Stat.HP: (800.0, 50.0),            # un peu plus fragile que le socle : il joue du tambour derrière la ligne
    Stat.HP_REGEN: (2.0, 0.3),
    Stat.ATTACK: (22.0, 2.0),
    Stat.ARMOR: (8.0, 1.5),
    Stat.MOVE_SPEED: 95.0,
    Stat.RANGE: 26.0,
    Stat.ATTACK_SPEED: 1.0,
    Stat.CRIT_DAMAGE: 1.5,
    Stat.MANA: (260.0, 14.0),
    Stat.MANA_REGEN: (4.0, 0.3),
}), TAIKO_SPELLS, TAIKO_TALENTS, desc="Un tambour de guerre : jouez le rythme au clavier (J et K) pour tirer, "
                                      "enrichir l'armée ou motiver les troupes.", role="Polyvalent",
   mechanic=TaikoMechanic)
