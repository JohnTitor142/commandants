"""Validation des messages envoyés par les clients (ne jamais faire confiance au client)."""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

Coord = Annotated[float, Field(ge=-1000, le=10000, allow_inf_nan=False)]
Token = Annotated[str, Field(max_length=64, pattern=r"^[A-Za-z0-9_-]*$")]
Faction = Literal["royaume", "nains", "elfes", "moderne", "orcs", "undead", "empire", "steppes"]   # voir sim.FACTIONS
HeroId = Annotated[str, Field(min_length=1, max_length=32, pattern=r"^[a-z0-9_]+$")]   # voir content/heroes


class _Msg(BaseModel):
    model_config = ConfigDict(extra="forbid")


class JoinMsg(_Msg):
    """Prendre un commandant. `seat` = jeton reçu lors d'une connexion précédente (reprise après une coupure)."""
    t: Literal["join"]
    name: Annotated[str, Field(min_length=1, max_length=16)]
    seat: Token | None = None
    auth: Token | None = None        # jeton de connexion d'un compte (étape 3b) : la partie compte pour son profil
    faction: Faction | None = None   # faction voulue (étape 4a) : un commandant libre de cette faction de préférence
    owner: Annotated[int, Field(ge=0, le=3)] | None = None    # couleur voulue ; prise = refus (pas une autre)
    hero: HeroId | None = None       # héros voulu (étape H6) ; inconnu = ignoré par sim.World.claim_commander


class SeatMsg(_Msg):
    """Changer de couleur au salon (place autour du QG) : une place libre."""
    t: Literal["seat"]
    owner: Annotated[int, Field(ge=0, le=3)]


class LineMsg(_Msg):
    """Tracer la ligne de front (A -> B = premier rang) des régiments choisis."""
    t: Literal["line"]
    regs: Annotated[list[Annotated[int, Field(ge=0, le=255)]], Field(min_length=1, max_length=64)]
    ax: Coord
    ay: Coord
    bx: Coord
    by: Coord
    queue: bool = False              # Maj + clic droit : à la suite des ordres en cours au lieu de les remplacer


class StopMsg(_Msg):
    """Ordres d'arrêt : `stop` = s'immobiliser sur place, `hold` = tenir position (ne plus reculer de soi-même)."""
    t: Literal["stop"]
    regs: Annotated[list[Annotated[int, Field(ge=0, le=255)]], Field(min_length=1, max_length=64)]
    hold: bool = False


class RelicMsg(_Msg):
    """Relique portée par mon héros (content/relics.py) : la poser à ses pieds, ou, au château, la donner (`to`)."""
    t: Literal["relic"]
    id: Annotated[str, Field(min_length=1, max_length=24)]
    to: Annotated[int, Field(ge=0, le=3)] | None = None


class RaidMsg(_Msg):
    """Attaquer un nid (content/nests.py) : chaque régiment se poste à sa portée, face à lui."""
    t: Literal["raid"]
    regs: Annotated[list[Annotated[int, Field(ge=0, le=255)]], Field(min_length=1, max_length=64)]
    nest: Annotated[int, Field(ge=0, le=65535)]


class HarassMsg(_Msg):
    """« Harceler » (tireurs montés des steppes) : tourner autour de ce point jusqu'au prochain ordre."""
    t: Literal["harass"]
    regs: Annotated[list[Annotated[int, Field(ge=0, le=255)]], Field(min_length=1, max_length=64)]
    x: Coord
    y: Coord


class RecruitMsg(_Msg):
    """Commander un régiment à sa caserne : un type d'unité de sa faction (vérifié par sim.World.recruit)."""
    t: Literal["recruit"]
    kind: Annotated[int, Field(ge=0, le=255)]  # World.recruit vérifie qu'il est dans les casernes de sa faction
    b: Annotated[int, Field(ge=-1, le=1023)] = -1     # caserne précise ; -1 = la moins chargée de ce type


class CancelRecruitMsg(_Msg):
    """Annuler le régiment n° `i` de la file de la caserne `b` (clic droit) : remboursé."""
    t: Literal["cancel_recruit"]
    b: Annotated[int, Field(ge=0, le=1023)]
    i: Annotated[int, Field(ge=0, le=15)]


class AbilityMsg(_Msg):
    """Compétence de troupe (touches Z X C V du sous-groupe actif) lancée par les régiments choisis."""
    t: Literal["ability"]
    regs: Annotated[list[Annotated[int, Field(ge=0, le=255)]], Field(min_length=1, max_length=64)]
    slot: Annotated[int, Field(ge=0, le=3)]
    x: Annotated[int, Field(ge=0, le=20000)] | None = None       # point visé (barricade des ingénieurs)
    y: Annotated[int, Field(ge=0, le=20000)] | None = None


class FormationMsg(_Msg):
    """Changer la formation des régiments choisis (0 ligne, 1 coin, 2 colonne, 3 carré, 4 tortue :
    content/formations.py)."""
    t: Literal["formation"]
    regs: Annotated[list[Annotated[int, Field(ge=0, le=255)]], Field(min_length=1, max_length=64)]
    form: Annotated[int, Field(ge=0, le=4)]


class FormMsg(_Msg):
    """Former un régiment neuf avec les survivants du dépôt : d'un type donné (255 = mixte), ou au mieux."""
    t: Literal["form"]
    kind: Annotated[int, Field(ge=0, le=255)] | None = None


class RefillMsg(_Msg):
    """Compléter les régiments choisis avec les survivants de leur type (gratuit, près du château)."""
    t: Literal["refill"]
    regs: Annotated[list[Annotated[int, Field(ge=0, le=255)]], Field(min_length=1, max_length=64)]


class AugmentMsg(_Msg):
    """Prendre une carte proposée, ou voter pour une carte commune (content/augments.py)."""
    t: Literal["augment"]
    id: Annotated[str, Field(min_length=1, max_length=24)]
    team: bool = False


class ForgeMsg(_Msg):
    """Acheter `n` rangs d'une amélioration sans fin (content/forge.py), partie continuée seulement."""
    t: Literal["forge"]
    id: Annotated[str, Field(min_length=1, max_length=24)]
    n: Annotated[int, Field(ge=1, le=100)] = 1


Workers = Annotated[list[Annotated[int, Field(ge=0, le=65535)]], Field(min_length=1, max_length=64)]


class WorkMsg(_Msg):
    """Ordre à des ouvriers (numéros d'unités `u`) : récolter au gisement `id`, bâtir ou reprendre le chantier `id`,
    aller en (x, y), ou tout arrêter (un chantier est mis en pause). Vérifié par sim.World.order_workers."""
    t: Literal["work"]
    do: Literal["mine", "build", "move", "stop"]
    u: Workers
    id: Annotated[int, Field(ge=-1, le=1023)] = -1
    x: Annotated[float, Field(ge=0, le=20000)] = 0.0
    y: Annotated[float, Field(ge=0, le=20000)] = 0.0
    queue: bool = False              # Maj : après les chantiers déjà prévus


class TrainMsg(_Msg):
    """Former un ouvrier au QG (n = 1) ou annuler le dernier commandé (n = -1)."""
    t: Literal["train"]
    n: Literal[1, -1] = 1


class ScrapMsg(_Msg):
    """Abandonner un chantier (une partie de l'or dépensé est rendue)."""
    t: Literal["scrap"]
    b: Annotated[int, Field(ge=0, le=1023)]


class UpgradeMsg(_Msg):
    """Améliorer la caserne `b` (T1 -> T2 -> T3), ou annuler l'amélioration en cours (`cancel`, remboursée)."""
    t: Literal["upgrade"]
    b: Annotated[int, Field(ge=0, le=1023)]
    cancel: bool = False


class WallMsg(_Msg):
    """Murailles et portes (content/ramparts.py) : `raise` = palissade -> muraille (tout l'ouvrage, ou ce seul tronçon
    si `one`), `gate` = percer une porte, `cancel` = annuler les travaux, `open` / `close`, `flip` = monter par l'autre
    côté, `raze` = démolir ce tronçon."""
    t: Literal["wall"]
    b: Annotated[int, Field(ge=0, le=1023)]
    do: Literal["raise", "gate", "cancel", "open", "close", "flip", "raze"]
    one: bool = False


class ConstructMsg(_Msg):
    """Faire poser un chantier par les ouvriers `u` : bâtiment `b` (numéro dans hello.buildings) au point (x, y) ;
    `kind` = modèle d'une caserne (numéro dans hello.halls). Le placement est vérifié par sim.World.can_build."""
    t: Literal["construct"]
    u: Workers
    queue: bool = False              # Maj : après les chantiers déjà prévus
    b: Annotated[int, Field(ge=0, le=15)]
    x: Annotated[float, Field(ge=0, le=20000)]
    y: Annotated[float, Field(ge=0, le=20000)]
    kind: Annotated[int, Field(ge=-1, le=254)] = -1
    # palissade (étape C3) : tracé de (x, y) à (x2, y2), découpé en tronçons
    x2: Annotated[float, Field(ge=0, le=20000)] | None = None
    y2: Annotated[float, Field(ge=0, le=20000)] | None = None


class ResearchMsg(_Msg):
    """Lancer une recherche de l'atelier (étape C4) : numéro dans hello.research ; -1 = abandonner celle en cours."""
    t: Literal["research"]
    r: Annotated[int, Field(ge=-1, le=63)]


class ReinforceMsg(_Msg):
    """Compléter les régiments choisis avec des recrues de leur caserne (payant)."""
    t: Literal["reinforce"]
    regs: Annotated[list[Annotated[int, Field(ge=0, le=255)]], Field(min_length=1, max_length=64)]


class GiveMsg(_Msg):
    """Don d'or à un autre commandant (joueur ou IA)."""
    t: Literal["give"]
    to: Annotated[int, Field(ge=0, le=3)]
    amount: Annotated[int, Field(ge=1, le=100_000)]


class PingMsg(_Msg):
    """Signal aux alliés : un point de la carte et une intention."""
    t: Literal["ping"]
    x: Annotated[float, Field(ge=0, le=100_000)]
    y: Annotated[float, Field(ge=0, le=100_000)]
    kind: Literal["here", "help", "attack", "defend"] = "here"


class RoomRequest(_Msg):
    """Corps de POST /api/rooms."""
    name: Annotated[str, Field(max_length=32)] = ""
    public: bool = False


class SupplyMsg(_Msg):
    """Armée moderne : envoyer ces escouades se ravitailler, ou (`auto` donné) régler leur départ automatique à sec."""
    t: Literal["supply"]
    regs: Annotated[list[Annotated[int, Field(ge=0, le=255)]], Field(min_length=1, max_length=64)]
    auto: bool | None = None


class AmmoMsg(_Msg):
    """Armée moderne : commander une livraison de caisses de munitions (payée en or)."""
    t: Literal["ammo"]


class AuthMsg(_Msg):
    """Le joueur vient de se connecter à son compte (ou de s'en déconnecter : token None) sans quitter la partie."""
    t: Literal["auth"]
    token: Token | None = None


class LeaveMsg(_Msg):
    """Quitter la partie depuis le menu : le commandant retourne tout de suite à l'IA (pas de siège réservé)."""
    t: Literal["leave"]


class FactionMsg(_Msg):
    """Changer la faction de son commandant (ses casernes changent ; ses régiments restent)."""
    t: Literal["faction"]
    faction: Faction


class HeroMsg(_Msg):
    """Choisir son héros (étape H6), au salon ou avant la première vague. Vérifié par sim.World.set_hero."""
    t: Literal["hero"]
    hero: HeroId


class HeroInputMsg(_Msg):
    """Entrée propre à la mécanique du héros (étape H6) : un petit dictionnaire d'entiers, relayé tel quel à la
    mécanique, qui le valide et le plafonne (content/mechanics.py). Ex. Taiko : {"sid": 1, "i": 2, "q": 2}."""
    t: Literal["hero_input"]
    data: Annotated[dict[Annotated[str, Field(min_length=1, max_length=8, pattern=r"^[a-z]+$")],
                         Annotated[int, Field(ge=0, le=100000, strict=True)]], Field(max_length=8)]


class PromptAnswerMsg(_Msg):
    """Réponse à une demande reçue d'un autre commandant (message `prompt`, ex. un duel de dés du Gambler)."""
    t: Literal["prompt_answer"]
    id: Annotated[int, Field(ge=0, le=10**9)]
    ok: bool


class SessionMsg(_Msg):
    """Session de jeu : lancer la partie depuis le salon, l'arrêter (retour au salon), la recommencer,
    ou la continuer après la victoire."""
    t: Literal["session"]
    action: Literal["start", "stop", "restart", "continue"]


class MapMsg(_Msg):
    """Changer de carte pendant le salon (identifiant = nom du fichier app/maps/<map>.json)."""
    t: Literal["map"]
    map: Annotated[str, Field(min_length=1, max_length=32, pattern=r"^[a-z0-9_-]+$")]


class ParamsMsg(_Msg):
    """Régler les paramètres de partie pendant le salon : nom -> valeur (bornes vérifiées par sim.World.set_params)."""
    t: Literal["params"]
    values: dict[Annotated[str, Field(max_length=24)], Annotated[float, Field(ge=-1000, le=1000)]] = Field(
        max_length=10)


class CastMsg(_Msg):
    """Lancer le sort `slot` (0 à 3) de son héros ; x, y = point visé (sorts ciblés). Vérifié par
    sim.World.cast."""
    t: Literal["cast"]
    slot: Annotated[int, Field(ge=0, le=3)]
    x: Coord | None = None
    y: Coord | None = None
    x2: Coord | None = None                                      # fin du tracé (Mur de lumière du Paladin)
    y2: Coord | None = None
    reg: Annotated[int, Field(ge=0, le=255)] | None = None       # régiment allié visé (Morsure de Dracula, Serment)


class TalentMsg(_Msg):
    """Dépenser un point de talent du héros dans le talent `node`. Vérifié par sim.World.learn_talent."""
    t: Literal["talent"]
    node: Annotated[str, Field(pattern=r"^[a-z0-9_]+$", max_length=32)]


class Credentials(_Msg):
    """Corps des routes HTTP /api/register et /api/login (la forme fine du pseudo est vérifiée par accounts.py)."""
    name: Annotated[str, Field(min_length=1, max_length=32)]
    password: Annotated[str, Field(min_length=1, max_length=128)]


# Raccourcis (étape C1) : { action: [combinaison, …] }, ex. {"camUp": ["KeyW", "ArrowUp"], "sound": []}. Le serveur ne
# connaît pas la liste des actions (client/src/keybinds.js) : il borne seulement la forme et la taille.
ActionId = Annotated[str, Field(min_length=1, max_length=32, pattern=r"^[A-Za-z][A-Za-z0-9_]*$")]
Combo = Annotated[str, Field(min_length=1, max_length=40, pattern=r"^((Ctrl|Alt|Shift|Meta)\+)*[A-Za-z0-9]+$")]


class Keybinds(_Msg):
    """Corps de PUT /api/keybinds : les surcharges du joueur (au plus 64 actions, 2 touches chacune)."""
    keybinds: Annotated[dict[ActionId, Annotated[list[Combo], Field(max_length=2)]], Field(max_length=64)]


class Bestiary(_Msg):
    """Corps de PUT /api/bestiary : monstres rencontrés en invité (les identifiants inconnus sont ignorés)."""
    seen: Annotated[list[Annotated[str, Field(min_length=1, max_length=32)]], Field(max_length=64)]


AnyMsg = (JoinMsg | LineMsg | StopMsg | HarassMsg | RaidMsg | AbilityMsg | FormationMsg | RecruitMsg | CancelRecruitMsg
          | FormMsg | WorkMsg | TrainMsg | ScrapMsg | UpgradeMsg | WallMsg | ConstructMsg | ReinforceMsg | RefillMsg
          | AugmentMsg | ForgeMsg | RelicMsg | SupplyMsg | AmmoMsg | AuthMsg | ResearchMsg | LeaveMsg | SeatMsg
          | FactionMsg | SessionMsg | CastMsg
          | MapMsg | ParamsMsg | TalentMsg | HeroMsg | HeroInputMsg | PromptAnswerMsg | GiveMsg | PingMsg)
client_msg: TypeAdapter[AnyMsg] = TypeAdapter(Annotated[AnyMsg, Field(discriminator="t")])
