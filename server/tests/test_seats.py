"""Sièges (seats.py) : réservation d'un commandant après une coupure, puis expiration."""
from __future__ import annotations

from app.seats import Seats


def test_seat_is_kept_during_grace_then_expires():
    seats = Seats(grace=60)
    token = seats.create(2)
    seats.leave(token, now=100.0)
    assert seats.absent() == {2}
    assert seats.expire(now=159.0) == []                 # encore réservé
    assert seats.resume(token) == 2                       # il revient à temps
    assert seats.absent() == set()
    seats.leave(token, now=200.0)
    assert seats.expire(now=260.0) == [2]                 # trop tard : le commandant retourne à l'IA
    assert seats.resume(token) is None


def test_unknown_tokens_resume_nothing():
    seats = Seats()
    assert seats.resume(None) is None
    assert seats.resume("") is None
    assert seats.resume("n-importe-quoi") is None
    assert seats.create(0) != seats.create(1)             # jetons distincts
