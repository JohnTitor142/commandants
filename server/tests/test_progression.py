"""Niveau global du compte : l'XP croît avec la vague atteinte, le niveau se déduit de l'XP totale."""
from __future__ import annotations

from app.accounts import Accounts
from app.progression import MAX_LEVEL, game_xp, level_info, level_of, wave_xp, waves_held, xp_for_level


def test_wave_xp_is_crescendo():
    xs = [wave_xp(w) for w in range(1, 101)]
    assert all(b > a for a, b in zip(xs, xs[1:], strict=False))
    assert xs[0] == 13 and wave_xp(5) == 31 and wave_xp(20) == 170 and wave_xp(100) == 2810
    assert wave_xp(40) > 5 * wave_xp(5)                      # aller plus loin rapporte de plus en plus


def test_game_xp_sums_the_waves_held_and_a_win_pays_more():
    assert game_xp(0) == 0 and game_xp(1) == 13 and game_xp(2) == 13 + wave_xp(2)
    assert game_xp(20, won=True) == round(game_xp(20) * 1.25)
    assert game_xp(40) > 4 * game_xp(20)                     # le double de vagues rapporte plus du double
    assert waves_held(7, won=False) == 6 and waves_held(20, won=True) == 20 and waves_held(1, won=False) == 0


def test_levels_follow_total_xp_and_are_capped():
    assert xp_for_level(1) == 0 and level_of(0) == 1
    ths = [xp_for_level(n) for n in range(1, MAX_LEVEL + 1)]
    assert all(b > a for a, b in zip(ths, ths[1:], strict=False))
    assert level_of(xp_for_level(7) - 1) == 6 and level_of(xp_for_level(7)) == 7
    assert level_of(10 ** 9) == MAX_LEVEL
    assert level_of(game_xp(20)) >= 5                         # une partie jusqu'à la vague 20 : plusieurs niveaux
    i = level_info(xp_for_level(3) + 5)
    assert (i["level"], i["xp_level"], i["xp_next"]) == (3, xp_for_level(3), xp_for_level(4))
    assert level_info(10 ** 9)["xp_next"] is None


def test_record_game_adds_account_xp_and_reports_the_gain():
    db = Accounts(":memory:")
    db.register("Jeanne", "orleans1429")
    account = db.account_for(db.login("Jeanne", "orleans1429")[0])
    p = db.record_game(account, won=False, wave=7, kills=1)   # perdue à la vague 7 : 6 vagues tenues
    assert p["gain"]["xp"] == game_xp(6) and p["xp"] == game_xp(6) and p["level"] == level_of(p["xp"])
    p = db.record_game(account, won=True, wave=20, kills=1)
    assert p["xp"] == game_xp(6) + game_xp(20, won=True) and p["gain"]["levels"] >= 1
    assert db.profile(account)["level"] == p["level"] and "gain" not in db.profile(account)
