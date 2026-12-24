"""Mécanique de héros et Taiko (étape H6) : registre de héros valide, partition identique au client, parties de
tambour (plafonds anti-triche, effets or / dégâts / moral, ultime et onde de choc), choix du héros, messages."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.content import spells, talents
from app.content.heroes import DEFAULT_HERO, HEROES, TAIKO
from app.content.heroes.taiko import DURATION, EARLY, GRACE, MAX_NOTES, PLAN, lead_of, taiko_chart
from app.models import client_msg
from app.sim import ORC, PHASE_LOBBY, RAT, REG_LINE, Settings, World
from tests.test_hero import DT, hero_unit, put_hero, quiet, run

DAMAGE, GOLD, MORALE, ULT = range(4)


def taiko_world(x: float = 2400, y: float = 1600) -> World:
    w = quiet()
    w.claim_commander("Alice")
    assert w.set_hero(0, "taiko")
    put_hero(w, 0, x, y)
    w.heroes[0].mana = 999
    return w


def play(w: World, slot: int) -> dict:
    assert w.cast(0, slot) is not None
    return w.heroes[0].mechanic.state_for_client()


def at_note(w: World, k: int) -> None:
    """Fait avancer le temps jusqu'à l'instant de la k-ième note (0 = la première) de la partie en cours."""
    m = w.heroes[0].mechanic
    target = m.lead + m.times[k]
    while m.elapsed < target:
        w.step(DT)


def test_every_hero_of_the_registry_is_valid():
    assert DEFAULT_HERO in HEROES and "taiko" in HEROES
    for h in HEROES.values():
        assert h.id.isascii() and h.name and h.desc and h.role
        assert spells.validate(h.spells) == [] and len(h.spells) == 4
        assert talents.validate(h.talents, {s.id for s in h.spells}, h.ai_talents) == []
        assert (h.mechanic is not None) == any(isinstance(e, spells.Play) for s in h.spells for e in s.effects)


def test_every_chart_is_short_on_the_beat_and_playable():
    for mode, (bpm, beats) in PLAN.items():
        assert beats * 60 / bpm == pytest.approx(DURATION)           # 5 s pour tous les modes
        assert lead_of(mode) == pytest.approx(4 * 60 / bpm)          # 4 temps de décompte
        for variant in (0, 1):
            c = taiko_chart(mode, variant)
            times = [t for t, _ in c]
            assert 5 <= len(c) <= MAX_NOTES and times[0] == 0 and times[-1] < DURATION
            half = 60 / bpm / 2
            assert all(abs(t / half - round(t / half)) < 0.01 for t in times)      # sur les demi-temps
            assert all(b - a >= half - 2e-3 for a, b in zip(times, times[1:], strict=False))
            assert all(k in (0, 1) for _, k in c)
    assert taiko_chart("gold", 0) == taiko_chart("gold", 2) != taiko_chart("gold", 1)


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


def test_a_taiko_spell_opens_a_session_and_the_state_is_sent_to_the_owner():
    w = taiko_world()
    st = play(w, GOLD)
    assert st["mode"] == "gold" and st["sid"] == 1 and st["lead"] == lead_of("gold")
    assert (st["bpm"], st["beats"], st["duration"]) == (*PLAN["gold"], DURATION)
    assert st["notes"] == len(st["chart"]) <= MAX_NOTES
    me = w.player_state(0)["hero"]["mech"]
    assert me["kind"] == "taiko" and me["chart"] == st["chart"]
    assert w.player_state(1)["hero"]["mech"]["kind"] == "paladin"   # chacun ne reçoit que le sien
    w.cast(0, GOLD)                                              # en recharge : refusé, la partie continue
    assert w.heroes[0].mechanic.sid == 1


def test_gold_mode_pays_for_good_notes_and_a_streak_pays_more():
    w = taiko_world()
    st = play(w, GOLD)
    sid, m = st["sid"], w.heroes[0].mechanic
    at_note(w, 3)                                                # 4 premières notes arrivées
    g0 = w.gold[0]
    assert w.hero_input(0, {"sid": sid, "n": 4, "p": 0, "c": 0})
    assert w.gold[0] - g0 == pytest.approx(4 * 4.0)             # 4 « bonnes » sans série : 4 or le point
    assert w.hero_input(0, {"sid": sid, "n": 0, "p": 0, "c": 0}) and m.n == 4
    at_note(w, 7)
    g1 = w.gold[0]
    w.hero_input(0, {"sid": sid, "n": 4, "p": 4, "c": 8})        # 4 parfaites avec une série de 8 (plafonnée à n = 8)
    assert w.gold[0] - g1 == pytest.approx(4 * 4.0 * 1.5 * 2.0)


def test_the_server_caps_a_cheating_client():
    w = taiko_world()
    st = play(w, GOLD)
    sid, m = st["sid"], w.heroes[0].mechanic
    g0 = w.gold[0]
    w.hero_input(0, {"sid": sid, "n": 500, "p": 500, "c": 500})  # avant la première note : rien n'est dû
    assert m.n == 0 and w.gold[0] == g0
    at_note(w, 5)
    w.hero_input(0, {"sid": sid, "n": 99, "p": 99, "c": 99})
    assert m.n <= len([t for t in m.times if t <= m.elapsed - m.lead + EARLY]) and m.perfect == m.n
    assert w.gold[0] - g0 <= 8 * 4.0 * 1.5 * 2.0 + 1e-6          # au plus 8 notes parfaites en série maximale
    w.hero_input(0, {"sid": sid + 1, "n": 1, "p": 0, "c": 0})    # mauvaise partie : refusé
    assert not w.hero_input(0, {"sid": sid + 1, "n": 1, "p": 0, "c": 0})
    run(w, 12)                                                   # tout le temps de jouer, puis la partie se ferme
    assert m.mode is None and m.last["sid"] == sid and m.last["total"] == st["notes"]
    n = m.n
    assert not w.hero_input(0, {"sid": sid, "n": 1, "p": 0, "c": 0}) and m.n == n
    assert w.player_state(0)["hero"]["mech"]["mode"] is None


def test_damage_mode_shoots_the_nearest_monsters_and_credits_the_hero():
    w = taiko_world()
    st = play(w, DAMAGE)
    at_note(w, 7)
    rats = [w._spawn(1, RAT, 2400 + 150 + 30 * k, 1600) for k in range(4)]
    far = w._spawn(1, RAT, 2400 + 900, 1600)                     # hors de portée des projectiles (520 px)
    gold, xp = w.gold[0], w.heroes[0].xp
    w.hero_input(0, {"sid": st["sid"], "n": 8, "p": 8, "c": 8})
    assert len(w.fx_out) >= 4 and all(f["spell"] == "taiko_shot" for f in w.fx_out)
    w.step(DT)
    assert not any(w.alive[r] for r in rats[:2]) and w.alive[far]
    assert w.gold[0] > gold and w.heroes[0].xp > xp              # or et XP des monstres tués vont au héros


def test_morale_mode_rallies_nearby_regiments_only():
    w = taiko_world(x=2400, y=1600)
    reg = next(r for r in range(len(w.reg_state)) if w.reg_state[r] == REG_LINE and not w.reg_hero[r])
    w.reg_morale[reg] = 20.0
    w.reg_cx[reg], w.reg_cy[reg] = 2500, 1600                    # à 100 px du héros
    st = play(w, MORALE)
    at_note(w, 3)
    w.hero_input(0, {"sid": st["sid"], "n": 4, "p": 0, "c": 0})
    assert w.reg_morale[reg] > 20.0
    far = next(r for r in range(len(w.reg_state)) if w.reg_state[r] == REG_LINE and not w.reg_hero[r] and r != reg)
    w.reg_cx[far], w.reg_cy[far], w.reg_morale[far] = 3500, 1600, 20.0
    at_note(w, 7)
    w.reg_morale[far] = 20.0
    near = w.reg_morale[reg]
    w.hero_input(0, {"sid": st["sid"], "n": 4, "p": 0, "c": 0})
    assert w.reg_morale[far] == 20.0 and w.reg_morale[reg] > near


def test_ultimate_needs_level_6_and_a_near_perfect_run_unleashes_the_shockwave():
    w = taiko_world()
    assert w.cast(0, ULT) is None                                # niveau 6 requis
    w.grant_xp(0, 1000)
    st = play(w, ULT)
    sid, m = st["sid"], w.heroes[0].mechanic
    total = len(m.times)
    assert (st["bpm"], st["duration"]) == (144, 5.0) and total == 8
    for k in range(total):                                       # toutes parfaites
        at_note(w, k)
        w.hero_input(0, {"sid": sid, "n": 1, "p": 1, "c": k + 1})
    orcs = [w._spawn(1, ORC, 2400 + 300, 1600 + 20 * k) for k in range(3)]
    kills = w.kills
    run(w, GRACE + 1)
    assert m.last["shock"] is True and m.last["perfect"] == total
    assert w.kills >= kills + 3                                  # onde de choc (rayon 450) : les orcs sont à 300 px
    assert not any(w.alive[o] and w.kind[o] == ORC and w.team[o] == 1 for o in orcs)


def test_ultimate_without_enough_perfects_has_no_shockwave():
    w = taiko_world()
    w.grant_xp(0, 1000)
    st = play(w, ULT)
    m = w.heroes[0].mechanic
    for k in range(len(m.times)):
        at_note(w, k)
        w.hero_input(0, {"sid": st["sid"], "n": 1, "p": 1 if k % 2 else 0, "c": 1})
    run(w, GRACE + 1)
    assert m.last["shock"] is False and 0 < m.last["perfect"] < 0.85 * m.last["total"]


def test_dying_ends_the_session_and_a_new_cast_replaces_the_current_one():
    w = taiko_world()
    st = play(w, GOLD)
    w.hp[hero_unit(w, 0)] = -1
    w.step(DT)
    m = w.heroes[0].mechanic
    assert m.mode is None and m.last["sid"] == st["sid"]
    w2 = taiko_world()
    play(w2, GOLD)
    w2.heroes[0].cooldowns[MORALE] = 0
    run(w2, 5)
    assert w2.cast(0, MORALE) is not None and w2.heroes[0].mechanic.sid == 2 and w2.heroes[0].mechanic.mode == "morale"


def test_talents_raise_the_power_of_a_mode():
    w = taiko_world()
    w.grant_xp(0, 400)                                           # niveau 4 : de quoi acheter 3 rangs de « pièces »
    for _ in range(3):
        assert w.learn_talent(0, "pieces")
    sp = w.heroes[0].spells[GOLD]
    assert sp.effects[0].power == pytest.approx(1.36)
    st = play(w, GOLD)
    at_note(w, 3)
    g0 = w.gold[0]
    w.hero_input(0, {"sid": st["sid"], "n": 4, "p": 0, "c": 0})
    assert w.gold[0] - g0 == pytest.approx(4 * (4.0 + 0.08 * (w.heroes[0].level - 1)) * 1.36)


def test_messages_hero_and_hero_input_are_validated():
    assert client_msg.validate_python({"t": "hero", "hero": "taiko"}).hero == "taiko"
    assert client_msg.validate_python({"t": "join", "name": "A", "hero": "taiko"}).hero == "taiko"
    m = client_msg.validate_python({"t": "hero_input", "data": {"sid": 1, "n": 4, "p": 3, "c": 9}})
    assert m.data == {"sid": 1, "n": 4, "p": 3, "c": 9}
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
