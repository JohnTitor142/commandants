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
from pydantic import ValidationError

from .models import BuildMsg, FormMsg, JoinMsg, LineMsg, RecruitMsg, ReinforceMsg, client_msg
from .seats import Seats
from .sim import SNAPSHOT_EVERY, TICK_RATE, Settings, World

log = logging.getLogger("commandants")

MAX_CLIENTS = 16
MAX_MSGS_PER_SEC = 30
SEND_TIMEOUT = 0.5


def settings_from_env() -> Settings:
    return Settings(monsters=int(os.environ.get("MONSTERS", 2000)), waves=int(os.environ.get("WAVES", 20)),
                    difficulty=float(os.environ.get("DIFFICULTY", 1.0)))


world = World(settings_from_env())
connections: set[WebSocket] = set()
need_key: set[WebSocket] = set()        # connectés qui attendent leur premier état complet
owners: dict[WebSocket, int] = {}       # joueur -> son commandant
seats = Seats()                         # jeton de siège -> commandant (reprise après une coupure, voir seats.py)
seat_ws: dict[str, WebSocket] = {}      # jeton -> connexion qui tient le siège en ce moment
PLAYER_EVERY = 10                       # état privé de chaque joueur (or, file, dépôt) toutes les 0,5 s
stats = {"snapshot_bytes": 0, "tick_ms_max": 0.0}


def dumps(obj: dict) -> str:
    return json.dumps(obj, separators=(",", ":"))


async def _send(ws: WebSocket, payload: bytes) -> None:
    try:
        await asyncio.wait_for(ws.send_bytes(payload), SEND_TIMEOUT)
    except Exception:
        log.debug("envoi impossible", exc_info=True)  # le handler du websocket fera le ménage


async def _send_text(ws: WebSocket, text: str) -> None:
    try:
        await asyncio.wait_for(ws.send_text(text), SEND_TIMEOUT)
    except Exception:
        log.debug("envoi impossible", exc_info=True)


async def game_loop() -> None:
    dt = 1.0 / TICK_RATE
    next_t = time.perf_counter()
    while True:
        if expired := seats.expire(time.monotonic()):      # joueurs partis depuis trop longtemps : l'IA reprend
            for owner in expired:
                world.release_commander(owner)
            await broadcast_players()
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
        if world.tick % PLAYER_EVERY == 0:
            if owners:
                await asyncio.gather(*[_send_text(ws, dumps(world.player_state(o))) for ws, o in list(owners.items())])
            mines, game = dumps(world.mines_state()), dumps(world.game_state())   # communs à tous (spectateurs compris)
            await asyncio.gather(*[_send_text(ws, t) for ws in list(connections) for t in (mines, game)])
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
    await ws.send_text(dumps(world.static_info()))
    await ws.send_text(dumps(players_msg()))
    await ws.send_text(dumps(world.mines_state()))
    await ws.send_text(dumps(world.game_state()))
    need_key.add(ws)
    connections.add(ws)
    owner: int | None = None
    token: str | None = None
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
                if owner is not None:
                    continue
                name = msg.name.strip() or "Commandant"
                owner = seats.resume(msg.seat)            # il revient : son commandant lui était réservé
                if owner is not None:
                    token = msg.seat
                    old = seat_ws.get(token)
                    seat_ws[token] = ws                     # avant de fermer l'ancienne, sinon elle quitte le siège
                    if old is not None and old is not ws:   # même siège ouvert ailleurs : l'ancienne connexion cède
                        owners.pop(old, None)
                        await old.close(code=4000)
                    world.humans[owner] = name
                else:
                    owner = world.claim_commander(name)
                    token = seats.create(owner) if owner is not None else None
                await ws.send_text(dumps({"t": "you", "owner": owner, "seat": token}))   # None = spectateur
                if owner is not None:
                    seat_ws[token] = ws
                    owners[ws] = owner
                    await ws.send_text(dumps(world.player_state(owner)))
                await broadcast_players()
            elif isinstance(msg, LineMsg) and owner is not None:
                world.order_line(owner, msg.regs, msg.ax, msg.ay, msg.bx, msg.by)
            elif isinstance(msg, RecruitMsg) and owner is not None:
                world.recruit(owner, msg.kind)
                await ws.send_text(dumps(world.player_state(owner)))
            elif isinstance(msg, BuildMsg) and owner is not None:
                world.build_mine(owner, msg.dep)
                await ws.send_text(dumps(world.player_state(owner)))
                await ws.send_text(dumps(world.mines_state()))
            elif isinstance(msg, ReinforceMsg) and owner is not None:
                world.reinforce(owner, msg.regs)
                await ws.send_text(dumps(world.player_state(owner)))
            elif isinstance(msg, FormMsg) and owner is not None:
                world.form(owner)
                await ws.send_text(dumps(world.player_state(owner)))
    except (WebSocketDisconnect, RuntimeError, KeyError):
        pass
    finally:
        connections.discard(ws)
        need_key.discard(ws)
        owners.pop(ws, None)
        if token is not None and seat_ws.get(token) is ws:   # (pas si une autre connexion a repris le siège)
            del seat_ws[token]
            seats.leave(token, time.monotonic())             # commandant réservé : voir seats.py
            await broadcast_players()


def players_msg() -> dict:
    """Noms des joueurs par commandant ; `away` = ceux qui se sont déconnectés et dont le siège est réservé."""
    return {"t": "players", "names": world.players(), "away": sorted(seats.absent())}


async def broadcast_players() -> None:
    payload = dumps(players_msg())
    for ws in list(connections):
        try:
            await asyncio.wait_for(ws.send_text(payload), SEND_TIMEOUT)
        except Exception:
            log.debug("envoi impossible", exc_info=True)
