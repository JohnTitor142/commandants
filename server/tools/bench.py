"""Mesure de la simulation sans réseau : temps par pas et taille des snapshots.

    python -m tools.bench                  # 2 000 monstres, 60 s de jeu simulées
    python -m tools.bench --monsters 3000 --seconds 120
    python -m tools.bench --seconds 120 --seed 2   # autre tirage (les fuites au QG varient d'une graine à l'autre)
    python -m tools.bench --waves 20 --seconds 1800   # une partie à vagues jouée par les 4 IA (jusqu'à la fin)
"""
from __future__ import annotations

import argparse
import time
import zlib

import numpy as np

from app.sim import FLOW_EVERY, REG_EMPTY, REG_ROUT, SNAPSHOT_EVERY, TICK_RATE, Settings, World


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--monsters", type=int, default=2000)
    p.add_argument("--seconds", type=float, default=60)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--waves", type=int, default=0, help="0 = horde sans fin (mesure) ; N = partie de N vagues")
    p.add_argument("--difficulty", type=float, default=1.0)
    p.add_argument("--map", default="classique", help="carte (app/maps/<map>.json)")
    a = p.parse_args()

    w = World(Settings(monsters=a.monsters, seed=a.seed, waves=a.waves, difficulty=a.difficulty, map=a.map))
    last_wave = 0
    dt = 1 / TICK_RATE
    times, raw, comp, keys, units, routs, flows = [], [], [], [], [], 0, []
    prev_state = w.reg_state.copy()
    for _ in range(int(a.seconds * TICK_RATE)):
        t0 = time.perf_counter()
        w.step(dt)
        if a.waves and w.wave != last_wave:
            last_wave = w.wave
            print(f"  {w.tick / TICK_RATE:6.0f} s : vague {w.wave} ; QG {w.base_hp:.0f} PV ; régiments perdus "
                  f"{w.regs_lost} ; or {w.gold.astype(int).tolist()}")
            print(f"           héros : niveaux {[h.level for h in w.heroes]} ; XP {[round(h.xp) for h in w.heroes]}")
        if a.waves and w.phase in ("won", "lost"):
            print(f"  {w.tick / TICK_RATE:6.0f} s : FIN, {'VICTOIRE' if w.phase == 'won' else 'DÉFAITE'} à la vague "
                  f"{w.wave} ; QG {w.base_hp:.0f} PV ; tués {w.kills} ; régiments perdus {w.regs_lost}")
            break
        times.append((time.perf_counter() - t0) * 1000)
        if w.tick % FLOW_EVERY == 1:
            flows.append(w.flow_ms)
        routs += int(((prev_state != REG_ROUT) & (w.reg_state == REG_ROUT)).sum())
        prev_state = w.reg_state.copy()
        if w.tick % SNAPSHOT_EVERY == 0:
            want_key = w.tick % (SNAPSHOT_EVERY * 20) == 0
            delta, key = w.snapshot(want_key=want_key)
            if w.tick > TICK_RATE:
                raw.append(len(delta))
                comp.append(len(zlib.compress(delta, 6)))   # ~ ce que fait la compression WebSocket
            if key:
                keys.append(len(zlib.compress(key, 6)))
            s, m = w.counts()
            units.append(s + m)

    t = np.array(times[TICK_RATE:])              # on ignore la 1re seconde (chauffe)
    per_s = TICK_RATE / SNAPSHOT_EVERY
    print(f"unités en jeu      : moyenne {np.mean(units):.0f}, max {max(units)}")
    print(f"temps par pas      : moyenne {t.mean():.2f} ms, p95 {np.percentile(t, 95):.2f} ms, max {t.max():.2f} ms"
          f"  (budget {1000 / TICK_RATE:.0f} ms à {TICK_RATE} Hz)")
    print(f"snapshot (delta)   : {np.mean(raw) / 1024:.1f} Ko brut, {np.mean(comp) / 1024:.1f} Ko compressé")
    print(f"débit par client   : {np.mean(raw) * per_s / 1024:.0f} Ko/s brut, {np.mean(comp) * per_s / 1024:.0f} Ko/s"
          f" compressé")
    print(f"état complet       : {np.mean(keys) / 1024:.1f} Ko compressé (une fois, à la connexion)")
    print(f"carte de flux      : {np.mean(flows):.2f} ms en moyenne (toutes les {FLOW_EVERY} pas)")
    regs = int((w.reg_state != REG_EMPTY).sum())
    mins = w.tick / TICK_RATE / 60
    print(f"économie           : {w.gold_earned.sum():.0f} or gagné ({w.gold_earned.sum() / mins:.0f}/min"
          f" pour 4 commandants) ; {regs} régiments en jeu ; dépôts : {w.depot.sum(axis=1).tolist()}")
    print(f"monstres tués      : {w.kills} ; arrivés au QG : {w.leaks} ({w.leaks / mins:.0f}/min) ;"
          f" déroutes : {routs}")


if __name__ == "__main__":
    main()
