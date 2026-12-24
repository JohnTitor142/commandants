"""Gisements d'une carte (éditeur, 22/12/2026) : avertissements sur leur place, d'après les règles des ouvriers."""
import pytest

from app.content.maps import HOME_PLACES, available, load, parse
from app.content.workers import HOME_DEPOSIT_R, MINE_SLOTS
from app.sim import Settings, World, map_preview

BX, BY = 2400, 1600
HOME = [[BX, BY - 440, 2], [BX + 440, BY, 2], [BX, BY + 440, 2], [BX - 440, BY, 2]]   # carte neuve de l'éditeur
GOOD = {"base": [BX, BY], "size": [4800, 3200], "spawns": [[2400, 60, 360, 40]],
        "sectors": {"facing": 45, "arc": 360, "ellipse": False, "fan": 1.0}}


def warnings(deposits, **kw) -> list[str]:
    out = map_preview(parse("t", {**GOOD, "deposits": deposits, **kw}))["warnings"]
    return [w for w in out if "gisement" in w]


def test_a_new_map_of_the_editor_has_no_warning():
    assert map_preview(parse("t", {**GOOD, "deposits": HOME}))["warnings"] == []


@pytest.mark.parametrize("name", available())
def test_maps_of_the_game_have_well_placed_deposits(name):
    known = {"circular": "gisement 10 : trop près"}        # touche un coin d'obstacle (3 % du tour) : y 3000 -> 3020
    w = [w for w in map_preview(load(name))["warnings"] if "gisement" in w]
    assert [x for x in w if name not in known or not x.startswith(known[name])] == []


def test_no_deposit_near_the_hq():
    for deposits in ([], [[BX + HOME_DEPOSIT_R + 20, BY, 2]] * 3):
        w = warnings(deposits)
        assert len(w) == 1 and "aucun gisement accessible" in w[0]
    assert warnings([[BX + HOME_DEPOSIT_R - 20, BY, 2]] * 3) == []


def test_too_few_places_near_the_hq():
    assert 2 * MINE_SLOTS < HOME_PLACES <= 3 * MINE_SLOTS
    assert warnings(HOME[:3]) == []
    assert any("16 places" in w for w in warnings(HOME[:2]))
    # les autres, plus loin, ne comptent pas : les ouvriers de départ vont aux plus proches (World._home_deposit)
    assert any("8 places" in w for w in warnings([HOME[0], [BX + 640, BY, 2], [BX - 640, BY, 2]]))


def test_a_deposit_that_cannot_be_reached():
    ring = [[3520, 480, 320, 64], [3520, 736, 320, 64], [3520, 480, 64, 320], [3776, 480, 64, 320]]
    w = warnings([*HOME, [3680, 640, 4]], obstacles=ring)
    assert len(w) == 1 and w[0].startswith("gisement 4 : aucun chemin")
    # seul gisement proche, mais enfermé : il ne met personne à l'abri (murs à 400 px du QG au moins)
    ring = [[2816, 1440, 256, 64], [2816, 1696, 256, 64], [2816, 1440, 64, 320], [3008, 1440, 64, 320]]
    w = warnings([[2944, 1600, 2]], obstacles=ring)
    assert len(w) == 2 and "aucun chemin" in w[0] and "aucun gisement accessible" in w[1]


@pytest.mark.parametrize("gap, bad", [(10, True), (30, True), (40, False), (64, False)])
def test_a_deposit_against_an_obstacle(gap, bad):
    w = warnings([*HOME, [3840 - gap, 1000, 4]], obstacles=[[3840, 800, 320, 400]])
    assert bool(w) == bad and all("gisement 4 : trop près" in x for x in w)


def test_a_deposit_on_the_edge_of_the_map():
    assert any("gisement 4 : trop près" in x for x in warnings([*HOME, [10, 1000, 4]]))


def test_same_home_deposits_as_the_game():
    w = World(Settings(monsters=0, waves=0, map="grand-carrefour"))
    assert {w._home_deposit(o) for o in range(4)} <= {0, 1, 2, 3}
    assert (w.dep_dist[:4] <= w.dep_dist.min() + 100).all()
