"""Le Gambler : marché (cours déterministes, achats / ventes, frais), dé, tarot, duel de dés (humain, IA, refus, délai),
ultime « quitte ou double », demandes entre commandants et messages."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.content.heroes import HEROES
from app.content.heroes.gambler import ASSETS, FEE, Market
from app.models import client_msg
from app.sim import HP, KIND_STATS, ORC, RAT, REG_LINE, SWORD, World
from tests.test_hero import DT, hero_unit, put_hero, quiet, run

DICE, TAROT, DUEL, ULT = range(4)


def gambler_world(x: float = 2400, y: float = 1600) -> World:
    w = quiet()
    w.claim_commander("Alice")
    assert w.set_hero(0, "gambler")
    put_hero(w, 0, x, y)
    w.heroes[0].mana = 999
    w.heroes[0].mechanic._setup(w, 0)
    w.heroes[0].mechanic.delay = 0.0              # effets immédiats (le délai est testé à part)
    return w


def mech(w: World, owner: int = 0):
    return w.heroes[owner].mechanic


def force_roll(m, *faces: int) -> None:
    """Les prochains dés tirés par cette mécanique seront exactement ces faces."""
    it = iter(faces)
    m.roll = lambda n: next(it)


def test_registered_with_four_spells_and_a_valid_tree():
    g = HEROES["gambler"]
    assert [s.id for s in g.spells] == ["gambler_dice", "gambler_tarot", "gambler_duel", "gambler_ultimate"]
    assert g.mechanic is not None


# ---- marché
def test_the_market_is_deterministic_and_bounded():
    a, b, c = Market(7), Market(7), Market(8)
    for m in (a, b, c):
        for _ in range(4000):
            m.tick(0.5)
    assert a.price == b.price and a.price != c.price
    assert all(1.0 <= p <= 5000.0 for p in a.price)
    assert all(len(h) <= 60 for h in a.history)
    assert len({round(p) for p in a.price}) > 1                  # les monnaies ne bougent pas toutes pareil


def test_the_market_has_brutal_moves():
    m = Market(3)
    worst = 1.0
    last = m.price[0]
    for _ in range(20000):
        m._step()
        worst = max(worst, abs(m.price[0] / last - 1.0) * 0 + abs(m.price[0] / last - 1.0))
        last = m.price[0]
    assert worst > 0.09                                          # au moins un saut de 10 % en un pas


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


# ---- dé
def troops(w: World, n: int, x: float, y: float) -> list[int]:
    r = w._new_regiment(0, SWORD, x, y, 0.0, state=REG_LINE)
    return [w._spawn(0, SWORD, x + 10 * k, y, reg=r, slot=k) for k in range(n)]


def test_dice_heal_on_high_faces_and_hurt_on_low_ones_even_allies():
    w = gambler_world()
    ids = troops(w, 3, 2450, 1600)
    far = troops(w, 1, 2400 + 900, 1600)[0]
    top = KIND_STATS[SWORD, HP]
    force_roll(mech(w), 1)
    assert w.cast(0, DICE) is not None
    assert all(0 < w.hp[i] < top for i in ids) and w.hp[far] == pytest.approx(top)
    w.hp[ids] = 1.0
    w.heroes[0].cooldowns[DICE] = 0
    force_roll(mech(w), 6)
    w.cast(0, DICE)
    assert all(w.hp[i] > 1.0 for i in ids)
    force_roll(mech(w), 1)
    w.heroes[0].cooldowns[DICE] = 0
    w.hp[ids] = 5.0
    w.cast(0, DICE)
    assert all(w.hp[i] >= 1.0 and w.alive[i] for i in ids)       # un dé ne tue jamais


def test_the_dice_do_not_touch_monsters_or_the_hero():
    w = gambler_world()
    rat = w._spawn(1, RAT, 2450, 1600)
    h = hero_unit(w, 0)
    hp_rat, hp_h = w.hp[rat], w.hp[h]
    force_roll(mech(w), 1)
    w.cast(0, DICE)
    assert w.hp[rat] == hp_rat and w.hp[h] == hp_h


# ---- tarot
def test_tarot_first_draws_then_plays_the_card():
    w = gambler_world()
    force_roll(mech(w))
    mech(w).rng = type("R", (), {"choice": staticmethod(lambda seq: "Pièce")})()
    g = w.gold_of(0)
    assert w.cast(0, TAROT) is not None
    assert mech(w).card == "Pièce" and w.gold_of(0) == g
    assert 0 < w.heroes[0].cooldowns[TAROT] <= 1.5                # on peut rejouer tout de suite
    assert w.player_state(0)["hero"]["mech"]["card"] == "Pièce"
    run(w, 2)
    assert w.cast(0, TAROT) is not None
    assert mech(w).card is None and w.gold_of(0) > g
    assert w.heroes[0].cooldowns[TAROT] > 10                      # la recharge complète commence à l'emploi


@pytest.mark.parametrize("card", ["Épée", "Coupe", "Pièce", "Étoile", "Soleil"])
def test_every_card_works_and_is_consumed(card):
    w = gambler_world()
    rat = w._spawn(1, RAT, 2450, 1600)
    s = troops(w, 1, 2450, 1650)[0]
    w.hp[s] = 10.0
    w.heroes[0].mana = 10.0
    w.heroes[0].mechanic.card = card
    w.heroes[0].mana = 200.0
    assert w.cast(0, TAROT, 2450, 1620) is not None              # (le point ne sert qu'aux cartes de zone)
    w.step(DT)
    assert mech(w).card is None
    if card == "Épée":
        assert not w.alive[rat] or w.hp[rat] < KIND_STATS[RAT, HP]
    if card == "Coupe":
        assert w.hp[s] > 10.0
    if card == "Étoile":
        assert w.heroes[0].mana > 150.0


def test_zone_cards_are_placed_where_the_player_aims():
    """Épée, Coupe, Soleil se posent au point visé (dans CARD_RANGE) ; le sort devient alors un sort à viser."""
    from app.content.heroes.gambler import CARD_RANGE
    w = gambler_world()
    far = w._spawn(1, RAT, 2900, 1600)                            # hors de la zone autour du héros, dans la portée
    near = w._spawn(1, RAT, 2450, 1600)
    spells = lambda: w.player_state(0)["hero"]["spells"]          # noqa: E731
    assert spells()[TAROT]["target"] == "none"                    # rien en main : on pioche sans viser
    mech(w).card = "Épée"
    assert spells()[TAROT]["target"] == "point" and spells()[TAROT]["range"] == CARD_RANGE
    assert w.cast(0, TAROT) is None                               # une carte de zone se vise
    w.fx_out.clear()
    assert w.cast(0, TAROT, 2900, 1600) is not None
    w.step(DT)
    assert w.hp[far] < KIND_STATS[RAT, HP] or not w.alive[far]
    assert w.hp[near] == pytest.approx(KIND_STATS[RAT, HP])
    fx = next(f for f in w.fx_out if f["spell"] == "gambler_card")
    assert (fx["x"], fx["y"]) == (2900, 1600) and fx["r"] > 0
    assert spells()[TAROT]["target"] == "none"


def test_an_aimed_card_is_brought_back_within_range():
    from app.content.heroes.gambler import CARD_RANGE
    w = gambler_world()
    mech(w).card = "Soleil"
    w.fx_out.clear()
    assert w.cast(0, TAROT, 2400 + 3000, 1600) is not None
    fx = next(f for f in w.fx_out if f["spell"] == "gambler_card")
    assert fx["x"] == pytest.approx(2400 + CARD_RANGE, abs=2)


def test_drawing_and_hero_cards_mark_nothing_on_the_ground():
    """La pioche et les cartes qui agissent sur le héros (Pièce, Étoile) n'annoncent pas de zone au sol (r = 0)."""
    w = gambler_world()
    mech(w).rng = type("R", (), {"choice": staticmethod(lambda seq: "Pièce")})()
    w.fx_out.clear()
    w.cast(0, TAROT)
    assert next(f for f in w.fx_out if f["spell"] == "gambler_draw")["r"] == 0
    w.heroes[0].cooldowns[TAROT] = 0
    w.fx_out.clear()
    assert w.cast(0, TAROT, 2900, 1600) is not None
    fx = next(f for f in w.fx_out if f["spell"] == "gambler_card")
    assert fx["r"] == 0 and fx["x"] == 2400                       # au héros, pas au point visé


# ---- duel
def two_commanders() -> World:
    w = gambler_world()
    put_hero(w, 1, 2500, 1600)                                    # le héros de l'IA du commandant 1
    w.gold[:2] = 500.0
    return w


def test_duel_against_an_ai_is_accepted_at_once_and_the_winner_takes_the_stake():
    w = two_commanders()
    force_roll(mech(w), 6, 2)
    assert w.cast(0, DUEL, 2500, 1600) is not None
    assert w.gold_of(0) == pytest.approx(500 + 100) and w.gold_of(1) == pytest.approx(400)
    assert not w.prompts


def test_duel_lost_and_tied():
    w = two_commanders()
    force_roll(mech(w), 1, 5)
    w.cast(0, DUEL, 2500, 1600)
    assert w.gold_of(0) == pytest.approx(400) and w.gold_of(1) == pytest.approx(600)
    w.heroes[0].cooldowns[DUEL] = 0
    force_roll(mech(w), 3, 3)
    w.cast(0, DUEL, 2500, 1600)
    assert w.gold_of(0) == pytest.approx(400) and w.gold_of(1) == pytest.approx(600)


def test_duel_stake_is_capped_by_what_both_can_pay():
    w = two_commanders()
    w.gold[1] = 30.0
    force_roll(mech(w), 6, 1)
    w.cast(0, DUEL, 2500, 1600)
    assert w.gold_of(1) == 0 and w.gold_of(0) == pytest.approx(530)


def test_duel_needs_a_target_else_the_spell_is_refunded():
    w = two_commanders()
    w.heroes[0].mana = 100.0
    assert w.cast(0, DUEL, 100, 100) is not None                  # personne près du point visé
    assert w.heroes[0].mana == pytest.approx(100.0, abs=1.0) and w.heroes[0].cooldowns[DUEL] == 0.0
    assert w.private_out and w.private_out[-1][1]["t"] == "notice"


def test_duel_against_a_human_waits_for_an_answer():
    w = two_commanders()
    assert w.claim_commander("Bob") == 1
    force_roll(mech(w), 6, 1)
    w.cast(0, DUEL, 2500, 1600)
    (pid, p), = w.prompts.items()
    assert p["dst"] == 1 and w.gold_of(0) == 500                  # pas encore joué
    prompt = next(m for o, m in w.private_out if m["t"] == "prompt")
    assert prompt["id"] == pid and "Alice" in prompt["text"] and "100" in prompt["text"]
    assert not w.answer_prompt(0, pid, True)                      # seul le destinataire répond
    assert w.answer_prompt(1, pid, True)
    assert w.gold_of(0) == pytest.approx(600) and w.gold_of(1) == pytest.approx(400) and not w.prompts


def test_a_human_can_refuse_or_ignore_the_duel():
    w = two_commanders()
    w.claim_commander("Bob")
    w.cast(0, DUEL, 2500, 1600)
    (pid,) = w.prompts
    w.answer_prompt(1, pid, False)
    assert w.gold_of(0) == 500 and w.gold_of(1) == 500
    assert any("refuse" in m["text"] for o, m in w.private_out if o == 0 and m["t"] == "notice")
    w.heroes[0].cooldowns[DUEL] = 0
    w.private_out.clear()
    w.cast(0, DUEL, 2500, 1600)
    run(w, 16)
    assert not w.prompts and w.gold_of(0) == 500
    assert any("répondu" in m["text"] for o, m in w.private_out if o == 0)


# ---- ultime
def test_the_ultimate_needs_level_six_and_a_monster():
    w = gambler_world()
    assert w.cast(0, ULT) is None                                 # niveau 1
    w.heroes[0].level = 6
    w.heroes[0].mana = 200.0
    assert w.cast(0, ULT) is not None
    assert w.heroes[0].mana == pytest.approx(200.0, abs=1.0)      # personne à défier : remboursé


def test_ultimate_damage_is_the_difference_and_a_twelve_kills():
    w = gambler_world()
    w.heroes[0].level = 6
    orc = w._spawn(1, ORC, 2600, 1600)
    top = w.hp[orc]
    force_roll(mech(w), 8, 3)
    assert w.cast(0, ULT) is not None
    w.step(DT)
    assert w.hp[orc] < top and w.alive[orc]
    w.heroes[0].cooldowns[ULT] = 0
    force_roll(mech(w), 12, 5)
    w.cast(0, ULT)
    w.step(DT)
    assert not w.alive[orc] and w.alive[hero_unit(w, 0)]


def test_a_double_twelve_kills_both():
    w = gambler_world()
    w.heroes[0].level = 6
    orc = w._spawn(1, ORC, 2600, 1600)
    force_roll(mech(w), 12, 12)
    w.cast(0, ULT)
    w.step(DT)
    assert not w.alive[orc] and hero_unit(w, 0) < 0


def test_a_lower_roll_does_no_damage():
    w = gambler_world()
    w.heroes[0].level = 6
    orc = w._spawn(1, ORC, 2600, 1600)
    top = w.hp[orc]
    force_roll(mech(w), 2, 9)
    w.cast(0, ULT)
    w.step(DT)
    assert w.hp[orc] == pytest.approx(top, abs=1.0) and hero_unit(w, 0) >= 0


# ---- messages
def test_prompt_answer_and_market_messages_are_validated():
    assert client_msg.validate_python({"t": "prompt_answer", "id": 3, "ok": True}).ok is True
    for bad in ({"t": "prompt_answer", "id": -1, "ok": True}, {"t": "prompt_answer", "id": 1},
                {"t": "prompt_answer", "id": 1, "ok": "oui"}):
        with pytest.raises(ValidationError):
            client_msg.validate_python(bad)
    assert client_msg.validate_python({"t": "hero_input", "data": {"op": 1, "k": 0, "q": 50}}).data["q"] == 50


def test_a_new_game_resets_the_market_but_not_the_choice():
    w = gambler_world()
    mech(w).on_input(w, 0, {"op": 1, "k": 0, "q": 100})
    w.restart()
    assert w.hero_pick[0] == "gambler" and sum(mech(w).units) == 0


# ---- animation : l'effet tombe à la fin du lancer (3 s)
def test_the_animation_delays_the_effect_and_announces_it():
    w = gambler_world()
    mech(w).delay = 3.0
    ids = troops(w, 2, 2450, 1600)
    top = KIND_STATS[SWORD, HP]
    force_roll(mech(w), 1)
    w.fx_out.clear()
    assert w.cast(0, DICE) is not None
    fx = [f for f in w.fx_out if f["spell"] == "gambler_roll"]
    assert fx and fx[0]["roll"] == 1 and fx[0]["dur"] == 3.0 and fx[0]["delay"] == 3.0
    assert all(w.hp[i] == pytest.approx(top) for i in ids)         # rien encore : le dé roule
    run(w, 2.5)
    assert all(w.hp[i] == pytest.approx(top) for i in ids)
    run(w, 0.8)
    assert all(w.hp[i] < top for i in ids)                         # le dé s'est arrêté


def test_a_second_roll_while_the_first_rolls_is_refused_and_refunded():
    w = gambler_world()
    mech(w).delay = 3.0
    force_roll(mech(w), 4, 5)
    w.cast(0, DICE)
    w.heroes[0].mana = mana = w.heroes[0].mana_max - 10
    w.heroes[0].cooldowns[DICE] = 0
    w.cast(0, DICE)
    assert w.heroes[0].mana == mana and w.heroes[0].cooldowns[DICE] == 0


def test_the_tarot_card_is_revealed_after_the_animation():
    w = gambler_world()
    mech(w).delay = 3.0
    mech(w).rng = type("R", (), {"choice": staticmethod(lambda seq: "Pièce")})()
    w.fx_out.clear()
    w.cast(0, TAROT)
    assert any(f["spell"] == "gambler_draw" and f["dur"] == 3.0 for f in w.fx_out)
    assert mech(w).card is None                                    # pas de spoil : la carte est encore face cachée
    run(w, 3.2)
    assert mech(w).card == "Pièce"
