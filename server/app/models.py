"""Validation des messages envoyés par les clients (ne jamais faire confiance au client)."""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

Coord = Annotated[float, Field(ge=-1000, le=10000, allow_inf_nan=False)]


class _Msg(BaseModel):
    model_config = ConfigDict(extra="forbid")


class JoinMsg(_Msg):
    t: Literal["join"]
    name: Annotated[str, Field(min_length=1, max_length=16)]


class LineMsg(_Msg):
    """Tracer la ligne de front (A -> B = premier rang) des régiments choisis."""
    t: Literal["line"]
    regs: Annotated[list[Annotated[int, Field(ge=0, le=255)]], Field(min_length=1, max_length=64)]
    ax: Coord
    ay: Coord
    bx: Coord
    by: Coord


client_msg: TypeAdapter[JoinMsg | LineMsg] = TypeAdapter(
    Annotated[JoinMsg | LineMsg, Field(discriminator="t")])
