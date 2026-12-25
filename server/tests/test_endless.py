"""Mode « Continuer » : la partie après la victoire (docs/FICHE_CONTINUER.md, content/endless.py)."""
import re
from pathlib import Path

import numpy as np
import pytest

from app import sim
from app.accounts import Accounts
from app.content import endless as el
from app.content.units import DPS, HP, KIND_INDEX
from app.progression import wave_xp

DT = 1 / sim.TICK_RATE
ORC, DRAGON, WORM, MOTHER, SPECTRE = (KIND_INDEX[k] for k in ("orc", "dragon", "sandworm", "mother", "spectre"))


def won(waves: int = 20, **kw) -> sim.World:
    """Partie gagnée par un joueur (commandant 1)."""
    w = sim.World(sim.Settings(waves=waves, seed=3, **kw))
    w.humans[1] = "Zoé"
    w.phase, w.wave, w.wave_left, w.wave_queue = sim.PHASE_WAVE, waves, 0, []
    w.step(DT)
    assert w.phase == sim.PHASE_WON
    return w


def next_wave(w: sim.World) -> None:
    w.timer = 0.0
    w.step(DT)
    assert w.phase == sim.PHASE_WAVE


def clear(w: sim.World) -> None:
    """Tous les monstres de la vague meurent."""
    w.wave_left, w.wave_queue = 0, []
    w.alive[w._foes()] = False
    w.step(DT)


def test_only_a_seated_player_continues_and_only_a_won_game():
    w = won()
    assert not w.continue_game(0) and w.phase == sim.PHASE_WON
    assert w.continue_game(1) and w.endless and w.phase == sim.PHASE_PAUSE
    assert not w.continue_game(1)                                   # déjà repartie
    lost = sim.World(sim.Settings(waves=20))
    lost.humans[1] = "Zoé"
    lost.base_hp = 0
    lost.step(DT)
    assert lost.phase == sim.PHASE_LOST and not lost.continue_game(1)


def test_everything_is_kept_and_the_castle_repaired():
    w = won()
    w.base_hp, w.gold[1] = 12.0, 4321.0
    army = w.reg_alive.copy()
    w.aug.own[1].append("steel")
    w.continue_game(1)
    assert w.base_hp == w.base_hp_max and w.gold[1] == 4321.0 and "steel" in w.aug.own[1]
    assert (w.reg_alive == army).all()
    w.step(DT)
    assert w.timer > el.PAUSE - 1                                   # la longue pause n'est pas raccourcie
    assert w.game_state()["incoming"] and w.game_state()["next"][1] > 0
    next_wave(w)
    assert w.wave == 21
    clear(w)
    assert w.phase == sim.PHASE_PAUSE and w.timer < el.PAUSE / 2    # les suivantes sont normales


def test_waves_stop_growing_but_monsters_get_stronger():
    n21, n22, n60 = (sim.wave_plan(n) for n in (21, 22, 60))
    assert n21[1] == n22[1] == n60[1] == el.SIZE
    assert sim.wave_plan(25)[0] == "Vague" and np.allclose(sim.wave_plan(25)[2], n21[2])     # plus de nuée
    assert len(sim.wave_special(61, bosses={})) == len(sim.wave_special(21, bosses={}))
    w = won()
    base = w.ks[ORC].copy()
    w.continue_game(1)
    next_wave(w)
    assert w.ks[ORC, HP] == pytest.approx(base[HP] * el.HP_GROW)
    assert w.ks[ORC, DPS] == pytest.approx(base[DPS] * el.DPS_GROW)
    clear(w)
    u = w._spawn(1, ORC, 60.0, 60.0)
    old = w.hp[u]
    sword = w.ks[0].copy()
    next_wave(w)
    assert w.hp[u] == pytest.approx(old * el.HP_GROW)               # ceux déjà là suivent, et restent à 100 %
    assert w.ks[ORC, HP] == pytest.approx(base[HP] * el.HP_GROW ** 2)
    assert (w.ks[0] == sword).all()
    assert w.game_state()["endless"] == {"hp": 1.08, "dps": 1.04}


def test_night_monsters_still_come_only_at_night():
    seen = [SPECTRE in sim.wave_special(n, bosses={}, mobs=True) for n in range(21, 29)]
    assert seen == [False, False, True, True] * 2


def test_bosses_every_five_waves_never_the_same_twice():
    rng, before = np.random.default_rng(1), (DRAGON,)
    out = set()
    for wave in range(21, 400):
        got = el.draw(rng, wave, before)
        assert len(got) == (0 if wave % 5 else 1 if wave < 40 else 2)
        if got:
            assert not set(got) & set(before) and not {DRAGON, WORM} <= set(got)
            before = got
            out |= set(got)
    assert out == set(el.BOSSES)


def test_a_boss_must_die_and_gives_the_castle_a_respite():
    w = won()
    w.continue_game(1)
    w.wave, w.timer, w.boss_waves[25] = 24, 0.0, (MOTHER,)
    w.step(DT)
    assert w.game_state()["final"] == [MOTHER]
    w.wave_left, w.wave_queue, w.wave_tail = 0, [], 999.0
    w.alive[w._foes()] = False
    u = w._spawn(1, MOTHER, 900.0, 900.0)
    w.step(DT)
    assert w.phase == sim.PHASE_WAVE                                # le délai de fin de vague ne suffit pas
    w.base_hp = 100.0
    w.hp[u] = 0.0
    w.step(DT)
    assert w.base_hp == 100.0 + el.BOSS_HQ


def test_profile_is_updated_after_each_wave_without_counting_a_new_game():
    w = won()
    first = w.pop_result()
    assert first["won"] and not first["extra"] and first["players"] == 1
    w.continue_game(1)
    next_wave(w)
    w.scores.kills[1, 0] += 40
    clear(w)
    r = w.pop_result()
    assert r["extra"] and r["held"] and r["wave"] == 21 and r["kills"][1] == 40
    next_wave(w)
    w.scores.kills[1, 0] += 5
    w.base_hp = 0.0
    w.step(DT)
    r = w.pop_result()
    assert w.phase == sim.PHASE_LOST and not r["won"] and r["extra"] and not r["held"] and r["kills"][1] == 5
    assert [j["end"] for j in w.journals] == ["won", "endless"]
    assert w.restart_game(1) and not w.endless and w.ks[ORC, HP] == sim.World(w.s).ks[ORC, HP]


def test_records_by_number_of_players():
    db = Accounts(":memory:")
    token, p = db.register("Clovis", "soissons")
    a = db.account_for(token)
    assert p["records"] == {}
    p = db.record_game(a, True, 20, 10, players=2, ranked=True)
    assert p["records"] == {"2": 20} and p["gain"]["record"] == {"players": 2, "wave": 20}
    xp = p["xp"]
    p = db.record_game(a, False, 21, 5, players=2, ranked=True, extra=True, held=True)
    assert p["records"] == {"2": 21} and (p["games"], p["wins"], p["best_wave"]) == (1, 1, 21)
    assert p["xp"] == xp + wave_xp(21)
    p = db.record_game(a, False, 22, 5, players=2, ranked=True, extra=True)      # vague perdue : pas d'XP
    assert p["xp"] == xp + wave_xp(21) and p["records"] == {"2": 22}
    p = db.record_game(a, False, 30, 5, players=1)                              # réglages trop faciles
    assert p["records"] == {"2": 22} and p["gain"]["record"] is None


def test_only_normal_or_harder_settings_count():
    js = (Path(__file__).parents[2] / "client/src/params.js").read_text(encoding="utf-8")
    presets = {k: {a: float(b) for a, b in re.findall(r"(\w+): ([\d.]+)", body)}
               for k, body in re.findall(r"id: '(\w+)', label: '[^']+', values: \{(.*?)\}", js, re.S)}
    assert not el.ranked(presets["relaxed"])
    assert el.ranked(presets["normal"]) and el.ranked(presets["hard"])
    assert not el.ranked({**presets["normal"], "ai_gold": 1.25})

