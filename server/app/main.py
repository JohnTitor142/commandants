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
import secrets
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from . import journal
from .accounts import AccountError, Accounts, Limiter
from .content.bestiary import MONSTER_IDS
from .content.maps import DEFAULT_MAP, TEST_MAP, catalog, delete_user_map, find, load, parse, path_for, save_user_map
from .content.units import UNITS
from .models import (
    AbilityMsg,
    AmmoMsg,
    AugmentMsg,
    AuthMsg,
    Bestiary,
    CancelRecruitMsg,
    CastMsg,
    ConstructMsg,
    Credentials,
    FactionMsg,
    ForgeMsg,
    FormationMsg,
    FormMsg,
    GiveMsg,
    HarassMsg,
    HeroInputMsg,
    HeroMsg,
    JoinMsg,
    Keybinds,
    LeaveMsg,
    LineMsg,
    MapMsg,
    ParamsMsg,
    PingMsg,
    PromptAnswerMsg,
    RaidMsg,
    RecruitMsg,
    RefillMsg,
    ReinforceMsg,
    RelicMsg,
    ResearchMsg,
    RoomRequest,
    ScrapMsg,
    SeatMsg,
    SessionMsg,
    StopMsg,
    SupplyMsg,
    TalentMsg,
    TrainMsg,
    UpgradeMsg,
    WallMsg,
    WorkMsg,
    client_msg,
)
from .rooms import HOME, Room, Rooms
from .sim import FACTIONS, OWNER_NAMES, OWNERS, SNAPSHOT_EVERY, TICK_RATE, Settings, World, map_preview, map_view

log = logging.getLogger("commandants")

MAX_CLIENTS = 16
GUEST_NAME = "Commandant"       # nom envoyé par un client sans pseudo
MAX_MSGS_PER_SEC = 30
SEND_TIMEOUT = 0.5


def settings_from_env() -> Settings:
    # FACTIONS : faction de départ des 4 commandants (ceux de l'IA), séparées par des virgules
    factions = tuple(f.strip() for f in os.environ.get("FACTIONS", "royaume,nains,elfes,moderne").split(","))
    if len(factions) != OWNERS or any(f not in FACTIONS for f in factions):
        log.warning("FACTIONS invalide (%s) : 4 noms parmi %s attendus", factions, ", ".join(FACTIONS))
        factions = ("royaume", "nains", "elfes", "moderne")
    return Settings(monsters=int(os.environ.get("MONSTERS", 4000)), waves=int(os.environ.get("WAVES", 20)),
                    difficulty=float(os.environ.get("DIFFICULTY", 1.0)), factions=factions,
                    # chaque salon a ses propres tirages (boss, cartes, reliques) ; SEED = toujours les mêmes (essais)
                    seed=int(os.environ.get("SEED") or secrets.randbelow(2**31)),
                    lobby=os.environ.get("LOBBY", "1") != "0",   # LOBBY=0 : pas de salon avant les parties
                    map=os.environ.get("MAP", DEFAULT_MAP))       # carte de départ (app/maps/<MAP>.json)


# Salons (rooms.py) : le salon public existe toujours, les autres sont créés par les joueurs
home = Room(HOME, World(settings_from_env()), "Salon public")
rooms = Rooms(home, int(os.environ.get("MAX_ROOMS", 3)))
# Raccourcis vers le salon public (santé du serveur, tests)
world, connections, seats, account_of = home.world, home.connections, home.seats, home.account_of
loops: dict[str, asyncio.Task] = {}     # code du salon -> sa boucle de jeu
# Comptes (SQLite dans DATA_DIR : un volume Docker en ligne) et limitation des essais de connexion
accounts = Accounts(os.path.join(os.environ.get("DATA_DIR", "data"), "commandants.db"))
met: dict[int, set[str]] = {}           # compte -> monstres que ce serveur a déjà notés dans son bestiaire
background: set[asyncio.Task] = set()   # tâches de fond en cours (sans référence, Python peut les ramasser)
fails_by_name = Limiter(5, 600)         # 5 mauvais mots de passe par pseudo en 10 min
tries_by_ip = Limiter(30, 600)          # 30 inscriptions / connexions par adresse en 10 min
rooms_by_ip = Limiter(10, 600)          # 10 salons créés par adresse en 10 min
PLAYER_EVERY = 10                       # état privé de chaque joueur (or, file, dépôt) toutes les 0,5 s
SCORES_EVERY = 20                       # tableau des scores, commun à tous, une fois par seconde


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


def start_loop(room: Room) -> None:
    """Lance la boucle du salon (dans la boucle asyncio en cours) si elle ne tourne pas déjà."""
    task = loops.get(room.code)
    if task is None or task.done():
        loops[room.code] = asyncio.create_task(game_loop(room))


async def game_loop(room: Room) -> None:
    world, connections, need_key, owners = room.world, room.connections, room.need_key, room.owners
    seats, account_of, stats = room.seats, room.account_of, room.stats
    dt = 1.0 / TICK_RATE
    next_t = time.perf_counter()
    while True:
        if expired := seats.expire(time.monotonic()):      # joueurs partis depuis trop longtemps : l'IA reprend
            for owner in expired:
                world.release_commander(owner)
                account_of.pop(owner, None)
            await broadcast_players(room)
        if rooms.get(room.code) is room and room.abandoned(time.monotonic()):
            rooms.remove(room.code)                 # plus personne depuis longtemps : le salon disparaît
            loops.pop(room.code, None)
            return
        if not connections:
            await asyncio.sleep(0.1)  # personne ne regarde : on ne simule pas
            next_t = time.perf_counter()
            continue
        next_t += dt
        t0 = time.perf_counter()
        world.step(dt)
        if world.fx_out:                                    # effets créés par les mécaniques des héros (projectiles…)
            texts = [dumps(fx) for fx in world.fx_out]
            world.fx_out.clear()
            await asyncio.gather(*[_send_text(ws, t) for ws in list(connections) for t in texts])
        if world.private_out:                               # notices et demandes pour un seul commandant
            out, world.private_out = world.private_out, []
            for o, m in out:
                text = dumps(m)
                await asyncio.gather(*[_send_text(ws, text) for ws, who in list(owners.items()) if who == o])
        if (result := world.pop_result()) is not None:
            asyncio.create_task(record_result(room, result))  # en tâche de fond : la base ne retarde pas le pas
        if world.journals:
            done, world.journals = world.journals, []
            task = asyncio.create_task(save_games(done))
            background.add(task)
            task.add_done_callback(background.discard)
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
            g_state = world.game_state()
            game = dumps(g_state)                               # communs à tous (spectateurs compris)
            if account_of and g_state["present"]:
                task = asyncio.create_task(record_bestiary(room, g_state["present"]))   # en tâche de fond
                background.add(task)
                task.add_done_callback(background.discard)
            blds = dumps(world.buildings_state())
            await asyncio.gather(*[_send_text(ws, t) for ws in list(connections) for t in (blds, game)])
        if world.tick % SCORES_EVERY == 0 and world.phase != "lobby":
            scores = dumps(world.scores.state())
            await asyncio.gather(*[_send_text(ws, scores) for ws in list(connections)])
        stats["tick_ms_max"] = max(stats["tick_ms_max"] * 0.999, (time.perf_counter() - t0) * 1000)
        delay = next_t - time.perf_counter()
        if delay > 0:
            await asyncio.sleep(delay)
        else:
            next_t = time.perf_counter()  # retard : on ne rattrape pas
            await asyncio.sleep(0)        # mais on laisse tourner les autres salons


@asynccontextmanager
async def lifespan(_: FastAPI):
    gc.collect()
    gc.freeze()
    for room in rooms.all():
        start_loop(room)
    yield
    for task in loops.values():
        task.cancel()
    loops.clear()


app = FastAPI(lifespan=lifespan)


@app.get("/health")
def health() -> dict:
    soldiers, monsters = world.counts()
    clients = sum(len(r.connections) for r in rooms.all())
    return {"ok": True, "clients": clients, "tick": world.tick, "soldiers": soldiers, "monsters": monsters,
            "sim_ms": round(world.sim_ms, 2), "tick_ms_max": round(home.stats["tick_ms_max"], 2),
            "snapshot_bytes": home.stats["snapshot_bytes"], "rooms": len(rooms.by_code),
            "commit": os.environ.get("SOURCE_COMMIT", "")}  # fourni par Coolify : la CI vérifie la version en ligne


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    room = rooms.get(ws.query_params.get("room"))
    if room is None:
        await ws.close(code=4004)                  # salon inconnu (ou disparu)
        return
    world, connections, need_key, owners = room.world, room.connections, room.need_key, room.owners
    seats, seat_ws, account_of = room.seats, room.seat_ws, room.account_of
    if len(connections) >= MAX_CLIENTS:
        await ws.close(code=1013)
        return
    await ws.send_text(dumps(world.static_info()))
    await ws.send_text(dumps(players_msg(room)))
    await ws.send_text(dumps(world.buildings_state()))
    await ws.send_text(dumps(world.game_state()))
    need_key.add(ws)
    connections.add(ws)
    start_loop(room)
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
                name = msg.name.strip() or GUEST_NAME
                owner = seats.resume(msg.seat)            # il revient : son commandant lui était réservé
                if owner is not None:
                    token = msg.seat
                    old = seat_ws.get(token)
                    seat_ws[token] = ws                     # avant de fermer l'ancienne, sinon elle quitte le siège
                    if old is not None and old is not ws:   # même siège ouvert ailleurs : l'ancienne connexion cède
                        owners.pop(old, None)
                        await old.close(code=4000)
                else:
                    owner = world.claim_commander(name, msg.faction, msg.hero, msg.owner)
                    token = seats.create(owner) if owner is not None else None
                    if owner is not None:
                        account_of.pop(owner, None)
                if owner is not None:        # un invité sans pseudo porte le nom de sa couleur (dons, pings)
                    world.humans[owner] = OWNER_NAMES[owner] if name == GUEST_NAME else name
                await ws.send_text(dumps({"t": "you", "owner": owner, "seat": token}))   # None = spectateur
                if owner is not None:
                    seat_ws[token] = ws
                    owners[ws] = owner
                    if msg.auth:
                        bind_account(room, owner, msg.auth)
                    await ws.send_text(dumps(world.player_state(owner)))
                await broadcast_players(room)
            elif isinstance(msg, SeatMsg) and owner is not None:
                if world.move_commander(owner, msg.owner):
                    old, owner = owner, msg.owner
                    owners[ws] = owner
                    seats.move(token, owner)
                    if old in account_of:
                        account_of[owner] = account_of.pop(old)
                    if world.humans[owner] == OWNER_NAMES[old]:      # invité : il porte le nom de sa couleur
                        world.humans[owner] = OWNER_NAMES[owner]
                    await ws.send_text(dumps({"t": "you", "owner": owner, "seat": token}))
                    await ws.send_text(dumps(world.player_state(owner)))
                    await broadcast_players(room)
            elif isinstance(msg, LeaveMsg) and owner is not None:
                owners.pop(ws, None)
                seat_ws.pop(token, None)
                seats.drop(token)
                world.release_commander(owner)
                account_of.pop(owner, None)
                owner = token = None
                await ws.send_text(dumps({"t": "you", "owner": None, "seat": None}))
                await broadcast_players(room)
            elif isinstance(msg, AuthMsg) and owner is not None:
                bind_account(room, owner, msg.token)
                await broadcast_players(room)
            elif isinstance(msg, GiveMsg) and owner is not None:
                if world.give_gold(owner, msg.to, msg.amount):
                    for c, o in list(owners.items()):          # les deux bourses à jour tout de suite
                        if o in (owner, msg.to):
                            await _send_text(c, dumps(world.player_state(o)))
            elif isinstance(msg, PingMsg) and owner is not None:
                stamp = time.monotonic()
                if 0 <= msg.x <= world.w and 0 <= msg.y <= world.h and not room.pings.blocked(owner, stamp):
                    room.pings.hit(owner, stamp)
                    text = dumps({"t": "ping", "owner": owner, "x": msg.x, "y": msg.y, "kind": msg.kind})
                    await asyncio.gather(*[_send_text(c, text) for c in list(connections)])
                    if msg.kind in ("help", "defend"):          # les IA disponibles viennent
                        world.support.call(owner, msg.x, msg.y)
            elif isinstance(msg, LineMsg) and owner is not None:
                world.order_line(owner, msg.regs, msg.ax, msg.ay, msg.bx, msg.by, msg.queue)
            elif isinstance(msg, StopMsg) and owner is not None:
                world.order_stop(owner, msg.regs, msg.hold)
            elif isinstance(msg, RaidMsg) and owner is not None:
                world.order_raid(owner, msg.regs, msg.nest)
            elif isinstance(msg, HarassMsg) and owner is not None:
                world.order_harass(owner, msg.regs, msg.x, msg.y)
            elif isinstance(msg, AbilityMsg) and owner is not None:
                if world.use_ability(owner, msg.regs, msg.slot, msg.x, msg.y):
                    await ws.send_text(dumps(world.player_state(owner)))   # recharges à jour tout de suite
            elif isinstance(msg, FormationMsg) and owner is not None:
                world.set_formation(owner, msg.regs, msg.form)     # visible au snapshot suivant (bits de l'état)
            elif isinstance(msg, (MapMsg, ParamsMsg)) and owner is not None:
                changed = (world.set_map(owner, msg.map) if isinstance(msg, MapMsg)
                           else world.set_params(owner, msg.values))
                if changed:                                    # nouvelle partie : tout le monde recharge le décor
                    hello, game = dumps(world.static_info()), dumps(world.game_state())
                    need_key.update(connections)
                    await asyncio.gather(*[_send_text(c, t) for c in list(connections) for t in (hello, game)])
                    mine = [_send_text(c, dumps(world.player_state(o))) for c, o in list(owners.items())]
                    await asyncio.gather(*mine)
            elif isinstance(msg, CastMsg) and owner is not None:
                if (fx := world.cast(owner, msg.slot, msg.x, msg.y, msg.reg,
                                    to=None if msg.x2 is None or msg.y2 is None else (msg.x2, msg.y2))) is not None:
                    text = dumps(fx)                            # tout le monde voit le sort (effet visuel)
                    await asyncio.gather(*[_send_text(c, text) for c in list(connections)])
                    await ws.send_text(dumps(world.player_state(owner)))   # mana et recharge à jour tout de suite
            elif isinstance(msg, TalentMsg) and owner is not None:
                if world.learn_talent(owner, msg.node):
                    await ws.send_text(dumps(world.player_state(owner)))   # rangs, points et stats à jour
            elif isinstance(msg, HeroInputMsg) and owner is not None:
                world.hero_input(owner, msg.data)               # pas de réponse : l'état revient dans le message « me »
            elif isinstance(msg, PromptAnswerMsg) and owner is not None:
                world.answer_prompt(owner, msg.id, msg.ok)
            elif isinstance(msg, HeroMsg) and owner is not None:
                if world.set_hero(owner, msg.hero):
                    await ws.send_text(dumps(world.player_state(owner)))
                    await broadcast_players(room)
            elif isinstance(msg, SessionMsg) and owner is not None:
                act = {"start": world.start_game, "stop": world.stop_game, "restart": world.restart_game,
                       "continue": world.continue_game}[msg.action]
                if not act(owner):
                    continue
                if msg.action == "continue":                    # même monde : seul l'état de la partie change
                    game = dumps(world.game_state())
                    await asyncio.gather(*[_send_text(c, game) for c in list(connections)])
                else:                                           # arrêt / relance : le monde est refait, tout recharge
                    hello, game = dumps(world.static_info()), dumps(world.game_state())
                    need_key.update(connections)
                    await asyncio.gather(*[_send_text(c, t) for c in list(connections) for t in (hello, game)])
                    mine = [_send_text(c, dumps(world.player_state(o))) for c, o in list(owners.items())]
                    await asyncio.gather(*mine)
                    await broadcast_players(room)
            elif isinstance(msg, FactionMsg) and owner is not None:
                world.set_faction(owner, msg.faction)
                await ws.send_text(dumps(world.player_state(owner)))
                await broadcast_players(room)
            elif isinstance(msg, RecruitMsg) and owner is not None:
                world.recruit(owner, msg.kind, msg.b)
                await ws.send_text(dumps(world.player_state(owner)))
            elif isinstance(msg, CancelRecruitMsg) and owner is not None:
                world.cancel_recruit(owner, msg.b, msg.i)
                await ws.send_text(dumps(world.player_state(owner)))
            elif isinstance(msg, WorkMsg) and owner is not None:
                world.order_workers(owner, msg.u, msg.do, msg.id, msg.x, msg.y, msg.queue)
                await ws.send_text(dumps(world.player_state(owner)))
            elif isinstance(msg, TrainMsg) and owner is not None:
                world.train(owner, msg.n)
                await ws.send_text(dumps(world.player_state(owner)))
            elif isinstance(msg, ScrapMsg) and owner is not None:
                world.scrap(owner, msg.b)
                await ws.send_text(dumps(world.player_state(owner)))
                await ws.send_text(dumps(world.buildings_state()))
            elif isinstance(msg, UpgradeMsg) and owner is not None:
                if msg.cancel:
                    world.cancel_upgrade(owner, msg.b)
                else:
                    world.upgrade(owner, msg.b)
                await ws.send_text(dumps(world.player_state(owner)))
                await ws.send_text(dumps(world.buildings_state()))
            elif isinstance(msg, WallMsg) and owner is not None:
                world.ramparts.order(owner, msg.b, msg.do, msg.one)
                await ws.send_text(dumps(world.player_state(owner)))
                await ws.send_text(dumps(world.buildings_state()))
            elif isinstance(msg, ConstructMsg) and owner is not None:
                if msg.x2 is not None and msg.y2 is not None:
                    world.construct_wall(owner, msg.b, msg.x, msg.y, msg.x2, msg.y2, msg.u, msg.queue)
                else:
                    world.construct(owner, msg.b, msg.x, msg.y, msg.kind, msg.u, msg.queue)
                await ws.send_text(dumps(world.player_state(owner)))
                await ws.send_text(dumps(world.buildings_state()))
            elif isinstance(msg, ResearchMsg) and owner is not None:
                world.research(owner, msg.r)
                await ws.send_text(dumps(world.player_state(owner)))
            elif isinstance(msg, ReinforceMsg) and owner is not None:
                world.reinforce(owner, msg.regs)
                await ws.send_text(dumps(world.player_state(owner)))
            elif isinstance(msg, SupplyMsg) and owner is not None:
                world.supply(owner, msg.regs, msg.auto)
                await ws.send_text(dumps(world.game_state()))
            elif isinstance(msg, AmmoMsg) and owner is not None:
                world.order_ammo(owner)
                await ws.send_text(dumps(world.player_state(owner)))
            elif isinstance(msg, FormMsg) and owner is not None:
                world.form(owner, msg.kind)
                await ws.send_text(dumps(world.player_state(owner)))
            elif isinstance(msg, RefillMsg) and owner is not None:
                world.refill(owner, msg.regs)
                await ws.send_text(dumps(world.player_state(owner)))
            elif isinstance(msg, RelicMsg) and owner is not None:
                if msg.to is None:
                    world.relics.put(owner, msg.id)
                else:
                    world.relics.give(owner, msg.to, msg.id)
                await ws.send_text(dumps(world.game_state()))
            elif isinstance(msg, ForgeMsg) and owner is not None:
                world.forge.buy(owner, msg.id, msg.n)
                await ws.send_text(dumps(world.player_state(owner)))
            elif isinstance(msg, AugmentMsg) and owner is not None:
                (world.aug.vote if msg.team else world.aug.pick)(owner, msg.id)
                await ws.send_text(dumps(world.player_state(owner)))
                game = dumps(world.game_state())
                await asyncio.gather(*[_send_text(c, game) for c in list(connections)])
    except (WebSocketDisconnect, RuntimeError, KeyError):
        pass
    finally:
        connections.discard(ws)
        need_key.discard(ws)
        owners.pop(ws, None)
        if token is not None and seat_ws.get(token) is ws:   # (pas si une autre connexion a repris le siège)
            del seat_ws[token]
            seats.leave(token, time.monotonic())             # commandant réservé : voir seats.py
            await broadcast_players(room)


async def record_bestiary(room: Room, present: list[int]) -> None:
    """Note les monstres présents sur le champ de bataille dans le bestiaire des comptes assis. `met` retient ce qui
    est déjà en base : on n'écrit qu'à une vraie découverte."""
    here = {UNITS[k].id for k in present}
    for account in set(room.account_of.values()):
        fresh = here - met.setdefault(account, set())
        if not fresh:
            continue
        met[account] |= fresh                                  # tout de suite : pas deux écritures en parallèle
        try:
            await asyncio.to_thread(accounts.add_bestiary, account, fresh)
        except Exception:
            met[account] -= fresh                              # on réessaiera au prochain message
            log.exception("bestiaire non enregistré")


async def save_games(games: list[dict]) -> None:
    """Journal des parties finies ou arrêtées (journal.py)."""
    for g in games:
        try:
            await asyncio.to_thread(journal.save, g)
        except Exception:
            log.exception("journal de partie non enregistré")


async def record_result(room: Room, result: dict) -> None:
    """Fin de partie : chaque joueur connecté à un compte voit son profil mis à jour (et le reçoit aussitôt)."""
    for owner, kills in result["kills"].items():
        account = room.account_of.get(owner)
        if account is None:
            continue
        try:
            profile = await asyncio.to_thread(accounts.record_game, account, result["won"], result["wave"], kills,
                                              *(result.get(k, d) for k, d in (("players", 1), ("ranked", False),
                                                                              ("extra", False), ("held", False))))
            room.records[account] = profile["records"]
        except Exception:
            log.exception("profil non enregistré")
            continue
        for ws, o in list(room.owners.items()):
            if o == owner:
                await _send_text(ws, dumps({"t": "profile", "profile": profile}))


def bind_account(room: Room, owner: int, auth: str | None) -> None:
    """Rattache le commandant au compte de ce jeton (son pseudo s'affiche) ; jeton absent ou faux = invité."""
    account = accounts.account_for(auth)
    if account is None:
        room.account_of.pop(owner, None)
        return
    room.account_of[owner] = account
    profile = accounts.profile(account)
    room.world.humans[owner], room.records[account] = profile["name"], profile["records"]


# ---------------------------------------------------------------------- comptes (HTTP)
# Routes synchrones : FastAPI les exécute dans un fil à part, le hachage argon2 (~50 ms) ne fige pas la partie.
@app.get("/api/games")
def games_list() -> list[dict]:
    """Dernières parties jouées (journal anonyme, pour régler le jeu)."""
    return journal.recent()


@app.get("/api/games/{gid}")
def games_get(gid: str) -> dict:
    if (g := journal.load(gid)) is None:
        raise HTTPException(404, "Partie inconnue")
    return g


def _client_ip(request: Request) -> str:
    # En ligne, Traefik (Coolify) met l'adresse réelle du joueur dans X-Real-Ip ; Caddy la transmet telle quelle.
    return request.headers.get("x-real-ip") or (request.client.host if request.client else "?")


def _check_tries(request: Request, name: str) -> tuple[str, str, float]:
    ip, key, now = _client_ip(request), " ".join(name.split()).casefold(), time.monotonic()
    if tries_by_ip.blocked(ip, now) or fails_by_name.blocked(key, now):
        raise HTTPException(429, "Trop d'essais : réessayez dans quelques minutes")
    tries_by_ip.hit(ip, now)
    return ip, key, now


@app.post("/api/register")
def register(body: Credentials, request: Request) -> dict:
    _check_tries(request, body.name)
    try:
        token, profile = accounts.register(body.name, body.password)
    except AccountError as e:
        raise HTTPException(400, str(e)) from None
    return {"token": token, "profile": profile, "keybinds": {}, "bestiary": []}


@app.post("/api/login")
def login(body: Credentials, request: Request) -> dict:
    _, key, now = _check_tries(request, body.name)
    try:
        token, profile = accounts.login(body.name, body.password)
    except AccountError as e:
        fails_by_name.hit(key, now)
        raise HTTPException(401, str(e)) from None
    account = accounts.account_for(token)
    return {"token": token, "profile": profile, "keybinds": accounts.keybinds(account),
            "bestiary": accounts.bestiary(account)}


def _bearer(authorization: str | None) -> str:
    scheme, _, token = (authorization or "").partition(" ")
    return token if scheme.lower() == "bearer" else ""


def _account(authorization: str | None) -> int:
    account = accounts.account_for(_bearer(authorization))
    if account is None:
        raise HTTPException(401, "Non connecté")
    return account


@app.get("/api/me")
def me(authorization: str | None = Header(default=None)) -> dict:
    account = _account(authorization)
    return {"profile": accounts.profile(account), "keybinds": accounts.keybinds(account),
            "bestiary": accounts.bestiary(account)}


@app.put("/api/keybinds")
def put_keybinds(body: Keybinds, authorization: str | None = Header(default=None)) -> dict:
    """Raccourcis du joueur connecté (étape C1) ; un invité les garde dans son navigateur."""
    accounts.set_keybinds(_account(authorization), body.keybinds)
    return {"ok": True}


@app.put("/api/bestiary")
def put_bestiary(body: Bestiary, authorization: str | None = Header(default=None)) -> dict:
    """Un nouveau compte adopte les monstres rencontrés en invité ; en partie, c'est le serveur qui les note."""
    return {"bestiary": accounts.add_bestiary(_account(authorization), set(body.seen) & MONSTER_IDS)}


@app.post("/api/logout")
def logout(authorization: str | None = Header(default=None)) -> dict:
    if token := _bearer(authorization):
        accounts.logout(token)
    return {"ok": True}


def players_msg(room: Room) -> dict:
    """Noms des joueurs par commandant ; `away` = ceux qui se sont déconnectés et dont le siège est réservé ;
    `factions` = faction de chaque commandant (ses casernes)."""
    return {"t": "players", "names": room.world.players(), "away": sorted(room.seats.absent()),
            "factions": room.world.faction, "heroes": room.world.hero_pick,
            "records": {o: room.records.get(a, {}) for o, a in room.account_of.items()}}


async def broadcast_players(room: Room) -> None:
    payload = dumps(players_msg(room))
    for ws in list(room.connections):
        try:
            await asyncio.wait_for(ws.send_text(payload), SEND_TIMEOUT)
        except Exception:
            log.debug("envoi impossible", exc_info=True)


# ---------------------------------------------------------------------- salons
@app.get("/api/rooms")
def list_rooms() -> dict:
    return {"rooms": [r.summary() for r in rooms.listed()], "full": rooms.full()}


@app.post("/api/rooms")
async def create_room(body: RoomRequest, request: Request) -> dict:
    ip, now = _client_ip(request), time.monotonic()
    if rooms_by_ip.blocked(ip, now):
        raise HTTPException(429, "Trop de salons créés : réessayez dans quelques minutes")
    full = HTTPException(503, "Le serveur héberge déjà le maximum de salons")
    if rooms.full():
        raise full
    rooms_by_ip.hit(ip, now)
    new_world = await asyncio.to_thread(lambda: World(settings_from_env()))   # ne fige pas les autres parties
    name = " ".join(body.name.split()) or "Salon sans nom"
    room = rooms.add(new_world, name, body.public, time.monotonic())
    if room is None:
        raise full
    start_loop(room)
    return {"code": room.code}


# ---------------------------------------------------------------- éditeur de cartes (page /editor.html du client)
def _can_save() -> bool:
    """Enregistrer une carte écrit dans app/maps/ : réservé au serveur local (MAP_EDITOR_SAVE=1). En ligne, l'éditeur
    propose de télécharger le fichier JSON (à ajouter au dépôt pour qu'il soit déployé)."""
    return os.environ.get("MAP_EDITOR_SAVE") == "1"


@app.get("/api/maps")
def list_maps() -> dict:
    return {"maps": catalog(), "can_save": _can_save(), "can_upload": True}


@app.get("/api/maps/{map_id}/view")
def view_map(map_id: str) -> dict:
    """La carte en petit, pour le menu : terrain, arrivées de la horde, place de chaque commandant."""
    if find(map_id) is None:
        raise HTTPException(404, "carte inconnue")
    return map_view(load(map_id))


@app.get("/api/maps/{map_id}")
def get_map(map_id: str) -> dict:
    try:
        path_for(map_id)                      # identifiant sûr ?
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    path = find(map_id)
    if path is None:
        raise HTTPException(404, "carte inconnue")
    return json.loads(path.read_text(encoding="utf-8"))


@app.post("/api/maps/check")
def check_map(data: dict) -> dict:
    """Vérifie une carte en cours d'édition : erreurs bloquantes, avertissements et places des commandants."""
    try:
        m = parse("brouillon", data)
    except (ValueError, TypeError, AttributeError) as e:
        return {"ok": False, "errors": str(e).split(" ; "), "warnings": [], "places": []}
    return {"ok": True, "errors": [], **map_preview(m)}


@app.put("/api/maps/{map_id}")
def save_map(map_id: str, data: dict, authorization: str | None = Header(default=None)) -> dict:
    """Serveur local (MAP_EDITOR_SAVE=1) : écrit dans app/maps/. Ailleurs : un joueur CONNECTÉ envoie sa carte, gardée
    dans le dossier de données (volume Docker) : jouable tout de suite, sans redéploiement."""
    if map_id == TEST_MAP:
        raise HTTPException(400, "la carte classique (celle des tests) ne se remplace pas : choisissez un autre nom")
    try:
        if _can_save():
            path = path_for(map_id)
            parse(map_id, data)
            path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        else:
            save_user_map(map_id, data, _account(authorization))
    except (ValueError, TypeError, AttributeError) as e:
        raise HTTPException(400, str(e)) from None
    return {"ok": True, "id": map_id}


@app.delete("/api/maps/{map_id}")
def delete_map(map_id: str, authorization: str | None = Header(default=None)) -> dict:
    """Supprime une carte envoyée par le joueur connecté (pas celles du jeu ; pas celle de la partie en cours)."""
    account = _account(authorization)
    if any(r.world.map.id == map_id for r in rooms.all()):
        raise HTTPException(409, "cette carte est celle de la partie en cours")
    try:
        delete_user_map(map_id, account)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    return {"ok": True}
