"""Salons : plusieurs parties en même temps sur le même serveur. Chaque salon a son monde, ses connexions et ses
sièges. Le salon PUBLIC (code vide) existe toujours ; les autres sont créés à la demande et disparaissent quand plus
personne n'y est. Module pur (aucune I/O, horloge passée en paramètre) ; main.py fait tourner une boucle par salon.

Tous les salons calculent dans le MÊME processus : leur nombre est borné (`MAX_ROOMS`).
"""
from __future__ import annotations

import secrets
from typing import Any

from .accounts import Limiter
from .seats import Seats

HOME = ""                                        # code du salon public permanent
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # sans I, O, 0, 1 (confondus quand on dicte un code)
CODE_LEN = 5
EMPTY_TTL = 180.0            # s sans connexion avant de supprimer un salon (plus long que la réservation d'un siège)
PING_BURST, PING_WINDOW = 4, 3.0                 # pings par commandant : 4 au plus toutes les 3 s


class Room:
    def __init__(self, code: str, world: Any, name: str = "", public: bool = True, now: float = 0.0) -> None:
        self.code, self.world, self.name, self.public = code, world, name, public
        self.connections: set = set()
        self.need_key: set = set()               # connectés qui attendent leur premier état complet
        self.owners: dict = {}                   # joueur (connexion) -> son commandant
        self.seats = Seats()                     # jeton de siège -> commandant (reprise après une coupure)
        self.seat_ws: dict = {}                  # jeton -> connexion qui tient le siège en ce moment
        self.account_of: dict[int, int] = {}     # commandant -> compte du joueur qui le tient
        self.records: dict[int, dict] = {}       # compte -> meilleures vagues (affichées au salon)
        self.pings = Limiter(PING_BURST, PING_WINDOW)
        self.stats = {"snapshot_bytes": 0, "tick_ms_max": 0.0}
        self.empty_since = now

    def abandoned(self, now: float) -> bool:
        """Vrai quand un salon (autre que le public) est vide depuis `EMPTY_TTL` secondes."""
        if self.code == HOME:
            return False
        if self.connections:
            self.empty_since = now
            return False
        return now - self.empty_since >= EMPTY_TTL

    def summary(self) -> dict:
        """Ligne de la liste des salons."""
        w = self.world
        return {"code": self.code, "name": self.name, "players": len(w.humans), "phase": w.game_state()["phase"],
                "wave": w.game_state()["wave"], "map": w.map.name, "map_id": w.map.id, "names": w.players()}


class Rooms:
    def __init__(self, home: Room, max_rooms: int) -> None:
        self.max_rooms = max(1, max_rooms)       # salon public compris
        self.by_code: dict[str, Room] = {HOME: home}

    def get(self, code: str | None) -> Room | None:
        return self.by_code.get((code or "").strip().upper())

    def full(self) -> bool:
        return len(self.by_code) >= self.max_rooms

    def new_code(self) -> str:
        while True:
            code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LEN))
            if code not in self.by_code:
                return code

    def add(self, world: Any, name: str, public: bool, now: float) -> Room | None:
        """Nouveau salon, ou None s'il n'y a plus de place."""
        if self.full():
            return None
        room = Room(self.new_code(), world, name, public, now)
        self.by_code[room.code] = room
        return room

    def remove(self, code: str) -> None:
        if code != HOME:
            self.by_code.pop(code, None)

    def listed(self) -> list[Room]:
        """Les salons visibles dans la liste : le public, puis les salons ouverts à tous."""
        return [r for r in self.by_code.values() if r.public]

    def all(self) -> list[Room]:
        return list(self.by_code.values())
