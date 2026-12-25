"""Jumeaux du client (17/12/2026) : l'aperçu des positions à l'arrivée (client/src/formations.js slotOffsets,
client/src/controls.js planLine) refait les calculs du serveur. Les vecteurs communs sont dans client/test/*.json ;
ce test vérifie qu'ils sont toujours ceux du serveur. Après un changement voulu : `python -m tests.test_client_twins`
les régénère (puis `npm test` côté client)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from app import sim
from app.content.buildings import WALL
from app.content.formations import slot_offsets
from app.content.heroes import paladin

FIXTURES = Path(__file__).resolve().parents[2] / "client" / "test"
SLOT_CASES = [(0, 10, 40), (0, 10, 37), (1, 8, 40), (1, 6, 15), (2, 10, 40), (3, 10, 40), (3, 10, 23), (0, 5, 3)]
# (régiments du commandant 0 pris dans l'ordre, ax, ay, bx, by) : tracés de longueurs diverses, et des clics
PLAN_CASES = [(2, 1400, 700, 1700, 700), (3, 1500, 500, 1500, 1100), (1, 1300, 900, 1450, 760),
              (2, 1600, 800, 1610, 805), (3, 900, 400, 902, 401), (2, 1500, 800, 1513, 800),
              (1, 1300, 900, 1468, 900)]      # 168 px : 10,5 rangées -> arrondi au pair (comme Python)


def slot_vectors() -> list[dict]:
    out = []
    for form, files, n in SLOT_CASES:
        lx, ly = slot_offsets(form, files, n, np.arange(n), sim.SPACING)
        out.append({"form": form, "files": files, "n": n,
                    "pts": [[round(float(a), 4), round(float(b), 4)] for a, b in zip(lx, ly, strict=True)]})
    return out


def plan_vectors() -> list[dict]:
    out = []
    for k, ax, ay, bx, by in PLAN_CASES:
        w = sim.World(sim.Settings(monsters=0))
        mine = [int(r) for r in np.flatnonzero((w.reg_owner == 0) & (w.reg_state == sim.REG_LINE) & ~w.reg_hero)][:k]
        w.reg_form[mine[0]] = 1 if k > 1 else 0          # une formation non triviale (coin) dans le lot
        regs = [{"id": r, "cx": round(float(w.reg_cx[r]), 3), "cy": round(float(w.reg_cy[r]), 3),
                 "face": round(float(w.reg_face[r]), 5), "files": int(w.reg_files[r]), "alive": int(w.reg_alive[r]),
                 "form": int(w.reg_form[r]), "cap": int(w.reg_cap[r])} for r in mine]
        for r in regs:                                    # le serveur part des mêmes valeurs arrondies que le client
            w.reg_cx[r["id"]], w.reg_cy[r["id"]], w.reg_face[r["id"]] = r["cx"], r["cy"], r["face"]
        w.order_line(0, mine, ax, ay, bx, by)
        out.append({"a": [ax, ay], "b": [bx, by], "regs": regs,
                    "plan": [{"id": r, "cx": round(float(w.reg_tx[r]), 3), "cy": round(float(w.reg_ty[r]), 3),
                              "face": round(float(w.reg_tface[r]), 5), "files": int(w.reg_tfiles[r])} for r in mine]})
    return out


def wall_vectors() -> list[dict]:
    """Mur de lumière du Paladin : (héros, début, fin du tracé ou None, longueur) -> centre et direction."""
    cases = [((0, 0), 100, 0, None, 180), ((0, 0), 60, 80, None, 260), ((50, 50), 50, 50, None, 180),
             ((0, 0), 100, 0, (100, 90), 180), ((0, 0), 100, 0, (100, 12), 180), ((300, 200), 180, 240, (90, 400), 260)]
    return [{"args": [*pos, x, y, to, size, paladin.WALL_DRAG],
             "out": [round(v, 4) for v in paladin.wall_line(pos, x, y, to, size)]} for pos, x, y, to, size in cases]


def garrison_vectors() -> list[dict]:
    """Régiment posté sur une muraille : murs (message `buildings`), arguments, résultat."""
    out = []
    for deg in (0, 180, 36):
        w = sim.World(sim.Settings(monsters=0))
        w.b_type[:] = -1                                     # (sans les casernes d'office des tests)
        ang = np.radians(deg)
        for i in range(9):
            x, y = round(1200 + 32 * i * np.cos(ang)), round(600 + 32 * i * np.sin(ang))
            b = w._add_building(WALL, 0, x, y, done=True)
            w.b_ang[b] = ang
        w.ramparts.refresh()
        walls = [r for r in w.buildings_state()["b"] if r[1] == WALL]
        x, y = walls[2][3], walls[2][4]
        face = float(np.arctan2(-np.cos(ang), np.sin(ang)))
        for args in ((x + 3, y + 5, None, 10, 40, 16.0, True), (x, y, None, 10, 40, 16.0, False),
                     (x, y - 4, face, 6, 40, 16.0, False), (x, y, face + 1.2, 6, 40, 16.0, False),
                     (x, y + 60, None, 6, 40, 16.0, True), (x, y, None, 4, 12, 16.0, True)):
            got = w.ramparts.garrison(*args)
            out.append({"walls": walls, "args": list(args), "out": got and [round(float(v), 4) for v in got]})
    return out


def joint_vectors() -> list[dict]:
    """Raccords entre deux murs, à plusieurs angles : murs (message `buildings`), [a, b, P, Q, na, nb]."""
    out = []
    for dx, dy, deg in ((0, 0, 90), (0, 0, -90), (24, 10, 90), (20, 0, 0), (-10, 5, 130), (60, 0, 0)):
        w = sim.World(sim.Settings(monsters=0))
        w.b_type[:] = -1
        c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
        for i in range(8):
            x, y = (1216 + 32 * i, 600) if i < 4 else (1328 + dx + c * (32 * i - 112), 600 + dy + s * (32 * i - 112))
            b = w._add_building(WALL, 0, round(x), round(y), done=True)
            w.b_ang[b] = 0 if i < 4 else np.radians(deg)
        w.ramparts.refresh()
        walls = [r for r in w.buildings_state()["b"] if r[1] == WALL]
        joints = [[a, b, *([round(float(v), 3) for v in p] for p in rest)] for a, b, *rest in w.ramparts.joints()]
        out.append({"walls": walls, "joints": joints})
    return out


def test_joint_vectors_are_the_servers():
    assert json.loads((FIXTURES / "joints.json").read_text(encoding="utf-8")) == json.loads(json.dumps(joint_vectors()))


def test_garrison_vectors_are_the_servers():
    assert json.loads((FIXTURES / "garrison.json").read_text(encoding="utf-8")) == json.loads(
        json.dumps(garrison_vectors()))


def test_wall_vectors_are_the_servers():
    text = (FIXTURES / "wall.json").read_text(encoding="utf-8")
    assert json.loads(text) == json.loads(json.dumps(wall_vectors()))


def test_slot_vectors_are_the_servers():
    assert json.loads((FIXTURES / "slots.json").read_text(encoding="utf-8")) == slot_vectors()


def test_plan_vectors_are_the_servers():
    assert json.loads((FIXTURES / "plan.json").read_text(encoding="utf-8")) == plan_vectors()


if __name__ == "__main__":
    (FIXTURES / "slots.json").write_text(json.dumps(slot_vectors()), encoding="utf-8")
    (FIXTURES / "plan.json").write_text(json.dumps(plan_vectors()), encoding="utf-8")
    (FIXTURES / "wall.json").write_text(json.dumps(wall_vectors()), encoding="utf-8")
    (FIXTURES / "joints.json").write_text(json.dumps(joint_vectors()), encoding="utf-8")
    (FIXTURES / "garrison.json").write_text(json.dumps(garrison_vectors()), encoding="utf-8")
    print("vecteurs régénérés dans", FIXTURES)
