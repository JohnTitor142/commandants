"""Casernes par faction (23/12/2026, content/halls.py) : plusieurs types par bâtiment, niveaux T1 à T3 débloqués par
l'amélioration, IA."""
import math
import struct
from pathlib import Path

import numpy as np
import pytest

from app import sim
from app.content import halls
from app.content.buildings import BARRACKS
from app.content.halls import HALLS, TIER_COST, TIER_TIME
from app.content.units import REG_COST, UNITS
from app.models import UpgradeMsg, client_msg

DT = 1 / sim.TICK_RATE
CASERNE, ARCHERIE = 0, 1


def world(humans=(0, 1, 2, 3), gold=5000.0, **kw):
    w = sim.World(sim.Settings(monsters=0, waves=0, prebuilt=False, **kw))
    w.humans = {o: f"j{o}" for o in humans}
    w.gold[:] = gold
    return w


def hall(w, h, owner=0, tier=1, slot=0):
    x, y, _, _ = w.barracks[owner * sim.HALL_SPOTS + slot]
    b = w._add_building(BARRACKS, owner, x, y, h, done=True)
    w.b_tier[b] = tier
    return b


def run(w, secs):
    for _ in range(round(secs * sim.TICK_RATE)):
        w.step(DT)


def test_every_troop_is_unlocked_once_by_its_faction():
    rosters = {f: {UNITS[k].id for k in d["roster"]} for f, d in sim.FACTIONS.items()}
    assert halls.validate(rosters) == []
    assert all(len(d["halls"]) == sim.HALL_SPOTS for d in sim.FACTIONS.values())
    bad = (halls.HallDef("x", "X", "royaume", ("spear", "spear")),)
    assert halls.validate({"royaume": {"spear"}}, bad)


def test_every_faction_can_hit_fliers_from_tier_one():
    melee_only = (halls.HallDef("x", "X", "royaume", ("spear", "archer")),)      # le tir n'arrive qu'au niveau 2
    assert any("volants" in e for e in halls.validate({"royaume": {"spear", "archer"}}, melee_only))
    for d in sim.FACTIONS.values():
        first = [HALLS[h].tiers[0] for h in d["halls"]]
        assert any(u.id in first and u.reach >= 60 for u in UNITS)


def test_each_upgrade_unlocks_one_more_troop():
    w = world()
    b = hall(w, CASERNE)
    for tier in (1, 2, 3):
        assert w.b_tier[b] == tier
        got = [w.recruit(0, k, b) for k in (sim.SPEAR, sim.SWORD, sim.KNIGHT)]
        assert got == [True] * tier + [False] * (3 - tier)            # les précédents restent disponibles
        w.b_queue[b].clear()
        if tier < 3:
            g = w.gold[0]
            assert w.upgrade(0, b) and w.gold[0] == g - TIER_COST[tier]
            run(w, TIER_TIME[tier] - 0.2)
            assert w.b_tier[b] == tier
            run(w, 0.3)
    assert not w.upgrade(0, b) and "maximal" in w.can_upgrade(0, b)
    assert any("Cavaliers" in m.get("text", "") for m in [{"text": m["text"].title()} for _, m in w.private_out])


def test_a_short_hall_stops_at_its_last_troop(monkeypatch):
    monkeypatch.setattr(sim, "HALL_TIERS", (sim.HALL_TIERS[0], sim.HALL_TIERS[1][:2], *sim.HALL_TIERS[2:]))
    w = world()
    b = hall(w, 1)                                                    # archerie réduite à deux types
    w.b_tier[b] = 1
    assert w.can_upgrade(0, b) is None
    w.b_tier[b] = 2
    assert w.can_upgrade(0, b) is not None and w.recruit(0, sim.MAGE)


def test_upgrade_is_refused_for_others_sites_poor_or_twice():
    w = world()
    b = hall(w, CASERNE)
    assert not w.upgrade(1, b) and not w.upgrade(0, -1) and not w.upgrade(0, 99999) and not w.upgrade(0, b + 1)
    w.gold[0] = TIER_COST[1] - 1
    assert not w.upgrade(0, b)
    w.gold[0] = 1000
    w.b_prog[b] = 0.5
    assert not w.upgrade(0, b)
    w.b_prog[b] = 1.0
    assert w.upgrade(0, b) and not w.upgrade(0, b)
    assert w.gold[0] == 1000 - TIER_COST[1]


def test_the_queue_waits_during_the_upgrade_but_the_regiment_on_its_way_comes_out():
    w = world()
    b = hall(w, CASERNE)
    assert w.recruit(0, sim.SPEAR, b) and w.recruit(0, sim.SPEAR, b)
    run(w, 5)
    r, out = int(w.b_reg[b]), int(w.reg_alive[w.b_reg[b]])
    assert w.upgrade(0, b)
    run(w, 5)
    assert w.reg_alive[r] > out
    w.b_up[b] = 0.0                                                   # (elle dure plus longtemps que la sortie)
    run(w, 26)
    assert w.b_up[b] > 0 and w.b_reg[b] == -1 and w.b_queue[b] == [sim.SPEAR]
    assert w.player_state(0)["barracks"][0][4] == 0                   # pas « bloquée » : elle s'améliore
    run(w, 5)
    assert w.b_tier[b] == 2 and w.b_reg[b] >= 0                       # finie : la file repart


def test_reinforcements_wait_too():
    w = world()
    b = hall(w, CASERNE)
    r = int(np.flatnonzero((w.reg_owner == 0) & (w.reg_kind == sim.SPEAR))[0])
    w.alive[np.flatnonzero(w.alive & (w.reg == r))[:10]] = False
    w.step(DT)
    w.upgrade(0, b)
    assert w.reinforce(0, [r]) == 0
    w.cancel_upgrade(0, b)
    assert w.reinforce(0, [r]) == 10


def test_cancel_and_destruction_give_the_price_back():
    w = world(gold=1000)
    b = hall(w, CASERNE, tier=2)
    assert not w.cancel_upgrade(0, b)
    w.upgrade(0, b)
    run(w, 3)
    assert not w.cancel_upgrade(1, b)
    assert w.cancel_upgrade(0, b) and w.gold[0] == 1000 and w.b_tier[b] == 2 and w.b_up[b] == -1
    w.upgrade(0, b)
    w.recruit(0, sim.SPEAR, b)
    w.b_hp[b] = 0.0
    w._hit_buildings(np.array([], dtype=np.int64), np.array([], dtype=np.int64), DT)
    assert w.b_type[b] == -1 and w.gold[0] == 1000
    nb = hall(w, CASERNE)
    assert nb == b and w.b_tier[nb] == 1 and w.b_up[nb] == -1        # la place resservie repart de zéro


def test_recruit_without_a_barracks_number_avoids_the_busy_one():
    w = world()
    a, b = hall(w, CASERNE), hall(w, CASERNE, slot=1)
    w.upgrade(0, a)
    assert w.recruit(0, sim.SPEAR) and w.b_queue[b] == [sim.SPEAR]
    run(w, TIER_TIME[1] + 0.2)
    assert w.recruit(0, sim.SWORD) and w.b_queue[a] == [sim.SWORD]    # la seule au niveau 2


def test_messages_and_public_state():
    m = client_msg.validate_python({"t": "upgrade", "b": 3})
    assert isinstance(m, UpgradeMsg) and not m.cancel
    assert client_msg.validate_python({"t": "upgrade", "b": 3, "cancel": True}).cancel
    w = world()
    b = hall(w, ARCHERIE)
    w.upgrade(0, b)
    run(w, TIER_TIME[1] / 2)
    row = w.buildings_state()["b"][0]
    assert row[7] == ARCHERIE and row[10] == 1 and row[11] == pytest.approx(50, abs=1)
    hello = w.static_info()
    assert hello["halls"][ARCHERIE]["tiers"] == [sim.ARCHER, sim.MAGE, sim.CLERIC] and len(hello["halls"]) == len(HALLS)
    assert hello["tiers"]["cost"][1] == TIER_COST[1]


# ---------------------------------------------------------------- IA
def test_the_ai_takes_what_it_can_train_until_the_upgrade():
    w = world(humans=())
    assert w._ai_kind(0, sim.MAGE) == -1
    b = hall(w, ARCHERIE)
    assert w._ai_kind(0, sim.MAGE) == sim.ARCHER                      # même catégorie : des archers
    assert w._ai_kind(0, sim.SWORD) == -1                             # jamais des archers pour la mêlée
    w.b_tier[b] = 2
    assert w._ai_kind(0, sim.MAGE) == sim.MAGE


@pytest.mark.parametrize("faction", list(sim.FACTIONS))
def test_the_ai_reaches_the_tiers_of_its_army(faction):
    """Avec de l'or, l'IA bâtit ses casernes et les améliore jusqu'à pouvoir refaire toute son armée."""
    w = world(humans=(), gold=20_000.0, factions=(faction,) * 4, workers=4)
    w.alive[(w.team == 0) & ~w.reg_hero[w.reg] & (w.reg >= 0)] = False   # (des pas plus rapides)
    w.reg_state[~w.reg_hero] = sim.REG_EMPTY
    w.vacant = [[] for _ in range(sim.OWNERS)]
    f = sim.FACTIONS[faction]
    need = {*f["start"], f["guard"]}
    for _ in range(240 * sim.TICK_RATE):
        w.step(DT)
        w.vacant = [[] for _ in range(sim.OWNERS)]
        if w.tick % 20 == 0 and all(w.barracks_of(o, k) >= 0 for o in range(sim.OWNERS) for k in need):
            break
    missing = {UNITS[k].name for o in range(sim.OWNERS) for k in need if w.barracks_of(o, k) < 0}
    assert not missing


def test_the_ai_shoots_with_bone_archers_until_its_necromancers():
    """Morts-vivants : en attendant la crypte de niveau 2, un poste de nécromanciens est tenu par des archers."""
    w = world(humans=(), factions=("undead",) * 4, gold=0.0)
    hall(w, 11)
    assert w._ai_kind(0, sim.NECROMANCER) == sim.BONEARCHER


def test_a_substitute_takes_the_post_of_its_own_kind_first():
    w = world(humans=())
    r = int(np.flatnonzero((w.reg_owner == 0) & (w.reg_kind == sim.ARCHER))[0])
    line = (w.bx + 600, w.by, 0.0, 10, sim.SPEAR, sim.POST_LINE)
    shot = (w.bx + 500, w.by, 0.0, 10, sim.MAGE, sim.POST_LINE)
    w.vacant[0] = [line, shot]
    w._on_ready(r)
    assert w.vacant[0] == [line]
    assert math.hypot(w.home_x[r] - shot[0], w.home_y[r] - shot[1]) < 200


def test_the_sprite_sheets_have_a_row_per_hall():
    """Halls.png (tools/build_halls.py) : une ligne par modèle, une colonne par niveau, cases de 72 px."""
    root = Path(__file__).resolve().parents[2] / "client" / "public" / "sprites"
    for name in ("Halls.png", "HallsAlt.png"):
        head = (root / name).read_bytes()[16:24]
        assert struct.unpack(">II", head) == (3 * 72, len(HALLS) * 72)


def test_costs_grow_with_the_tier():
    """Dans chaque caserne, la première troupe est la moins chère : monter en niveau donne mieux."""
    for tiers in sim.HALL_TIERS:
        assert REG_COST[tiers[0]] == min(REG_COST[k] for k in tiers)


def _ai_world(faction, gold):
    """Un commandant IA sans horde, deux casernes T1 finies, aucun poste vacant."""
    w = world(humans=(), gold=0.0, factions=(faction,) * 4)
    for slot, h in enumerate(sim.FACTIONS[faction]["halls"]):
        hall(w, h, slot=slot)
    w.vacant = [[] for _ in range(4)]
    w.gold[0] = gold
    return w


def test_a_substitute_does_not_erase_the_wanted_troop():
    """Des brutes tiennent le poste d'un ogre (T3) : quand elles tombent, c'est un ogre que l'IA rachète."""
    w = _ai_world("orcs", 0.0)
    ogre, grunt = sim.HALL_TIERS[8][2], sim.HALL_TIERS[8][0]
    r = next(i for i in range(24) if w.reg_owner[i] == 0 and w.reg_kind[i] == ogre)
    w._free_regiment(r)
    assert [p[4] for p in w.vacant[0]] == [ogre]
    s = next(i for i in range(24) if w.reg_owner[i] == 0 and w.reg_kind[i] == grunt)
    w._on_ready(s)
    assert not w.vacant[0]
    w._free_regiment(s)
    assert [p[4] for p in w.vacant[0]] == [ogre]


def test_the_ai_fills_a_breach_before_a_comfort_upgrade():
    w = _ai_world("royaume", 620.0)
    r = next(i for i in range(24) if w.reg_owner[i] == 0 and w.reg_kind[i] == 0)
    w._free_regiment(r)                                    # épéistes (T2) perdus : des lanciers (T1) y vont
    w._update_ai()
    assert w.b_up[(w.b_owner == 0) & (w.b_hall == CASERNE)] == -1      # (l'archerie, elle, peut s'améliorer)
    assert w.queued(0) == 1


def test_an_impossible_post_is_not_counted_as_served():
    """Sans crypte, pas de tireur : un seul régiment de squelettes en route, pas deux."""
    w = world(humans=(), gold=0.0, factions=("undead",) * 4)
    hall(w, 10)                                             # l'ossuaire seul
    w.vacant = [[] for _ in range(4)]
    skeleton, necro = sim.HALL_TIERS[10][0], sim.HALL_TIERS[11][1]
    w.vacant[0] = [(0.0, 0.0, 0.0, 10, necro, 0), (50.0, 0.0, 0.0, 10, skeleton, 0)]
    assert w._ai_todo(0) == [skeleton]
    w.gold[0] = 1000.0
    assert w.recruit(0, skeleton)
    assert w._ai_todo(0) == []
