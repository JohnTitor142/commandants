"""Le Gambler : un joueur de casino en grand chapeau. Sa règle : SAVOIR S'ARRÊTER (fiche docs/heroes/FICHES_REWORK.md,
validée le 24/12/2026). Chaque gain peut être remis en jeu ; la malchance donne des JETONS, qui servent à tricher.

Le SERVEUR décide de tout : dés, cartes, cours du marché (`random.Random`, graine de la partie). Le client affiche
`me.hero.mech` et envoie `{"t": "hero_input", "data": {"op": …}}` : 1 achat (k, q or), 2 vente (k, q % détenu),
3 doubler le dé (ou le relancer), 4 défier un commandant (k, q mise).

Sorts :
1 Dés pipés   : un dé roule au point visé, puis explose selon sa face ; pendant DOUBLE_TIME on peut DOUBLER.
2 Piocher     : une carte de plus en main.
3 Abattre     : toute la main au point visé ; plusieurs cartes identiques = combinaison (COMBO).
4 Quitte ou double : dé à 12 faces contre le plus gros monstre proche.
Messages `fx` : `gambler_die` (stage roll / ready / bust / miss / boom), `gambler_hand`, `gambler_roll` (duel, ultime).

LE MARCHÉ : les cours ne suivent aucune tendance visible. Seules les RUMEURS renseignent : une monnaie va monter ou
baisser, et c'est vrai 2 fois sur 3. L'or placé est plafonné (`cap`).
"""
from __future__ import annotations

import math
import random

from ..mechanics import HeroMechanic
from ..spells import Play, SpellDef
from ..stats import Stat, Stats
from ..talents import SpellBonus, StatBonus, TalentNode
from .base import HeroDef

# ---- marché
ASSETS = ("Orcoin", "Gobelium", "Draconex")
START_PRICE = 100.0
STEP = 0.5                  # s entre deux mouvements de cours
FEE = 0.01                  # frais de chaque achat / vente
HISTORY = 60                # points d'historique envoyés au client (un toutes les 2 s)
HISTORY_EVERY = 4           # pas de marché par point d'historique
VOL = 0.007                 # bruit d'un pas (écart-type, en log) : sans tendance, donc sans information
PULL = 0.001                # rappel vers START_PRICE par pas : un cours ne s'écrase pas pour toujours
RUMOR_WAIT = (9.0, 17.0)    # s entre la fin d'une rumeur et la suivante
RUMOR_LEAD = (7.0, 12.0)    # s entre l'annonce et le mouvement : le temps d'acheter
RUMOR_MOVE = 5.0            # s que dure le mouvement
RUMOR_SHOW = 5.0            # s d'affichage du verdict (vraie / fausse)
RUMOR_SIZE = (0.30, 0.52)   # ampleur du mouvement (en log : +35 à +68 %, ou l'inverse)
RUMOR_TRUE = 2 / 3
RUMOR_TRUE_UP = 3 / 4       # talent Initié
CAP = (300.0, 25.0)         # or placé au plus (niveau 1, par niveau)
PRICE_MIN, PRICE_MAX = 1.0, 5000.0

# ---- jetons
CHIPS_MAX = 10
BAD_LUCK = 2                # jetons d'un mauvais tirage
KILLS_PER_CHIP = 15
WAVE_CHIPS = 2              # talent Mise de fond : au début de chaque vague

# ---- dé
ROLL_TIME = 1.0             # s : le dé roule jusqu'au point visé
AGAIN_TIME = 0.8            # s : il est relancé sur place
DOUBLE_TIME = 2.0           # s pour doubler ; sinon il explose
DOUBLES = 2                 # doublements permis (3 avec Tapis)
BUST = 2                    # un doublement est perdu sur 1 ou 2
FACE_HIT = (0.0, 75.0, 100.0, 130.0, 160.0, 210.0)       # dégâts selon la face (1 = raté)
DIE_LEVEL = 0.08            # + par niveau
DIE_HEAL = 0.20             # un 6 soigne les soldats de la zone (part des PV max)
SIDE_DIE = 80.0             # px : talent Dé explosif, où tombe le second dé

# ---- cartes
CARDS = ("Épée", "Coupe", "Bouclier", "Étoile", "Soleil")
JOKER = "Joker"
JOKER_CHANCE = 1 / 8        # talent Joker
HAND = 3                    # cartes en main (4 avec le talent)
COMBO = (1.0, 2.5, 5.0, 8.0)                 # effet total de 1, 2, 3, 4 cartes identiques
SWORD_HIT = (125.0, 13.0)   # dégâts d'une Épée (niveau 1, par niveau)
CUP_HEAL = 0.15             # part des PV max d'une Coupe
STAR_MANA = 30.0            # mana d'une Étoile (et 1 jeton par carte)
SUN_MORALE = 12.0
BUFF_TIME = 6.0             # s : Bouclier et Soleil
SHIELD_TAKEN = (0.75, 0.60, 0.45, 0.35)      # dégâts reçus, selon le nombre de Boucliers
SUN_ATK = (1.15, 1.30, 1.50, 1.70)

# ---- ultime et duel
ULT_RANGE = 650.0           # px : le plus gros monstre à cette distance est défié
ULT_DAMAGE = (0.10, 0.01)   # part des PV max du monstre par point d'écart (base, par niveau)
ULT_CHIPS = 2               # jetons misés au plus, +1 au dé chacun
ULT_CONSOLE = 3             # jetons rendus si on perd
ULT_TIME = 1.8              # s d'animation
KILL = 1e7
DUEL_TIME = 1.8
DUEL_COOLDOWN = 25.0
STAKES = (100, 400)         # mise d'un duel entre commandants

T_REROLL, T_BOOM, T_ALL_IN = "relance", "explosif", "tapis"
T_FOURTH, T_JOKER, T_ROYAL = "quatrieme", "joker", "royale"
T_INSIDER, T_FUND, T_BANK = "initie", "fonds", "banque"


class Market:
    """Un marché de monnaies fictives. Pur : ne dépend que de sa graine (`random.Random`)."""

    def __init__(self, seed: int) -> None:
        self.rng = random.Random(seed)
        self.price = [START_PRICE] * len(ASSETS)
        self.history: list[list[float]] = [[round(p, 2)] for p in self.price]
        self.steps = 0
        self.acc = 0.0
        self.truth = RUMOR_TRUE
        self.wait = 8.0                       # s avant la prochaine rumeur
        self.rumor: dict | None = None        # {k, up, true, lead, move, show, size}

    def tick(self, dt: float) -> None:
        self.acc += dt
        while self.acc >= STEP:
            self.acc -= STEP
            self._step()

    def _step(self) -> None:
        self.steps += 1
        r = self.rng
        push = self._gossip()
        for i, p in enumerate(self.price):
            move = VOL * r.gauss(0.0, 1.0) - PULL * math.log(p / START_PRICE)
            if push and push[0] == i:
                move += push[1]
            self.price[i] = min(PRICE_MAX, max(PRICE_MIN, p * math.exp(move)))
            if self.steps % HISTORY_EVERY == 0:
                h = self.history[i]
                h.append(round(self.price[i], 2))
                del h[:-HISTORY]

    def _gossip(self) -> tuple[int, float] | None:
        """Fait avancer la rumeur ; renvoie (monnaie, mouvement du pas) quand le cours bouge pour de bon."""
        g, r = self.rumor, self.rng
        if g is None:
            self.wait -= STEP
            if self.wait <= 0:
                self.rumor = {"k": r.randrange(len(ASSETS)), "up": r.random() < 0.5, "true": r.random() < self.truth,
                              "lead": r.uniform(*RUMOR_LEAD), "move": RUMOR_MOVE, "show": RUMOR_SHOW,
                              "size": r.uniform(*RUMOR_SIZE)}
            return None
        if g["lead"] > 0:
            g["lead"] -= STEP
            return None
        if g["move"] > 0:
            g["move"] -= STEP
            sign = 1 if g["up"] == g["true"] else -1
            return g["k"], sign * g["size"] * STEP / RUMOR_MOVE
        g["show"] -= STEP
        if g["show"] <= 0:
            self.rumor, self.wait = None, r.uniform(*RUMOR_WAIT)
        return None

    def gossip(self) -> dict | None:
        """La rumeur telle que le joueur la voit : jamais si elle est vraie avant la fin du mouvement."""
        g = self.rumor
        if g is None:
            return None
        done = g["lead"] <= 0 and g["move"] <= 0
        return {"k": g["k"], "up": g["up"], "left": round(max(0.0, g["lead"]), 1), "true": g["true"] if done else None}


def combos(cards: list[str]) -> list[tuple[str, int]]:
    """Main -> [(carte, nombre)], la plus grosse combinaison d'abord. Les jokers rejoignent la plus nombreuse
    (une main de jokers = des Épées)."""
    count = {c: cards.count(c) for c in CARDS if c in cards}
    jokers = cards.count(JOKER)
    if jokers:
        best = max(count, key=lambda c: count[c]) if count else CARDS[0]
        count[best] = count.get(best, 0) + jokers
    return sorted(count.items(), key=lambda kv: -kv[1])


def card_power(card: str, n: int, level: int, p: float = 1.0) -> tuple[float, float]:
    """Effet de `n` cartes identiques abattues ensemble (p = puissance du sort) : (valeur, durée en s ou 0).
    Épée : dégâts ; Coupe : part des PV max ; Bouclier : dégâts reçus x ; Étoile : mana ; Soleil : attaque x."""
    i = min(n, len(COMBO)) - 1
    k = COMBO[i] * p
    if card == "Épée":
        return (SWORD_HIT[0] + SWORD_HIT[1] * (level - 1)) * k, 0.0
    if card == "Coupe":
        return CUP_HEAL * k, 0.0
    if card == "Bouclier":
        return SHIELD_TAKEN[i], BUFF_TIME * p
    if card == "Étoile":
        return STAR_MANA * k, 0.0
    return SUN_ATK[i], BUFF_TIME * p


def card_text(card: str, n: int, level: int, p: float = 1.0) -> str:
    """Ce même effet en quelques mots, écrit sur la carte et sous la main."""
    v, secs = card_power(card, n, level, p)
    if card == "Épée":
        return f"{v:.0f} dégâts"
    if card == "Coupe":
        return f"soin {min(100, v * 100):.0f} %"
    if card == "Bouclier":
        return f"-{(1 - v) * 100:.0f} % reçus, {secs:.0f} s"
    if card == "Étoile":
        return f"+{v:.0f} mana, +{n} jeton{'s' * (n > 1)}"
    return f"+{(v - 1) * 100:.0f} % attaque, {secs:.0f} s"


class GamblerMechanic(HeroMechanic):
    counts_kills = True

    def __init__(self, hero) -> None:
        super().__init__(hero)
        self.market: Market | None = None          # créé au premier pas (il lui faut la graine de la partie)
        self.units = [0.0] * len(ASSETS)           # monnaies détenues
        self.invested = [0.0] * len(ASSETS)        # or dépensé net par monnaie (gain affiché, plafond)
        self.rng: random.Random | None = None
        self.chips = 0
        self.tally = 0                             # tués depuis le dernier jeton
        self.hand: list[str] = []
        self.die: dict | None = None               # le dé en jeu : stage (roll, ready, bust), t = s restantes, …
        self.duel_cd = 0.0
        self.pending: list[list] = []              # [secondes restantes, fonction] : effets en attente
        self.wave = 0

    # ---- outils
    def _setup(self, world, owner: int) -> None:
        if self.market is None:
            seed = world.s.seed * 7919 + owner * 104729 + 17
            self.market = Market(seed)
            self.rng = random.Random(seed + 1)

    def has(self, talent: str) -> bool:
        return self.hero.ranks.get(talent, 0) > 0

    def roll(self, faces: int) -> int:
        assert self.rng is not None
        return self.rng.randint(1, faces)

    def earn(self, n: int) -> None:
        self.chips = min(CHIPS_MAX, self.chips + n)

    def _slot(self, sp_id: str) -> int:
        return next(i for i, s in enumerate(self.hero.defn.spells) if s.id == sp_id)

    @property
    def hand_max(self) -> int:
        return HAND + self.has(T_FOURTH)

    @property
    def cap(self) -> float:
        return CAP[0] + CAP[1] * (self.hero.level - 1)

    # ---- crochets
    def on_tick(self, world, owner: int, dt: float, alive: bool) -> None:
        self._setup(world, owner)
        assert self.market is not None
        self.market.truth = RUMOR_TRUE_UP if self.has(T_INSIDER) else RUMOR_TRUE
        self.market.tick(dt)
        self.duel_cd = max(0.0, self.duel_cd - dt)
        if world.wave > self.wave:
            self.wave = world.wave
            if self.has(T_FUND):
                self.earn(WAVE_CHIPS)
        if self.pending:
            for p in self.pending:
                p[0] -= dt
            due = [p for p in self.pending if p[0] <= 0]
            self.pending = [p for p in self.pending if p[0] > 0]
            for _, fn in due:
                fn()
        if self.die is not None:
            self.die["t"] -= dt
            if self.die["t"] <= 0:
                self._advance(world, owner)

    def on_kills(self, world, owner: int, units) -> None:
        self.tally += len(units)
        self.earn(self.tally // KILLS_PER_CHIP)
        self.tally %= KILLS_PER_CHIP

    def on_input(self, world, owner: int, data: dict[str, int]) -> bool:
        self._setup(world, owner)
        op, k, q = data.get("op", 0), data.get("k", -1), data.get("q", 0)
        if op in (1, 2):
            return self._trade(world, owner, op, k, q)
        if op == 3:
            return self._double(world, owner)
        if op == 4:
            return self._duel(world, owner, k, q)
        return False

    def refuses(self, sp: SpellDef) -> bool:
        if sp.id == "gambler_dice":
            return self.die is not None
        if sp.id == "gambler_draw":
            return len(self.hand) >= self.hand_max and self.chips < 1
        return sp.id == "gambler_play" and not self.hand

    def pick(self, world, owner: int, sp: SpellDef, x: float, y: float, reg: int | None) -> bool:
        if sp.id != "gambler_ultimate" or world.strongest_monster(x, y, ULT_RANGE) is not None:
            return True
        world.notify(owner, "Personne à défier.")
        return False

    def on_cast(self, world, owner: int, sp: SpellDef, play: Play, level: int, x: float = 0.0,
                y: float = 0.0) -> None:
        self._setup(world, owner)
        if play.mode == "dice":
            self._throw(world, owner, sp, play, level, x, y)
        elif play.mode == "draw":
            self._draw()
        elif play.mode == "play":
            self._play(world, owner, sp, play, level, x, y)
        elif play.mode == "ultimate":
            self._ultimate(world, owner, play, level, x, y)

    def state_for_client(self) -> dict:
        m = self.market
        out = {"kind": "gambler", "assets": [], "chips": self.chips, "chips_max": CHIPS_MAX, "hand": list(self.hand),
               "hand_max": self.hand_max, "dying": self.die is not None, "cards": self._card_texts()}
        if m is None:
            return out
        return out | {
            "fee": FEE, "cap": round(self.cap), "placed": round(sum(self.invested)), "rumor": m.gossip(),
            "truth": round(m.truth, 2), "duel": round(self.duel_cd, 1), "stakes": list(STAKES),
            "assets": [{"name": ASSETS[i], "price": round(m.price[i], 2), "units": round(self.units[i], 4),
                        "invested": round(self.invested[i]), "history": m.history[i]} for i in range(len(ASSETS))]}

    def _card_texts(self) -> dict[str, list[str]]:
        """Pour chaque carte : son effet seule, en paire, en brelan (et en carré), au niveau et aux talents actuels."""
        sp = self.hero.spells[self._slot("gambler_play")]
        p = next(e.power for e in sp.effects if isinstance(e, Play))
        return {c: [card_text(c, n, self.hero.level, p) for n in range(1, self.hand_max + 1)] for c in CARDS}

    # ---- marché
    def _trade(self, world, owner: int, op: int, k: int, q: int) -> bool:
        assert self.market is not None
        if not 0 <= k < len(ASSETS) or q <= 0:
            return False
        price = self.market.price[k]
        if op == 1:                                           # achat : q = or dépensé, frais compris
            spend = min(float(q), world.gold_of(owner), self.cap - sum(self.invested))
            if spend < 1 or not world.spend_gold(owner, spend):
                return False
            self.units[k] += spend * (1.0 - FEE) / price
            self.invested[k] += spend
            return True
        left = 1.0 - min(100, q) / 100.0                      # vente : q = % des unités détenues
        part = self.units[k] * (1.0 - left)
        if part <= 0:
            return False
        self.units[k] *= left
        self.invested[k] *= left
        world.grant_gold(owner, part * price * (1.0 - FEE))
        return True

    # ---- sorts
    def _fx(self, world, owner: int, kind: str, x: float, y: float, r: float, **extra) -> None:
        pos = world.hero_position(owner) or (x, y)
        world.emit_fx({"t": "fx", "spell": kind, "owner": owner, "x": round(x), "y": round(y),
                       "from": [round(pos[0]), round(pos[1])], "r": round(r), "delay": 0, **extra})

    def _die_fx(self, world, owner: int, stage: str, dur: float = 0.0, **extra) -> None:
        d = self.die
        assert d is not None
        self._fx(world, owner, "gambler_die", d["x"], d["y"], d["r"], stage=stage, face=d["face"], n=d["n"], dur=dur,
                 **extra)

    def _throw(self, world, owner: int, sp: SpellDef, play: Play, level: int, x: float, y: float) -> None:
        self.die = {"x": x, "y": y, "r": sp.radius, "cd": sp.cooldown, "n": 0, "face": self.roll(6), "luck": 0,
                    "unit": play.power * (1.0 + DIE_LEVEL * (level - 1)), "stage": "roll", "t": ROLL_TIME}
        self._die_fx(world, owner, "roll", ROLL_TIME)

    def _advance(self, world, owner: int) -> None:
        """Le temps du dé est écoulé : il s'arrête, il explose, ou il est perdu."""
        d = self.die
        assert d is not None
        if d["stage"] == "roll":
            if d["face"] == 1:                                # raté : rien, mais la malchance paie
                self.earn(BAD_LUCK)
                self._die_fx(world, owner, "miss")
                self.die = None
            else:
                self._settle(world, owner)
        elif d["stage"] == "again":
            if d["luck"] > BUST:
                d["n"] += 1
                self._settle(world, owner)
            elif self.has(T_REROLL) and self.chips > 0:       # Dé relancé : un jeton pour retenter
                d["stage"], d["t"] = "bust", DOUBLE_TIME
                self._die_fx(world, owner, "save", DOUBLE_TIME, luck=d["luck"])
            else:
                self._bust(world, owner)
        elif d["stage"] == "bust":
            self._bust(world, owner)
        else:
            self._boom(world, owner)

    def _settle(self, world, owner: int) -> None:
        d = self.die
        assert d is not None
        if d["n"] >= DOUBLES + self.has(T_ALL_IN):
            self._boom(world, owner)
            return
        d["stage"], d["t"] = "ready", DOUBLE_TIME
        self._die_fx(world, owner, "ready", DOUBLE_TIME)

    def _double(self, world, owner: int) -> bool:
        """Le joueur remet son dé en jeu (ou paie un jeton pour rattraper un doublement perdu)."""
        d = self.die
        if d is None or d["stage"] not in ("ready", "bust"):
            return False
        if d["stage"] == "bust":
            self.chips -= 1
        d["luck"], d["stage"], d["t"] = self.roll(6), "again", AGAIN_TIME
        self._die_fx(world, owner, "again", AGAIN_TIME, luck=d["luck"])
        return True

    def _bust(self, world, owner: int) -> None:
        """Doublement perdu : plus d'explosion, recharge deux fois plus longue, mais des jetons."""
        d = self.die
        assert d is not None
        self.earn(BAD_LUCK)
        slot = self._slot("gambler_dice")
        self.hero.cooldowns[slot] += d["cd"]
        self._die_fx(world, owner, "bust", luck=d["luck"])
        self.die = None

    def _boom(self, world, owner: int) -> None:
        d = self.die
        assert d is not None
        mult = 2 ** d["n"]
        self._die_fx(world, owner, "boom")
        self._explode(world, owner, d["x"], d["y"], d["r"], d["face"], d["unit"] * mult)
        self.die = None
        if d["face"] == 6 and self.has(T_BOOM):               # Dé explosif : un second dé gratuit, juste à côté
            assert self.rng is not None
            a = self.rng.uniform(0, 2 * math.pi)
            x = min(max(d["x"] + SIDE_DIE * math.cos(a), 0.0), world.w - 1.0)
            y = min(max(d["y"] + SIDE_DIE * math.sin(a), 0.0), world.h - 1.0)
            face = self.roll(6)
            self._fx(world, owner, "gambler_die", x, y, d["r"], stage="roll", face=face, n=d["n"], dur=ROLL_TIME,
                     side=1)

            def second() -> None:
                self._fx(world, owner, "gambler_die", x, y, d["r"], stage="boom" if face > 1 else "miss", face=face,
                         n=d["n"], dur=0, side=1)
                self._explode(world, owner, x, y, d["r"], face, d["unit"] * mult)

            self.pending.append([ROLL_TIME, second])

    def _explode(self, world, owner: int, x: float, y: float, r: float, face: int, unit: float) -> None:
        if FACE_HIT[face - 1] > 0:
            world.zone_damage(owner, x, y, r, FACE_HIT[face - 1] * unit)
        if face == 6:
            world.troops_zone(owner, x, y, r, DIE_HEAL)

    def _draw(self) -> None:
        assert self.rng is not None
        if len(self.hand) >= self.hand_max:                   # main pleine : un jeton remplace la plus ancienne
            self.chips -= 1
            self.hand.pop(0)
        joker = self.has(T_JOKER) and self.rng.random() < JOKER_CHANCE
        self.hand.append(JOKER if joker else self.rng.choice(CARDS))

    def _play(self, world, owner: int, sp: SpellDef, play: Play, level: int, x: float, y: float) -> None:
        sets, cards = combos(self.hand), self.hand
        self.hand = []
        p, r = play.power, sp.radius
        self._fx(world, owner, "gambler_hand", x, y, r, cards=cards, sets=[list(s) for s in sets])
        regs = world.regs_in_zone(x, y, r)
        for card, n in sets:
            v, secs = card_power(card, n, level, p)
            if card == "Épée":
                world.zone_damage(owner, x, y, r, v)
            elif card == "Coupe":
                world.troops_zone(owner, x, y, r, v)
            elif card == "Bouclier":
                for g in regs:
                    world.aid_reg(int(g), "gambler_shield", secs, taken=v)
            elif card == "Étoile":
                self.hero.mana = min(self.hero.mana_max, self.hero.mana + v)
                self.earn(n)
            else:
                world.rally_zone(owner, x, y, r, SUN_MORALE * COMBO[min(n, len(COMBO)) - 1] * p)
                for g in regs:
                    world.aid_reg(int(g), "gambler_sun", secs, atk=v)
        if sets[0][1] >= 3 and self.has(T_ROYAL):
            self.hero.cooldowns[self._slot(sp.id)] *= 0.5

    def _ultimate(self, world, owner: int, play: Play, level: int, x: float, y: float) -> None:
        m = world.strongest_monster(x, y, ULT_RANGE)
        if m is None:
            return
        a, b = self.roll(12), self.roll(12)
        bet = min(ULT_CHIPS, self.chips)
        self.chips -= bet
        mx, my = float(world.x[m]), float(world.y[m])
        kind = int(world.kind[m])
        self._fx(world, owner, "gambler_roll", mx, my, 60.0, roll=a, bonus=bet, faces=12, foe=b,
                 good=a + bet > b or a == 12, dur=ULT_TIME, delay=ULT_TIME)

        def land() -> None:
            target = m
            if not world.alive[m] or world.team[m] != 1 or world.kind[m] != kind:      # mort entre-temps : son voisin
                target = world.strongest_monster(mx, my, 200.0)
                if target is None:
                    world.notify(owner, "Le monstre défié a disparu.")
                    return
            base, per_level = ULT_DAMAGE
            dmg = KILL if a == 12 else (max(0, a + bet - b) * (base + per_level * (level - 1)) * play.power
                                        * world.unit_max_hp(target))
            if dmg > 0:
                world.hit_unit(owner, target, dmg, raw=True)
                if self.has(T_BANK) and world.hp[target] <= dmg * world.u_taken[target]:
                    self.hero.cooldowns[self._slot("gambler_ultimate")] *= 0.5
            else:
                self.earn(ULT_CONSOLE)
            if a == b == 12 and (hu := world.hero_unit(owner)) >= 0:      # double 12 : ils tombent tous les deux
                world.hit_unit(owner, hu, KILL, raw=True)
            end = " : mort nette !" if a == 12 else f" : perdu, +{ULT_CONSOLE} jetons." if dmg <= 0 else "."
            world.notify(owner, f"Quitte ou double : {a}{f' + {bet}' if bet else ''} contre {b}{end}")

        self.pending.append([ULT_TIME, land])

    # ---- duel entre commandants (bouton du marché)
    def _duel(self, world, owner: int, target: int, stake: int) -> bool:
        if (target == owner or not 0 <= target < len(world.heroes) or self.duel_cd > 0
                or not STAKES[0] <= stake <= STAKES[1]):
            return False
        if min(world.gold_of(owner), world.gold_of(target)) < 1:
            world.notify(owner, "Duel impossible : l'un de vous deux n'a plus d'or.")
            return False

        def resolve() -> None:
            pay = min(float(stake), world.gold_of(owner), world.gold_of(target))
            for o in (owner, target):                         # mises bloquées : on ne dépense plus cet or entre-temps
                world.spend_gold(o, pay)
            a, b = self.roll(6), self.roll(6)
            x, y = world.hero_position(owner) or (world.bx, world.by)
            self._fx(world, owner, "gambler_roll", x, y, 40.0, roll=a, faces=6, foe=b, foe_owner=target, good=a >= b,
                     dur=DUEL_TIME, delay=DUEL_TIME)

            def land() -> None:
                if a == b:
                    world.refund_gold(owner, pay)
                    world.refund_gold(target, pay)
                    msg = f"Duel : {a} contre {b}, égalité, personne ne paie."
                else:
                    winner = owner if a > b else target
                    world.refund_gold(winner, pay)
                    world.grant_gold(winner, pay)
                    msg = f"Duel : {a} contre {b}, {world.human_name(winner)} gagne {round(pay)} or."
                for o in (owner, target):
                    world.notify(o, msg)

            self.pending.append([DUEL_TIME, land])

        if not world.ask(owner, target, "duel",
                         f"{world.human_name(owner)} vous défie aux dés (mise {stake} or).", resolve):
            return False
        self.duel_cd = DUEL_COOLDOWN
        return True


# ---- le héros
def _spell(id: str, name: str, desc: str, mode: str, mana: float, cooldown: float, radius: float, level: int = 1,
           target: str = "point", range: float = 0.0) -> SpellDef:
    return SpellDef(id, name, desc, target, mana, cooldown, radius, range=range, level=level, effects=(Play(mode),))


GAMBLER_SPELLS = (
    _spell("gambler_dice", "Dés pipés",
           "Lance un dé qui explose au point visé : plus la face est haute, plus il frappe fort (1 = raté, "
           "6 = soigne aussi vos soldats). Rappuyez dans les 2 s pour doubler : sur 1 ou 2, tout est perdu "
           "et la recharge double. Deux fois au plus.", "dice", mana=30, cooldown=8, radius=78, range=620),
    _spell("gambler_draw", "Piocher",
           "Ajoute une carte à votre main, 3 au plus. Main pleine : un jeton remplace la plus ancienne.", "draw",
           mana=8, cooldown=3, radius=40, target="none"),
    _spell("gambler_play", "Abattre",
           "Joue toute votre main au point visé. Épée : dégâts ; Coupe : soin ; Bouclier : protection ; Étoile : mana "
           "et jeton ; Soleil : moral et attaque. Paire : effet x 2,5 ; brelan : x 5.", "play", mana=20, cooldown=6,
           radius=130, range=650),
    _spell("gambler_ultimate", "Quitte ou double",
           "Défie le plus gros monstre proche aux dés à 12 faces : l'écart fait les dégâts, un 12 le tue net, "
           "double 12 vous tue aussi. Mise jusqu'à 2 jetons, +1 chacun ; perdu, 3 jetons rendus.", "ultimate",
           mana=100, cooldown=90, radius=ULT_RANGE, level=6, target="none"),
)

D, C, K = "Dés", "Cartes", "Casino"
GAMBLER_TALENTS = (
    TalentNode("ivoire", "Dés d'ivoire", "Dés pipés : +12 % de dégâts.", D, 2,
               (SpellBonus("gambler_dice", damage=0.12),),
               ranks=3),
    TalentNode("chapeau", "Grand chapeau", "+8 % de PV max.", D, 2, (StatBonus(Stat.HP, mult=0.08),), ranks=3),
    TalentNode(T_REROLL, "Dé relancé", "Un doublement raté peut être relancé pour 1 jeton ; +5 % de dégâts.", D, 5,
               (SpellBonus("gambler_dice", damage=0.05),), requires=("ivoire",)),
    TalentNode("feutre", "Tapis vert", "Dés pipés : +10 px de zone, 1 s de recharge en moins.", D, 9,
               (SpellBonus("gambler_dice", radius=10, cooldown=-1),), ranks=2, requires=("ivoire",)),
    TalentNode(T_BOOM, "Dé explosif", "Dés pipés : un 6 lance un second dé gratuit à côté ; +10 % de dégâts.", D, 13,
               (SpellBonus("gambler_dice", damage=0.10),), requires=(T_REROLL,)),
    TalentNode(T_ALL_IN, "Tapis", "Dés pipés : un troisième doublement est permis ; +25 % de dégâts.", D, 17,
               (SpellBonus("gambler_dice", damage=0.25),), requires=(T_BOOM, "feutre")),

    TalentNode("jeu", "Cartes biseautées", "Abattre : +12 % d'effet.", C, 2, (SpellBonus("gambler_play", damage=0.12),),
               ranks=3),
    TalentNode("agilite", "Doigts agiles", "+6 % de vitesse de déplacement.", C, 2,
               (StatBonus(Stat.MOVE_SPEED, mult=0.06),),
               ranks=2),
    TalentNode(T_FOURTH, "Quatrième carte", "Une carte de plus en main ; un carré vaut x 8 ; +5 % d'effet.", C, 5,
               (SpellBonus("gambler_play", damage=0.05),), requires=("jeu",)),
    TalentNode("tirage", "Tirage rapide", "Piocher : 0,5 s de recharge et 2 mana en moins ; Abattre : +15 px de zone.",
               C, 9,
               (SpellBonus("gambler_draw", cooldown=-0.5, mana=-2), SpellBonus("gambler_play", radius=15)), ranks=2,
               requires=("jeu",)),
    TalentNode(T_JOKER, "Joker", "Une pioche sur 8 donne un joker, qui complète votre meilleure combinaison ; "
               "+10 % d'effet.",
               C, 13, (SpellBonus("gambler_play", damage=0.10),), requires=(T_FOURTH,)),
    TalentNode(T_ROYAL, "Main royale", "Abattre un brelan ou mieux : recharge deux fois plus courte ; +25 % d'effet.",
               C, 17,
               (SpellBonus("gambler_play", damage=0.25),), requires=(T_JOKER, "tirage")),

    TalentNode("bourse", "Grosse bourse", "+40 de mana max.", K, 2, (StatBonus(Stat.MANA, flat=40),), ranks=3),
    TalentNode("veine", "Veine", "+6 d'armure.", K, 2, (StatBonus(Stat.ARMOR, flat=6),), ranks=3),
    TalentNode(T_INSIDER, "Initié", "Les rumeurs du marché sont vraies 3 fois sur 4 ; +1 mana régénéré par seconde.",
               K, 5,
               (StatBonus(Stat.MANA_REGEN, flat=1.0),), requires=("bourse",)),
    TalentNode("sangfroid", "Sang-froid", "+1,5 mana régénéré par seconde.", K, 9,
               (StatBonus(Stat.MANA_REGEN, flat=1.5),),
               ranks=2, requires=("bourse",)),
    TalentNode(T_FUND, "Mise de fond", "+2 jetons au début de chaque vague ; Quitte ou double : 20 mana en moins.",
               K, 13,
               (SpellBonus("gambler_ultimate", mana=-20),), requires=(T_INSIDER,)),
    TalentNode(T_BANK, "La banque gagne", "Quitte ou double : +40 % de dégâts ; tuer le monstre défié le "
               "recharge à moitié.",
               K, 17, (SpellBonus("gambler_ultimate", damage=0.40),), requires=(T_FUND, "sangfroid")),
)

GAMBLER = HeroDef("gambler", "Gambler", Stats({
    Stat.HP: (850.0, 55.0),
    Stat.HP_REGEN: (2.0, 0.3),
    Stat.ATTACK: (24.0, 2.0),
    Stat.ARMOR: (8.0, 1.5),
    Stat.MOVE_SPEED: 98.0,
    Stat.RANGE: 26.0,
    Stat.ATTACK_SPEED: 1.0,
    Stat.CRIT_DAMAGE: 1.5,
    Stat.MANA: (240.0, 12.0),
    Stat.MANA_REGEN: (6.0, 0.4),
}), GAMBLER_SPELLS, GAMBLER_TALENTS, desc="Un flambeur : doublez vos dés, montez une main de cartes, écoutez les "
                                          "rumeurs du marché, et "
                                          "défiez un monstre à quitte ou double.", role="Dégâts / chance",
   mechanic=GamblerMechanic)
