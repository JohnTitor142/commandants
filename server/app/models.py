"""Validation des messages envoyés par les clients (ne jamais faire confiance au client)."""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

Coord = Annotated[float, Field(ge=-1000, le=10000, allow_inf_nan=False)]


class _Msg(BaseModel):
    model_config = ConfigDict(extra="forbid")


class JoinMsg(_Msg):
    """Prendre un commandant. `seat` = jeton reçu lors d'une connexion précédente (reprise après une coupure)."""
    t: Literal["join"]
    name: Annotated[str, Field(min_length=1, max_length=16)]
    seat: Annotated[str, Field(max_length=64, pattern=r"^[A-Za-z0-9_-]*$")] | None = None


class LineMsg(_Msg):
    """Tracer la ligne de front (A -> B = premier rang) des régiments choisis."""
    t: Literal["line"]
    regs: Annotated[list[Annotated[int, Field(ge=0, le=255)]], Field(min_length=1, max_length=64)]
    ax: Coord
    ay: Coord
    bx: Coord
    by: Coord


class RecruitMsg(_Msg):
    """Commander un régiment à sa caserne : 0 épéistes, 1 lanciers, 2 archers, 3 mages."""
    t: Literal["recruit"]
    kind: Annotated[int, Field(ge=0, le=3)]


class FormMsg(_Msg):
    """Reformer un régiment avec les survivants du dépôt."""
    t: Literal["form"]


class BuildMsg(_Msg):
    """Construire une mine sur un gisement (numéro dans la liste `deposits` du message hello)."""
    t: Literal["build"]
    dep: Annotated[int, Field(ge=0, le=63)]


class ReinforceMsg(_Msg):
    """Compléter les régiments choisis avec des recrues de leur caserne (payant)."""
    t: Literal["reinforce"]
    regs: Annotated[list[Annotated[int, Field(ge=0, le=255)]], Field(min_length=1, max_length=64)]


AnyMsg = JoinMsg | LineMsg | RecruitMsg | FormMsg | BuildMsg | ReinforceMsg
client_msg: TypeAdapter[AnyMsg] = TypeAdapter(Annotated[AnyMsg, Field(discriminator="t")])
