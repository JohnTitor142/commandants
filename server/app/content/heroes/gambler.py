"""Le Gambler : un joueur de casino en grand chapeau. Mécanique unique : un MARCHÉ de cryptomonnaies fictives où il
achète et revend de l'or en direct (menu dépliable en haut de l'écran), plus quatre sorts de hasard (idées de
l'utilisateur : docs/heroes/idees.md).

Qui juge quoi : ici le SERVEUR décide de tout (« autorité serveur », docs/HEROES_DESIGN.md § 9) : il simule les cours
(marche aléatoire à régimes et sauts, graine = celle de la partie : tests déterministes), exécute achats et ventes
(c'est de l'or) et tire tous les dés. Le client n'est qu'une interface : il affiche les cours reçus (`me.hero.mech`)
et envoie `{"t": "hero_input", "data": {"op": 1 achat / 2 vente, "k": n° de monnaie, "q": or à dépenser (achat)
ou % détenu (vente)}}`.

Sorts : 1 Dé (soigne ou blesse les troupes autour, même alliées) ; 2 Tarot (pioche une carte : le sort PREND
l'effet de la carte et la joue au prochain lancer) ; 3 Duel (défie un autre commandant : un humain peut refuser, une IA
accepte toujours ; le gagnant prend la mise) ; 4 ultime, Quitte ou double (duel de dés à 12 faces contre le plus gros
monstre proche : 12 le tue net, double 12 = les deux meurent).
"""
from __future__ import annotations

import math
import random

from ..mechanics import HeroMechanic
from ..spells import Play, SpellDef
from ..stats import Stat, Stats
from ..talents import SpellBonus, StatBonus, TalentNode
from .base import HeroDef

ASSETS = ("Orcoin", "Gobelium", "Draconex")
START_PRICE = 100.0
STEP = 0.5                  # s entre deux mouvements de cours
FEE = 0.02                  # frais de chaque achat / vente (le marché n'est pas un cadeau)
HISTORY = 60                # points d'historique envoyés au client (un toutes les 2 s)
HISTORY_EVERY = 4           # pas de marché par point d'historique
# régime -> (tendance par pas, volatilité par pas). La tendance est en log : +0,6 % par demi-seconde = gros boom.
REGIMES = {"calme": (0.0, 0.004), "hausse": (0.006, 0.008), "baisse": (-0.006, 0.008), "folie": (0.0, 0.022)}
SWITCH = 1 / 40             # chance par pas de changer de régime (un régime dure ~20 s)
JUMP = 1 / 150              # chance par pas d'un saut brutal (chute ou envolée de 10 à 35 %)
PRICE_MIN, PRICE_MAX = 1.0, 5000.0

DICE_RADIUS = 220.0
DICE_HEAL = (-0.30, -0.20, -0.10, 0.15, 0.30, 0.45)        # part des PV max, selon la face 1..6
CARDS = ("Épée", "Coupe", "Pièce", "Étoile", "Soleil")
CARD_RADIUS = 260.0
CARD_RANGE = 650.0          # px : une carte de zone (PLACED) se pose où l'on veut dans cette portée
PLACED = ("Épée", "Coupe", "Soleil")   # cartes qui agissent sur une zone ; les autres agissent sur le héros
ROLL_TIME = 3.0             # s : durée de l'animation (dé qui roule, carte qui se retourne) ; l'effet tombe à la fin
TAROT_PICK_CD = 0.5         # s APRÈS la révélation de la carte : de quoi la jouer aussitôt
STAKE = (100.0, 15.0)       # mise d'un duel (base, par niveau)
DUEL_RANGE = 160.0          # px : on désigne un commandant en cliquant près de son héros
ULT_RANGE = 650.0           # px : le plus gros monstre à cette distance est défié
ULT_DAMAGE = (0.10, 0.01)   # part des PV max du monstre par point d'écart (base, par niveau)
KILL = 1e7


class Market:
    """Un marché de monnaies fictives. Pur : ne dépend que de sa graine (`random.Random`)."""

    def __init__(self, seed: int) -> None:
        self.rng = random.Random(seed)
        self.price = [START_PRICE] * len(ASSETS)
        self.regime = ["calme"] * len(ASSETS)
        self.history: list[list[float]] = [[round(p, 2)] for p in self.price]
        self.steps = 0
        self.acc = 0.0

    def tick(self, dt: float) -> None:
        self.acc += dt
        while self.acc >= STEP:
            self.acc -= STEP
            self._step()

    def _step(self) -> None:
        self.steps += 1
        r = self.rng
        for i in range(len(ASSETS)):
            if r.random() < SWITCH:
                self.regime[i] = r.choice(list(REGIMES))
            drift, vol = REGIMES[self.regime[i]]
            move = drift + vol * r.gauss(0.0, 1.0)
            if r.random() < JUMP:
                move += math.copysign(math.log(1.0 + r.uniform(0.10, 0.35)), r.choice((-1, 1)))
            self.price[i] = min(PRICE_MAX, max(PRICE_MIN, self.price[i] * math.exp(move)))
            if self.steps % HISTORY_EVERY == 0:
                h = self.history[i]
                h.append(round(self.price[i], 2))
                del h[:-HISTORY]


class GamblerMechanic(HeroMechanic):
    def __init__(self, hero) -> None:
        super().__init__(hero)
        self.market: Market | None = None          # créé au premier pas (il lui faut la graine de la partie)
        self.units = [0.0] * len(ASSETS)           # monnaies détenues
        self.invested = [0.0] * len(ASSETS)        # or dépensé net par monnaie (pour afficher le gain)
        self.card: str | None = None               # carte de tarot piochée, pas encore jouée
        self.rng: random.Random | None = None
        self.last = ""                             # dernier résultat de dé (affichage)
        self.delay = ROLL_TIME                     # 0 : effets immédiats (tests)
        self.pending: list[list] = []              # [secondes restantes, fonction] : effets en attente
        self.busy = 0.0                            # s : une animation de dé / carte est en cours (pas de 2e lancer)

    # ---- hasard
    def _setup(self, world, owner: int) -> None:
        if self.market is None:
            seed = world.s.seed * 7919 + owner * 104729 + 17
            self.market = Market(seed)
            self.rng = random.Random(seed + 1)

    def roll(self, faces: int) -> int:
        assert self.rng is not None
        return self.rng.randint(1, faces)

    # ---- crochets
    def on_tick(self, world, owner: int, dt: float, alive: bool) -> None:
        self._setup(world, owner)
        assert self.market is not None
        self.market.tick(dt)
        self.busy = max(0.0, self.busy - dt)
        if self.pending:
            due = [p for p in self.pending if (p.__setitem__(0, p[0] - dt) or p[0]) <= 0]
            self.pending = [p for p in self.pending if p[0] > 0]
            for _, fn in due:
                fn()

    def _later(self, fn) -> None:
        """Applique `fn` à la fin de l'animation (tout de suite si le délai est nul)."""
        if self.delay <= 0:
            fn()
        else:
            self.pending.append([self.delay, fn])
            self.busy = self.delay

    def on_input(self, world, owner: int, data: dict[str, int]) -> bool:
        self._setup(world, owner)
        assert self.market is not None
        op, k, q = data.get("op", 0), data.get("k", -1), data.get("q", 0)
        if op not in (1, 2) or not 0 <= k < len(ASSETS) or q <= 0:
            return False
        price = self.market.price[k]
        if op == 1:                                           # achat : q = or dépensé (frais déduits des unités)
            spend = min(float(q), world.gold_of(owner))
            if spend < 1 or not world.spend_gold(owner, spend):
                return False
            self.units[k] += spend * (1.0 - FEE) / price
            self.invested[k] += spend
        else:                                                 # vente : q = % des unités détenues
            part = self.units[k] * min(100, q) / 100.0
            if part <= 0:
                return False
            gain = part * price * (1.0 - FEE)
            self.units[k] -= part
            if self.units[k] < 1e-9:
                self.units[k] = 0.0
            self.invested[k] = max(0.0, self.invested[k] * (self.units[k] / (self.units[k] + part)))
            world.grant_gold(owner, gain)
        return True

    def on_cast(self, world, owner: int, sp: SpellDef, play: Play, level: int, x: float = 0.0,
                y: float = 0.0) -> None:
        self._setup(world, owner)
        pos = world.hero_position(owner)
        if pos is None:
            return
        slot = next((i for i, s in enumerate(self.hero.defn.spells) if s.id == sp.id), 0)
        if self.busy > 0 and play.mode in ("dice", "tarot", "ultimate"):     # le dé roule encore : patience
            self.hero.mana = min(self.hero.mana_max, self.hero.mana + sp.mana)
            self.hero.cooldowns[slot] = 0.0
            world.notify(owner, "Patience : le sort précédent n'est pas fini.")
            return
        refund = False
        if play.mode == "dice":
            self._dice(world, owner, sp, play, pos)
        elif play.mode == "tarot":
            self._tarot(world, owner, sp, play, level, pos, slot, (x, y))
        elif play.mode == "duel":
            refund = not self._duel(world, owner, sp, play, level, x, y)
        elif play.mode == "ultimate":
            refund = not self._ultimate(world, owner, play, level, pos)
        if refund:                                            # rien à viser : le sort n'est pas dépensé
            self.hero.mana = min(self.hero.mana_max, self.hero.mana + sp.mana)
            self.hero.cooldowns[slot] = 0.0
            world.notify(owner, "Personne à défier.")

    def state_for_client(self) -> dict:
        m = self.market
        if m is None:
            return {"kind": "gambler", "assets": []}
        return {"kind": "gambler", "card": self.card, "last": self.last, "fee": FEE,
                "assets": [{"name": ASSETS[i], "price": round(m.price[i], 2), "regime": m.regime[i],
                            "units": round(self.units[i], 4), "invested": round(self.invested[i]),
                            "history": m.history[i]} for i in range(len(ASSETS))]}

    def aim(self, sp: SpellDef) -> float | None:
        return CARD_RANGE if sp.id == "gambler_tarot" and self.card in PLACED else None

    # ---- sorts
    def _fx(self, world, owner: int, kind: str, pos, r: float, **extra) -> None:
        world.emit_fx({"t": "fx", "spell": kind, "owner": owner, "x": round(pos[0]), "y": round(pos[1]),
                       "from": [round(pos[0]), round(pos[1])], "r": r, "delay": 0, **extra})

    def _dice(self, world, owner: int, sp: SpellDef, play: Play, pos) -> None:
        face = self.roll(6)
        frac = DICE_HEAL[face - 1] * play.power
        self._fx(world, owner, "gambler_roll", pos, sp.radius, roll=face, faces=6, good=face >= 4, dur=self.delay,
                 delay=self.delay)

        def land() -> None:
            n = world.troops_zone(pos[0], pos[1], sp.radius, frac)
            self.last = f"Dé : {face}"
            world.notify(owner, f"Dé : {face} - {'soigne' if face >= 4 else 'blesse'} {n} soldats.")

        self._later(land)

    def _tarot(self, world, owner: int, sp: SpellDef, play: Play, level: int, pos, slot: int, at) -> None:
        """1er lancer : pioche (rien au sol : la carte n'est révélée qu'au bout de ROLL_TIME). 2e lancer : la carte est
        jouée ; une carte de zone (PLACED) agit au point visé `at` (World.cast l'a ramené à CARD_RANGE), les autres
        sur le héros."""
        if self.card is None:                                 # 1er lancer : on pioche, le sort devient la carte
            drawn = self.rng.choice(CARDS) if self.rng else CARDS[0]
            self.hero.cooldowns[slot] = self.delay + TAROT_PICK_CD
            self._fx(world, owner, "gambler_draw", pos, 0.0, dur=self.delay, delay=self.delay)

            def reveal() -> None:
                self.card = drawn
                world.notify(owner, f"Tarot : {drawn}. Relancez le sort pour la jouer.")

            self._later(reveal)
            return
        card, self.card = self.card, None                     # 2e lancer : on joue la carte, recharge complète
        self.hero.cooldowns[slot] = sp.cooldown
        if card in PLACED:
            pos = at
        self._fx(world, owner, "gambler_card", pos, CARD_RADIUS if card in PLACED else 0.0, card=card,
                 dur=self.delay, delay=self.delay)
        self._later(lambda: self._play_card(world, owner, card, play.power, level, pos))

    def _play_card(self, world, owner: int, card: str, p: float, level: int, pos) -> None:
        if card == "Épée":
            world.zone_damage(owner, pos[0], pos[1], CARD_RADIUS, (160.0 + 20.0 * (level - 1)) * p)
        elif card == "Coupe":
            world.troops_zone(pos[0], pos[1], CARD_RADIUS, 0.35 * p)
        elif card == "Pièce":
            world.grant_gold(owner, (60.0 + 5.0 * (level - 1)) * p)
        elif card == "Étoile":
            self.hero.mana = min(self.hero.mana_max, self.hero.mana + 70.0 * p)
        elif card == "Soleil":
            world.rally_zone(owner, pos[0], pos[1], CARD_RADIUS, 30.0 * p)

    def _duel(self, world, owner: int, sp: SpellDef, play: Play, level: int, x: float, y: float) -> bool:
        """Défie l'autre commandant dont le héros est le plus proche du point visé. False : personne à défier."""
        best, bd = None, DUEL_RANGE
        for o in range(len(world.heroes)):
            u = world.hero_unit(o) if o != owner else -1
            if u >= 0 and (d := math.hypot(world.x[u] - x, world.y[u] - y)) <= bd:
                best, bd = o, d
        if best is None:
            return False
        stake = (STAKE[0] + STAKE[1] * (level - 1)) * play.power
        target = best

        def resolve() -> None:
            amount = min(stake, world.gold_of(owner), world.gold_of(target))
            if amount < 1:
                world.notify(owner, "Duel annulé : pas assez d'or.")
                return
            a, b = self.roll(6), self.roll(6)
            if (pos := world.hero_position(owner)) is not None:      # les deux joueurs voient rouler les dés
                self._fx(world, owner, "gambler_roll", pos, 40.0, roll=a, faces=6, foe=b, foe_owner=target, good=a >= b,
                         dur=self.delay, delay=self.delay)

            def land() -> None:
                winner = owner if a > b else target if b > a else None
                if winner is None:
                    msg = f"Duel : {a} contre {b}, égalité, personne ne paie."
                else:
                    loser = target if winner == owner else owner
                    pay = min(amount, world.gold_of(loser))
                    world.spend_gold(loser, pay)
                    world.grant_gold(winner, pay)
                    msg = f"Duel : {a} contre {b}, {world.human_name(winner)} gagne {round(pay)} or."
                for o in (owner, target):
                    world.notify(o, msg)

            self._later(land)

        world.ask(owner, target, "duel", f"{world.human_name(owner)} vous défie aux dés (mise {round(stake)} or).",
                  resolve)
        return True

    def _ultimate(self, world, owner: int, play: Play, level: int, pos) -> bool:
        m = world.strongest_monster(pos[0], pos[1], ULT_RANGE)
        if m is None:
            return False
        a, b = self.roll(12), self.roll(12)
        mx, my = float(world.x[m]), float(world.y[m])
        base, per_level = ULT_DAMAGE
        self._fx(world, owner, "gambler_roll", (mx, my), 60.0, roll=a, faces=12, foe=b, good=a >= b, dur=self.delay,
                 delay=self.delay)

        def land() -> None:
            target = m
            if self.delay > 0 and (target := world.strongest_monster(mx, my, 120.0)) is None:
                world.notify(owner, "Le monstre défié a disparu.")
                return
            if a == 12:
                world.hit_unit(owner, target, KILL)
            else:
                world.hit_unit(owner, target, max(0, a - b) * (base + per_level * (level - 1)) * play.power
                               * world.unit_max_hp(target))
            if b == 12 and (hu := world.hero_unit(owner)) >= 0:   # le monstre fait 12 aussi : le héros tombe avec lui
                world.hit_unit(owner, hu, KILL)
            self.last = f"Défi : {a} contre {b}"
            world.notify(owner, f"Quitte ou double ! Vous : {a}. Lui : {b}.")

        self._later(land)
        return True


# ---- le héros
def _spell(id: str, name: str, desc: str, mode: str, mana: float, cooldown: float, radius: float, level: int = 1,
           power: float = 1.0, target: str = "none", range: float = 0.0) -> SpellDef:
    return SpellDef(id, name, desc, target, mana, cooldown, radius, range=range, level=level,
                    effects=(Play(mode, power),))


GAMBLER_SPELLS = (
    _spell("gambler_dice", "Dé du hasard",
           "Jette un dé : 1-3 blesse les troupes autour (même alliées), 4-6 les soigne.", "dice", mana=30,
           cooldown=14, radius=DICE_RADIUS),
    _spell("gambler_tarot", "Tarot",
           "Pioche une carte : le sort devient cette carte (épée, coupe, pièce, étoile, soleil) jusqu'à son emploi.",
           "tarot", mana=25, cooldown=20, radius=CARD_RADIUS),
    _spell("gambler_duel", "Duel de dés",
           "Défie un autre commandant (clic sur son héros) : mise de 100 or, le gagnant l'empoche. Un humain peut "
           "refuser, une IA accepte toujours.", "duel", mana=20, cooldown=25, radius=40, target="point", range=900),
    _spell("gambler_ultimate", "Quitte ou double",
           "Défie le plus gros monstre proche à un duel de dés à 12 faces : l'écart fait les dégâts, un 12 tue net, "
           "double 12 : les deux meurent.", "ultimate", mana=100, cooldown=90, radius=ULT_RANGE, level=6),
)

M, L, D = "Marchés", "Chance", "Croupier"
GAMBLER_TALENTS = (
    # Marchés : l'or et la bourse
    TalentNode("pieces", "Poches pleines", "Tarot : la carte Pièce rapporte +20 %.", M, 2,
               (SpellBonus("gambler_tarot", damage=0.20),), ranks=3),
    TalentNode("bourse", "Grosse bourse", "+40 de mana max.", M, 2, (StatBonus(Stat.MANA, flat=40),), ranks=3),
    TalentNode("flair", "Flair", "Duel de dés : +30 % de mise.", M, 5, (SpellBonus("gambler_duel", damage=0.30),),
               ranks=2, requires=("pieces",)),
    TalentNode("souffle", "Sang-froid", "+1,5 mana régénéré par seconde.", M, 9,
               (StatBonus(Stat.MANA_REGEN, flat=1.5),), ranks=2, requires=("bourse",)),
    TalentNode("croupier", "Banquier", "Duel de dés : 5 s de recharge en moins, 5 mana en moins.", M, 13,
               (SpellBonus("gambler_duel", cooldown=-5, mana=-5),), requires=("flair",)),
    TalentNode("jackpot", "Jackpot", "Tarot : +50 % d'effet, 4 s de recharge en moins.", M, 17,
               (SpellBonus("gambler_tarot", damage=0.50, cooldown=-4),), requires=("croupier", "souffle")),
    # Chance : le dé et l'ultime
    TalentNode("des", "Dés pipés", "Dé du hasard : +15 % d'effet.", L, 2, (SpellBonus("gambler_dice", damage=0.15),),
               ranks=3),
    TalentNode("chapeau", "Grand chapeau", "+8 % de PV max.", L, 2, (StatBonus(Stat.HP, mult=0.08),), ranks=3),
    TalentNode("tapis", "Tapis vert", "Dé du hasard : +50 px de zone, 2 s de recharge en moins.", L, 5,
               (SpellBonus("gambler_dice", radius=50, cooldown=-2),), ranks=2, requires=("des",)),
    TalentNode("veine", "Veine", "+6 d'armure.", L, 9, (StatBonus(Stat.ARMOR, flat=6),), ranks=2,
               requires=("chapeau",)),
    TalentNode("banco", "Banco", "Quitte ou double : +40 % de dégâts, 20 mana en moins.", L, 13,
               (SpellBonus("gambler_ultimate", damage=0.40, mana=-20),), requires=("tapis",)),
    TalentNode("destin", "Maître du destin", "Quitte ou double : 25 s de recharge en moins, +40 % de dégâts.", L, 17,
               (SpellBonus("gambler_ultimate", damage=0.40, cooldown=-25),), requires=("banco", "veine")),
    # Croupier : tarot et cartes
    TalentNode("jeu", "Jeu de cartes", "Tarot : +15 % d'effet.", D, 2, (SpellBonus("gambler_tarot", damage=0.15),),
               ranks=3),
    TalentNode("agilite", "Doigts agiles", "+6 % de vitesse de déplacement.", D, 2,
               (StatBonus(Stat.MOVE_SPEED, mult=0.06),), ranks=2),
    TalentNode("tirage", "Tirage rapide", "Tarot : 3 s de recharge en moins.", D, 5,
               (SpellBonus("gambler_tarot", cooldown=-3),), ranks=2, requires=("jeu",)),
    TalentNode("sante", "Bonne santé", "+2 PV régénérés par seconde.", D, 9, (StatBonus(Stat.HP_REGEN, flat=2),),
               ranks=2, requires=("agilite",)),
    TalentNode("quinte", "Quinte flush", "Dé du hasard : +40 % d'effet.", D, 13,
               (SpellBonus("gambler_dice", damage=0.40),), requires=("tirage",)),
    TalentNode("royal", "Main royale", "Tarot : +50 % d'effet, 10 mana en moins.", D, 17,
               (SpellBonus("gambler_tarot", damage=0.50, mana=-10),), requires=("quinte", "sante")),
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
    Stat.MANA_REGEN: (4.0, 0.3),
}), GAMBLER_SPELLS, GAMBLER_TALENTS, desc="Un flambeur : misez sur des marchés fous, jetez les dés, piochez un tarot, "
                                          "défiez un monstre à quitte ou double.", role="Économie / chance",
   mechanic=GamblerMechanic)
