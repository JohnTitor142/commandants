"""Parties IA contre IA sans réseau : durée d'une partie, coût des ticks, taille des snapshots.

    python tools/simulate.py                       # 5 parties (graines 1 à 5) : qui gagne, en combien de temps
    python tools/simulate.py --seeds 7 --minutes 30
    python tools/simulate.py --stress --minutes 8  # QG indestructibles : les armées grossissent sans fin de partie
    python tools/simulate.py --stress --army 240 --minutes 8   # + 40 unités par IA dès le départ (plafond)
    python tools/simulate.py --seeds 1 2 3 4 5 6 7 8 --jobs 4  # 4 parties en parallèle (durées et vainqueurs ;
                                                               # les temps de tick sont alors faussés)

Mesures (temps processeur réel de cette machine) : médiane, 99e centile et pire tick, nombre de ticks au-delà
du budget (33 ms à 30 Hz), taille moyenne / max d'un snapshot JSON et débit par client à 15 snapshots/s.
Un tick lent est aussi chronométré en temps PROCESSEUR : si le temps processeur est bien plus court que le temps
réel, c'est que le système a interrompu le programme (autre logiciel), pas que le jeu a trop calculé.
"""
from __future__ import annotations

import argparse
import gc
import json
import statistics
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # console Windows : pas de plantage sur un accent
from app.game import SNAPSHOT_EVERY, TICK_RATE, UNITS, Settings, World  # noqa: E402

BUDGET = 1.0 / TICK_RATE


def _cpu_clock():
    """Horloge du temps PROCESSEUR du fil d'exécution, en secondes. Sous Windows, process_time() n'avance que par
    pas de 15,6 ms : on compte plutôt les cycles processeur (QueryThreadCycleTime), étalonnés une fois."""
    if sys.platform != "win32":
        return time.thread_time
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.windll.kernel32
    k32.GetCurrentThread.restype = wintypes.HANDLE
    k32.QueryThreadCycleTime.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_ulonglong)]
    thread = k32.GetCurrentThread()
    buf = ctypes.c_ulonglong()

    def cycles() -> int:
        k32.QueryThreadCycleTime(thread, ctypes.byref(buf))
        return buf.value

    c0, t0 = cycles(), time.perf_counter()
    while time.perf_counter() - t0 < 0.2:      # boucle active : temps réel ≈ temps processeur
        pass
    hz = (cycles() - c0) / (time.perf_counter() - t0)
    return lambda: cycles() / hz


cpu_clock = _cpu_clock()


def run(seed: int, minutes: float, stress: bool, verbose: bool, army: int = 0) -> dict:
    w = World(Settings(fill_to=6), seed=seed)
    w.start_ai_match()
    if stress:
        for team in (0, 1):
            w.hq(team).hp = 1e12
    kinds = list(UNITS)
    for c in w.commanders.values():           # armée de départ (mesure de charge) : au point de rassemblement
        gx, gy = w._gather_point(c)
        for i in range(army // len(w.commanders)):
            w._add_unit(c, kinds[i % len(kinds)], gx + (i % 8) * 30 - 105, gy + (i // 8) * 30 - 60)
    dt = 1.0 / TICK_RATE
    ticks, cpus, slow, sizes = [], [], [], []
    trained, built = Counter(), Counter()
    gc.collect()
    gc.freeze()                       # comme au démarrage du serveur : les objets permanents ne sont plus rescannés
    for i in range(int(minutes * 60 * TICK_RATE)):
        t, c = time.perf_counter(), cpu_clock()
        w.step(dt)
        el = time.perf_counter() - t
        cpu = cpu_clock() - c
        trained.update(u.kind for u in w._new_units)
        built.update(w.buildings[ev[1]].kind for ev in w.events if ev[0] == "build" and ev[1] in w.buildings)
        if w.units and len(w.units) >= (min(200, army or 200) if stress else 0):
            ticks.append(el)
            cpus.append(cpu)
        if el > BUDGET:
            slow.append((round(el * 1000, 1), round(cpu * 1000, 1), round(w.now), len(w.units)))
        if i % SNAPSHOT_EVERY == 0:
            sizes.append(len(json.dumps(w.snapshot(), separators=(",", ":"))))
        if verbose and i % (TICK_RATE * 60) == 0:
            hq = [w.hq(t) for t in (0, 1)]
            print(f"  {w.now / 60:4.0f} min : {len(w.units):3d} unités, {len(w.buildings):2d} bâtiments, "
                  f"PV des QG {[round(h.hp) if h and h.hp < 1e9 else '∞' for h in hq]}")
        if w.phase == "end":
            break
    ticks.sort()
    per_s = TICK_RATE // SNAPSHOT_EVERY        # snapshots par seconde
    q = lambda p: ticks[min(len(ticks) - 1, int(len(ticks) * p))] * 1000 if ticks else 0.0
    return {
        "seed": seed, "winner": w.winner, "duration": round(w.now - w.started_at), "units_max": len(w.units),
        "ticks": len(ticks), "median_ms": round(q(0.5), 2), "p99_ms": round(q(0.99), 2),
        "max_ms": round(ticks[-1] * 1000, 1) if ticks else 0.0, "slow": slow,
        "cpu_max_ms": round(max(cpus) * 1000, 1) if cpus else 0.0,
        "cpu_slow": sum(1 for c in cpus if c > BUDGET),
        "snap_avg": round(statistics.mean(sizes)), "snap_max": max(sizes),
        "kbps": round(statistics.mean(sizes) * TICK_RATE / SNAPSHOT_EVERY / 1024, 1),
        "kbps_peak": round(max(sum(sizes[i:i + per_s]) for i in range(max(1, len(sizes) - per_s + 1))) / 1024, 1),
        "fields": w.fields.computed, "trained": dict(trained.most_common()), "built": dict(built.most_common()),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seeds", type=int, nargs="*", default=[1, 2, 3, 4, 5])
    ap.add_argument("--minutes", type=float, default=30)
    ap.add_argument("--stress", action="store_true", help="QG indestructibles (mesure de charge)")
    ap.add_argument("--army", type=int, default=0, help="unités données d'emblée (réparties entre les 6 IA)")
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("--jobs", type=int, default=1, help="parties simulées en parallèle (faussent les temps de tick)")
    a = ap.parse_args()
    if a.jobs > 1:
        with ProcessPoolExecutor(a.jobs) as ex:
            n = len(a.seeds)
            results = list(ex.map(run, a.seeds, [a.minutes] * n, [a.stress] * n, [False] * n, [a.army] * n))
    else:
        results = (run(seed, a.minutes, a.stress, a.verbose, a.army) for seed in a.seeds)
    wins = Counter()
    for r in results:
        seed = r["seed"]
        wins[r["winner"]] += 1
        mins, secs = divmod(r["duration"], 60)
        end = (f"victoire {'Bleu' if r['winner'] == 0 else 'Rouge'} en {mins} min {secs:02d}"
               if r["winner"] is not None else f"pas de vainqueur après {mins} min")
        print(f"graine {seed} : {end} ; ticks{' (≥ 200 unités)' if a.stress else ''} : médiane {r['median_ms']} ms, "
              f"p99 {r['p99_ms']} ms, pire {r['max_ms']} ms ({len(r['slow'])} > 33 ms) ; temps processeur : pire "
              f"{r['cpu_max_ms']} ms ({r['cpu_slow']} > 33 ms) ; unités en fin : "
              f"{r['units_max']} ; snapshot moyen {r['snap_avg']} o (max {r['snap_max']}) = {r['kbps']} Ko/s/client "
              f"en moyenne, "
              f"{r['kbps_peak']} Ko/s sur la pire seconde")
        for el, cpu, t, n in sorted(r["slow"], reverse=True)[:5]:
            print(f"    tick lent : {el} ms (processeur {cpu} ms) à {t} s, {n} unités")
        if a.verbose or a.jobs > 1:
            print(f"    unités formées : {r['trained']}")
            print(f"    bâtiments : {r['built']}")
    if len(a.seeds) > 1:
        print(f"bilan : Bleu {wins[0]}, Rouge {wins[1]}, sans vainqueur {wins[None]}")


if __name__ == "__main__":
    main()
