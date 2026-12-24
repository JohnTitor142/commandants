"""Sièges : qui tient quel commandant, et reprise après une coupure (rafraîchir la page, réseau qui saute).

À son arrivée, un joueur reçoit un JETON de siège (aléatoire, gardé par le navigateur dans sessionStorage). S'il se
déconnecte, son commandant lui reste RÉSERVÉ pendant `grace` secondes : ses régiments gardent leurs derniers ordres
(l'IA ne les reprend pas) et il le retrouve en revenant avec le même jeton. Passé ce délai, le siège expire et le
commandant retourne à l'IA.

Module pur (aucune I/O, horloge passée en paramètre) : main.py s'en sert, les tests le pilotent directement.
"""
from __future__ import annotations

import secrets
from dataclasses import dataclass

GRACE_SECONDS = 60.0


@dataclass
class Seat:
    owner: int
    left_at: float | None = None     # None = joueur connecté ; sinon instant de la déconnexion


class Seats:
    def __init__(self, grace: float = GRACE_SECONDS) -> None:
        self.grace = grace
        self.by_token: dict[str, Seat] = {}

    def resume(self, token: str | None) -> int | None:
        """Le commandant réservé à ce jeton (le joueur revient), ou None si le jeton est inconnu ou expiré."""
        seat = self.by_token.get(token) if token else None
        if seat is None:
            return None
        seat.left_at = None
        return seat.owner

    def create(self, owner: int) -> str:
        """Nouveau siège pour un commandant qui vient d'être attribué : renvoie son jeton."""
        token = secrets.token_urlsafe(18)
        self.by_token[token] = Seat(owner)
        return token

    def leave(self, token: str, now: float) -> None:
        """Le joueur s'est déconnecté : son commandant reste réservé `grace` secondes."""
        seat = self.by_token.get(token)
        if seat is not None:
            seat.left_at = now

    def move(self, token: str, owner: int) -> None:
        """Le joueur change de commandant (au salon) : même jeton, autre place."""
        self.by_token[token].owner = owner

    def drop(self, token: str) -> None:
        """Le joueur quitte la partie : son siège disparaît (pas de délai de grâce)."""
        self.by_token.pop(token, None)

    def expire(self, now: float) -> list[int]:
        """Libère les sièges abandonnés depuis plus de `grace` secondes ; renvoie leurs commandants."""
        gone = [t for t, s in self.by_token.items() if s.left_at is not None and now - s.left_at >= self.grace]
        return [self.by_token.pop(t).owner for t in gone]

    def absent(self) -> set[int]:
        """Commandants réservés dont le joueur est momentanément déconnecté."""
        return {s.owner for s in self.by_token.values() if s.left_at is not None}
