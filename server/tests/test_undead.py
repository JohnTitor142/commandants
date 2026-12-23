"""Morts-vivants (23/12/2026, docs/FICHES_FACTIONS.md § 7) : le stock commun de cadavres et ses cinq usages (relever,
faire exploser, dévorer, bâtir, s'armer) ; chaque cadavre ne sert qu'une fois."""
import math

import numpy as np
import pytest

from app import sim
from app.content.buildings import BARRICADE
from app.content.factions import undead as ud
from app.content.units import KIND_ABILITIES, KIND_SIZE

DT = 1.0 / sim.TICK_RATE


def world(*factions, human=True):
    w = sim.World(sim.Settings(monsters=0, factions=(factions + ("royaume",) * sim.OWNERS)[:sim.OWNERS]))
    if human:
        assert w.claim_commander("joueur") == 0
    w.gold[:] = 0.0
    return w


@pytest.fixture
def w():
    """Commandant 0 mort-vivant, tenu par un joueur, sans horde (rien ne tue à part le test)."""
    return world("undead")


def reg(w, kind, owner=0):
    return int(np.flatnonzero((w.reg_kind == kind) & (w.reg_owner == owner) & (w.reg_state == sim.REG_LINE))[0])


def alone(w, *regs):
    """Il ne reste que ces régiments sur le terrain."""
    w.alive[~np.isin(w.reg, regs)] = False
    for r in np.flatnonzero(~np.isin(np.arange(len(w.reg_state)), regs) & (w.reg_state == sim.REG_LINE) & ~w.reg_hero):
        w._free_regiment(int(r))
    w.reg_alive[:] = np.bincount(w.reg[w.alive & (w.team == 0)], minlength=len(w.reg_state))


def bodies(w, r, n, dist=60.0, kind=sim.ORC):
    """n cadavres devant le régiment r, en ligne."""
    f = float(w.reg_face[r])
    side = 8.0 * (np.arange(n) - n / 2)
    w.rules["undead"].add(w.reg_cx[r] + math.cos(f) * dist - math.sin(f) * side,
                          w.reg_cy[r] + math.sin(f) * dist + math.cos(f) * side, np.full(n, kind))


def stock(w):
    return int((w.rules["undead"].left > 0).sum())


def cast(w, r, dist=60.0):
    a = KIND_ABILITIES[int(w.reg_kind[r])][0]
    f = float(w.reg_face[r])
    at = (w.reg_cx[r] + math.cos(f) * dist, w.reg_cy[r] + math.sin(f) * dist) if a.range else ()
    return w.use_ability(int(w.reg_owner[r]), [r], 0, *at)


def refused(w, r, words):
    w.private_out.clear()
    n = stock(w)
    assert cast(w, r) == 0 and not w.reg_cd[r].any() and stock(w) == n      # rien n'est dépensé...
    assert words in w.private_out[-1][1]["text"]                            # ... et le joueur sait pourquoi


# ------------------------------------------------------------------ le stock
def test_everything_that_dies_on_the_ground_leaves_a_corpse_except_fliers_bosses_and_heroes(w):
    alone(w, reg(w, sim.REVENANT))
    ally = reg(world("undead"), sim.SWORD, 1)                                # (un épéiste d'un allié)
    x, y = w.bx + 900, w.by
    units = [w._spawn(1, sim.RAT, x, y), w._spawn(1, sim.ORC, x, y), w._spawn(0, sim.SWORD, x, y, reg=ally),
             w._spawn(1, sim.BAT, x, y), w._spawn(1, sim.KIND_INDEX["warlord"], x, y)]
    hero = w._spawn(0, sim.HERO, x, y, reg=int(w.hero_reg[1]))
    w.hp[[*units, hero]] = 0.0
    w.step(DT)
    rule = w.rules["undead"]
    assert sorted(rule.kind[rule.left > 0]) == sorted([sim.RAT, sim.ORC, sim.SWORD])
    for _ in range(int(ud.CORPSE_TTL / DT) + 1):
        rule.update(DT)
    assert stock(w) == 0                                                     # 30 s, puis plus rien


def test_no_undead_commander_no_corpses():
    w = world("nains")
    w.hp[w._spawn(1, sim.RAT, w.bx + 900, w.by)] = 0.0
    w.step(DT)
    assert stock(w) == 0 and "bodies" not in w.game_state()


def test_a_full_stock_forgets_the_oldest_corpses(w):
    rule = w.rules["undead"]
    z = np.zeros(10)
    rule.add(z + 1.0, z, z)
    rule.left -= DT * (rule.left > 0)
    rest = np.zeros(ud.CORPSE_MAX - 4)
    rule.add(rest + 2.0, rest, rest)
    assert stock(w) == ud.CORPSE_MAX and (rule.x == 1.0).sum() == 4
    rule.add(np.zeros(3000) + 3.0, np.zeros(3000), np.zeros(3000))           # une hécatombe : jamais plus que la table
    assert stock(w) == ud.CORPSE_MAX and (rule.x == 3.0).all()


# ------------------------------------------------------------------ relever
def wounded_skeletons(w, lost):
    sk, n = reg(w, sim.SKELETON), reg(w, sim.NECROMANCER)
    alone(w, sk, n)
    w.alive[np.flatnonzero(w.alive & (w.reg == sk))[:lost]] = False
    w.reg_alive[sk] -= lost
    return sk, n


def test_necromancers_raise_monsters_as_skeletons_three_at_a_time(w):
    sk, n = wounded_skeletons(w, 5)
    bodies(w, n, 10)
    w.step(DT)
    back = np.flatnonzero(w.alive & (w.reg == sk) & (w.hp < w.ks[sim.SKELETON, sim.HP]))
    assert len(back) == ud.RAISE_N and (w.kind[back] == sim.SKELETON).all()
    assert np.allclose(w.hp[back], w.ks[sim.SKELETON, sim.HP] * ud.RAISE_HP)
    assert w.reg_alive[sk] == 38 and stock(w) == 7
    assert len([f for f in w.fx_out if f["t"] == "raise"][0]["pts"]) == 3
    for _ in range(int(3 * ud.RAISE_EVERY / DT)):
        w.step(DT)
    assert w.reg_alive[sk] == 40 and stock(w) == 5                           # complet : il ne grossit pas


def test_no_raise_without_necromancers_or_far_from_them(w):
    sk, n = wounded_skeletons(w, 5)
    bodies(w, n, 5, dist=ud.RAISE_R + 50)
    w.step(DT)
    assert w.reg_alive[sk] == 35
    bodies(w, n, 5)
    w.reg_state[n] = sim.REG_ROUT                                            # ils flanchent : plus de relève
    w.step(DT)
    assert w.reg_alive[sk] == 35


def test_only_skeleton_regiments_are_refilled(w):
    sp, n = reg(w, sim.BONESPEAR), reg(w, sim.NECROMANCER)
    alone(w, sp, n)
    w.alive[np.flatnonzero(w.reg == sp)[:5]] = False
    bodies(w, n, 5)
    w.step(DT)
    assert w.reg_alive[sp] == 35 and stock(w) == 5


# ------------------------------------------------------------------ sacrifice
def test_sacrifice_turns_ten_skeletons_into_corpses_without_opening_the_front(w):
    r = reg(w, sim.SKELETON)
    alone(w, r)
    morale = float(w.reg_morale[r])
    front = np.flatnonzero(w.alive & (w.reg == r) & (w.slot < 10))
    assert cast(w, r) == 1
    assert w.reg_alive[r] == 30 and stock(w) == 10 and w.alive[front].all()
    w.step(DT)
    assert w.reg_alive[r] == 30 and w.reg_morale[r] >= morale
    for _ in range(2):
        w.reg_cd[r] = 0
        cast(w, r)
    w.reg_cd[r] = 0
    refused(w, r, "pas assez de squelettes")                                 # il ne s'anéantit pas lui-même
    assert w.reg_alive[r] == 10


# ------------------------------------------------------------------ faire exploser
def test_corpse_blast_uses_every_corpse_of_the_zone_and_hurts_around_each(w):
    r = reg(w, sim.NECROMANCER)
    alone(w, r)
    refused(w, r, "aucun cadavre")
    f = float(w.reg_face[r])
    cx, cy = float(w.reg_cx[r]) + 200 * math.cos(f), float(w.reg_cy[r]) + 200 * math.sin(f)
    rule = w.rules["undead"]
    rule.add(np.array([cx, cx, cx + 400]), np.array([cy, cy, cy]), np.full(3, sim.RAT))
    assert cast(w, r, 200) == 0
    assert "aucun monstre" in w.private_out[-1][1]["text"] and stock(w) == 3
    near, far = w._spawn(1, sim.ORC, cx + 40, cy), w._spawn(1, sim.ORC, cx + 60, cy)
    assert cast(w, r, 200) == 1
    assert w.spell_dmg[near] == 2 * ud.BLAST_DMG and w.spell_dmg[far] == 0 and stock(w) == 1
    assert w.fx_out[-1]["bodies"] == [[round(cx), round(cy)]] * 2


def test_piled_up_corpses_do_not_stack_without_limit(w):
    r = reg(w, sim.NECROMANCER)
    alone(w, r)
    f = float(w.reg_face[r])
    x, y = float(w.reg_cx[r]) + 200 * math.cos(f), float(w.reg_cy[r]) + 200 * math.sin(f)
    w.rules["undead"].add(np.full(40, x), np.full(40, y), np.full(40, sim.RAT))
    u = w._spawn(1, sim.ORC, x, y)
    assert cast(w, r, 200) == 1
    assert w.spell_dmg[u] == ud.BLAST_STACK * ud.BLAST_DMG


def test_a_blast_does_not_chain_by_itself(w):
    """Les monstres tués par l'explosion laissent des corps... qui attendent une nouvelle compétence."""
    r = reg(w, sim.NECROMANCER)
    alone(w, r)
    f = float(w.reg_face[r])
    x, y = float(w.reg_cx[r]) + 200 * math.cos(f), float(w.reg_cy[r]) + 200 * math.sin(f)
    w.rules["undead"].add(np.array([x]), np.array([y]), np.array([sim.RAT]))
    rats = [w._spawn(1, sim.RAT, x + 10 * math.cos(a), y + 10 * math.sin(a)) for a in range(6)]
    beyond = w._spawn(1, sim.RAT, x + 80 * math.cos(f), y + 80 * math.sin(f))
    w.hp[[*rats, beyond]] = 10.0
    w.ks[sim.RAT, sim.SPEED] = w.ks[sim.NECROMANCER, sim.DPS] = 0.0
    assert cast(w, r, 200) == 1
    for _ in range(40):
        w.step(DT)
    assert not w.alive[rats].any() and w.alive[beyond]
    assert stock(w) == 6 and cast(w, r, 200) == 0                            # recharge : pas deux fois de suite


# ------------------------------------------------------------------ dévorer
def test_feast_heals_and_enrages_the_ghouls_that_eat(w):
    r = reg(w, sim.GHOUL)
    alone(w, r)
    refused(w, r, "aucun cadavre")
    men = np.flatnonzero(w.alive & (w.reg == r))
    top = w.ks[sim.GHOUL, sim.HP]
    w.hp[men] = 0.9 * top
    w.hp[men[:5]] = 0.2 * top
    bodies(w, r, 5)
    assert cast(w, r) == 1
    assert np.allclose(w.hp[men[:5]], 0.6 * top) and np.allclose(w.hp[men[5:]], 0.9 * top)     # les plus blessées
    assert stock(w) == 0 and w.reg_buff[r] == 6
    w._update_factions(DT)
    assert w.reg_mul[r, 0] * w.f_atk[r] == pytest.approx(1 + 0.6 * 5 / 20)   # 5 repues sur 20
    w.reg_buff[r] = w.reg_cd[r] = 0
    bodies(w, r, 25)
    assert cast(w, r) == 1 and stock(w) == 5
    w._update_factions(DT)
    assert w.reg_mul[r, 0] * w.f_atk[r] == pytest.approx(1.6)


# ------------------------------------------------------------------ bâtir, s'armer
def test_bone_wall_costs_ten_corpses(w):
    r = reg(w, sim.BONESPEAR)
    alone(w, r)
    bodies(w, r, 9)
    refused(w, r, "10 cadavres")
    bodies(w, r, 3)
    assert cast(w, r, 120) == 1
    assert (w.b_type == BARRICADE).sum() == 5 and stock(w) == 2
    w.reg_cd[r] = 0
    bodies(w, r, 10)
    assert cast(w, r, 120) == 0 and stock(w) == 12                           # pas la place : rien n'est dépensé


def test_bone_armor_absorbs_two_thousand_then_breaks(w):
    r = reg(w, sim.REVENANT)
    alone(w, r)
    bodies(w, r, 7)
    refused(w, r, "8 cadavres")
    bodies(w, r, 2)
    assert cast(w, r) == 1 and stock(w) == 1
    men = np.flatnonzero(w.alive & (w.reg == r))
    full = w.hp[men].copy()

    def blow(amount):
        w.aoe_dmg[men] = amount / len(men)
        w.aoe_hit = True
        w.step(DT)
        return float((full - w.hp[men]).sum())

    assert blow(1500) == 0 and w.game_state()["bone"] == {r: 25}
    assert blow(1500) == pytest.approx(1000)
    w.step(DT)
    assert w.reg_buff[r] == 0 and w.game_state()["bone"] == {}               # usée avant ses 12 s
    assert blow(600) == pytest.approx(1600)


def test_bone_armor_ends_after_its_time(w):
    r = reg(w, sim.REVENANT)
    alone(w, r)
    bodies(w, r, 8)
    assert cast(w, r) == 1
    for _ in range(int(12 / DT) + 2):
        w.step(DT)
    assert w.rules["undead"].armor[r] == 0


# ------------------------------------------------------------------ concurrence
def test_two_abilities_at_the_same_step_never_share_a_corpse(w):
    sp, rv, gh = reg(w, sim.BONESPEAR), reg(w, sim.REVENANT), reg(w, sim.GHOUL)
    alone(w, sp, rv, gh)
    for r in (rv, gh):                                                       # tous au même endroit
        w.reg_cx[r], w.reg_cy[r] = w.reg_cx[sp], w.reg_cy[sp]
    bodies(w, sp, 20)
    assert cast(w, sp, 120) == 1 and cast(w, rv) == 1                        # 10 + 8 : il en reste 2
    assert stock(w) == 2
    assert cast(w, gh) == 1 and stock(w) == 0
    used = [tuple(p) for f in w.fx_out if f["t"] == "fx" for p in f["bodies"]]
    assert len(used) == len(set(used)) == 20


def test_two_undead_commanders_share_one_stock_once():
    w = world("undead", "undead")
    assert w.claim_commander("autre") == 1
    a, b = reg(w, sim.REVENANT, 0), reg(w, sim.REVENANT, 1)
    alone(w, a, b)
    w.reg_cx[b], w.reg_cy[b] = w.reg_cx[a], w.reg_cy[a]
    bodies(w, a, 12)
    assert cast(w, a) == 1
    refused(w, b, "4 pour l'instant")


# ------------------------------------------------------------------ messages
def test_only_undead_players_are_told_about_corpses_and_only_the_changes():
    w = world("undead", "royaume")
    assert w.claim_commander("allié") == 1
    r = reg(w, sim.REVENANT)
    alone(w, r)

    def told():
        out = [(o, m) for o, m in w.private_out if m["t"] == "corpses"]
        w.private_out.clear()
        return out

    w.tick = 1
    bodies(w, r, 9)
    for _ in range(ud.SEND_EVERY):
        w.step(DT)
    (o, m), = told()
    assert o == 0 and len(m["add"]) == 9 and not m["gone"] and not m["full"]
    for _ in range(ud.SEND_EVERY):
        w.step(DT)
    assert told() == []                                                      # rien de neuf : pas de message
    assert cast(w, r) == 1
    w.step(DT)
    (_, m), = told()
    assert len(m["gone"]) == 8 and not m["add"]                              # dépensés : dit au pas suivant
    w.tick = ud.FULL_EVERY - 1
    w.step(DT)
    (_, m), = told()
    assert m["full"] and len(m["add"]) == 1


def test_the_card_counts_corpses_in_reach(w):
    n, rv = reg(w, sim.NECROMANCER), reg(w, sim.REVENANT)
    alone(w, n, rv)
    w.reg_cx[rv], w.reg_cy[rv] = w.reg_cx[n], w.reg_cy[n]
    bodies(w, n, 6)
    bodies(w, n, 4, dist=350)
    assert w.game_state()["bodies"] == {n: 10, rv: 6}                        # 420 px, 250 px
    hello = w.static_info()["corpse"]
    assert hello["need"][sim.BONESPEAR] == 10 and hello["reach"][sim.NECROMANCER] == ud.RAISE_R


# ------------------------------------------------------------------ IA
def foes(w, r, n, dist):
    f = float(w.reg_face[r])
    for i in range(n):
        s = 5.0 * (i - n / 2)
        w._spawn(1, sim.ORC, float(w.reg_cx[r]) + math.cos(f) * dist - math.sin(f) * s,
                 float(w.reg_cy[r]) + math.sin(f) * dist + math.cos(f) * s)


@pytest.mark.parametrize("kind, need", [(sim.NECROMANCER, 6), (sim.BONESPEAR, 10), (sim.REVENANT, 8), (sim.GHOUL, 20)])
def test_the_ai_keeps_fifteen_corpses_for_its_necromancers(kind, need):
    w = world("undead", human=False)
    w.phase = sim.PHASE_WAVE
    n = reg(w, sim.NECROMANCER)
    r = n if kind == sim.NECROMANCER else reg(w, kind)
    alone(w, n, r)
    mask = np.arange(len(w.reg_state)) == r
    dist = 200 if kind == sim.NECROMANCER else 100
    foes(w, r, 20, dist)
    if kind == sim.NECROMANCER:                                              # un tas à faire sauter, le reste derrière
        bodies(w, r, need, dist=dist)
        bodies(w, r, ud.AI_KEEP - 1, dist=-200)
    else:
        bodies(w, r, ud.AI_KEEP + need - 1)
    w._ai_abilities(mask)
    assert not w.reg_cd[r].any()
    bodies(w, r, 1, dist=-200)
    w._ai_abilities(mask)
    assert w.reg_cd[r, 0] > 0 and stock(w) >= ud.AI_KEEP


def test_the_ai_never_sacrifices_its_skeletons():
    w = world("undead", human=False)
    w.phase = sim.PHASE_WAVE
    r = reg(w, sim.SKELETON)
    foes(w, r, 20, 60)
    w._ai_abilities(np.arange(len(w.reg_state)) == r)
    assert w.reg_alive[r] == KIND_SIZE[sim.SKELETON] and not w.reg_cd[r].any()
