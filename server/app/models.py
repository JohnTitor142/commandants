"""Messages client -> serveur, validés par Pydantic (jamais de confiance au client).

Ce ne sont que des INTENTIONS : la logique de jeu (game.py) vérifie ensuite la propriété des unités et
bâtiments, l'or disponible et l'emplacement.
"""
from typing import Annotated, Literal

from pydantic import BaseModel, Field, TypeAdapter

Coord = Annotated[float, Field(ge=-1000, le=20000, allow_inf_nan=False)]
EntityId = Annotated[int, Field(ge=1, le=2**31)]
Ids = Annotated[list[EntityId], Field(min_length=1, max_length=200)]


class JoinMsg(BaseModel):
    t: Literal["join"]
    name: str = Field(default="", max_length=40)


class MoveMsg(BaseModel):
    """Déplacer des unités ; am = attaque-mouvement (combat en chemin)."""
    t: Literal["move"]
    ids: Ids
    x: Coord
    y: Coord
    am: bool = False


class AttackMsg(BaseModel):
    t: Literal["attack"]
    ids: Ids
    target: EntityId


class StopMsg(BaseModel):
    t: Literal["stop"]
    ids: Ids


class BuildMsg(BaseModel):
    t: Literal["build"]
    kind: Literal["barracks", "archery", "stable", "tower"]
    x: Coord
    y: Coord


class TrainMsg(BaseModel):
    t: Literal["train"]
    building: EntityId
    kind: Literal["infantry", "archer", "cavalry"]


class RallyMsg(BaseModel):
    t: Literal["rally"]
    building: EntityId
    x: Coord
    y: Coord


ClientMsg = Annotated[JoinMsg | MoveMsg | AttackMsg | StopMsg | BuildMsg | TrainMsg | RallyMsg,
                      Field(discriminator="t")]
client_msg = TypeAdapter(ClientMsg)
