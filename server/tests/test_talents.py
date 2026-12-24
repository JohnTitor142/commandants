"""Talents des héros (étape H5) : données valides, règles d'achat (points, niveau, prérequis, rangs), effets sur les
statistiques et les sorts, achat automatique des héros IA, message `talent`."""
from __future__ import annotations

import pytest

from app.content.heroes import XP_LEVELS
from app.content.stats import Stat
from app.content.talents import (
    SpellBonus,
    StatBonus,
    TalentNode,
    validate,
)
from app.hero import Hero
from app.models import client_msg
from app.sim import PHASE_LOBBY, Settings, World
from tests.classic_hero import CLASSIC, CLASSIC_AI_ORDER, CLASSIC_SPELLS, CLASSIC_TALENTS, classic
from tests.test_hero import hero_unit, quiet

WHIRL, RALLY, LEAP, SMITE = range(4)


def at_level(level: int) -> Hero:
    h = Hero(0, CLASSIC)
    h.gain_xp(XP_LEVELS[level - 1])
    return h


def test_talent_data_is_valid_and_offers_a_real_choice():
    assert validate(CLASSIC_TALENTS, {s.id for s in CLASSIC_SPELLS}, CLASSIC_AI_ORDER) == []
    assert CLASSIC.talents == CLASSIC_TALENTS
    assert sum(n.ranks for n in CLASSIC_TALENTS) > 20                # plus de rangs que de points : il faut choisir
    assert {n.branch for n in CLASSIC_TALENTS} == {"Guerrier", "Chef", "Arcanes"}


def test_validation_catches_design_errors():
    ok = TalentNode("a", "A", "", "X", 2, (StatBonus(Stat.ARMOR, flat=1),))
    bad = [
        (ok, ok),                                                                     # doublon
        (TalentNode("b", "B", "", "X", 2, (StatBonus(Stat.ARMOR, flat=1),), requires=("a",)), ok),   # déclaré après
        (TalentNode("c", "C", "", "X", 2, (SpellBonus("nope", damage=1),)),),         # sort inconnu
        (TalentNode("d", "D", "", "X", 2, ()),),                                      # aucun effet
        (TalentNode("e", "E", "", "X", 9, (StatBonus(Stat.HP, flat=1),)),
         TalentNode("f", "F", "", "X", 5, (StatBonus(Stat.HP, flat=1),), requires=("e",))),   # prérequis plus tardif
        (TalentNode("G-1", "G", "", "X", 2, (StatBonus(Stat.HP, flat=1),)),),         # identifiant invalide
    ]
    for nodes in bad:
        assert validate(nodes, {"whirl"}), nodes
    assert validate((ok,), set(), ("zzz",))


def test_points_level_prerequisites_and_max_rank():
    h = Hero(0, CLASSIC)
    assert h.points == 0 and not h.learn("force")                   # niveau 1 : aucun point
    h = at_level(5)
    assert h.points == 4
    assert not h.learn("tourbillon")                                # prérequis « force » pas appris
    assert not h.learn("vigueur")                                   # niveau 9 requis
    assert not h.learn("inconnu")
    assert h.learn("force") and h.learn("tourbillon")
    assert h.learn("force") and h.learn("force")
    assert h.points == 0 and h.ranks == {"force": 3, "tourbillon": 1}
    h.points = 5
    assert not h.learn("force")                                     # rang maximal (3)


def test_stat_talents_go_through_the_resolver():
    h = at_level(10)
    atk, armor, mana = h.stat(Stat.ATTACK), h.stat(Stat.ARMOR), h.mana
    h.learn("force")
    h.learn("force")
    assert h.stat(Stat.ATTACK) == pytest.approx(atk * 1.16)
    h.learn("cuir")
    assert h.stat(Stat.ARMOR) == pytest.approx(armor + 6)
    h.learn("reserve")
    assert h.mana_max == pytest.approx(200 + 10 * 9 + 40) and h.mana == pytest.approx(mana + 40)
    h.learn("source")
    h.learn("concentration")
    assert h.stat(Stat.COOLDOWN_REDUCTION) == pytest.approx(0.08)
    assert h.private_state()["stats"]["cdr"] == pytest.approx(0.1, abs=0.05)
    gain = h.stat(Stat.ATTACK)
    h.gain_xp(XP_LEVELS[10] - h.xp)                                 # un niveau de plus : le bonus suit la base
    assert h.stat(Stat.ATTACK) == pytest.approx((gain / 1.16 + 2.5) * 1.16)


def test_spell_talents_change_the_spells():
    h = at_level(17)
    h.points = 20
    for t in ("force", "tourbillon", "tourbillon", "voix", "soins", "foudre", "orage"):
        assert h.learn(t), t
    whirl, rally, smite = h.spells[WHIRL], h.spells[RALLY], h.spells[SMITE]
    assert whirl.radius == 90 + 40 and whirl.effects[0].amount == 70 + 40
    assert rally.radius == 260 + 40 and rally.effects[0].morale == 35 + 10
    assert rally.effects[0].heal == pytest.approx(0.35) and rally.cooldown == 18
    assert smite.cooldown == 40 and smite.mana == 80 and smite.radius == 165
    assert CLASSIC.spells[WHIRL].radius == 90                         # les données d'origine ne bougent pas
    me = h.private_state()
    assert me["spells"][WHIRL]["radius"] == 130 and me["talents"]["tourbillon"] == 2 and me["hero"] == "classic"


def test_world_applies_hp_talents_and_refuses_outside_the_game():
    w = quiet()
    o = w.claim_commander("Alice")
    classic(w, o)
    w.grant_xp(o, XP_LEVELS[8])                                     # niveau 9
    assert w.heroes[o].points == 8 and w.heroes[o].ranks == {}      # un joueur choisit lui-même
    u = hero_unit(w, o)
    hp, top = w.hp[u], w.heroes[o].hp_max
    w.heroes[o].learn("cuir")
    assert w.learn_talent(o, "vigueur")
    assert w.heroes[o].hp_max == pytest.approx(top * 1.1)
    assert w.hp[u] == pytest.approx(min(w.heroes[o].hp_max, hp + top * 0.1))
    assert not w.learn_talent(o, "colosse") and not w.learn_talent(9, "force")
    lobby = World(Settings(lobby=True))
    a = lobby.claim_commander("Bob")
    lobby.heroes[a].points = 1
    assert lobby.phase == PHASE_LOBBY and not lobby.learn_talent(a, "force")


def test_ai_heroes_spend_their_points_by_themselves():
    w = quiet()
    classic(w, 2)
    w.grant_xp(2, XP_LEVELS[20])                                    # niveau 21 d'un coup
    h = w.heroes[2]
    assert h.points == 0 and sum(h.ranks.values()) == 20
    assert h.ranks["cuir"] == 3 and "colosse" in h.ranks            # l'ordre de l'IA, jusqu'au talent ultime
    assert w.static_info()["talents"]["socle"][0]["id"] == "cuir"


def test_talent_message_is_validated():
    assert client_msg.validate_python({"t": "talent", "node": "force"}).node == "force"
    for bad in ("", "Force", "../x", "x" * 40):
        with pytest.raises(ValueError):
            client_msg.validate_python({"t": "talent", "node": bad})
