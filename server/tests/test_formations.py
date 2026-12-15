"""Géométrie des formations (app/content/formations.py) : places distinctes, encombrement exact, formes attendues ;
puis dans la partie : formation par défaut des types, changement de formation, protocole."""
import numpy as np
import pytest

from app import sim
from app.content.formations import COLUMN, COLUMN_FILES, LINE, SQUARE, WEDGE, extent, slot_offsets
from app.content.units import KIND_FORMS, KIND_INDEX
from app.models import FormationMsg, client_msg

S = 16.0
DT = 1.0 / sim.TICK_RATE
WOLF, GRUNT, JAVELIN = 3, 1, 4                          # places des régiments de départ de la horde orque


def orc_world() -> sim.World:
    return sim.World(sim.Settings(monsters=0, factions=("orcs", "royaume", "royaume", "royaume")))


def run(w: sim.World, seconds: float) -> None:
    for _ in range(round(seconds * sim.TICK_RATE)):
        w.step(DT)


def soldier_gaps(w: sim.World, r: int) -> float:
    """Écart moyen (px) entre les soldats d'un régiment et leurs places."""
    s = np.flatnonzero(w.alive & (w.reg == r))
    lx, ly = slot_offsets(w.reg_form[r], w.reg_files[r], len(s), w.slot[s], S)
    f = w.reg_face[r]
    gx = w.reg_cx[r] + lx * np.cos(f) - ly * np.sin(f)
    gy = w.reg_cy[r] + lx * np.sin(f) + ly * np.cos(f)
    return float(np.hypot(w.x[s] - gx, w.y[s] - gy).mean())


def places(form, files, n):
    lx, ly = slot_offsets(np.full(n, form), np.full(n, files), np.full(n, n), np.arange(n), S)
    return lx, ly


@pytest.mark.parametrize("form", [LINE, WEDGE, COLUMN, SQUARE])
@pytest.mark.parametrize("files", [2, 4, 7, 10, 20])
@pytest.mark.parametrize("n", [1, 2, 4, 8, 12, 15, 20, 30, 39, 40])
def test_places_are_distinct_and_inside_the_extent(form, files, n):
    lx, ly = places(form, files, n)
    if n > 1:
        d = np.hypot(lx[:, None] - lx[None, :], ly[:, None] - ly[None, :]) + np.eye(n) * 1e9
        assert d.min() >= 0.85 * S                       # personne l'un sur l'autre
    width, depth, point = extent(form, files, n, S)
    assert lx.max() <= 1e-9 and -lx.min() <= depth + 1e-6   # premier rang devant, rien au-delà de la profondeur
    assert np.abs(ly).max() <= width / 2 + 1e-6
    assert 0 <= point <= depth + 1e-9


def test_line_is_the_original_rectangle():
    lx, ly = places(LINE, 10, 40)
    assert sorted(set(np.round(-lx / S).astype(int))) == [0, 1, 2, 3]
    assert np.allclose(ly[:10], (np.arange(10) - 4.5) * S)


def test_wedge_has_one_rider_at_the_point_then_widens():
    lx, ly = places(WEDGE, 10, 15)                        # 15 cavaliers : rangs de 1, 2, 3, 4, 5
    assert lx[0] == 0 and ly[0] == 0
    rows = np.round(-lx / (S * 0.87)).astype(int)
    assert np.bincount(rows).tolist() == [1, 2, 3, 4, 5]
    assert extent(WEDGE, 10, 15, S)[0] == 4 * S
    lx, ly = places(WEDGE, 3, 12)                         # plafonné à 3 de large : 1, 2, 3, puis 3 et 3
    rows = np.round(-lx / (S * 0.87)).astype(int)
    assert np.bincount(rows).tolist() == [1, 2, 3, 3, 3]


def test_column_is_narrow_whatever_the_drawn_width():
    lx, ly = places(COLUMN, 20, 40)
    assert len(set(np.round(ly, 3))) == COLUMN_FILES
    assert extent(COLUMN, 20, 40, S)[:2] == ((COLUMN_FILES - 1) * S, 9 * S)


def test_square_faces_every_side_and_is_centred():
    lx, ly = places(SQUARE, 10, 40)                       # côté 7 : 24 dehors + 16 dedans
    side = extent(SQUARE, 10, 40, S)[0]
    assert side == 6 * S
    assert abs(ly.mean()) < 1e-6 and abs(lx.mean() + side / 2) < 1e-6
    for edge in (lx == 0, lx == -side, ly == side / 2, ly == -side / 2):
        assert edge.sum() == 7                            # chaque côté est tenu
    lx, ly = places(SQUARE, 10, 8)                        # petit régiment : un seul anneau, régulier
    assert abs(ly.mean()) < 1e-6


def test_each_type_has_its_default_formation():
    assert KIND_FORMS[KIND_INDEX["knight"]][0] == WEDGE and KIND_FORMS[KIND_INDEX["wolf"]][0] == WEDGE
    assert KIND_FORMS[KIND_INDEX["sword"]] == (LINE, COLUMN, SQUARE)
    assert KIND_FORMS[KIND_INDEX["archer"]] == (LINE, COLUMN)
    assert KIND_FORMS[KIND_INDEX["hero"]] == (LINE,)
    w = orc_world()
    assert w.reg_kind[WOLF] == KIND_INDEX["wolf"] and w.reg_form[WOLF] == WEDGE
    assert w.reg_form[GRUNT] == LINE and w.reg_form[w.hero_reg[0]] == LINE
    assert soldier_gaps(w, WOLF) < 1e-6                 # l'armée de départ est posée en coin


def test_set_formation_checks_owner_and_allowed_forms():
    w = orc_world()
    assert w.set_formation(0, [WOLF, GRUNT, JAVELIN], SQUARE) == [GRUNT]   # loups et javelots : pas de carré
    assert w.set_formation(1, [WOLF], LINE) == []                         # pas à lui
    assert w.set_formation(0, [w.hero_reg[0]], COLUMN) == []              # le héros reste seul
    assert w.set_formation(0, [WOLF, JAVELIN], COLUMN) == [WOLF, JAVELIN]
    assert (w.reg_form[[WOLF, GRUNT, JAVELIN]] == [COLUMN, SQUARE, COLUMN]).all()
    assert isinstance(client_msg.validate_python({"t": "formation", "regs": [3], "form": 1}), FormationMsg)
    for bad in ({"t": "formation", "regs": [], "form": 1}, {"t": "formation", "regs": [3], "form": 4}):
        with pytest.raises(ValueError):
            client_msg.validate_python(bad)


def test_soldiers_take_their_new_places_and_the_snapshot_carries_the_formation():
    w = orc_world()
    run(w, 0.5)
    w.set_formation(0, [GRUNT], SQUARE)
    run(w, 6)
    assert soldier_gaps(w, GRUNT) < 3
    key = w.snapshot(want_key=True)[1]
    head = np.frombuffer(key, sim.HEADER, 1)[0]
    regs = np.frombuffer(key, sim.REG_DTYPE, int(head["nreg"]), sim.HEADER.itemsize)
    state = {int(i): int(s) for i, s in zip(regs["id"], regs["state"], strict=True)}
    assert state[GRUNT] >> 3 == SQUARE and state[WOLF] >> 3 == WEDGE and state[JAVELIN] >> 3 == LINE
    assert state[GRUNT] & 3 == sim.REG_LINE


@pytest.mark.parametrize("form", [WEDGE, COLUMN, LINE])
def test_a_wedge_or_a_column_marches_and_arrives_in_shape(form):
    w = orc_world()
    w.set_formation(0, [WOLF], form)
    x0, y0 = float(w.reg_cx[WOLF]), float(w.reg_cy[WOLF])
    w.order_line(0, [WOLF], x0 - 300, y0 + 500, x0 - 300, y0 + 500)        # en terrain dégagé
    for _ in range(40 * sim.TICK_RATE):
        w.step(DT)
        if not w.reg_moving[WOLF]:
            break
    assert not w.reg_moving[WOLF]
    run(w, 4)
    assert soldier_gaps(w, WOLF) < 3


def _rear_drain(form: int) -> float:
    """Moral perdu en 1 s par un régiment de brutes qu'un monstre frappe de dos, dans cette formation."""
    w = orc_world()
    w.set_formation(0, [GRUNT], form)
    run(w, 8)                                            # les soldats ont rejoint leurs places
    s = int(np.flatnonzero(w.alive & (w.reg == GRUNT))[0])
    f = w.reg_face[GRUNT]
    m = w._spawn(1, KIND_INDEX["goblin"], w.x[s] - np.cos(f) * 20, w.y[s] - np.sin(f) * 20)   # derrière lui
    before = float(w.reg_morale[GRUNT])
    w._flank_pressure(np.array([m]), np.array([s]), 1.0)
    return before - float(w.reg_morale[GRUNT])


def test_the_square_ignores_rear_attacks_and_wedge_and_column_suffer_more():
    line = _rear_drain(LINE)
    assert line > 0
    assert _rear_drain(SQUARE) == 0
    assert _rear_drain(COLUMN) == pytest.approx(1.5 * line)


def _march_distance(form: int, seconds: float = 3.0) -> float:
    w = orc_world()
    w.set_formation(0, [GRUNT], form)
    x0, y0 = float(w.reg_cx[GRUNT]), float(w.reg_cy[GRUNT])
    w.order_line(0, [GRUNT], x0 - 900, y0, x0 - 900, y0)
    run(w, seconds)
    return float(np.hypot(w.reg_cx[GRUNT] - x0, w.reg_cy[GRUNT] - y0))


def test_column_marches_faster_and_square_slower():
    line = _march_distance(LINE)
    assert _march_distance(COLUMN) > 1.15 * line
    assert _march_distance(SQUARE) < 0.6 * line


def test_a_square_does_not_charge_but_a_wedge_does():
    w = orc_world()
    w.set_formation(0, [GRUNT], SQUARE)
    run(w, 0.1)
    w.reg_run[[WOLF, GRUNT]] = 5.0                       # ont marché assez longtemps
    w.reg_moving[[WOLF, GRUNT]] = True
    w._contact = np.zeros(len(w.reg_state), dtype=bool)
    w._contact[[WOLF, GRUNT]] = True                     # et touchent la horde
    w._update_charges(DT, np.flatnonzero(w.alive))
    assert w.reg_charge[WOLF] > 0 and w.reg_charge[GRUNT] == 0
