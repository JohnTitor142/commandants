"""Diagnostic d'une partie jouée par les 4 IA : POURQUOI elle est perdue (docs/PLAN.md § 2).

    python -m tools.diag                          # graine 1, 20 vagues, horde de 2 000, Grand carrefour
    python -m tools.diag --seed 2 --monsters 4000 --factions royaume,nains,elfes,orcs
    python -m tools.diag --monster-hp 1.5 --monster-dps 1.2      # autre réglage de partie

Écrit toutes les --every s de jeu une ligne CSV par commandant (server/data/diag/diag_<carte>_<graine>.csv, à
ouvrir dans un tableur) et affiche un bilan PAR VAGUE puis PAR COMMANDANT. Le processus tourne en priorité
basse : le PC reste utilisable.

Ce qu'on cherche (hypothèses du plan) :
1. plafond de régiments plein (de fuyards) alors que l'IA voudrait racheter -> colonne `bloque_plafond_s`
2. l'IA ne dépense pas, ou n'a pas l'or -> `or`, `bloque_or_s`
3. chaîne de panique -> déroutes par cause (`deroutes_panique`)
4. vagues trop fortes -> fuites au QG par type, régiments anéantis sans déroute
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
import time
from pathlib import Path

import numpy as np

from app.content.units import BASE_DMG, REG_COST, UNITS
from app.sim import (
    AI_EVERY,
    CAUSES,
    FACTIONS,
    MAX_REGS_PER_OWNER,
    OWNERS,
    REG_EMPTY,
    REG_LINE,
    REG_REFORM,
    REG_ROUT,
    TICK_RATE,
    Settings,
    World,
)

NAMES = [u.id for u in UNITS]
CAUSE_COLS = ("pertes", "flanc", "panique")        # même ordre que sim.CAUSES


def low_priority() -> None:
    """Le calcul passe après le reste du PC (le jeu, le navigateur…)."""
    try:
        if sys.platform == "win32":
            import ctypes
            k = ctypes.windll.kernel32
            k.SetPriorityClass(k.GetCurrentProcess(), 0x4000)   # BELOW_NORMAL_PRIORITY_CLASS
        else:
            os.nice(10)
    except Exception:   # noqa: BLE001 — confort seulement
        pass


def blocked_reason(w: World, owner: int) -> str | None:
    """Ce qui empêche un commandant IA de racheter un poste vacant en ce moment (None = rien ne bloque, ou rien à
    racheter). Même logique que World._update_ai / World.recruit."""
    if owner in w.humans:
        return None
    coming = w.b_reg[(w.b_owner == owner) & (w.b_reg >= 0)]
    pending = w.queued(owner) + int((w.reg_state[coming] == REG_REFORM).sum()) + int(w.forming[owner] >= 0)
    want = w.vacant[owner][pending:]
    if not want:
        return None
    if w._used_regs(owner) + w.queued(owner) >= MAX_REGS_PER_OWNER:
        return "plafond"
    kind = w._roster_kind(owner, want[0][4])
    kind = w._ai_kind(owner, kind)
    if kind < 0:
        return "caserne"
    if w.gold[owner] < REG_COST[kind]:
        return "or"
    return "autre"


def fmt_kinds(counts: np.ndarray) -> str:
    return " ".join(f"{NAMES[k]}:{int(counts[k])}" for k in np.argsort(-counts) if counts[k] > 0)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--waves", type=int, default=20)
    p.add_argument("--seconds", type=float, default=2400, help="durée de jeu simulée au plus")
    p.add_argument("--every", type=float, default=5, help="s de jeu entre deux lignes du CSV")
    p.add_argument("--monsters", type=int, default=2000, help="monstres vivants au plus (serveur en ligne : 4000)")
    p.add_argument("--difficulty", type=float, default=1.0)
    p.add_argument("--map", default="grand-carrefour", help="carte (défaut : celle du jeu)")
    p.add_argument("--factions", default="", help="4 factions séparées par des virgules (défaut : tout Royaume)")
    p.add_argument("--monster-hp", type=float, default=None)
    p.add_argument("--monster-dps", type=float, default=None)
    p.add_argument("--out", default="", help="fichier CSV (défaut : data/diag/diag_<carte>_<graine>.csv)")
    a = p.parse_args()
    low_priority()

    kw = {}
    if a.factions:
        f = tuple(a.factions.split(","))
        if len(f) != OWNERS or any(x not in FACTIONS for x in f):
            p.error(f"--factions : {OWNERS} parmi {', '.join(FACTIONS)}")
        kw["factions"] = f
    if a.monster_hp is not None:
        kw["monster_hp"] = a.monster_hp
    if a.monster_dps is not None:
        kw["monster_dps"] = a.monster_dps
    w = World(Settings(monsters=a.monsters, seed=a.seed, waves=a.waves, difficulty=a.difficulty, map=a.map, **kw))
    print(f"Partie IA : graine {a.seed}, {a.waves} vagues, horde {a.monsters}, carte {a.map}, factions {w.faction}, "
          f"monstres PV x{w.s.monster_hp} dégâts x{w.s.monster_dps}")

    out = Path(a.out) if a.out else Path("data/diag") / f"diag_{a.map}_{a.seed}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    # BOM : Excel lit les accents ; fichier écrit au fil de la partie (lisible même si on l'interrompt)
    fh = open(out, "w", newline="", encoding="utf-8-sig")  # noqa: SIM115
    cw = csv.writer(fh, delimiter=";")
    cw.writerow(["t", "vague", "phase", "qg", "monstres", "fuites", "fuites_types", "commandant", "faction",
                 "en_ligne", "en_deroute", "en_rassemblement", "places", "file", "vacants_ligne", "vacants_reserve",
                 "or", "or_gagne", "depot", "soldats", "manquants", "moral_moyen", "moral_min",
                 *(f"deroutes_{c}" for c in CAUSE_COLS), "aneantis", "bloque_plafond_s", "bloque_or_s",
                 "bloque_autre_s"])

    dt = 1 / TICK_RATE
    every = max(1, int(a.every * TICK_RATE))
    n_c = len(CAUSES)
    # Compteurs de l'intervalle en cours (remis à zéro à chaque ligne du CSV) et de la vague en cours
    iv_routs = np.zeros((OWNERS, n_c), dtype=np.int64)
    iv_wiped = np.zeros(OWNERS, dtype=np.int64)
    iv_block = np.zeros((OWNERS, 3))                       # plafond, or, autre (s)
    wv_routs = np.zeros((OWNERS, n_c), dtype=np.int64)
    wv_wiped = np.zeros(OWNERS, dtype=np.int64)
    wv_block = np.zeros((OWNERS, 3))
    tot_routs = np.zeros((OWNERS, n_c), dtype=np.int64)
    tot_wiped = np.zeros(OWNERS, dtype=np.int64)
    tot_block = np.zeros((OWNERS, 3))
    gold_max = np.zeros(OWNERS)
    iv_leak0, wv_leak0 = w.leak_kinds.copy(), w.leak_kinds.copy()
    wv_hp0, wv_t0, wave = w.base_hp, 0.0, w.wave
    last_event = -1
    wave_rows = []
    t_start = time.perf_counter()

    def close_wave(t: float) -> None:
        leaked = w.leak_kinds - wv_leak0
        wave_rows.append((wave, t - wv_t0, wv_hp0, w.base_hp, leaked, wv_routs.sum(axis=0).copy(), int(wv_wiped.sum()),
                          wv_block.sum(axis=0).copy()))

    for _ in range(int(a.seconds * TICK_RATE)):
        prev_state, prev_owner, prev_hero = w.reg_state.copy(), w.reg_owner.copy(), w.reg_hero.copy()
        w.step(dt)
        t = w.tick / TICK_RATE
        # Déroutes (avec leur cause, celle que voit le joueur) et régiments anéantis SANS déroute
        for e in w.events:
            if e["tick"] > last_event:
                c = CAUSES.index(e["reason"])
                for arr in (iv_routs, wv_routs, tot_routs):
                    arr[e["owner"], c] += 1
        if w.events:
            last_event = max(last_event, max(e["tick"] for e in w.events))
        wiped = (prev_state == REG_LINE) & ~prev_hero & ((w.reg_state == REG_EMPTY) | (w.reg_state == REG_REFORM))
        if wiped.any():
            n = np.bincount(prev_owner[wiped], minlength=OWNERS)
            iv_wiped += n
            wv_wiped += n
            tot_wiped += n
        if w.tick % AI_EVERY == 0:
            for o in range(OWNERS):
                why = blocked_reason(w, o)
                if why:
                    i = ("plafond", "or").index(why) if why in ("plafond", "or") else 2
                    span = AI_EVERY * dt
                    iv_block[o, i] += span
                    wv_block[o, i] += span
                    tot_block[o, i] += span
        gold_max = np.maximum(gold_max, w.gold)

        if w.wave != wave:                                  # nouvelle vague : bilan de la précédente
            if wave > 0:
                close_wave(t)
            wave, wv_t0, wv_hp0 = w.wave, t, w.base_hp
            wv_leak0 = w.leak_kinds.copy()
            wv_routs[:] = 0
            wv_wiped[:] = 0
            wv_block[:] = 0
        over = w.phase in ("won", "lost")

        if w.tick % every == 0 or over:
            leaked = w.leak_kinds - iv_leak0
            iv_leak0 = w.leak_kinds.copy()
            n_mons = int((w.alive & (w.team == 1)).sum())
            for o in range(OWNERS):
                mine = (w.reg_owner == o) & (w.reg_state != REG_EMPTY) & ~w.reg_hero
                line = mine & (w.reg_state == REG_LINE)
                vac = w.vacant[o]
                mor = w.reg_morale[line]
                cw.writerow([round(t, 1), w.wave, w.phase, round(w.base_hp), n_mons, int(leaked.sum()),
                             fmt_kinds(leaked), o, w.faction[o], int(line.sum()),
                             int((mine & (w.reg_state == REG_ROUT)).sum()),
                             int((mine & (w.reg_state == REG_REFORM)).sum()), w._used_regs(o), w.queued(o),
                             sum(not p[5] for p in vac), sum(bool(p[5]) for p in vac), round(w.gold[o]),
                             round(w.gold_earned[o]), int(w.depot[o].sum()), int(w.reg_alive[mine].sum()),
                             int((w.reg_cap[line] - w.reg_alive[line]).clip(0).sum()),
                             round(float(mor.mean()), 1) if len(mor) else "",
                             round(float(mor.min()), 1) if len(mor) else "",
                             *iv_routs[o].tolist(), int(iv_wiped[o]), *np.round(iv_block[o], 1).tolist()])
            iv_routs[:] = 0
            iv_wiped[:] = 0
            iv_block[:] = 0
        if over:
            close_wave(t)
            break
    fh.close()
    t = w.tick / TICK_RATE
    real = time.perf_counter() - t_start

    # ---------------------------------------------------------------- bilan
    print(f"\nFIN à {t:.0f} s de jeu ({real:.0f} s de calcul) : "
          f"{ {'won': 'VICTOIRE', 'lost': 'DÉFAITE'}.get(w.phase, 'durée atteinte, partie en cours')} "
          f"à la vague {w.wave} ; QG {w.base_hp:.0f} PV ; tués {w.kills} ; régiments perdus {w.regs_lost}")
    print("\nPAR VAGUE   (déroutes : pertes / flanc-dos / panique ;"
          " bloqué = s cumulées des 4 IA qui voulaient racheter)")
    print(f"{'vague':>5} {'durée':>6} {'QG':>9} {'fuites':>7} {'déroutes':>11} {'anéantis':>8} "
          f"{'bloqué plafond/or/autre':>24}  fuites par type")
    for n, dur, hp0, hp1, leaked, routs, wiped, block in wave_rows:
        print(f"{n:>5} {dur:>5.0f}s {hp0:>4.0f}>{hp1:<4.0f} {int(leaked.sum()):>7} "
              f"{'/'.join(str(int(x)) for x in routs):>11} {wiped:>8} "
              f"{'/'.join(f'{x:.0f}' for x in block):>24}  {fmt_kinds(leaked)}")
    lk = w.leak_kinds
    print(f"\nFUITES AU QG : {int(lk.sum())} monstres ; PV perdus par type : "
          + " ".join(f"{NAMES[k]}:{lk[k] * BASE_DMG[k]:.0f}" for k in np.argsort(-lk * BASE_DMG) if lk[k] > 0))
    print("\nPAR COMMANDANT")
    print(f"{'cdt':>3} {'faction':<9} {'déroutes p/f/pa':>16} {'anéantis':>8} {'bloqué plafond':>14} {'bloqué or':>9} "
          f"{'or max':>7} {'or gagné':>8}")
    for o in range(OWNERS):
        print(f"{o:>3} {w.faction[o]:<9} {'/'.join(str(int(x)) for x in tot_routs[o]):>16} {int(tot_wiped[o]):>8} "
              f"{tot_block[o, 0]:>13.0f}s {tot_block[o, 1]:>8.0f}s {gold_max[o]:>7.0f} {w.gold_earned[o]:>8.0f}")
    print(f"\nCSV : {out.resolve()}")


if __name__ == "__main__":
    main()
