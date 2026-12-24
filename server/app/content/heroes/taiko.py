"""Le Taiko (refait le 24/12/2026, docs/heroes/FICHES_REWORK.md § 3) : le tambour qui mène l'armée.

- PHRASES : chaque sort est une phrase courte (4 notes, 2,5 s), toujours la même : on la joue à l'oreille, les yeux sur
  la bataille, sur deux touches (J = « don », centre ; K = « ka », bord). Chaque note juste agit TOUT DE SUITE. Une
  phrase lancée pendant une autre s'enchaîne pile sur la mesure d'après.
- TRANSE (0 à 4) : une phrase réussie (3 notes sur 4) en donne un cran, une phrase ratée ou le silence en retire. Chaque
  cran donne +20 % à tous les effets.
- SOLO LIBRE (ultime) : 6 s sans aucune note imposée. Le joueur frappe ce qu'il veut SUR LE BATTEMENT : J blesse autour
  de lui, K soutient les régiments ; chaque frappe dans le rythme monte le CRESCENDO. Puis 2 s de ROULEMENT : il martèle
  J et K, et l'explosion finale dépend du nombre de frappes et du crescendo.

Qui juge quoi : le CLIENT juge chaque frappe avec son horloge (l'oreille du joueur, pas le réseau) et l'envoie
aussitôt ; le SERVEUR n'accepte que des notes possibles : chacune une fois, autour de son heure, frappes du
roulement plafonnées.

Messages : `{"t": "drum", …}` (privé, tout de suite) annonce une phrase ou le solo ; le client répond par `hero_input` :
`{sid, i, q}` note i de la phrase (q : 1 = bon, 2 = parfait), `{sid, b, k}` battement b du solo (k : 0 = J, 1 = K),
`{sid, m}` frappe à contretemps, `{sid, r}` nombre de frappes du roulement depuis son début.
"""
from __future__ import annotations

import math

import numpy as np

from ..mechanics import HeroMechanic
from ..spells import Play, SpellDef
from ..stats import Stat, Stats
from ..talents import SpellBonus, StatBonus, TalentNode
from .base import HeroDef

# Phrases : 96 battements par minute, 4 temps ; une note = (case en DEMI-temps, 0 « don » / 1 « ka »)
BPM = 96
LENGTH = 4 * 60.0 / BPM       # s : 2,5
LEAD = 2 * 60.0 / BPM         # s de décompte avant une phrase isolée
SHORT = 0.5                   # s : enchaînement trop court pour être annoncé -> deux temps de plus
EARLY, LATE = 0.3, 0.8        # s : une note est acceptée autour de son heure (jeu à l'avance ; réseau)
CHARTS = {"damage": ((0, 0), (2, 0), (4, 0), (6, 1)),
          "gold": ((0, 0), (3, 1), (4, 0), (6, 1)),
          "morale": ((0, 0), (1, 0), (4, 1), (5, 1))}
MELODIES = {"damage": ((0, 0), (1, 0), (2, 0), (4, 0), (5, 0), (6, 1)),      # 6 notes : talents du niveau 5
            "gold": ((0, 0), (1, 1), (3, 0), (4, 1), (5, 0), (7, 1)),
            "morale": ((0, 0), (1, 0), (3, 1), (4, 1), (6, 0), (7, 1))}
# Transe
TRANCE_MAX, TRANCE_GAIN = 4, 0.20
SUCCESS = 0.75                # part de notes justes pour gagner un cran
IDLE_FIRST, IDLE_NEXT = 10.0, 5.0                # s de silence avant de perdre un cran, puis chaque cran suivant
# Roulement de guerre : une onde par note (dégâts : base, par niveau)
WAVE_HIT, WAVE_LEN = (7.5, 1.2), 320.0
WAVE_W, WAVE_W_PERFECT = 30.0, 48.0              # px : demi-largeur
WAVE_KNOCK = 60.0
ECHO_DELAY, ECHO_PART = 0.45, 0.6
WALL_SLOW, WALL_SECS = 0.5, 3.0
# Appel au butin
LOOT_R, LOOT_R_BIG, LOOT_SECS = 200.0, 280.0, 10.0
LOOT_GOOD, LOOT_PERFECT = 0.20, 0.30             # or en plus par note
LOOT_CAP = (45.0, 1.0)                           # or gagné au plus par le Taiko sur une phrase (les alliés : le double)
LOOT_BIG = 1.5
TIP = 15.0
# Chant de cadence
SONG_R, SONG_SECS = 320.0, 8.0
SONG_MORALE, SONG_BOOST, SONG_MAX = 3.0, 0.05, 0.5
SONG_CALM = 1 / 3                                # « Cœur de l'armée » : part du moral encore perdue
CHOIR_RANGE = 900.0
# Solo libre
SOLO_BPM, SOLO_BEATS, SOLO_LEAD, ROLL_SECS = 120, 12, 2.0, 2.0
SOLO_LEN = SOLO_BEATS * 60.0 / SOLO_BPM          # s : 6
CRES_MAX, CRES_TRANCE = 12, 1.5                  # crescendo : maximum, et départ par cran de Transe
SOLO_HIT, SOLO_R = (11.0, 1.6), (110.0, 8.0)  # dégâts (base, par niveau) ; rayon (base, par cran de crescendo)
SOLO_MORALE = 4.0
ROLL_RATE, ROLL_MAX = 16.0, 24                   # frappes par seconde acceptées ; au-delà de 24 : plus de gain
ROLL_HIT, ROLL_R = (3.0, 0.36), (250.0, 200.0)   # dégâts par frappe ; rayon (base, en plus à 24 frappes)
ROLL_KNOCK, ROLL_KNOCK_AT = 100.0, 12
# Talents qui changent les règles
T_BURST, T_ECHO, T_WALL = "rafale", "echo", "mur_du_son"
T_FAIR, T_TIP, T_PRIZE = "foire", "tournee", "prime"
T_CHARGE, T_CHOIR, T_HEART = "pas_de_charge", "choeur", "coeur"
MELODY_OF = {"damage": T_BURST, "gold": T_FAIR, "morale": T_CHARGE}


def at(value: tuple[float, float], level: int) -> float:
    return value[0] + value[1] * (level - 1)


def phrase(mode: str, melody: bool) -> list[tuple[float, int]]:
    """Notes d'une phrase : (instant en s depuis la première, touche)."""
    half = 60.0 / BPM / 2
    return [(round(i * half, 4), k) for i, k in (MELODIES if melody else CHARTS)[mode]]


class TaikoMechanic(HeroMechanic):
    def __init__(self, hero) -> None:
        super().__init__(hero)
        self.sid = 0
        self.trance = 0
        self.idle = 0.0                    # s de silence
        self.phrases: list[dict] = []      # en cours ou annoncées ; `t` = s depuis leur première note
        self.solo: dict | None = None
        self.echoes: list[dict] = []
        self.song: dict[int, list[float]] = {}     # régiment -> [bonus, s restantes, protégé]
        self.loot: list[dict] = []         # ses zones de butin, aussi dans World.loot_zones

    def has(self, talent: str) -> bool:
        return self.hero.ranks.get(talent, 0) > 0

    @property
    def mult(self) -> float:
        return 1.0 + TRANCE_GAIN * self.trance

    def _fx(self, world, owner: int, kind: str, to, r: float, src, **extra) -> None:
        world.emit_fx({"t": "fx", "spell": kind, "owner": owner, "x": round(to[0]), "y": round(to[1]),
                       "from": [round(src[0]), round(src[1])], "r": round(r), "delay": 0, **extra})

    # ---- lancement
    def blocks_cast(self) -> bool:
        return self.solo is not None

    def refuses(self, sp: SpellDef) -> bool:
        return sum(p["t"] < LENGTH for p in self.phrases) >= 2          # une en cours, une annoncée : c'est assez

    def aim(self, sp: SpellDef) -> float | None:
        return CHOIR_RANGE if sp.id == "taiko_morale" and self.has(T_CHOIR) else None

    def on_cast(self, world, owner: int, sp: SpellDef, play: Play, level: int, x: float = 0.0,
                y: float = 0.0) -> None:
        pos = world.hero_position(owner)
        if pos is None:
            return
        self.sid += 1
        self.idle = 0.0
        left = max([LENGTH - p["t"] for p in self.phrases if p["t"] < LENGTH], default=0.0)
        msg = {"t": "drum", "sid": self.sid, "mode": play.mode}
        if play.mode == "solo":
            lead = left + SOLO_LEAD
            self.solo = {"sid": self.sid, "t": -lead, "cres": CRES_TRANCE * self.trance, "beats": set(), "roll": 0,
                         "power": play.power, "level": level}
            msg |= {"bpm": SOLO_BPM, "beats": SOLO_BEATS, "notes": [], "lead": round(lead, 3), "ticks": 4,
                    "roll": ROLL_SECS, "cap": ROLL_MAX}
            dur = round(lead + SOLO_LEN + ROLL_SECS, 2)
            self._fx(world, owner, "taiko_play", pos, sp.radius, pos, dur=dur, solo=True)
        else:
            lead = LEAD if left <= 0 else left + (LEAD if left < SHORT else 0.0)
            notes = phrase(play.mode, self.has(MELODY_OF[play.mode]))
            d = math.hypot(x - pos[0], y - pos[1])
            ang = math.atan2(y - pos[1], x - pos[0]) if d > 1 else 0.0
            self.phrases.append({"sid": self.sid, "mode": play.mode, "t": -lead, "times": [t for t, _ in notes],
                                 "q": [0] * len(notes), "won": False, "power": play.power, "level": level,
                                 "r": sp.radius, "ang": ang, "at": (x, y), "zone": None})
            msg |= {"bpm": BPM, "beats": 4, "notes": [list(n) for n in notes], "lead": round(lead, 3),
                    "ticks": 0 if left >= SHORT else 2, "roll": 0}
            self._fx(world, owner, "taiko_play", pos, sp.radius, pos, dur=round(lead + LENGTH, 2), solo=False)
        world.private_out.append((owner, msg))

    # ---- frappes du joueur
    def on_input(self, world, owner: int, data: dict[str, int]) -> bool:
        sid = data.get("sid")
        if self.solo is not None and self.solo["sid"] == sid:
            return self._solo_input(world, owner, data)
        p = next((p for p in self.phrases if p["sid"] == sid), None)
        i, q = data.get("i", -1), data.get("q", 0)
        if p is None or not 0 <= i < len(p["q"]) or q not in (1, 2) or p["q"][i] \
                or not p["times"][i] - EARLY <= p["t"] <= p["times"][i] + LATE:
            return False
        p["q"][i] = q
        self.idle = 0.0
        pos = world.hero_position(owner)
        if pos is None:
            return True
        getattr(self, "_" + p["mode"])(world, owner, p, i, q == 2, pos)
        if not p["won"] and sum(k > 0 for k in p["q"]) >= SUCCESS * len(p["q"]):
            p["won"] = True
            self.trance = min(TRANCE_MAX, self.trance + 1)
        if all(k == 2 for k in p["q"]) and p["zone"] is not None:
            p["zone"]["tip"] = self.has(T_TIP)
        if all(p["q"]) and p["mode"] == "morale" and self.has(T_CHARGE):
            world.charge_regs(self._reach(world, p, pos))
        return True

    def _damage(self, world, owner: int, p: dict, i: int, perfect: bool, pos) -> None:
        """Roulement de guerre : une onde droit devant lui, d'où qu'il soit au moment de la note."""
        end = (pos[0] + p["r"] * math.cos(p["ang"]), pos[1] + p["r"] * math.sin(p["ang"]))
        dmg = at(WAVE_HIT, p["level"]) * p["power"] * self.mult
        w = WAVE_W_PERFECT if perfect else WAVE_W
        self._wave(world, owner, pos, end, w, dmg, last=i == len(p["q"]) - 1)
        if perfect and self.has(T_ECHO):
            self.echoes.append({"t": ECHO_DELAY, "a": end, "b": pos, "w": w, "dmg": dmg * ECHO_PART})

    def _wave(self, world, owner: int, a, b, w: float, dmg: float, last: bool = False, echo: bool = False) -> None:
        m = world.monsters_along(*a, *b, w)
        world.hit_units(owner, m, dmg)
        if len(m) and last:
            world.knock_units(*a, m, WAVE_KNOCK)
        if len(m) and self.trance >= TRANCE_MAX and self.has(T_WALL):
            world.slow_units(m, WALL_SLOW, WALL_SECS)
        self._fx(world, owner, "taiko_wave", b, w, a, n=len(m), last=last, echo=echo)

    def _gold(self, world, owner: int, p: dict, i: int, perfect: bool, pos) -> None:
        """Appel au butin : la première note juste marque la zone, chaque note juste y augmente l'or des tués."""
        z = p["zone"]
        if z is None:
            big = self.has(T_FAIR)
            room = 2 * at(LOOT_CAP, p["level"]) * p["power"] * (LOOT_BIG if big else 1.0)
            r = LOOT_R_BIG if big else LOOT_R
            z = p["zone"] = {"owner": owner, "x": p["at"][0], "y": p["at"][1], "r": r, "bonus": 0.0, "room": room,
                             "left": LOOT_SECS, "paid": 0.0, "prize": self.has(T_PRIZE), "tip": False}
            self.loot.append(z)
            world.loot_zones.append(z)
        z["bonus"] += (LOOT_PERFECT if perfect else LOOT_GOOD) * self.mult
        self._fx(world, owner, "taiko_loot", (z["x"], z["y"]), z["r"], pos, dur=round(z["left"], 2),
                 bonus=round(100 * z["bonus"]))

    def _reach(self, world, p: dict, pos) -> np.ndarray:
        regs = world.regs_in_zone(*pos, p["r"])
        return np.union1d(regs, world.regs_in_zone(*p["at"], p["r"])) if self.has(T_CHOIR) else regs

    def _morale(self, world, owner: int, p: dict, i: int, perfect: bool, pos) -> None:
        k = (1.5 if perfect else 1.0) * p["power"] * self.mult
        self._sing(world, owner, self._reach(world, p, pos), k, pos, p["r"])

    def _sing(self, world, owner: int, regs: np.ndarray, k: float, pos, r: float, morale: float = SONG_MORALE) -> None:
        """Moral tout de suite, et cadence de frappe et de marche en plus pour quelques secondes."""
        world.lift_regs(regs, morale * k)
        calm = self.trance >= TRANCE_MAX and self.has(T_HEART)
        for reg in regs.tolist():
            old = self.song.get(reg, [0.0, 0.0, False])
            self.song[reg] = [min(SONG_MAX, old[0] + SONG_BOOST * k), SONG_SECS, calm or old[2]]
        self._fx(world, owner, "taiko_song", pos, r, pos, regs=regs.tolist(), dur=SONG_SECS)

    def _solo_input(self, world, owner: int, data: dict[str, int]) -> bool:
        s, pos = self.solo, world.hero_position(owner)
        if pos is None:
            return False
        if "r" in data:                                        # roulement : total des frappes depuis son début
            if s["t"] < SOLO_LEN - EARLY:
                return False
            due = ROLL_RATE * (s["t"] - SOLO_LEN + EARLY) + 1
            s["roll"] = max(s["roll"], min(int(data["r"]), int(due), ROLL_MAX))
            return True
        if "m" in data:                                        # à contretemps
            s["cres"] = max(0.0, s["cres"] - 1.0)
            return True
        b, step = data.get("b", -1), 60.0 / SOLO_BPM
        if not 0 <= b < SOLO_BEATS or b in s["beats"] or not b * step - EARLY <= s["t"] <= b * step + LATE:
            return False
        s["beats"].add(b)
        s["cres"] = min(float(CRES_MAX), s["cres"] + 1.0)
        k = self._cres_power()
        if data.get("k", 0) == 0:
            r = at(SOLO_R, int(s["cres"]) + 1)
            m = world.monsters_near(*pos, r)
            world.hit_units(owner, m, at(SOLO_HIT, s["level"]) * k)
            self._fx(world, owner, "taiko_beat", pos, r, pos, n=len(m), cres=round(s["cres"] / CRES_MAX, 2))
        else:
            self._sing(world, owner, world.regs_in_zone(*pos, SONG_R), k, pos, SONG_R, SOLO_MORALE)
        return True

    def _cres_power(self) -> float:
        return self.solo["power"] * (0.5 + self.solo["cres"] / CRES_MAX)

    def _blast(self, world, owner: int, pos) -> None:
        s = self.solo
        n = s["roll"]
        if not n:
            return
        r = ROLL_R[0] + ROLL_R[1] * n / ROLL_MAX
        m = world.monsters_near(*pos, r)
        world.hit_units(owner, m, n * at(ROLL_HIT, s["level"]) * self._cres_power())
        if n >= ROLL_KNOCK_AT and len(m):
            world.knock_units(*pos, m, ROLL_KNOCK)
        self._fx(world, owner, "taiko_blast", pos, r, pos, n=n, power=round(n / ROLL_MAX * s["cres"] / CRES_MAX, 2))

    # ---- temps qui passe
    def on_tick(self, world, owner: int, dt: float, alive: bool) -> None:
        for reg in [r for r, v in self.song.items() if v[1] <= dt or not world.troop_regs()[r]]:
            del self.song[reg]
        for v in self.song.values():
            v[1] -= dt
        for z in self.loot:
            z["left"] -= dt
            if z["left"] <= 0 and z["tip"] and z["paid"] > 0:
                for o in range(len(world.gold)):
                    world.grant_gold(o, TIP)
        self.loot = [z for z in self.loot if z["left"] > 0]
        world.loot_zones[:] = [z for z in world.loot_zones if z["left"] > 0]
        if not alive:
            return
        for e in self.echoes:
            e["t"] -= dt
            if e["t"] <= 0:
                self._wave(world, owner, e["a"], e["b"], e["w"], e["dmg"], echo=True)
        self.echoes = [e for e in self.echoes if e["t"] > 0]
        for p in self.phrases:
            p["t"] += dt
            if p["t"] > LENGTH + LATE and not p["won"]:
                self.trance = max(0, self.trance - 1)
        self.phrases = [p for p in self.phrases if p["t"] <= LENGTH + LATE]
        if self.solo is not None:
            self.solo["t"] += dt
            if self.solo["t"] >= SOLO_LEN + ROLL_SECS + EARLY:
                self._blast(world, owner, world.hero_position(owner))
                self.solo = None
                self.idle = 0.0
        if self.phrases or self.solo is not None:
            self.idle = 0.0
        elif self.trance:
            self.idle += dt
            if self.idle >= IDLE_FIRST:
                self.trance -= 1
                self.idle = IDLE_FIRST - IDLE_NEXT

    def on_death(self, world, owner: int) -> None:
        if self.phrases or self.solo is not None:
            world.private_out.append((owner, {"t": "drum", "sid": 0, "mode": None}))
        self.phrases, self.solo, self.echoes, self.trance = [], None, [], 0

    def on_factors(self, world, owner: int) -> None:
        for reg, (bonus, _, calm) in self.song.items():
            world.f_atk[reg] *= 1 + bonus
            world.f_speed[reg] *= 1 + bonus
            if calm:
                world.f_morale[reg] *= SONG_CALM

    def state_for_client(self) -> dict:
        s = self.solo
        left = IDLE_FIRST - self.idle if self.trance and not self.phrases and s is None else 0
        return {"kind": "taiko", "trance": self.trance, "trance_max": TRANCE_MAX, "left": round(left, 1),
                "sid": self.sid if self.phrases or s else 0,
                "solo": {"cres": s["cres"], "max": CRES_MAX, "roll_max": ROLL_MAX} if s else None}

    def public_state(self) -> dict:
        return {"trance": self.trance}


# ---- le héros
def _spell(id: str, name: str, desc: str, mode: str, mana: float, cooldown: float, radius: float, level: int = 1,
           target: str = "none", range: float = 0.0) -> SpellDef:
    return SpellDef(id, name, desc, target, mana, cooldown, radius, range=range, level=level, effects=(Play(mode),))


TAIKO_SPELLS = (
    _spell("taiko_shot", "Roulement de guerre",
           "Phrase de 4 notes : chaque note juste envoie une onde de choc droit devant, qui traverse les monstres. "
           "Parfaite : onde plus large. La dernière les repousse.",
           "damage", mana=25, cooldown=7, radius=WAVE_LEN, target="point", range=WAVE_LEN),
    _spell("taiko_gold", "Appel au butin",
           "Phrase de 4 notes : marque une zone pendant 10 s. Les monstres qui y meurent rapportent 20 % d'or en plus "
           "par note juste (30 % si parfaite), à ceux qui les tuent ; le Taiko touche la moitié de ce bonus en plus.",
           "gold", mana=30, cooldown=16, radius=LOOT_R, target="point", range=600),
    _spell("taiko_morale", "Chant de cadence",
           "Phrase de 4 notes : chaque note juste rend du moral aux régiments proches, alliés compris, qui frappent et "
           "marchent ensuite plus vite pendant 8 s.", "morale", mana=30, cooldown=10, radius=SONG_R),
    _spell("taiko_ultimate", "Solo libre",
           "6 s d'improvisation : frappez sur le battement, J blesse autour de vous, K soutient les régiments, et le "
           "crescendo monte. Puis martelez J et K pendant 2 s : plus il y a de frappes, plus l'explosion est forte.",
           "solo", mana=110, cooldown=90, radius=ROLL_R[0] + ROLL_R[1], level=6),
)

P, M, C = "Percussion", "Marchand", "Chef de guerre"
TAIKO_TALENTS = (
    # Percussion : le tambour qui frappe
    TalentNode("baguettes", "Baguettes lourdes", "Roulement de guerre : +12 % de dégâts.", P, 2,
               (SpellBonus("taiko_shot", damage=0.12),), ranks=3),
    TalentNode("poignets", "Poignets d'acier", "+6 d'armure.", P, 2, (StatBonus(Stat.ARMOR, flat=6),), ranks=3),
    TalentNode(T_BURST, "Mélodie : Rafale", "Roulement de guerre : 6 notes dans le même temps, donc 6 ondes.", P, 5,
               (SpellBonus("taiko_shot", mana=5),), requires=("baguettes",)),
    TalentNode("peau", "Peau de tambour", "+10 % de PV max.", P, 9, (StatBonus(Stat.HP, mult=0.10),), ranks=2,
               requires=("poignets",)),
    TalentNode(T_ECHO, "Écho", "L'onde d'une note parfaite revient vers lui et frappe encore, à 60 %.", P, 13,
               (SpellBonus("taiko_shot", damage=0.10),), requires=(T_BURST,)),
    TalentNode(T_WALL, "Mur du son", "À Transe 4, les ondes ralentissent les monstres de moitié pendant 3 s. Solo "
               "libre : +20 % d'effet.", P, 17, (SpellBonus("taiko_ultimate", damage=0.20),),
               requires=(T_ECHO, "peau")),
    # Marchand : le tambour qui rapporte
    TalentNode("pieces", "Pièces sonnantes", "Appel au butin : +12 % d'or gagné au plus.", M, 2,
               (SpellBonus("taiko_gold", damage=0.12),), ranks=3),
    TalentNode("bourse", "Bourse bien remplie", "+40 de mana max.", M, 2, (StatBonus(Stat.MANA, flat=40),), ranks=3),
    TalentNode(T_FAIR, "Mélodie : Foire", "Appel au butin : 6 notes, zone de 280 px, moitié plus d'or au plus.", M, 5,
               (SpellBonus("taiko_gold", radius=LOOT_R_BIG - LOOT_R),), requires=("pieces",)),
    TalentNode("souffle", "Souffle long", "+1,5 mana régénéré par seconde.", M, 9,
               (StatBonus(Stat.MANA_REGEN, flat=1.5),), ranks=2, requires=("bourse",)),
    TalentNode(T_TIP, "Tournée générale", "Après un Appel au butin entièrement parfait qui a rapporté de l'or, chaque "
               "commandant reçoit 15 or.", M, 13, (SpellBonus("taiko_gold", mana=-5),), requires=(T_FAIR,)),
    TalentNode(T_PRIZE, "Prime", "Un boss tué dans la zone rapporte le double, sans limite. 3 s de recharge en "
               "moins.", M, 17, (SpellBonus("taiko_gold", cooldown=-3),), requires=(T_TIP, "souffle")),
    # Chef de guerre : le tambour qui motive
    TalentNode("cadence", "Cadence", "Chant de cadence : +12 % d'effet.", C, 2,
               (SpellBonus("taiko_morale", damage=0.12),), ranks=3),
    TalentNode("pas", "Pas cadencé", "+6 % de vitesse de déplacement.", C, 2,
               (StatBonus(Stat.MOVE_SPEED, mult=0.06),), ranks=2),
    TalentNode(T_CHARGE, "Mélodie : Pas de charge", "Chant de cadence : 6 notes ; sans aucune faute, la mêlée retrouve "
               "son bonus de charge.", C, 5, (SpellBonus("taiko_morale", mana=5),), requires=("cadence",)),
    TalentNode("voix", "Souffle de guerre", "+2 PV régénérés par seconde.", C, 9,
               (StatBonus(Stat.HP_REGEN, flat=2),), ranks=2, requires=("pas",)),
    TalentNode(T_CHOIR, "Reprise en chœur", "Chant de cadence : se vise, et couvre aussi les régiments autour du point "
               "choisi (jusqu'à 900 px).", C, 13, (SpellBonus("taiko_morale", cooldown=-1),), requires=(T_CHARGE,)),
    TalentNode(T_HEART, "Cœur de l'armée", "À Transe 4, les régiments qui entendent le Chant perdent trois fois moins "
               "de moral tant qu'il dure.", C, 17, (SpellBonus("taiko_morale", cooldown=-1),),
               requires=(T_CHOIR, "voix")),
)

TAIKO = HeroDef("taiko", "Taiko", Stats({
    Stat.HP: (800.0, 50.0),            # plus fragile que le Paladin : il joue du tambour derrière la ligne
    Stat.HP_REGEN: (2.0, 0.3),
    Stat.ATTACK: (22.0, 2.0),
    Stat.ARMOR: (8.0, 1.5),
    Stat.MOVE_SPEED: 95.0,
    Stat.RANGE: 26.0,
    Stat.ATTACK_SPEED: 1.0,
    Stat.CRIT_DAMAGE: 1.5,
    Stat.MANA: (260.0, 14.0),
    Stat.MANA_REGEN: (6.0, 0.3),
}), TAIKO_SPELLS, TAIKO_TALENTS, desc="Le tambour qui mène l'armée : des phrases courtes à jouer en rythme (J et K), "
                                      "une Transe qui monte, et un solo où vous improvisez.", role="Polyvalent",
   mechanic=TaikoMechanic)
