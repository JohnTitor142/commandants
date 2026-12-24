"""Mécanique de héros et Taiko (refait le 24/12/2026) : registre valide, phrases, Transe, chaque sort, solo libre,
talents, frappes impossibles refusées, choix du héros, messages."""
from __future__ import annotations

import numpy as np
import pytest
from pydantic import ValidationError

from app.content import spells, talents
from app.content.heroes import DEFAULT_HERO, HEROES, TAIKO
from app.content.heroes import taiko as tk
from app.content.heroes.taiko import BPM, CHARTS, LEAD, LENGTH, MELODIES, phrase
from app.models import client_msg
from app.sim import CHARGE_TIME, ORC, PHASE_LOBBY, Settings, World
from tests.test_hero import DT, hero_unit, put_hero, quiet, run

DAMAGE, GOLD, MORALE, ULT = range(4)


def taiko_world(x: float = 2400, y: float = 1600) -> World:
    w = quiet()
    w.claim_commander("Alice")
    assert w.set_hero(0, "taiko")
    put_hero(w, 0, x, y)
    w.heroes[0].mana = 999
    return w


def play(w: World, slot: int, x: float = 2700, y: float = 1600) -> dict:
    """Lance un sort ; renvoie l'annonce envoyée au joueur (message `drum`)."""
    w.private_out.clear()
    w.heroes[0].cooldowns[slot] = 0.0
    assert w.cast(0, slot, x, y) is not None
    return next(m for o, m in w.private_out if o == 0 and m["t"] == "drum")


def mech(w: World):
    return w.heroes[0].mechanic


def go(w: World, t: float, solo: bool = False) -> None:
    """Avance jusqu'à `t` s après la première note de la dernière phrase (ou après le premier battement du solo)."""
    while (mech(w).solo if solo else mech(w).phrases[-1])["t"] < t:
        w.step(DT)


def drum(w: World, msg: dict, q: int = 2, notes: int = 99) -> None:
    """Joue la phrase : toutes ses notes (ou les `notes` premières), bonnes (1) ou parfaites (2)."""
    for i, (t, _) in enumerate(msg["notes"][:notes]):
        go(w, t)
        assert w.hero_input(0, {"sid": msg["sid"], "i": i, "q": q})


def learn(w: World, *ids: str) -> None:
    w.heroes[0].ranks.update({i: 1 for i in ids})


def lines(w: World) -> list[int]:
    return [int(r) for r in np.flatnonzero(w.troop_regs())]


def test_every_hero_of_the_registry_is_valid():
    assert DEFAULT_HERO in HEROES and "taiko" in HEROES
    for h in HEROES.values():
        assert h.id.isascii() and h.name and h.desc and h.role
        assert spells.validate(h.spells) == [] and len(h.spells) == 4
        assert talents.validate(h.talents, {s.id for s in h.spells}, h.ai_talents) == []
        assert (h.mechanic is not None) == any(isinstance(e, spells.Play) for s in h.spells for e in s.effects)


def test_every_phrase_is_short_on_the_beat_and_different():
    half = 60 / BPM / 2
    for charts, n in ((CHARTS, 4), (MELODIES, 6)):
        assert set(charts) == {"damage", "gold", "morale"} and len(set(charts.values())) == 3
        for mode in charts:
            notes = phrase(mode, charts is MELODIES)
            times = [t for t, _ in notes]
            assert len(notes) == n and times[0] == 0 and times[-1] < LENGTH and all(k in (0, 1) for _, k in notes)
            assert all(abs(t / half - round(t / half)) < 0.01 for t in times)


def test_choosing_a_hero_in_the_lobby_and_only_there():
    w = World(Settings(monsters=0, waves=0, lobby=True))
    assert not w.set_hero(0, "taiko")                            # personne n'est assis
    w.claim_commander("Alice")
    assert w.hero_pick[0] == "socle" and not w.set_hero(0, "inconnu")
    assert w.set_hero(0, "taiko") and w.heroes[0].defn is TAIKO and w.heroes[0].mechanic is not None
    assert hero_unit(w, 0) >= 0 and w.hp[hero_unit(w, 0)] == pytest.approx(w.heroes[0].hp_max)
    assert w.hp[hero_unit(w, 0)] == pytest.approx(800)
    assert not w.set_hero(1, "taiko")                            # c'est le siège d'une IA
    w.restart()                                                  # nouvelle partie : le choix reste, le niveau repart
    assert w.hero_pick[0] == "taiko" and w.heroes[0].defn is TAIKO
    w.release_commander(0)
    assert w.hero_pick[0] == "socle" and w.heroes[0].defn.id == "socle"
    w.phase = "wave"
    w.claim_commander("Bob")
    assert not w.set_hero(0, "taiko")                            # plus de choix en pleine vague


def test_joining_with_a_hero_picks_it():
    w = quiet()
    assert w.claim_commander("Alice", None, "taiko") == 0 and w.hero_pick[0] == "taiko"
    assert w.claim_commander("Bob", None, "n_importe_quoi") == 1 and w.hero_pick[1] == "socle"


def test_a_phrase_is_announced_at_once_and_the_next_one_follows_on_the_bar():
    w = taiko_world()
    a = play(w, DAMAGE)
    assert a["lead"] == LEAD and (a["bpm"], a["beats"]) == (96, 4) and len(a["notes"]) == 4
    go(w, 0.5)
    b = play(w, MORALE)
    left = LENGTH - mech(w).phrases[0]["t"]
    assert b["lead"] == pytest.approx(left, abs=0.01)                # pile après la première
    w.heroes[0].cooldowns[GOLD] = 0
    mana = w.heroes[0].mana
    assert w.cast(0, GOLD, 2500, 1600) is None and w.heroes[0].mana == mana     # une en cours, une annoncée
    me = w.player_state(0)["hero"]["mech"]
    assert me["kind"] == "taiko" and me["trance"] == 0 and w.player_state(1)["hero"]["mech"]["kind"] == "paladin"


def test_each_note_sends_a_wave_through_the_monsters_ahead():
    w = taiko_world()
    msg = play(w, DAMAGE, 2700, 1600)                                # vers la droite
    go(w, 0)
    ahead = [w._spawn(1, ORC, 2400 + d, 1600) for d in (100, 280)]
    other = [w._spawn(1, ORC, 2200, 1600), w._spawn(1, ORC, 2550, 1750)]
    hp = w.hp[ahead + other].copy()
    assert w.hero_input(0, {"sid": msg["sid"], "i": 0, "q": 1})
    assert (w.spell_dmg[ahead] == tk.WAVE_HIT[0]).all() and (w.spell_dmg[other] == 0).all()
    w.step(DT)
    assert (w.hp[ahead] < hp[:2]).all() and w.scores.dmg[0].sum() > 0


def test_impossible_notes_are_refused():
    w = taiko_world()
    msg = play(w, DAMAGE)
    say = lambda **d: w.hero_input(0, {"sid": msg["sid"], **d})      # noqa: E731
    assert not say(i=0, q=2)                                         # trop tôt : le décompte n'est pas fini
    go(w, 0)
    assert say(i=0, q=2) and not say(i=0, q=2)                       # une seule fois
    assert not say(i=3, q=2) and not say(i=1, q=3) and not say(i=9, q=1) and not say(n=5)
    assert not w.hero_input(0, {"sid": msg["sid"] + 1, "i": 1, "q": 1})
    go(w, tk.LATE + 0.7)
    assert not say(i=1, q=1)                                         # trop tard


def test_trance_rises_with_good_phrases_and_falls_with_bad_ones_and_silence():
    w = taiko_world()
    for k in range(5):
        drum(w, play(w, DAMAGE), 1, 3)                               # 3 notes sur 4 suffisent
        assert mech(w).trance == min(4, k + 1)
        run(w, 2.5)
        w.heroes[0].mana = 999
    assert mech(w).mult == pytest.approx(1.8) and w.heroes_state()[0]["trance"] == 4
    drum(w, play(w, DAMAGE), 2, 2)                                   # 2 sur 4 : ratée
    run(w, 3)
    assert mech(w).trance == 3
    run(w, 10.2)
    assert mech(w).trance == 2
    run(w, 5)
    assert mech(w).trance == 1
    drum(w, play(w, DAMAGE), 1, 1)
    w.hp[hero_unit(w, 0)] = -1
    w.step(DT)
    assert mech(w).trance == 0 and not mech(w).phrases               # la mort fait tout retomber


def test_loot_pays_only_for_monsters_that_die_in_the_zone_and_is_capped():
    w = taiko_world()
    msg = play(w, GOLD, 2700, 1600)
    g0 = w.gold[0]
    drum(w, msg, 1)
    assert w.gold[0] == g0                                           # le tambour seul ne rapporte rien
    z = w.loot_zones[0]
    bonus = z["bonus"]
    assert bonus == pytest.approx(0.2 * 3 + 0.2 * 1.2)               # la 4e note profite du cran de Transe
    inside, outside = w._spawn(1, ORC, 2700, 1650), w._spawn(1, ORC, 2700, 2000)
    g0, g1 = w.gold[0], w.gold[1]
    for u in (inside, outside):
        w.hit_unit(1, u, 1e6)                                        # tués par un AUTRE commandant
    w.step(DT)
    assert w.gold[1] - g1 == pytest.approx(5 * (2 + bonus)) and w.gold[0] - g0 == pytest.approx(5 * bonus / 2)
    many = [w._spawn(1, ORC, 2650 + k, 1600) for k in range(80)]
    for u in many:
        w.hit_unit(1, u, 1e6)
    w.step(DT)
    assert w.gold[0] - g0 == pytest.approx(45) and z["room"] == pytest.approx(0)      # plafond du niveau 1
    assert w.gold[1] - g1 == pytest.approx(82 * 5 + 90)
    run(w, 10)
    assert not w.loot_zones and not mech(w).loot


def test_the_song_lifts_and_hastens_nearby_regiments_then_fades():
    w = taiko_world()
    near, far = lines(w)[:2]
    msg = play(w, MORALE)
    for i, (t, _) in enumerate(msg["notes"]):
        go(w, t)
        w.reg_cx[near], w.reg_cy[near] = 2500, 1600
        w.reg_cx[far], w.reg_cy[far] = 3500, 1600
        if not i:
            w.reg_morale[[near, far]] = 20.0
        w.hero_input(0, {"sid": msg["sid"], "i": i, "q": 1})
    assert w.reg_morale[near] > 31 and far not in mech(w).song
    w.step(DT)
    assert w.f_atk[near] == pytest.approx(1 + 0.05 * 4.2) == w.f_speed[near] and w.f_atk[far] == 1
    run(w, 8.2)
    assert w.f_atk[near] == 1 and not mech(w).song


def solo(w: World) -> dict:
    w.grant_xp(0, 1000)
    w.heroes[0].mana = 999
    return play(w, ULT)


def test_free_solo_needs_level_6_and_any_key_works_on_the_beat():
    w = taiko_world()
    assert w.cast(0, ULT) is None
    msg = solo(w)
    assert msg["notes"] == [] and (msg["bpm"], msg["beats"], msg["roll"]) == (120, 12, 2.0)
    w.heroes[0].cooldowns[DAMAGE] = 0
    assert w.cast(0, DAMAGE, 2700, 1600) is None                     # rien d'autre pendant le solo
    say = lambda **d: w.hero_input(0, {"sid": msg["sid"], **d})      # noqa: E731
    assert not say(b=0, k=0)                                         # trop tôt
    go(w, 0, True)
    orc = w._spawn(1, ORC, 2500, 1600)
    reg = lines(w)[0]
    w.reg_cx[reg], w.reg_cy[reg], w.reg_morale[reg] = 2300, 1600, 20.0
    assert say(b=0, k=0) and w.spell_dmg[orc] > 0 and mech(w).solo["cres"] == 1
    assert not say(b=0, k=1) and not say(b=5, k=1)                   # une frappe par battement, à son heure
    go(w, 0.5, True)
    w.reg_cx[reg], w.reg_cy[reg] = 2300, 1600
    assert say(b=1, k=1) and w.reg_morale[reg] > 20 and mech(w).song[reg][0] > 0
    assert say(m=1) and mech(w).solo["cres"] == 1                    # contretemps : un cran de moins


def blast(presses: int, on_beat: int) -> float:
    """Dégâts de l'explosion finale à un orc proche, selon les frappes du roulement et celles du solo."""
    w = taiko_world()
    msg = solo(w)
    for b in range(on_beat):
        go(w, b * 0.5, True)
        assert w.hero_input(0, {"sid": msg["sid"], "b": b, "k": 1})
    assert not w.hero_input(0, {"sid": msg["sid"], "r": 5}) or on_beat == 12       # le roulement n'a pas commencé
    go(w, tk.SOLO_LEN + tk.ROLL_SECS, True)
    w.hero_input(0, {"sid": msg["sid"], "r": presses})
    w.fx_out.clear()
    orc = w._spawn(1, ORC, 2450, 1600)
    w.hp[orc] = 1e6
    while mech(w).solo is not None:
        w.step(DT)
    assert len([f for f in w.fx_out if f["spell"] == "taiko_blast"]) == (presses > 0)
    w.step(DT)
    return 1e6 - float(w.hp[orc])


def test_the_final_roll_grows_with_the_number_of_presses_and_the_crescendo():
    none, few, many, cheat = blast(0, 0), blast(8, 0), blast(24, 0), blast(5000, 0)
    assert none < 5 < few < many and cheat == pytest.approx(many, rel=0.05)      # 24 frappes au plus
    assert blast(24, 12) > 2.5 * many


def test_dying_ends_the_solo_without_a_blast_and_tells_the_player():
    w = taiko_world()
    solo(w)
    go(w, 1, True)
    w.private_out.clear()
    w.hp[hero_unit(w, 0)] = -1
    w.step(DT)
    assert mech(w).solo is None and any(m.get("t") == "drum" and m["mode"] is None for _, m in w.private_out)


def test_level_5_melodies_have_6_notes_and_change_the_spell():
    w = taiko_world()
    learn(w, tk.T_BURST, tk.T_FAIR, tk.T_CHARGE)
    assert len(play(w, DAMAGE)["notes"]) == 6
    w = taiko_world()
    learn(w, tk.T_FAIR)
    msg = play(w, GOLD)
    drum(w, msg, 1, 1)
    assert w.loot_zones[0]["r"] == 280 and w.loot_zones[0]["room"] == pytest.approx(135)
    w = taiko_world()
    learn(w, tk.T_CHARGE)
    reg = next(r for r in lines(w) if w.ks[w.reg_kind[r], 3] < 60)
    msg = play(w, MORALE)
    for i, (t, _) in enumerate(msg["notes"]):
        assert w.reg_charge[reg] == 0
        go(w, t)
        w.reg_cx[reg], w.reg_cy[reg] = 2500, 1600
        w.hero_input(0, {"sid": msg["sid"], "i": i, "q": 1})
    assert w.reg_charge[reg] == CHARGE_TIME


def test_echo_comes_back_and_the_wall_of_sound_slows_at_full_trance():
    w = taiko_world()
    learn(w, tk.T_ECHO, tk.T_WALL)
    mech(w).trance = 4
    msg = play(w, DAMAGE)
    go(w, 0)
    orc = w._spawn(1, ORC, 2500, 1600)
    w.hp[orc] = 1e6
    w.hero_input(0, {"sid": msg["sid"], "i": 0, "q": 2})
    assert w.slow[orc] == 0.5
    w.step(DT)
    first = 1e6 - w.hp[orc]
    run(w, 0.6)
    assert 1e6 - w.hp[orc] > 1.5 * first


def test_prize_doubles_a_boss_and_the_round_of_drinks_pays_everyone():
    w = taiko_world()
    learn(w, tk.T_PRIZE, tk.T_TIP)
    drum(w, play(w, GOLD, 2700, 1600), 2)
    boss = w._spawn(1, 18, 2700, 1600)                              # Seigneur de guerre : 100 or
    w.hit_unit(1, boss, 1e6)
    g = w.gold.copy()
    w.step(DT)
    assert w.gold[1] - g[1] >= 199 and w.gold[0] - g[0] >= 49
    g = w.gold_earned.copy()                                         # (une IA dépense le sien)
    run(w, 11)
    assert w.gold_earned[2] - g[2] == pytest.approx(15)


def test_choir_is_aimed_and_the_heart_of_the_army_protects_morale():
    w = taiko_world()
    assert w.heroes[0].target_of(w.heroes[0].spells[MORALE])[0] == "none"
    learn(w, tk.T_CHOIR, tk.T_HEART)
    assert w.heroes[0].target_of(w.heroes[0].spells[MORALE]) == ("point", 900)
    mech(w).trance = 4
    reg = lines(w)[0]
    msg = play(w, MORALE, 3200, 1600)
    go(w, 0)
    w.reg_cx[reg], w.reg_cy[reg] = 3300, 1600                        # loin de lui, près du point choisi
    w.hero_input(0, {"sid": msg["sid"], "i": 0, "q": 2})
    w.step(DT)
    assert mech(w).song[reg][2] and w.f_morale[reg] == pytest.approx(1 / 3)


def test_messages_hero_and_hero_input_are_validated():
    assert client_msg.validate_python({"t": "hero", "hero": "taiko"}).hero == "taiko"
    assert client_msg.validate_python({"t": "join", "name": "A", "hero": "taiko"}).hero == "taiko"
    m = client_msg.validate_python({"t": "hero_input", "data": {"sid": 1, "i": 2, "q": 2}})
    assert m.data == {"sid": 1, "i": 2, "q": 2}
    for bad in ({"t": "hero", "hero": "Taiko!"}, {"t": "hero", "hero": ""},
                {"t": "hero_input", "data": {"n": -1}}, {"t": "hero_input", "data": {"n": 1.5}},
                {"t": "hero_input", "data": {"N": 1}}, {"t": "hero_input", "data": {"n": 10 ** 9}},
                {"t": "hero_input", "data": {f"k{'a' * i}": 1 for i in range(1, 10)}},
                {"t": "hero_input", "data": {"n": "1"}}, {"t": "hero_input", "data": {"n": True}},
                {"t": "hero_input"}):
        with pytest.raises(ValidationError):
            client_msg.validate_python(bad)


def test_hello_lists_the_heroes_and_the_players_message_their_picks():
    from app import main
    w = World(Settings(monsters=0, waves=0, lobby=True))
    info = w.static_info()
    assert [h["id"] for h in info["heroes"]] == list(HEROES) and set(info["talents"]) == set(HEROES)
    assert info["heroes"][1]["spells"][0][0] == "Roulement de guerre"
    assert w.phase == PHASE_LOBBY
    main.world.hero_pick[0] = "taiko"
    try:
        assert main.players_msg(main.home)["heroes"][0] == "taiko"
    finally:
        main.world.hero_pick[0] = "socle"
