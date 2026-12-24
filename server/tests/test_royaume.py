"""Royaume (23/12/2026, docs/FICHES_FACTIONS.md § 3) : liens entre armes différentes, ordre partagé, rupture, Clercs.

`compute_links` a un jumeau dans le client (aperçu pendant le tracé d'un ordre) : client/test/links.json contient les
vecteurs communs ; après un changement voulu, `python -m tests.test_royaume` les régénère."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from app import sim
from app.content.factions import royaume as roy
from app.content.units import KIND_SIZE

DT = 1.0 / sim.TICK_RATE
FIXTURE = Path(__file__).resolve().parents[2] / "client" / "test" / "links.json"
S, L, A, M, K, C = roy.ARMS                                # épée, lance, arc, mage, cavalier, clerc


@pytest.fixture
def w():
    """Aucune horde ; les régiments de départ sont retirés : chaque test pose les siens (`make`)."""
    w = sim.World(sim.Settings(monsters=0))
    for name in "abcd":
        w.claim_commander(name)
    for r in np.flatnonzero((w.reg_state != sim.REG_EMPTY) & ~w.reg_hero):
        w.alive[w.reg == r] = False
        w._free_regiment(int(r))
    return w


def make(w, kind, x, y, face=0.0, owner=0):
    """Régiment complet, arrêté, dont le milieu du premier rang est en (x, y), tourné vers l'est."""
    r = w._new_regiment(owner, kind, x, y, face, state=sim.REG_LINE)
    for s in range(int(KIND_SIZE[kind])):
        w._spawn(0, kind, *w._slot_pos(r, s), reg=r, slot=s)
    w.reg_alive[r] = KIND_SIZE[kind]
    return r


def look(w):
    """Recalcule les liens et applique les facteurs, sans rien déplacer."""
    w.rules["royaume"].next = 0
    w._update_factions(DT)
    return w.rules["royaume"].links


def pair(w, one, two, gap=30.0):
    """Deux régiments côte à côte, face à l'est, loin de tout."""
    a = make(w, one, 1400, 900)
    b = make(w, two, 1400, 900)
    wa, wb = (sim.form_extent(int(w.reg_form[r]), int(w.reg_files[r]), int(w.reg_alive[r]), sim.SPACING)[0]
              for r in (a, b))
    shift(w, b, 0, (wa + wb) / 2 + gap)
    return a, b


def shift(w, r, dx, dy):
    men = np.flatnonzero(w.alive & (w.reg == r))
    w.x[men] += dx
    w.y[men] += dy
    w.reg_cx[r] += dx
    w.reg_cy[r] += dy
    w.reg_tx[r], w.reg_ty[r] = w.reg_cx[r], w.reg_cy[r]


# ------------------------------------------------------------------ qui se lie à qui
def test_two_weapons_side_by_side_are_linked(w):
    a, b = pair(w, L, S)
    assert look(w) == [(a, b)]
    shift(w, b, 0, 60)                                     # 90 px d'écart : trop loin
    assert look(w) == []


def test_the_same_weapon_never_links(w):
    pair(w, S, S)
    assert look(w) == []


def test_ranks_must_be_level_and_face_the_same_way(w):
    a, b = pair(w, L, S)
    shift(w, b, 60, 0)                                     # décalé vers l'avant
    assert look(w) == []
    shift(w, b, -60, 0)
    w.reg_face[b] = 0.6
    assert look(w) == []
    w.reg_face[b] = 0.2                                    # la ligne en arc du départ : 0,1 rad entre voisins
    assert look(w) == [(a, b)]


def test_archers_behind_the_line_are_linked(w):
    a = make(w, L, 1400, 900)
    depth = sim.form_extent(0, int(w.reg_files[a]), int(w.reg_alive[a]), sim.SPACING)[1]
    b = make(w, A, 1400 - depth - 90, 900)
    assert look(w) == [(a, b)]
    shift(w, b, -20, 0)                                    # 110 px derrière le dernier rang
    assert look(w) == []
    shift(w, b, 20, 100)                                   # derrière, mais presque à côté
    assert look(w) == []


def test_two_links_at_most_and_a_new_weapon_first():
    row = [(i, k, 0.0, 170.0 * i, 0.0, 144.0, 48.0) for i, k in enumerate((S, L, S))]
    assert roy.compute_links(row) == [(0, 1), (1, 2)]
    back = (3, A, -140.0, 170.0, 0.0, 144.0, 32.0)         # des archers derrière les lanciers, un peu plus loin
    assert roy.compute_links([*row, back]) == [(0, 1), (1, 3)]      # l'arc vaut mieux qu'une 2e épée
    assert roy.compute_links([*row, back], [(1, 2)]) == [(1, 2), (1, 3)]     # un lien en place ne saute pas


def test_two_commanders_can_link(w):
    a, b = pair(w, L, S)
    w.reg_owner[b] = 1
    assert look(w) == [(a, b)]


def test_mixed_regiments_and_other_factions_never_link(w):
    a, b = pair(w, L, S)
    w.reg_mixed[b] = True
    assert look(w) == []
    w.reg_mixed[b] = False
    w.reg_kind[b] = sim.AXE
    assert look(w) == []


def test_the_start_line_is_linked():
    w = sim.World(sim.Settings(monsters=0))
    links = look(w)
    assert (0, 1) in links and (2, 3) in links             # épée-lance, lance-épée


# ------------------------------------------------------------------ bonus
@pytest.mark.parametrize("arm, factor, value", [(L, "f_taken", 0.8), (S, "f_morale", 0.7), (A, "f_atk", 1.15),
                                                (M, "f_cool", 0.75), (K, "f_flank", 0.0)])
def test_each_neighbour_gives_its_own_bonus(w, arm, factor, value):
    me, _ = pair(w, L if arm != L else S, arm)
    look(w)
    assert getattr(w, factor)[me] == pytest.approx(value)
    others = {"f_taken", "f_morale", "f_atk", "f_cool", "f_flank"} - {factor}
    assert all(getattr(w, f)[me] == 1.0 for f in others)


def test_clerics_heal_their_neighbour(w):
    me, _ = pair(w, L, C)
    men = np.flatnonzero(w.alive & (w.reg == me))
    top = float(w.ks[L, sim.HP])
    w.hp[men] = top * 0.5
    for _ in range(int(4 / DT)):
        w.step(DT)
    assert w.hp[men].mean() / top == pytest.approx(0.54, abs=0.006)


def test_leaving_on_orders_costs_nothing_and_the_bonus_lingers(w):
    a, b = pair(w, L, S)
    look(w)
    morale = float(w.reg_morale[a])
    shift(w, b, 0, 300)
    assert look(w) == []
    assert w.f_morale[a] == pytest.approx(0.7)
    for _ in range(int(3.8 / DT)):
        w._update_factions(DT)
    assert w.f_morale[a] == pytest.approx(0.7)
    for _ in range(int(0.4 / DT)):
        w._update_factions(DT)
    assert w.f_morale[a] == 1.0 and w.reg_morale[a] == morale and not w.fx_out


@pytest.mark.parametrize("fate", ["rout", "dead", "reused"])
def test_a_lost_neighbour_breaks_the_link_and_costs_morale(w, fate):
    a, b = pair(w, L, S)
    look(w)
    morale = float(w.reg_morale[a])
    if fate == "rout":
        w.reg_state[b] = sim.REG_ROUT
    else:
        w.alive[w.reg == b] = False
        w.reg_alive[b] = 0
        if fate == "reused":                               # sa place est reprise avant le pas suivant
            w._free_regiment(b)
            assert make(w, S, 2600, 900) == b
    w._update_factions(DT)
    assert w.reg_morale[a] == morale - roy.RUPTURE and w.f_morale[a] == 1.0
    assert [m["reg"] for m in w.fx_out if m["t"] == "rupture"] == [a]
    w._update_factions(DT)
    assert w.reg_morale[a] == morale - roy.RUPTURE         # une seule fois


# ------------------------------------------------------------------ ordre partagé
def test_an_ability_gives_half_of_itself_to_the_linked_neighbour(w):
    a, b = pair(w, L, S)
    far = make(w, L, 1400, 2400)
    look(w)
    assert w.use_ability(0, [b], 0) == 1                   # Rempart : dégâts reçus x 0,5
    look(w)
    assert w.f_taken[a] == pytest.approx(0.75) and w.f_taken[far] == 1.0
    assert w.buffs_state()[a][:3] == [1.0, 0.75, 1.0]
    for _ in range(int(8.2 / DT)):
        w._update_factions(DT)
    assert w.f_taken[a] == 1.0


def test_an_ability_alone_shares_nothing(w):
    b = make(w, S, 1400, 900)
    look(w)
    assert w.use_ability(0, [b], 0) == 1 and not w.aids


def test_mages_shorten_the_neighbours_cooldown(w):
    a, _ = pair(w, S, M)
    look(w)
    w.use_ability(0, [a], 0)
    assert w.reg_cd[a, 0] == pytest.approx(sim.KIND_ABILITIES[S][0].cooldown * 0.75)


def test_prayer_heals_the_clerics_and_half_as_much_their_neighbour(w):
    me, cl = pair(w, L, C)
    look(w)
    assert w.use_ability(0, [cl], 0) == 0 and w.reg_cd[cl, 0] == 0        # personne de blessé : refusée
    w.rules["royaume"].links, w.rules["royaume"].next = [(me, cl)], 10**9
    for r in (me, cl):
        w.hp[w.reg == r] = 0.5 * w.ks[w.reg_kind[r], sim.HP]
    assert w.use_ability(0, [cl], 0) == 1
    for _ in range(int(6.5 / DT)):
        w._update_regen(DT)                                # sans le soin continu du lien
    assert w.rules["royaume"]._health(cl) == pytest.approx(0.7, abs=0.01)
    assert w.rules["royaume"]._health(me) == pytest.approx(0.6, abs=0.01)


# ------------------------------------------------------------------ IA
def test_the_ai_picks_a_replacement_that_restores_a_link(w):
    a = make(w, S, 1400, 900)
    rule = w.rules["royaume"]
    post = (1400.0, 900.0 + 170.0, 0.0, 10, S, 0)
    assert rule.ai_kind(0, post, S, [S, L]) == L           # à côté d'épéistes : des lanciers
    assert rule.ai_kind(0, post, S, [S]) == S              # pas d'autre caserne : le type prévu
    shift(w, a, 0, 1500)
    assert rule.ai_kind(0, post, S, [S, L]) == S           # personne à côté : le type prévu


# ------------------------------------------------------------------ vecteurs communs avec le client
@pytest.mark.parametrize("name", ["grand-carrefour", "carrefour", "classique"])
def test_the_starting_line_is_linked_and_stands_on_open_ground(name):
    w = sim.World(sim.Settings(monsters=0, map=name))
    links = look(w)
    assert all(any(p[0] // sim.REGS_PER_OWNER == o for p in links) for o in range(4))
    assert all(p[0] // sim.REGS_PER_OWNER == p[1] // sim.REGS_PER_OWNER or name != "grand-carrefour" for p in links)
    men = np.flatnonzero(w.alive & (w.team == 0) & (w.reg >= 0))
    assert not w.blocked[(w.x[men] // sim.CELL).astype(int), (w.y[men] // sim.CELL).astype(int)].any()


def link_vectors() -> list[dict]:
    """Régiments au hasard (graine fixe) près d'une ligne : ce que le serveur lie, sans puis avec des liens en place."""
    rng = np.random.default_rng(7)
    out = []
    for case in range(24):
        regs, face = [], float(rng.uniform(-3, 3))
        for i in range(int(rng.integers(2, 9))):
            along, back = (i % 4) * 175.0 + rng.uniform(-25, 25), (i // 4) * 130.0 + rng.uniform(-25, 25)
            regs.append({"id": i + case, "kind": int(rng.choice(roy.ARMS)), "form": int(rng.integers(0, 4)),
                         "cx": round(2000 - along * math.sin(face) - back * math.cos(face), 2),
                         "cy": round(2000 + along * math.cos(face) - back * math.sin(face), 2),
                         "face": round(face + float(rng.uniform(-0.3, 0.3)), 4),
                         "files": int(rng.integers(5, 13)), "alive": int(rng.integers(8, 41))})
        boxes = [(r["id"], r["kind"], r["cx"], r["cy"], r["face"],
                  *sim.form_extent(r["form"], r["files"], r["alive"], sim.SPACING)[:2]) for r in regs]
        links = roy.compute_links(boxes)
        prev = [list(p) for p in links[1:]]
        out.append({"regs": regs, "links": [list(p) for p in links], "prev": prev,
                    "again": [list(p) for p in roy.compute_links(boxes, prev)]})
    return out


def test_link_vectors_are_the_servers():
    assert json.loads(FIXTURE.read_text(encoding="utf-8")) == link_vectors()
    assert sum(len(v["links"]) for v in link_vectors()) > 15          # des cas utiles


if __name__ == "__main__":
    FIXTURE.write_text(json.dumps(link_vectors()), encoding="utf-8")
    print("vecteurs régénérés dans", FIXTURE)
