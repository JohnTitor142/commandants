"""Serveur réseau : FastAPI + WebSocket, boucle à tick fixe. Toute la simulation est dans sim.py.

Étape 0 (prototype de mesure) : le client ne fait que regarder ; il reçoit un message JSON « hello » (carte), puis
des snapshots BINAIRES 10 fois par seconde : un état complet à l'arrivée, puis seulement les différences
(voir World.snapshot et client/src/protocol.js).
"""
from __future__ import annotations

import asyncio
import gc
import json
import logging
import os
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from .sim import SNAPSHOT_EVERY, TICK_RATE, Settings, World

log = logging.getLogger("commandants")

MAX_CLIENTS = 16
MAX_MSGS_PER_SEC = 30
SEND_TIMEOUT = 0.5


def settings_from_env() -> Settings:
    return Settings(monsters=int(os.environ.get("MONSTERS", 2000)))


world = World(settings_from_env())
connections: set[WebSocket] = set()
need_key: set[WebSocket] = set()        # connectés qui attendent leur premier état complet
stats = {"snapshot_bytes": 0, "tick_ms_max": 0.0}


async def _send(ws: WebSocket, payload: bytes) -> None:
    try:
        await asyncio.wait_for(ws.send_bytes(payload), SEND_TIMEOUT)
    except Exception:
        log.debug("envoi impossible", exc_info=True)  # le handler du websocket fera le ménage


async def game_loop() -> None:
    dt = 1.0 / TICK_RATE
    next_t = time.perf_counter()
    while True:
        if not connections:
            await asyncio.sleep(0.1)  # personne ne regarde : on ne simule pas
            next_t = time.perf_counter()
            continue
        next_t += dt
        t0 = time.perf_counter()
        world.step(dt)
        if world.tick % SNAPSHOT_EVERY == 0:
            # Les clients déjà synchronisés reçoivent les différences ; les nouveaux, un état complet (keyframe).
            fresh = [ws for ws in connections if ws in need_key]
            delta, key = world.snapshot(want_key=bool(fresh))
            stats["snapshot_bytes"] = len(delta)
            sends = [_send(ws, key if ws in need_key else delta) for ws in list(connections)]
            need_key.difference_update(fresh)
            await asyncio.gather(*sends)
        stats["tick_ms_max"] = max(stats["tick_ms_max"] * 0.999, (time.perf_counter() - t0) * 1000)
        delay = next_t - time.perf_counter()
        if delay > 0:
            await asyncio.sleep(delay)
        else:
            next_t = time.perf_counter()  # retard : on ne rattrape pas


@asynccontextmanager
async def lifespan(_: FastAPI):
    gc.collect()
    gc.freeze()
    task = asyncio.create_task(game_loop())
    yield
    task.cancel()


app = FastAPI(lifespan=lifespan)


@app.get("/health")
def health() -> dict:
    soldiers, monsters = world.counts()
    return {"ok": True, "clients": len(connections), "tick": world.tick, "soldiers": soldiers,
            "monsters": monsters, "sim_ms": round(world.sim_ms, 2), "tick_ms_max": round(stats["tick_ms_max"], 2),
            "snapshot_bytes": stats["snapshot_bytes"],
            "commit": os.environ.get("SOURCE_COMMIT", "")}  # fourni par Coolify : la CI vérifie la version en ligne


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    if len(connections) >= MAX_CLIENTS:
        await ws.close(code=1013)
        return
    await ws.send_text(json.dumps(world.static_info(), separators=(",", ":")))
    need_key.add(ws)
    connections.add(ws)
    window_start, count = time.monotonic(), 0
    try:
        while True:
            await ws.receive_text()        # étape 0 : aucun ordre n'est encore accepté ; on limite le débit
            now = time.monotonic()
            if now - window_start >= 1.0:
                window_start, count = now, 0
            count += 1
            if count > MAX_MSGS_PER_SEC:
                await ws.close(code=1008)
                return
    except (WebSocketDisconnect, RuntimeError, KeyError):
        pass
    finally:
        connections.discard(ws)
        need_key.discard(ws)
