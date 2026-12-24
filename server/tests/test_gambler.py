"""Le Gambler (docs/heroes/FICHES_REWORK.md) : marché et rumeurs, dé à doubler, main de cartes, jetons, ultime, duel."""
from __future__ import annotations

import math

import pytest
from pydantic import ValidationError

from app.content.heroes import HEROES
from app.content.heroes import gambler as gb
from app.content.heroes.gambler import ASSETS, FEE, Market, combos
from app.content.talents import validate
from app.models import client_msg
from app.sim import BAT, HP, KIND_STATS, ORC, REG_LINE, SWORD, World
from tests.test_hero import DT, hero_unit, put_hero, quiet, run

DICE, DRAW, PLAY, ULT = range(4)


def gambler_world(x: float = 2400, y: float = 1600) -> World:
    w = quiet()
    w.claim_commander("Alice")
    assert w.set_hero(0, "gambler")
    put_hero(w, 0, x, y)
    w.heroes[0].mana = 999
    w.heroes[0].mechanic._setup(w, 0)
    return w


def mech(w: World, owner: int = 0):
    return w.heroes[owner].mechanic


def force_roll(m, *faces: int) -> None:
    """Les prochains dés tirés par cette mécanique seront exactement ces faces."""
    it = iter(faces)
    m.roll = lambda n: next(it)


def test_registered_with_four_spells_and_a_valid_tree():
    g = HEROES["gambler"]
    assert [s.id for s in g.spells] == ["gambler_dice", "gambler_draw", "gambler_play", "gambler_ultimate"]
    assert g.mechanic is not None and validate(g.talents, {s.id for s in g.spells}) == []
    assert sum(n.ranks for n in g.talents) >= 20
    keys = {gb.T_REROLL, gb.T_BOOM, gb.T_ALL_IN, gb.T_FOURTH, gb.T_JOKER, gb.T_ROYAL, gb.T_INSIDER, gb.T_FUND,
            gb.T_BANK}
    assert keys <= {n.id for n in g.talents}


# ---- marché
def test_the_market_is_deterministic_and_bounded():
    a, b, c = Market(7), Market(7), Market(8)
    for m in (a, b, c):
        for _ in range(4000):
            m.tick(0.5)
    assert a.price == b.price and a.price != c.price
    assert all(1.0 <= p <= 5000.0 for p in a.price)
    assert all(len(h) <= 60 for h in a.history)


def test_rumors_are_right_two_times_out_of_three_and_never_reveal_themselves_early():
    good = seen = 0
    for seed in range(60):
        m = Market(seed)
        start = None
        for _ in range(1200):
            m._step()
            r = m.gossip()
            if r is None:
                start = None
            elif start is None:
                start = m.price[r["k"]]
                assert r["true"] is None and r["left"] > gb.RUMOR_LEAD[0] - 1
            elif r["true"] is not None and start > 0:
                moved = m.price[r["k"]] > start
                assert (moved == r["up"]) == r["true"]              # le verdict dit bien ce que le cours a fait
                seen, good, start = seen + 1, good + r["true"], -1.0
    assert seen > 600 and good / seen == pytest.approx(2 / 3, abs=0.06)


def income(mode: str) -> float:
    """Or gagné par partie de 10 min avec 300 or placés à la fois, en moyenne sur 150 marchés."""
    total = 0.0
    for seed in range(150):
        m, units, k, since = Market(seed), 0.0, 0, 0
        for s in range(1200):
            m._step()
            r = m.gossip()
            if units:
                over = r is not None and r["true"] is not None if mode == "rumor" else s - since > 40
                if over:
                    total += units * m.price[k] * (1 - FEE) - 300
                    units = 0.0
            elif (r is not None and r["up"] and r["left"] > 1) if mode == "rumor" else s % 60 == 0:
                k, since = (r["k"] if mode == "rumor" else s // 60 % 3), s
                units = 300 * (1 - FEE) / m.price[k]
    return total / 150


def test_listening_pays_a_little_and_blind_trading_does_not():
    assert 250 < income("rumor") < 1200                             # avant le 24/12 : 300 or -> 9 000 en 10 min
    assert abs(income("blind")) < 200


def test_buy_then_sell_at_the_same_price_costs_the_fees():
    w = gambler_world()
    m = mech(w)
    g0 = w.gold_of(0)
    assert m.on_input(w, 0, {"op": 1, "k": 0, "q": 200})
    assert w.gold_of(0) == pytest.approx(g0 - 200)
    assert m.units[0] == pytest.approx(200 * (1 - FEE) / m.market.price[0])
    assert m.on_input(w, 0, {"op": 2, "k": 0, "q": 100})
    assert m.units[0] == 0.0
    assert w.gold_of(0) == pytest.approx(g0 - 200 + 200 * (1 - FEE) ** 2)


def test_selling_a_part_and_the_limits_of_the_market():
    w = gambler_world()
    m = mech(w)
    assert not m.on_input(w, 0, {"op": 2, "k": 0, "q": 50})      # rien à vendre
    assert not m.on_input(w, 0, {"op": 1, "k": 9, "q": 50})      # monnaie inconnue
    assert not m.on_input(w, 0, {"op": 3, "k": 0, "q": 50})      # opération inconnue
    assert not m.on_input(w, 0, {"op": 1, "k": 0, "q": 0})
    w.gold[0] = 100
    assert m.on_input(w, 0, {"op": 1, "k": 1, "q": 100000})      # on ne dépense jamais plus que ce qu'on a
    assert w.gold_of(0) == 0 and not m.on_input(w, 0, {"op": 1, "k": 1, "q": 10})
    before = m.units[1]
    assert m.on_input(w, 0, {"op": 2, "k": 1, "q": 50})
    assert m.units[1] == pytest.approx(before / 2)


def test_a_price_change_is_a_real_gain_or_loss():
    w = gambler_world()
    m = mech(w)
    m.on_input(w, 0, {"op": 1, "k": 2, "q": 100})
    m.market.price[2] *= 2
    g = w.gold_of(0)
    m.on_input(w, 0, {"op": 2, "k": 2, "q": 100})
    assert w.gold_of(0) - g == pytest.approx(100 * (1 - FEE) * 2 * (1 - FEE))


def test_the_state_for_the_client_shows_prices_and_holdings():
    w = gambler_world()
    m = mech(w)
    m.on_input(w, 0, {"op": 1, "k": 0, "q": 100})
    st = w.player_state(0)["hero"]["mech"]
    assert st["kind"] == "gambler" and [a["name"] for a in st["assets"]] == list(ASSETS)
    assert st["assets"][0]["units"] > 0 and st["assets"][0]["history"]


def test_the_market_keeps_running_while_the_hero_is_dead():
    w = gambler_world()
    p = list(mech(w).market.price)
    w.hp[hero_unit(w, 0)] = -1.0
    run(w, 20)
    assert mech(w).market.price != p


def test_the_gold_placed_is_capped_and_grows_with_the_level():
    w = gambler_world()
    m = mech(w)
    w.gold[0] = 5000.0
    assert m.on_input(w, 0, {"op": 1, "k": 0, "q": 100000}) and w.gold_of(0) == pytest.approx(4700)
    assert not m.on_input(w, 0, {"op": 1, "k": 1, "q": 50})
    w.heroes[0].level = 5
    assert m.on_input(w, 0, {"op": 1, "k": 1, "q": 100000}) and w.gold_of(0) == pytest.approx(4600)
    m.on_input(w, 0, {"op": 2, "k": 0, "q": 100})                   # vendre libère la place
    assert m.on_input(w, 0, {"op": 1, "k": 2, "q": 300})


# ---- jetons
def test_chips_come_from_kills_and_stop_at_ten():
    w = gambler_world()
    m = mech(w)
    m.on_kills(w, 0, range(gb.KILLS_PER_CHIP - 1))
    assert m.chips == 0
    m.on_kills(w, 0, range(gb.KILLS_PER_CHIP + 1))
    assert m.chips == 2 and m.tally == 0
    m.on_kills(w, 0, range(1000))
    assert m.chips == gb.CHIPS_MAX


def learn(w: World, *ids: str) -> None:
    for i in ids:
        w.heroes[0].ranks[i] = 1


# ---- dé
def troops(w: World, n: int, x: float, y: float) -> list[int]:
    r = w._new_regiment(0, SWORD, x, y, 0.0, state=REG_LINE)
    return [w._spawn(0, SWORD, x + 10 * k, y, reg=r, slot=k) for k in range(n)]


def tough(w: World, x: float, y: float, hp: float = 1e5) -> int:
    """Un monstre gelé sur place, qui ne meurt pas."""
    u = w._spawn(1, BAT, x, y)
    w.ice_t[u] = 1e6
    w.hp[u] = hp
    return u


def stages(w: World) -> list[str]:
    return [f["stage"] for f in w.fx_out if f["spell"] == "gambler_die"]


def throw(w: World, *faces: int, x: float = 2900, y: float = 1600) -> None:
    force_roll(mech(w), *faces)
    w.fx_out.clear()
    w.heroes[0].cooldowns[DICE] = 0
    w.heroes[0].mana = 200.0
    assert w.cast(0, DICE, x, y) is not None


def test_the_die_rolls_waits_then_explodes_where_aimed():
    w = gambler_world()
    foe = tough(w, 2900, 1600)
    throw(w, 4)
    run(w, gb.ROLL_TIME + 0.2)
    assert w.hp[foe] == 1e5 and stages(w) == ["roll", "ready"]
    assert w.cast(0, DICE, 2900, 1600) is None                      # un dé à la fois
    run(w, gb.DOUBLE_TIME + 0.1)
    assert w.hp[foe] == pytest.approx(1e5 - gb.FACE_HIT[3], abs=1.0) and stages(w)[-1] == "boom"
    assert mech(w).die is None


def test_a_higher_face_hits_harder_and_a_one_only_gives_chips():
    assert list(gb.FACE_HIT) == sorted(gb.FACE_HIT) and gb.FACE_HIT[0] == 0
    w = gambler_world()
    foe = tough(w, 2900, 1600)
    throw(w, 1)
    run(w, 4)
    assert stages(w) == ["roll", "miss"] and w.hp[foe] == 1e5 and mech(w).chips == gb.BAD_LUCK


def test_a_six_heals_soldiers_and_the_die_never_hurts_them():
    w = gambler_world()
    ids = troops(w, 3, 2900, 1600)
    for face in (2, 6):
        w.hp[ids] = 40.0
        throw(w, face)
        run(w, 3.2)
        want = 40.0 + (gb.DIE_HEAL * KIND_STATS[SWORD, HP] if face == 6 else 0)
        assert all(w.hp[i] == pytest.approx(want) for i in ids)
    assert w.scores.heal.sum() > 0                                  # compté dans le tableau des scores


def test_doubling_twice_then_it_explodes_by_itself():
    w = gambler_world()
    foe = tough(w, 2900, 1600)
    assert not mech(w).on_input(w, 0, {"op": 3})                    # pas de dé en jeu
    throw(w, 3, 5, 6)
    assert not mech(w).on_input(w, 0, {"op": 3})                    # il roule encore
    for _ in range(2):
        run(w, 1.1)
        assert w.hero_input(0, {"op": 3})
    run(w, 1.0)
    assert stages(w) == ["roll", "ready", "again", "ready", "again", "boom"]
    assert w.hp[foe] == pytest.approx(1e5 - 4 * gb.FACE_HIT[2], abs=1.0)


@pytest.mark.parametrize("luck", [1, 2])
def test_a_lost_double_costs_everything_but_gives_chips(luck):
    w = gambler_world()
    foe = tough(w, 2900, 1600)
    throw(w, 6, luck)
    run(w, 1.1)
    w.hero_input(0, {"op": 3})
    before = w.heroes[0].cooldowns[DICE]
    run(w, 1.0)
    assert stages(w)[-1] == "bust" and w.hp[foe] == 1e5 and mech(w).die is None
    assert mech(w).chips == gb.BAD_LUCK
    assert w.heroes[0].cooldowns[DICE] == pytest.approx(before + w.heroes[0].spells[DICE].cooldown - 1.0, abs=0.1)


def test_reroll_talent_saves_a_lost_double_for_a_chip():
    w = gambler_world()
    foe = tough(w, 2900, 1600)
    learn(w, gb.T_REROLL)
    mech(w).chips = 1
    throw(w, 4, 1, 5)
    run(w, 1.1)
    w.hero_input(0, {"op": 3})
    run(w, 0.9)
    assert stages(w)[-1] == "save" and mech(w).chips == 1           # rien n'est dépensé sans le vouloir
    assert w.hero_input(0, {"op": 3}) and mech(w).chips == 0
    run(w, 0.9)
    run(w, 2.1)
    assert w.hp[foe] == pytest.approx(1e5 - 2 * gb.FACE_HIT[3], abs=1.0)
    throw(w, 4, 1)                                                  # sans jeton : perdu tout de suite
    run(w, 1.1)
    w.hero_input(0, {"op": 3})
    run(w, 0.9)
    assert stages(w)[-1] == "bust"


def test_all_in_and_explosive_die_talents():
    w = gambler_world()
    learn(w, gb.T_ALL_IN, gb.T_BOOM)
    throw(w, 6, 3, 3, 3, 5)
    for _ in range(3):
        run(w, 1.1)
        assert w.hero_input(0, {"op": 3})
    run(w, 2.2)
    side = [f for f in w.fx_out if f.get("side")]
    assert [f["stage"] for f in side] == ["roll", "boom"] and side[0]["n"] == 3
    assert math.hypot(side[0]["x"] - 2900, side[0]["y"] - 1600) == pytest.approx(gb.SIDE_DIE, abs=2)


# ---- cartes
def test_combos_count_identical_cards_and_jokers_join_the_biggest_set():
    assert combos(["Épée", "Coupe", "Épée"]) == [("Épée", 2), ("Coupe", 1)]
    assert combos(["Soleil", "Joker", "Coupe", "Soleil"]) == [("Soleil", 3), ("Coupe", 1)]
    assert combos(["Joker", "Joker"]) == [("Épée", 2)] and combos([]) == []


def draw(w: World) -> bool:
    w.heroes[0].cooldowns[DRAW] = 0
    w.heroes[0].mana = 200.0
    return w.cast(0, DRAW) is not None


def test_drawing_fills_the_hand_then_a_chip_replaces_the_oldest_card():
    w = gambler_world()
    m = mech(w)
    assert all(draw(w) for _ in range(3)) and len(m.hand) == 3
    mana = w.heroes[0].mana = 200.0
    w.heroes[0].cooldowns[DRAW] = 0
    assert w.cast(0, DRAW) is None and w.heroes[0].mana == mana     # main pleine, pas de jeton : rien n'est payé
    m.chips = 1
    m.hand = ["Épée", "Coupe", "Soleil"]
    assert draw(w) and m.hand[:2] == ["Coupe", "Soleil"] and len(m.hand) == 3 and m.chips == 0
    learn(w, gb.T_FOURTH)
    assert draw(w) and len(m.hand) == 4


def test_the_joker_only_comes_with_its_talent():
    w = gambler_world()
    m = mech(w)
    m.chips = 10
    def many() -> set[str]:
        seen = set()
        for _ in range(200):
            m.hand.clear()
            m._draw()
            seen |= set(m.hand)
        return seen
    assert many() == set(gb.CARDS)
    learn(w, gb.T_JOKER)
    assert "Joker" in many()


def play(w: World, *cards: str, x: float = 2900, y: float = 1600) -> dict | None:
    mech(w).hand = list(cards)
    w.heroes[0].cooldowns[PLAY] = 0
    w.heroes[0].mana = 100.0
    return w.cast(0, PLAY, x, y)


def test_an_empty_hand_cannot_be_played():
    w = gambler_world()
    assert play(w) is None and w.heroes[0].mana == 100.0


@pytest.mark.parametrize("n", [1, 2, 3])
def test_swords_hit_the_zone_and_a_set_multiplies(n):
    w = gambler_world()
    foe, away = tough(w, 2900, 1600), tough(w, 2400, 1600)
    assert play(w, *["Épée"] * n) is not None and mech(w).hand == []
    w.step(DT)
    assert w.hp[foe] == pytest.approx(1e5 - gb.SWORD_HIT[0] * gb.COMBO[n - 1], abs=1.0)
    assert w.hp[away] > 1e5 - 100                                   # hors de la zone (le héros peut le frapper)


def test_cup_shield_sun_and_star():
    w = gambler_world()
    m = mech(w)
    ids = troops(w, 5, 2900, 1600)
    r = int(w.reg[ids[0]])
    w.step(DT)
    w.hp[ids] = 30.0
    w.reg_morale[r] = 40.0
    w.reg_xp[r] = 0.0
    play(w, "Coupe", "Bouclier", "Soleil")
    assert all(w.hp[i] == pytest.approx(30.0 + gb.CUP_HEAL * KIND_STATS[SWORD, HP]) for i in ids)
    assert w.reg_morale[r] == pytest.approx(40.0 + gb.SUN_MORALE)
    w.step(DT)
    assert w.f_taken[r] == pytest.approx(gb.SHIELD_TAKEN[0]) and w.f_atk[r] == pytest.approx(gb.SUN_ATK[0])
    run(w, gb.BUFF_TIME + 0.2)
    assert w.f_taken[r] == 1.0 and w.f_atk[r] == 1.0
    mana = 100.0 - w.heroes[0].spells[PLAY].mana
    play(w, "Étoile", "Étoile")
    assert m.chips == 2 and w.heroes[0].mana == pytest.approx(mana + gb.STAR_MANA * gb.COMBO[1])


def test_royal_hand_halves_the_cooldown_of_a_triple():
    w = gambler_world()
    learn(w, gb.T_ROYAL)
    play(w, "Épée", "Épée", "Coupe")
    full = w.heroes[0].cooldowns[PLAY]
    play(w, "Épée", "Épée", "Épée")
    assert w.heroes[0].cooldowns[PLAY] == pytest.approx(full / 2)


# ---- ultime
def ready_for_ult(hp: float = 0.0) -> tuple[World, int]:
    w = gambler_world()
    w.heroes[0].level = 6
    w.heroes[0].mana = 200.0
    orc = w._spawn(1, ORC, 2800, 1600)
    if hp:
        w.hp[orc] = hp
    return w, orc


def challenge(w: World, a: int, b: int) -> None:
    force_roll(mech(w), a, b)
    w.heroes[0].cooldowns[ULT] = 0
    w.heroes[0].mana = 200.0
    assert w.cast(0, ULT) is not None
    run(w, gb.ULT_TIME + 0.1)


def test_the_ultimate_needs_level_six_and_a_monster():
    w = gambler_world()
    assert w.cast(0, ULT) is None                                   # niveau 1
    w.heroes[0].level = 6
    w.heroes[0].mana = 200.0
    assert w.cast(0, ULT) is None and w.heroes[0].mana == 200.0     # personne à défier : rien n'est payé


def test_ultimate_damage_is_the_difference_and_a_twelve_kills():
    w, orc = ready_for_ult(1e5)
    challenge(w, 8, 3)
    assert 1e5 - w.hp[orc] == pytest.approx(5 * 0.15 * KIND_STATS[ORC, HP], rel=0.3)
    challenge(w, 12, 5)
    assert not w.alive[orc] and w.alive[hero_unit(w, 0)]


def test_chips_help_the_ultimate_but_do_not_make_a_twelve():
    w, orc = ready_for_ult(1e5)
    mech(w).chips = 5
    challenge(w, 11, 10)
    assert mech(w).chips == 3 and w.alive[orc] and w.hp[orc] < 1e5  # 11 + 2 = 13 : l'écart, pas la mort


def test_a_lost_challenge_gives_chips_and_a_monster_twelve_alone_is_harmless():
    w, orc = ready_for_ult(1e5)
    challenge(w, 2, 12)
    assert mech(w).chips == gb.ULT_CONSOLE and w.hp[orc] > 1e5 - 200 and hero_unit(w, 0) >= 0


def test_a_double_twelve_kills_both():
    w, orc = ready_for_ult()
    challenge(w, 12, 12)
    assert not w.alive[orc] and hero_unit(w, 0) < 0


def test_the_bank_wins_talent_refunds_half_the_ultimate_when_it_kills():
    w, _ = ready_for_ult()
    learn(w, gb.T_BANK)
    challenge(w, 12, 1)
    assert w.heroes[0].cooldowns[ULT] < 46


def test_starting_fund_gives_chips_at_each_wave():
    w = gambler_world()
    learn(w, gb.T_FUND)
    mech(w).wave = w.wave
    w.wave += 1
    run(w, 0.2)
    assert mech(w).chips == gb.WAVE_CHIPS


# ---- duel entre commandants
def two_commanders() -> World:
    w = gambler_world()
    w.gold[:2] = 500.0
    return w


def duel(w: World, *faces: int, stake: int = 100, to: int = 1) -> bool:
    mech(w).duel_cd = 0.0
    if faces:
        force_roll(mech(w), *faces)
    return w.hero_input(0, {"op": 4, "k": to, "q": stake})


def test_duel_against_an_ai_is_accepted_and_the_winner_takes_the_stake():
    w = two_commanders()
    assert duel(w, 6, 2)
    assert w.gold_of(0) == w.gold_of(1) == 400                      # mises bloquées pendant que les dés roulent
    assert not w.hero_input(0, {"op": 4, "k": 1, "q": 100})         # recharge
    run(w, gb.DUEL_TIME + 0.1)
    assert w.gold_of(0) == pytest.approx(600) and not w.prompts
    w.gold[1] = 400.0                                               # (l'IA a pu dépenser le sien)
    assert duel(w, 3, 3, stake=400)
    run(w, 2)
    assert w.gold_of(0) == pytest.approx(600)                       # égalité


def test_duel_limits():
    w = two_commanders()
    for bad in ({"stake": 50}, {"stake": 500}, {"to": 0}, {"to": 9}):
        assert not duel(w, **bad)
    w.gold[1] = 30.0
    assert duel(w, 6, 1, stake=300)
    run(w, 2)
    assert w.gold_of(1) == 0 and w.gold_of(0) == pytest.approx(530)
    w.gold[1] = 0.0
    assert not duel(w)                                              # il n'a plus rien


def test_duel_against_a_human_waits_for_an_answer():
    w = two_commanders()
    assert w.claim_commander("Bob") == 1
    assert duel(w, 6, 1, stake=200)
    (pid, p), = w.prompts.items()
    prompt = next(m for o, m in w.private_out if m["t"] == "prompt")
    assert p["dst"] == 1 and prompt["id"] == pid and "Alice" in prompt["text"] and "200" in prompt["text"]
    assert not w.answer_prompt(0, pid, True)                        # seul le destinataire répond
    assert w.answer_prompt(1, pid, True)
    run(w, 2)
    assert w.gold_of(0) == pytest.approx(700) and w.gold_of(1) == pytest.approx(300) and not w.prompts


def test_a_human_can_refuse_or_ignore_the_duel():
    w = two_commanders()
    w.claim_commander("Bob")
    duel(w)
    (pid,) = w.prompts
    w.answer_prompt(1, pid, False)
    assert any("refuse" in m["text"] for o, m in w.private_out if o == 0 and m["t"] == "notice")
    w.private_out.clear()
    duel(w)
    run(w, 16)
    assert not w.prompts and w.gold_of(0) == 500 and w.gold_of(1) == 500
    assert any("répondu" in m["text"] for o, m in w.private_out if o == 0)


# ---- messages
def test_prompt_answer_and_market_messages_are_validated():
    assert client_msg.validate_python({"t": "prompt_answer", "id": 3, "ok": True}).ok is True
    for bad in ({"t": "prompt_answer", "id": -1, "ok": True}, {"t": "prompt_answer", "id": 1},
                {"t": "prompt_answer", "id": 1, "ok": "oui"}):
        with pytest.raises(ValidationError):
            client_msg.validate_python(bad)
    assert client_msg.validate_python({"t": "hero_input", "data": {"op": 1, "k": 0, "q": 50}}).data["q"] == 50


def test_a_new_game_resets_the_gambler_but_not_the_choice():
    w = gambler_world()
    mech(w).on_input(w, 0, {"op": 1, "k": 0, "q": 100})
    mech(w).chips = 4
    w.restart()
    assert w.hero_pick[0] == "gambler" and sum(mech(w).units) == 0 and mech(w).chips == 0


def test_the_text_on_a_card_is_what_it_does():
    """L'effet écrit sur chaque carte et sous la main vient du même calcul que le sort."""
    from app.content.heroes.gambler import card_power, card_text
    assert card_power("Épée", 1, 1)[0] == 125 and card_power("Épée", 2, 1)[0] == 312.5
    assert card_text("Épée", 2, 1) == "312 dégâts"
    assert card_text("Coupe", 1, 1) == "soin 15 %" and card_text("Coupe", 4, 1) == "soin 100 %"
    assert card_text("Bouclier", 1, 1) == "-25 % reçus, 6 s"
    assert card_text("Étoile", 3, 1) == "+150 mana, +3 jetons"
    assert card_text("Soleil", 2, 1) == "+30 % attaque, 6 s"
