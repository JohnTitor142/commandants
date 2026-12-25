"""Forge du mode « Continuer » : améliorations sans fin (content/forge.py, docs/FICHE_CONTINUER.md § 3)."""
import numpy as np
import pytest

from app import sim
from app.content import augments as ag
from app.content import endless as el
from app.content import forge as fg
from app.content import scores as sc
from app.content.units import DPS, HP, KIND_INDEX

DT = 1 / sim.TICK_RATE
ORC, SWORD = KIND_INDEX["orc"], KIND_INDEX["sword"]


def on(gold: float = 1e6, **kw) -> sim.World:
    """Partie continuée par le commandant 1 ; aucun monstre."""
    w = sim.World(sim.Settings(waves=20, seed=3, **kw))
    w.humans[1] = "Zoé"
    w.phase, w.wave, w.wave_left, w.wave_queue = sim.PHASE_WAVE, 20, 0, []
    w.step(DT)
    assert w.continue_game(1)
    w.gold[:] = 0
    w.gold[1] = gold
    return w


def test_ranks_are_bought_only_in_a_continued_game_and_paid():
    w = sim.World(sim.Settings(waves=20))
    w.gold[1] = 1e6
    assert not w.forge.buy(1, "arms")                                  # la partie ordinaire ne change pas
    w = on(gold=fg.price(fg.ARMS, 0, 3) + 10)
    assert not w.forge.buy(1, "nope")
    assert w.forge.buy(1, "arms", 5)                                   # l'or ne suffit que pour trois
    assert w.forge.rank[1].tolist() == [3, 0, 0, 0, 0] and w.gold[1] == pytest.approx(10)
    assert not w.forge.buy(1, "arms") and w.gold[1] == pytest.approx(10)
    rank, one, five, now, then = w.player_state(1)["forge"][fg.ARMS]
    assert (rank, one, five) == (3, fg.price(0, 3), fg.price(0, 3, 5))
    assert now == [round(fg.ATK ** 3, 4)] and then == [round(fg.ATK ** 4, 4)]
    w.restart()
    assert not w.forge.any and w.player_state(1)["forge"] is None


def test_there_is_no_last_rank_and_each_costs_more():
    w = on(gold=1e15)
    for _ in range(3):
        for u in fg.UPGRADES:
            assert w.forge.buy(1, u.id, 100)
    assert (w.forge.rank[1] == 300).all() and np.isfinite(w.forge.atk[1])
    for i in range(len(fg.UPGRADES)):
        assert fg.price(i, 5) > fg.price(i, 4)
        assert fg.price(i, 4, 2) == fg.price(i, 4) + fg.price(i, 5)


def test_one_rank_is_worth_at_least_one_wave_of_monsters():
    assert el.HP_GROW <= fg.ATK and 1 / el.DPS_GROW >= fg.TAKEN


def duel(rank: int, what: str) -> tuple[float, float]:
    """(PV perdus par un orc, PV perdus par le régiment d'épéistes qui le frappe) en 1 s."""
    w = on(augments=False)
    if rank:
        w.forge.buy(1, what, rank)
    r = next(r for r in np.flatnonzero(w.reg_owner == 1) if w.reg_kind[r] == SWORD and w.reg_state[r] == sim.REG_LINE)
    men = np.flatnonzero(w.alive & (w.reg == r))
    u = w._spawn_monsters(1, [ORC], 0)
    u = np.flatnonzero(w.alive & (w.team == 1)) if u is None else np.atleast_1d(u)
    w.x[u], w.y[u] = w.x[men[0]] + 10, w.y[men[0]]
    w.hp[u] = 1e6
    for _ in range(sim.TICK_RATE):
        w.step(DT)
    return float(1e6 - w.hp[u].min()), float((w.ks[SWORD, HP] - w.hp[men]).sum())


def test_arms_and_armor_change_the_blows_of_troops():
    base, ouch = duel(0, "")
    assert base > 0 and ouch > 0
    assert duel(10, "arms")[0] == pytest.approx(base * fg.ATK ** 10, rel=1e-6)
    assert duel(10, "armor")[1] == pytest.approx(ouch * fg.TAKEN ** 10, rel=1e-6)


def one_orc(w: sim.World) -> np.ndarray:
    w._spawn_monsters(1, [ORC], 0)
    u = np.flatnonzero(w.alive & (w.team == 1))
    w.hp[u] = 1e6
    return u


def test_arms_apply_to_spells_burns_and_abilities_but_not_to_shares_of_hp():
    w = on()
    u = one_orc(w)
    w.forge.buy(1, "arms", 10)
    k = fg.ATK ** 10
    w.hit_units(1, u, 100.0)
    assert w.spell_dmg[u[0]] == pytest.approx(100 * k)
    w.hit_unit(1, int(u[0]), 100.0, raw=True)
    assert w.spell_dmg[u[0]] == pytest.approx(100 * k + 100)
    w.zone_damage(0, float(w.x[u[0]]), float(w.y[u[0]]), 50, 100.0)          # un autre commandant : rien de plus
    assert w.spell_dmg[u[0]] == pytest.approx(100 * k + 200)
    w.spell_dmg[:] = 0
    assert w.strike_units(1, u, 100.0) == pytest.approx(100 * k)
    w.spell_dmg[:] = 0
    w.ignite_units(1, u, 10.0, 5.0)
    w._update_status(0.5)
    assert w.spell_dmg[u[0]] == pytest.approx(5 * k)


def test_announced_boss_blows_keep_their_share_whatever_the_armor():
    left = []
    for rank in (0, 20):
        w = on()
        if rank:
            w.forge.buy(1, "armor", rank)
        men = np.flatnonzero(w.alive & (w.team == 0) & (w.reg_owner[w.reg] == 1))[:1]
        w.aoe_dmg[men] += 0.4 * w.ks[w.kind[men], HP] * w.forge.share(men)
        w.aoe_hit = True
        w.step(DT)
        left.append(float(w.hp[men[0]]))
    assert left[1] == pytest.approx(left[0]) and left[0] < w.ks[w.kind[men[0]], HP]


def test_discipline_works_and_supply():
    w = on()
    r = int(np.flatnonzero((w.reg_owner == 1) & (w.reg_state == sim.REG_LINE) & ~w.reg_hero)[0])
    before = (w.res_tower[1], w.res_bld[1], w.res_mine[1], w.sortie(1))
    for what in ("discipline", "works", "supply"):
        w.forge.buy(1, what, 5)
    w._update_factions(DT)
    assert w._morale_factor()[r] == pytest.approx(fg.MORALE ** 5)
    men = np.flatnonzero(w.alive & (w.reg == r))
    w.hp[men] = 10
    sc.healed(w, men, np.full(len(men), 2.0), 1, 0)
    assert w.hp[men[0]] == pytest.approx(10 + 2 * fg.HEAL ** 5)
    assert w.res_tower[1] == pytest.approx(before[0] * fg.TOWER ** 5)
    assert w.res_bld[1] == pytest.approx(before[1] * fg.BLD ** 5)
    assert w.res_mine[1] == pytest.approx(before[2] * (1 + 5 * fg.GOLD))
    assert w.sortie(1) == pytest.approx(before[3] * fg.RECRUIT ** 5)
    assert w.res_tower[0] == 1.0 and w.forge.atk[0] == 1.0                    # chacun pour soi


def test_the_ai_spends_what_it_can_spare_troops_first():
    w = on()
    w.gold[0] = 60000.0
    for _ in range(20):
        w.forge.ai(0, 800.0)
    r = w.forge.rank[0]
    assert r[fg.ARMS] == r[fg.ARMOR] > r[2:].max() > 0
    w.gold[0] = 900.0
    left = w.forge.rank[0].copy()
    w.forge.ai(0, 800.0)
    assert (w.forge.rank[0] == left).all()                                    # il garde de quoi racheter ses régiments


def test_a_personal_card_every_five_waves_without_a_vote():
    w = on(augments=True)
    assert [n for n in range(21, 36) if w.aug.open_after(n)] == [25, 30, 35]
    team = list(w.aug.team)
    w.aug.open()
    assert w.aug.offer[1] and not w.aug.vote_offer and w.aug.waiting() == [1]
    assert w.aug.own[0]                                                       # les IA ont déjà pris la leur
    w.aug.settle(force=True)                                                  # sans réponse : le sort choisit
    assert not w.aug.offer[1] and len(w.aug.own[1]) == 1 and w.aug.team == team
    for o in range(4):
        w.aug.own[o] = [a.id for a in ag.AUGMENTS if a.family != "team"]
    w.aug.open()                                                              # plus rien à prendre : on n'attend pas
    assert not w.aug.waiting()


def test_a_soldier_with_forged_ranks_stands_up_to_the_wave_of_the_same_number():
    """Un rang d'Armes et d'Armures par vague : le rapport de force avec un orc ne se dégrade pas."""
    n = 40
    hp, dps = el.growth(20 + n, 20)
    ks = sim.World(sim.Settings(waves=20)).ks
    now = (ks[SWORD, DPS] * fg.ATK ** n / (ks[ORC, HP] * hp)) * (ks[SWORD, HP] / (ks[ORC, DPS] * dps * fg.TAKEN ** n))
    assert now >= (ks[SWORD, DPS] / ks[ORC, HP]) * (ks[SWORD, HP] / ks[ORC, DPS])
