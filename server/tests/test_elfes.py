"""Elfes (23/12/2026, docs/FICHES_FACTIONS.md § 4) : la marque, qui la pose, qui l'exploite, la détonation, la charge
fantôme, la sève, l'IA, ce que reçoit le client."""
import math

import numpy as np
import pytest

from app import sim
from app.content.factions import elfes
from app.content.units import KIND_ABILITIES, KIND_SIZE, SHOT_PERIOD

DT = 1.0 / sim.TICK_RATE
X, Y = 1500.0, 800.0


@pytest.fixture
def w():
    """Terrain vide, face à droite ; tous les commandants sont tenus par un joueur (pas d'IA)."""
    w = sim.World(sim.Settings(monsters=0, waves=0))
    w.alive[:] = False
    for r in np.flatnonzero(w.reg_state != sim.REG_EMPTY):
        w._free_regiment(int(r))
    w.vacant = [[] for _ in range(sim.OWNERS)]
    w.humans = {o: "j" for o in range(sim.OWNERS)}
    w.hero_respawn[:] = 1e9
    w.phase = sim.PHASE_WAVE
    return w


def reg(w, kind, x=X, y=Y, owner=0, n=None):
    r = w._new_regiment(owner, kind, x, y, 0.0, state=sim.REG_LINE)
    n = int(KIND_SIZE[kind]) if n is None else n
    for s in range(n):
        w._spawn(0, kind, *w._slot_pos(r, s), reg=r, slot=s)
    w.reg_alive[r] = n
    return r


def foe(w, x, y=Y, kind=sim.ORC, hp=1e9, marked=False):
    u = w._spawn(1, kind, x, y)
    w.hp[u] = hp
    w.ks[kind, [sim.SPEED, sim.DPS]] = 0.0                      # immobile et inoffensif
    if marked:
        w.mark_t[u] = elfes.MARK_TIME
    return u


def lost(w, u, secs=DT):
    before = w.hp[u].copy()
    for _ in range(round(secs / DT)):
        w.step(DT)
    return before - w.hp[u]


# ------------------------------------------------------------------ la marque
def test_a_mark_fades_is_renewed_not_stacked_and_never_inherited(w):
    reg(w, sim.BLADE)
    u = foe(w, 2200.0)
    rule = w.rules["elfes"]
    rule.mark(np.array([u]))
    for _ in range(round(5 / DT)):
        w.step(DT)
    assert w.mark_t[u] == pytest.approx(3.0)
    rule.mark(np.array([u]))
    assert w.mark_t[u] == elfes.MARK_TIME
    for _ in range(round(8 / DT) + 1):
        w.step(DT)
    assert w.mark_t[u] == 0 and "marked" not in w.game_state()
    w.alive[u] = False
    w.mark_t[~w.alive] = 5.0                                   # morts encore marqués : leur numéro resservira
    assert w.mark_t[w._spawn(1, sim.RAT, 100.0, 100.0)] == 0
    w._spawn_monsters(20)
    assert not w.mark_t[w.alive].any()


def test_watchers_mark_with_their_arrows_and_spread_the_marks(w):
    r = reg(w, sim.WATCHER)
    us = np.array([foe(w, X + 120 + 14 * (i % 5), Y - 60 + 14 * (i // 5)) for i in range(40)])
    for _ in range(round(4 / DT)):
        w.step(DT)
    assert (w.mark_t[us] > 0).sum() >= 20
    assert w.reg_state[r] == sim.REG_LINE


def test_other_elf_shooters_aim_at_the_marked_first(w):
    near, far = foe(w, X + 80), foe(w, X + 170, marked=True)          # (une autre case de la grille)
    for k in (sim.SENTINEL, sim.ARCANIST):
        r = reg(w, k, n=3)
        w.y[w.alive & (w.reg == r)] = Y                         # en face, à portée des deux
        w.mark_t[far] = elfes.MARK_TIME
        d = lost(w, np.array([near, far]))
        assert d[0] == 0 and d[1] > 0, k
        w.mark_t[far] = 0.0
        d = lost(w, np.array([near, far]))
        assert d[0] > 0 and d[1] == 0, k
        w.alive[w.reg == r] = False
        w._free_regiment(r)
    reg(w, sim.ARCHER)                                          # un archer humain n'obéit pas à la marque
    w.mark_t[far] = elfes.MARK_TIME
    d = lost(w, np.array([near, far]))
    assert d[0] > 0 and d[1] == 0


@pytest.mark.parametrize("kind, marked, mult", [
    (sim.SENTINEL, False, 0.85), (sim.SENTINEL, True, 1.5), (sim.WATCHER, False, 0.85), (sim.WATCHER, True, 1.0),
    (sim.TREEWARDEN, True, 1.0), (sim.ARCHER, False, 1.0), (sim.ARCHER, True, 1.1), (sim.KNIGHT, True, 1.1)])
def test_damage_multipliers(w, kind, marked, mult):
    n = 5
    reg(w, kind, n=n)
    u = foe(w, X + 25, marked=marked)
    w.x[(w.reg >= 0) & w.alive], w.y[(w.reg >= 0) & w.alive] = X, Y
    w.reg_owner[:] = 1                                          # la marque ne regarde pas le commandant
    assert lost(w, u) == pytest.approx(mult * n * w.ks[kind, sim.DPS] * DT)


def test_a_stag_charge_doubles_only_on_the_marked(w):
    r = reg(w, sim.STAG)
    w.x[w.reg == r], w.y[w.reg == r] = X, Y
    u = foe(w, X + 15)
    out = {}
    for charge in (0.0, 1.0):
        for m in (False, True):
            w.mark_t[u] = elfes.MARK_TIME if m else 0.0
            w.reg_charge[r] = charge
            w.x[w.reg == r], w.y[w.reg == r] = X, Y
            out[charge, m] = float(lost(w, u))
    assert out[0.0, True] == pytest.approx(out[0.0, False] / 0.85)
    assert out[1.0, True] == pytest.approx(2.0 * out[1.0, False] / 0.85)


def test_arcanist_zone_spills_on_marked_neighbours_only(w):
    r = reg(w, sim.ARCANIST)
    c = sim.SPLASH_CELL
    cx, cy = (X + 100) // c * c + c / 2, Y // c * c + c / 2
    same, side, bare = foe(w, cx + 5, cy), foe(w, cx + c, cy, marked=True), foe(w, cx + c + 4, cy)
    far, target = foe(w, cx + 2 * c, cy, marked=True), foe(w, cx, cy, marked=True)
    w.x[w.reg == r], w.y[w.reg == r] = cx - 60, cy                # tous visent le premier
    d = lost(w, np.array([target, same, side, bare, far]))
    power = KIND_SIZE[sim.ARCANIST] * w.ks[sim.ARCANIST, sim.DPS] * DT
    assert d == pytest.approx([power * (1 + sim.SPLASH), power * sim.SPLASH * 0.85,
                               power * sim.SPLASH * elfes.SPILL, 0.0, 0.0])


def test_no_mark_means_no_work(w, monkeypatch):
    """Sans marque : ni recherche de cible en plus, ni message ; sans elfe non plus, aucun multiplicateur."""
    reg(w, sim.ARCHER)
    foe(w, X + 100)
    rule = w.rules["elfes"]
    real, calls = sim._nearest_in_reach, []
    monkeypatch.setattr(sim, "_nearest_in_reach", lambda *a, **k: calls.append(1) or real(*a, **k))
    w.step(DT)
    base = len(calls)
    boost = np.ones(1)
    rule.strike(np.array([0]), np.array([1]), boost)
    assert not rule.on and boost[0] == 1.0 and "marked" not in w.game_state()
    reg(w, sim.SENTINEL, y=Y + 400)
    calls.clear()
    w.step(DT)
    assert rule.on and len(calls) <= base + 1                    # + 1 : les sentinelles ont une autre portée


# ------------------------------------------------------------------ compétences
def test_designate_marks_a_zone_within_range(w):
    r = reg(w, sim.WATCHER)
    a = KIND_ABILITIES[sim.WATCHER][0]
    inside, outside = foe(w, X + 300, Y + 100), foe(w, X + 300, Y + 140)
    assert w.use_ability(0, [r], 0) == 0                         # visée : il faut un point
    assert w.use_ability(0, [r], 0, X - 300, Y) == 0 and w.reg_cd[r, 0] == 0
    assert "aucun monstre" in str(w.private_out[-1])
    assert w.use_ability(0, [r], 0, X + 300, Y) == 1
    assert w.mark_t[inside] == elfes.MARK_TIME and w.mark_t[outside] == 0 and w.reg_cd[r, 0] == a.cooldown
    assert w.fx_out[-1]["marks"] == [inside] and w.game_state()["marked"] == [inside]
    w.reg_cd[r] = 0
    assert w.use_ability(0, [r], 0, X + 900, Y) == 1              # trop loin : ramené à la portée
    assert w.fx_out[-1]["at"] == [X + a.range, Y]


def test_precision_shoots_only_the_marked(w):
    r = reg(w, sim.SENTINEL)
    bare, u = foe(w, X + 60), foe(w, X + 150)
    assert w.use_ability(0, [r], 0) == 0 and w.reg_cd[r, 0] == 0
    w.mark_t[u] = 5.0
    assert w.use_ability(0, [r], 0) == 1
    shot = w.ks[sim.SENTINEL, sim.DPS] * SHOT_PERIOD[sim.SENTINEL] * 4 * 1.5
    assert w.spell_dmg[u] == pytest.approx(20 * shot) and w.spell_dmg[bare] == 0


def test_detonation_consumes_the_marks_and_chains(w):
    r = reg(w, sim.ARCANIST)
    assert w.use_ability(0, [r], 0) == 0 and w.reg_cd[r, 0] == 0
    lone = foe(w, X + 100, Y - 200, marked=True)
    pack = [foe(w, X + 200 + 3 * i, Y, marked=True) for i in range(6)]
    beside, away = foe(w, X + 200, Y + 35), foe(w, X + 200, Y + 60)
    far = foe(w, X + 400, marked=True)
    assert w.use_ability(0, [r], 0) == 1
    b = elfes.BLAST_DAMAGE
    assert w.spell_dmg[lone] == b and w.spell_dmg[away] == 0 and w.spell_dmg[far] == 0
    assert w.spell_dmg[pack] == pytest.approx(elfes.BLAST_STACK * b) and w.spell_dmg[beside] == elfes.BLAST_STACK * b
    assert not w.mark_t[[lone, *pack]].any() and w.mark_t[far] > 0
    assert w.fx_out[-1]["n"] == 7 and len(w.fx_out[-1]["blasts"]) == 7


def test_blades_heal_and_dance_longer_on_marked_kills(w):
    r = reg(w, sim.BLADE)
    top = w.ks[sim.BLADE, sim.HP]
    assert w.use_ability(0, [r], 0) == 1
    left = float(w.reg_buff[r])
    for marked in (False, True):
        w.hp[w.reg == r] = 0.5 * top
        men = np.flatnonzero(w.alive & (w.reg == r))
        u = foe(w, float(w.x[men[0]]) + 5, float(w.y[men[0]]), hp=0.1, marked=marked)
        w.step(DT)
        assert not w.alive[u]
        healed = w.hp[men] > 0.5 * top
        assert healed.any() == marked
        if marked:
            assert w.hp[men][healed] == pytest.approx((0.5 + elfes.BLADE_HEAL) * top)
    assert w.reg_buff[r] == pytest.approx(left - 2 * DT + 0.5)
    for _ in range(40):
        foe(w, float(w.x[men[0]]) + 5, float(w.y[men[0]]), hp=0.1, marked=True)
        w.step(DT)
    assert w.rules["elfes"].dance[r] == elfes.DANCE_MAX - 6        # 12 s au plus en tout


def test_a_marked_death_near_the_treewardens_feeds_the_elves(w):
    reg(w, sim.TREEWARDEN)
    b, s = reg(w, sim.BLADE, y=Y + 150), reg(w, sim.SWORD, y=Y - 150)
    top = w.ks[w.kind, sim.HP]
    for marked, at in ((False, 200), (True, 400), (True, 200)):
        w.hp[(w.team == 0) & w.alive] = 0.5 * top[(w.team == 0) & w.alive]
        foe(w, X + at, hp=0.0, marked=marked)
        w.step(DT)
        good = marked and at == 200
        assert (w.hp[w.alive & (w.reg == b)] / w.ks[sim.BLADE, sim.HP] ==
                pytest.approx(0.5 + good * elfes.SAP_HEAL))
        assert w.hp[w.alive & (w.reg == s)] / w.ks[sim.SWORD, sim.HP] == pytest.approx(0.5)      # pas un elfe


def test_sap_heals_every_ally_around_for_a_while(w):
    r, s = reg(w, sim.TREEWARDEN), reg(w, sim.SWORD, y=Y + 150, owner=1)
    assert w.use_ability(0, [r], 0) == 0 and w.reg_cd[r, 0] == 0   # personne n'est blessé
    w.hp[(w.reg == s) & w.alive] = 0.4 * w.ks[sim.SWORD, sim.HP]
    assert w.use_ability(0, [r], 0) == 1
    for _ in range(round(8 / DT)):
        w.step(DT)
    assert w.hp[(w.reg == s) & w.alive] / w.ks[sim.SWORD, sim.HP] == pytest.approx(0.4 + 5 * elfes.BLOOM_HEAL, abs=0.01)


def test_ghost_charge_crosses_the_melee_to_the_marked(w):
    r = reg(w, sim.STAG)
    wall = np.array([foe(w, X + 150 + 12 * i, Y - 60 + 12 * j) for i in range(3) for j in range(11)])
    assert w.use_ability(0, [r], 0) == 0 and not w.reg_moving[r]      # rien de marqué
    prey = np.array([foe(w, X + 380, Y - 20 + 10 * i, marked=True) for i in range(5)])
    assert w.use_ability(0, [r], 0) == 1
    before = w.hp.copy()
    for _ in range(round(4 / DT)):
        w.step(DT)
        if w.reg_charge[r] > 0:
            break
    men = w.alive & (w.reg == r)
    assert w.x[men].mean() > X + 230                               # de l'autre côté du mur de monstres
    assert w.hp[wall] == pytest.approx(before[wall])               # sans s'arrêter à le combattre
    for _ in range(round(2 / DT)):
        w.step(DT)
    assert (w.hp[prey] < before[prey]).any()
    for _ in range(round(3 / DT)):
        w.step(DT)
    assert not w.reg_pass[r] and not w.rules["elfes"].prey


def test_another_order_ends_the_ghost_charge(w):
    r = reg(w, sim.STAG)
    foe(w, X + 380, marked=True)
    assert w.use_ability(0, [r], 0) == 1
    w.step(DT)
    assert w.reg_pass[r]
    w.order_line(0, [r], X, Y + 300, X, Y + 300)
    goal = float(w.reg_ty[r])
    w.step(DT)
    assert not w.reg_pass[r] and w.reg_ty[r] == goal


# ------------------------------------------------------------------ IA, casernes, messages
def test_the_ai_designates_the_biggest_group_and_waits_for_twelve_marks(w):
    d, a = reg(w, sim.WATCHER), reg(w, sim.ARCANIST, y=Y + 40)
    rule = w.rules["elfes"]
    big = [foe(w, X + 200 + 8 * (i % 4), Y - 60 + 8 * (i // 4)) for i in range(12)]
    foe(w, X + 100, Y + 200)
    x, y = rule.ai_aim(d, KIND_ABILITIES[sim.WATCHER][0])
    assert math.hypot(x - w.x[big].mean(), y - w.y[big].mean()) < 40
    w.mark_t[big[:11]] = 5.0
    assert rule.ai_aim(a, KIND_ABILITIES[sim.ARCANIST][0]) is False
    w.mark_t[big] = 5.0
    assert rule.ai_aim(a, KIND_ABILITIES[sim.ARCANIST][0]) is True
    assert rule.ai_aim(d, KIND_ABILITIES[sim.WATCHER][0]) is False   # plus rien à marquer


def test_the_ai_uses_the_whole_combination(w):
    w.humans = {}
    regs = [reg(w, sim.WATCHER), reg(w, sim.ARCANIST, y=Y + 90)]
    for i in range(30):
        foe(w, X + 200 + 8 * (i % 5), Y + 8 * (i // 5))
    mask = np.isin(np.arange(len(w.reg_state)), regs)
    w._ai_abilities(mask)
    names = [m["ability"] for m in w.fx_out if m.get("spell") == "ability"]
    assert names == ["designate", "detonation"]


def test_tiers_and_message_format(w):
    f = sim.FACTIONS["elfes"]
    assert sim.HALL_OF[sim.WATCHER][1] == 1 == sim.HALL_OF[sim.BLADE][1] and sim.HALL_OF[sim.TREEWARDEN][1] == 3
    assert f["guard"] == sim.WATCHER and sim.TREEWARDEN in f["roster"]
    assert elfes.pack(np.array([40, 7, 9])) == [7, 2, 31]
    assert all(KIND_ABILITIES[k][0].rule == "elfes" for k in f["roster"])
