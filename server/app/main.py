"""Serveur réseau : FastAPI + WebSocket, boucle à tick fixe. Toute la logique de jeu est dans game.py."""
from __future__ import annotations

import asyncio
import gc
import json
import logging
import os
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from .game import SNAPSHOT_EVERY, TICK_RATE, Settings, World
from .models import AttackMsg, BuildMsg, JoinMsg, MoveMsg, RallyMsg, StopMsg, TrainMsg, client_msg

log = logging.getLogger("commandants")

MAX_MSGS_PER_SEC = 60              # un client normal envoie quelques ordres par seconde
SEND_TIMEOUT = 0.5


def settings_from_env() -> Settings:
    env = os.environ.get
    return Settings(
        map=env("MAP", "vallee"),
        fill_to=int(env("FILL_TO", 6)),
        end_seconds=float(env("END_SECONDS", 10)),
    )


world = World(settings_from_env())
connections: dict[int, WebSocket] = {}


def dumps(obj: dict) -> str:
    return json.dumps(obj, separators=(",", ":"))


async def _send(ws: WebSocket, payload: str) -> None:
    try:
        await asyncio.wait_for(ws.send_text(payload), SEND_TIMEOUT)
    except Exception:
        log.debug("envoi impossible", exc_info=True)  # le handler du websocket fera le ménage


async def broadcast() -> None:
    base = dumps(world.snapshot())
    sends = []
    for cid, ws in list(connections.items()):
        sends.append(_send(ws, f'{base[:-1]},"me":{dumps(world.me(cid))}}}'))  # seul "me" diffère par client
    if sends:
        await asyncio.gather(*sends)


async def game_loop() -> None:
    dt = 1.0 / TICK_RATE
    next_t = time.perf_counter()
    while True:
        if not connections:
            await asyncio.sleep(0.1)  # personne : on ne simule pas
            next_t = time.perf_counter()
            continue
        next_t += dt
        world.step(dt)
        if world.tick % SNAPSHOT_EVERY == 0:
            await broadcast()
        delay = next_t - time.perf_counter()
        if delay > 0:
            await asyncio.sleep(delay)
        else:
            next_t = time.perf_counter()  # retard : on ne rattrape pas


@asynccontextmanager
async def lifespan(_: FastAPI):
    gc.collect()
    gc.freeze()          # les objets créés au démarrage (carte, grille) ne sont plus rescannés par le ramasse-miettes
    task = asyncio.create_task(game_loop())
    yield
    task.cancel()


app = FastAPI(lifespan=lifespan)


@app.get("/health")
def health() -> dict:
    return {"ok": True, "players": world.real_count, "commanders": len(world.commanders),
            "units": len(world.units), "phase": world.phase, "tick": world.tick, "game": world.game_no,
            "commit": os.environ.get("SOURCE_COMMIT", "")}  # fourni par Coolify : la CI vérifie la version en ligne


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    cid: int | None = None
    window_start, count = time.monotonic(), 0
    try:
        while True:
            raw = await ws.receive_text()

            now = time.monotonic()
            if now - window_start >= 1.0:
                window_start, count = now, 0
            count += 1
            if count > MAX_MSGS_PER_SEC:
                await ws.close(code=1008)
                return

            try:
                msg = client_msg.validate_json(raw)
            except ValidationError:
                continue

            if isinstance(msg, JoinMsg):
                if cid is not None:
                    continue
                c = world.add_player(msg.name)
                if c is None:
                    await ws.close(code=1013)  # partie pleine
                    return
                cid = c.id
                connections[cid] = ws
                await ws.send_text(dumps(world.static_info(cid)))
            elif cid is None:
                continue
            elif isinstance(msg, MoveMsg):
                world.order_move(cid, msg.ids, msg.x, msg.y, attack=msg.am)
            elif isinstance(msg, AttackMsg):
                world.order_attack(cid, msg.ids, msg.target)
            elif isinstance(msg, StopMsg):
                world.order_stop(cid, msg.ids)
            elif isinstance(msg, BuildMsg):
                if world.build(cid, msg.kind, msg.x, msg.y) is None:
                    await ws.send_text(dumps({"t": "err", "m": world.last_error}))   # refusé : on dit pourquoi
            elif isinstance(msg, TrainMsg):
                world.train(cid, msg.building, msg.kind)
            elif isinstance(msg, RallyMsg):
                world.set_rally(cid, msg.building, msg.x, msg.y)
    except (WebSocketDisconnect, RuntimeError, KeyError):
        pass
    finally:
        if cid is not None:
            connections.pop(cid, None)
            world.remove_player(cid)
