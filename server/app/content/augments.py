"""Augmentations (24/12/2026, docs/PLAN.md § 10, S5) : pendant certaines pauses, chaque commandant choisit une carte
parmi trois (une par famille), puis les joueurs votent pour une carte commune. Acquises pour toute la partie.

`AUGMENTS` : le catalogue (données pures). `Draft` : les choix d'une partie et leurs effets, appelé par sim.py
(`World.aug`). Ajouter une carte = une ligne du catalogue + son effet là où `Draft` calcule les siens.
Valeurs = premiers jets, à régler en jouant."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .buildings import BUILDINGS
from .daytime import is_night
from .stats import Stat
from .units import HP, IS_BOSS, KIND_CHARGE, KIND_INDEX, REG_COST, UNITS

EVERY = 3                      # un choix après les vagues 3, 6, 9… (sauf la dernière)
DRAFT_PAUSE = 40.0             # s de pause quand un joueur doit choisir (raccourcie dès que tous ont fini)
EVERY_ON = 5                   # partie continuée : une carte personnelle toutes les 5 vagues, sans vote
OFFER = 3                      # cartes communes proposées

STEEL_ATK, EAGLE_REACH = 1.15, 1.12
SHOCK_TIME = 2.0               # s de charge en plus
LAST_ATK, LAST_PART = 1.3, 0.5
VETERAN_XP = 1.5
PICK_GOLD, HUNT_GOLD = 1.25, 1.2
LEVY_TIME = 2 / 3
MASON_SPEED, MASON_TAKEN = 1.4, 0.8
CHEST_GOLD, CHEST_PART, CHEST_MAX = 600.0, 0.05, 100.0
MIND_CDR = 0.2
PRESENCE_R, PRESENCE_ATK = 250.0, 1.12
SAVIOR_HEAL, SAVIOR_TIME = 0.25, 5.0
BREATH_HP = 0.3
GIANT_DMG = 1.4
RETURN_TIME = 0.5
HOLY_HP = 60.0
BROTHER_R, BROTHER_MORALE = 250.0, 0.8
VIGIL_TIME = 10.0
RUSH_GOLD, RUSH_WAVE = 1.3, 1.1
HOT_ATK, HOT_TAKEN = 1.2, 1.1
BOSS_GOLD, BOSS_HP = 500.0, 1.3
LINE_COST, LINE_DEF = 0.8, 1.5
PACT_GOLD, PACT_SPEED = 1.4, 1.15


@dataclass(frozen=True)
class Augment:
    id: str
    family: str                # "army" | "eco" | "hero" | "team"
    name: str
    desc: str
    price: str = ""            # contrepartie (cartes communes)


FAMILIES = ("army", "eco", "hero")
AUGMENTS = (
    Augment("steel", "army", "Acier trempé", "Vos troupes de mêlée font 15 % de dégâts en plus."),
    Augment("eagle", "army", "Œil de faucon", "Vos tireurs portent 12 % plus loin."),
    Augment("shock", "army", "Premier choc", "Vos charges durent 2 secondes de plus."),
    Augment("last", "army", "Derniers debout",
            "Un régiment qui a perdu plus de la moitié de ses soldats fait 30 % de dégâts en plus."),
    Augment("veteran", "army", "Vieille garde", "Vos régiments gagnent 50 % d'expérience en plus."),
    Augment("banner", "army", "Étendard de plus", "Vous pouvez commander un régiment de plus."),
    Augment("picks", "eco", "Pioches de maître", "Vos ouvriers rapportent 25 % d'or en plus."),
    Augment("hunt", "eco", "Prime de chasse", "Les monstres que vous tuez rapportent 20 % d'or en plus."),
    Augment("levy", "eco", "Levée rapide", "Un régiment sort de caserne en 20 s au lieu de 30."),
    Augment("mason", "eco", "Maîtres d'œuvre",
            "Vos chantiers avancent 40 % plus vite et vos bâtiments subissent 20 % de dégâts en moins."),
    Augment("twin", "eco", "Tours jumelles", "Vos tours tirent sur deux cibles à la fois."),
    Augment("chest", "eco", "Coffre de guerre",
            "600 or tout de suite, puis 5 % de votre or à la fin de chaque vague (100 au plus)."),
    Augment("mind", "hero", "Esprit vif", "Les sorts de votre héros se rechargent 20 % plus vite."),
    Augment("presence", "hero", "Présence", "Vos régiments proches de votre héros font 12 % de dégâts en plus."),
    Augment("savior", "hero", "Sauveur",
            "Un régiment chancelant que votre héros sauve regagne 25 % de ses PV en 5 secondes."),
    Augment("breath", "hero", "Second souffle",
            "Une fois par vague, votre héros survit à un coup mortel avec 30 % de ses PV."),
    Augment("giant", "hero", "Tueur de géants",
            "Coups et sorts de votre héros, compétences de vos troupes : 40 % de dégâts en plus "
            "contre les boss et les trolls."),
    Augment("return", "hero", "Retour éclair", "Votre héros réapparaît deux fois plus vite."),
    Augment("holy", "team", "Remparts sacrés", "Le château récupère 60 PV."),
    Augment("brothers", "team", "Frères d'armes",
            "Un régiment proche de celui d'un autre commandant perd 20 % de moral en moins."),
    Augment("vigil", "team", "Longue veille", "Les pauses entre les vagues durent 10 secondes de plus."),
    Augment("rush", "team", "Ruée vers l'or", "Les ouvriers de tous rapportent 30 % d'or en plus.",
            "10 % de monstres en plus à chaque vague"),
    Augment("hot", "team", "Sang chaud", "Toutes les troupes font 20 % de dégâts en plus.",
            "elles en subissent 10 % de plus"),
    Augment("bounty", "team", "Prime de boss", "Chaque boss tué rapporte 500 or à chaque commandant.",
            "les boss ont 30 % de PV en plus"),
    Augment("line", "team", "Tout pour la ligne", "Les régiments coûtent 20 % moins cher.",
            "tours et palissades coûtent 50 % de plus"),
    Augment("pact", "team", "Pacte de nuit", "La nuit, les monstres tués rapportent 40 % d'or en plus.",
            "la nuit, ils sont 15 % plus rapides"),
)
BY_ID = {a.id: a for a in AUGMENTS}
MELEE = np.array([u.role in ("melee", "tank") for u in UNITS])
SHOOTS = np.array([u.role == "ranged" for u in UNITS])
TOWERS = [i for i, b in enumerate(BUILDINGS) if b.damage > 0]
BIG = IS_BOSS.copy()
BIG[KIND_INDEX["troll"]] = True


def info() -> dict:
    return {a.id: {"family": a.family, "name": a.name, "desc": a.desc, "price": a.price} for a in AUGMENTS}


class Draft:
    """Cartes d'une partie : celles de chaque commandant (`own`), les communes (`team`), le choix en cours."""

    def __init__(self, w) -> None:
        self.w = w
        n = len(w.gold)
        self.own: list[list[str]] = [[] for _ in range(n)]
        self.team: list[str] = []
        self.offer: list[list[str]] = [[] for _ in range(n)]     # cartes proposées, vide = rien (ou déjà choisi)
        self.vote_offer: list[str] = []                          # vide = pas de vote en cours
        self.votes: dict[int, str] = {}
        self.rng = np.random.default_rng([w.s.seed, 5])          # tirages à part : ne change pas ceux de la partie
        self.peak = np.zeros(len(w.reg_state), dtype=np.int64)   # plus grand effectif atteint par chaque régiment
        self.breath = np.ones(n, dtype=bool)                     # second souffle encore disponible cette vague

    def has(self, card: str) -> np.ndarray:
        """Quels commandants ont cette carte (masque)."""
        return np.array([card in c for c in self.own])

    # --- Choix
    def open_after(self, wave: int) -> bool:
        w = self.w
        if not w.s.augments:
            return False
        return wave % EVERY_ON == 0 and wave > w.s.waves if w.endless else wave % EVERY == 0 and 0 < wave < w.s.waves

    def _useful(self, owner: int, card: str) -> bool:
        w = self.w
        roster = list(w.roster(owner))
        if card == "steel":
            return bool(MELEE[roster].any())
        if card == "eagle":
            return bool(SHOOTS[roster].any())
        if card == "shock":
            return bool((KIND_CHARGE[roster] > 1).any())
        if card == "twin":
            return bool((np.isin(w.b_type, TOWERS) & (w.b_owner == owner) & (w.b_prog >= 1.0)).any())
        return True

    def _useful_team(self, card: str) -> bool:
        w = self.w
        if card == "holy":
            return w.base_hp < w.base_hp_max
        if card == "bounty":
            return w.bosses_ahead()
        return True

    def open(self) -> None:
        """Tire les cartes ; les IA choisissent tout de suite, au hasard."""
        w = self.w
        for o in range(len(self.own)):
            self.offer[o] = []
            for fam in FAMILIES:
                pool = [a.id for a in AUGMENTS if a.family == fam and a.id not in self.own[o] and self._useful(o, a.id)]
                if pool:
                    self.offer[o].append(str(self.rng.choice(pool)))
        pool = [a.id for a in AUGMENTS if a.family == "team" and a.id not in self.team and self._useful_team(a.id)]
        self.votes = {}
        self.vote_offer = [] if w.endless else [str(c) for c in self.rng.permutation(pool)[:OFFER]]
        for o in range(len(self.own)):
            if o not in w.humans:
                self._draw(o)
        self.settle()

    def pick(self, owner: int, card: str) -> bool:
        """Un commandant prend une de ses trois cartes (définitif)."""
        if card not in self.offer[owner]:
            return False
        self.offer[owner] = []
        self.own[owner].append(card)
        self._gain(owner, card)
        self.w.emit_fx({"t": "augment", "owner": owner, "id": card})
        self.settle()
        return True

    def vote(self, owner: int, card: str) -> bool:
        """Un joueur vote (il peut changer d'avis tant que le vote est ouvert)."""
        if owner not in self.w.humans or card not in self.vote_offer:
            return False
        self.votes[owner] = card
        self.settle()
        return True

    def _draw(self, owner: int) -> None:
        if self.offer[owner]:
            self.pick(owner, str(self.rng.choice(self.offer[owner])))

    def waiting(self) -> list[int]:
        """Joueurs qui n'ont pas fini de choisir."""
        return [o for o in self.w.humans if self.offer[o] or (self.vote_offer and o not in self.votes)]

    def settle(self, force: bool = False) -> None:
        """Dépouille le vote quand tout le monde a fini (ou à la fin de la pause, `force` : le sort décide pour ceux
        qui n'ont pas répondu)."""
        if self.waiting() and not force:
            return
        if not self.vote_offer:                                   # (partie continuée : pas de vote)
            for o in range(len(self.own)):
                self._draw(o)
            return
        cards, self.vote_offer = self.vote_offer, []
        for o in range(len(self.own)):                            # (y compris un joueur parti entre-temps)
            self._draw(o)
        cast = [c for o, c in self.votes.items() if o in self.w.humans]
        best = max((cast.count(c) for c in cards), default=0)
        card = str(self.rng.choice([c for c in cards if cast.count(c) == best]))
        self.team.append(card)
        self._gain_team(card)
        self.w.emit_fx({"t": "augment", "owner": -1, "id": card, "votes": dict(self.votes)})

    # --- Effets immédiats
    def _gain(self, owner: int, card: str) -> None:
        w = self.w
        if card == "chest":
            w.grant_gold(owner, CHEST_GOLD)
        elif card == "mind":
            w.heroes[owner].mods.add("augment", Stat.COOLDOWN_REDUCTION, flat=MIND_CDR)
            w.heroes[owner].refresh()
        w._research_tables()

    def _gain_team(self, card: str) -> None:
        w = self.w
        if card == "holy":
            w.base_hp = min(w.base_hp_max, w.base_hp + HOLY_HP)
        elif card == "rush":
            w._draw_roster(w.wave + 1)                            # la vague annoncée grossit elle aussi
        elif card == "bounty":
            w.ks[IS_BOSS, HP] *= BOSS_HP
        elif card == "line":
            w.reg_cost = REG_COST * LINE_COST
        w._research_tables()

    # --- Effets continus, lus par sim.py
    def wave_end(self) -> None:
        for o in np.flatnonzero(self.has("chest")):
            self.w.grant_gold(int(o), min(CHEST_MAX, CHEST_PART * float(self.w.gold[o])))

    def tables(self) -> None:
        """Complète les tables des recherches (World._research_tables)."""
        w = self.w
        w.res_atk[np.ix_(self.has("steel"), MELEE)] *= STEEL_ATK
        w.res_mine[self.has("picks")] *= PICK_GOLD
        w.res_bld[self.has("mason")] *= MASON_TAKEN
        if "rush" in self.team:
            w.res_mine *= RUSH_GOLD

    def factors(self) -> None:
        """Facteurs `f_*` des régiments pour ce pas (les héros n'en ont pas)."""
        w = self.w
        self.peak[w.reg_alive == 0] = 0
        self.peak = np.maximum(self.peak, w.reg_alive)
        if not self.team and not any(self.own):
            return
        troop = ~w.reg_hero & (w.reg_alive > 0)
        o = w.reg_owner
        w.f_reach[troop & self.has("eagle")[o]] *= EAGLE_REACH
        w.f_atk[troop & self.has("last")[o] & (w.reg_alive < LAST_PART * self.peak)] *= LAST_ATK
        near = self.has("presence")
        if near.any():
            for owner, u in enumerate(w._hero_units()):
                if near[owner] and u >= 0:
                    d = np.hypot(w.reg_cx - w.x[u], w.reg_cy - w.y[u])
                    w.f_atk[troop & (o == owner) & (d <= PRESENCE_R)] *= PRESENCE_ATK
        if "hot" in self.team:
            w.f_atk[troop] *= HOT_ATK
            w.f_taken[troop] *= HOT_TAKEN
        if "brothers" in self.team:
            i = np.flatnonzero(troop)
            d = np.hypot(w.reg_cx[i, None] - w.reg_cx[i], w.reg_cy[i, None] - w.reg_cy[i])
            w.f_morale[i[((d <= BROTHER_R) & (o[i, None] != o[i])).any(axis=1)]] *= BROTHER_MORALE

    def charge_time(self, regs: np.ndarray) -> np.ndarray:
        """Secondes de charge en plus de ces régiments."""
        return SHOCK_TIME * self.has("shock")[self.w.reg_owner[regs]]

    def xp_mult(self) -> np.ndarray:
        return np.where(self.has("veteran"), VETERAN_XP, 1.0)

    def bounty(self) -> np.ndarray:
        """Multiplicateur, par commandant, de l'or des monstres tués."""
        night = "pact" in self.team and is_night(self.w.day_t)
        return np.where(self.has("hunt"), HUNT_GOLD, 1.0) * (PACT_GOLD if night else 1.0)

    def monster_speed(self) -> float:
        return PACT_SPEED if "pact" in self.team and is_night(self.w.day_t) else 1.0

    def pause_bonus(self) -> float:
        return VIGIL_TIME if "vigil" in self.team else 0.0

    def wave_size(self) -> float:
        return RUSH_WAVE if "rush" in self.team else 1.0

    def extra_regs(self, owner: int) -> int:
        return int("banner" in self.own[owner])

    def reg_time(self, owner: int) -> float:
        """Multiplicateur du temps de sortie d'un régiment."""
        return LEVY_TIME if "levy" in self.own[owner] else 1.0

    def build_speed(self, owner: int) -> float:
        return MASON_SPEED if "mason" in self.own[owner] else 1.0

    def defence_cost(self) -> float:
        """Multiplicateur du prix des tours et des palissades."""
        return LINE_DEF if "line" in self.team else 1.0

    def respawn(self, owner: int) -> float:
        return RETURN_TIME if "return" in self.own[owner] else 1.0

    def rescued(self, r: int, by: int) -> None:
        """Le héros de `by` vient de sauver le régiment chancelant `r`."""
        if by >= 0 and "savior" in self.own[by]:
            self.w.reg_regen[r], self.w.reg_regen_t[r] = SAVIOR_HEAL / SAVIOR_TIME, SAVIOR_TIME
            self.w.reg_healer[r] = (by, KIND_INDEX["hero"])

    def giants(self, owner: np.ndarray, kind: np.ndarray) -> np.ndarray:
        """Multiplicateur des dégâts de héros de ces commandants contre des monstres de ces types."""
        return np.where(self.has("giant")[owner] & BIG[kind], GIANT_DMG, 1.0)

    def last_breath(self) -> None:
        """Dégâts du pas appliqués, morts pas encore comptés : un héros mortellement touché peut tenir."""
        w = self.w
        if not self.breath.any() or not any("breath" in c for c in self.own):
            return
        for o, u in enumerate(w._hero_units()):
            if u >= 0 and w.hp[u] <= 0 and self.breath[o] and "breath" in self.own[o]:
                self.breath[o] = False
                w.hp[u] = BREATH_HP * w.heroes[o].hp_max
                w.emit_fx({"t": "breath", "owner": o, "x": round(float(w.x[u])), "y": round(float(w.y[u]))})

    def bosses_down(self, n: int) -> None:
        if n and "bounty" in self.team:
            for o in range(len(self.own)):
                self.w.grant_gold(o, BOSS_GOLD * n)

    # --- Messages
    def state(self) -> dict:
        """Commun à tous (`game.augs`) : cartes acquises ; vote en cours (cartes, voix, joueurs attendus)."""
        out = {"own": self.own, "team": self.team}
        if self.vote_offer:
            out["vote"] = {"cards": self.vote_offer, "votes": self.votes, "wait": sorted(self.waiting())}
        return out

    def mods(self, owner: int) -> dict:
        """Ce que les cartes changent aux nombres affichés chez ce commandant (prix, temps, plafond)."""
        return {"reg": LINE_COST if "line" in self.team else 1.0, "def": self.defence_cost(),
                "time": self.reg_time(owner), "regs": self.extra_regs(owner)}
