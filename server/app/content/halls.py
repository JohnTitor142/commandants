"""Casernes par faction (23/12/2026) : données PURES. Un bâtiment « caserne » (buildings.BARRACKS) est toujours d'un
MODÈLE de cette table : le numéro du modèle = sa position dans HALLS (il circule dans les messages et donne l'image du
bâtiment : ligne de client/public/sprites/Halls.png ; ne jamais le changer, ajouter à la fin).

Un modèle forme plusieurs types d'unités, un par NIVEAU : bâti, il est T1 et forme `tiers[0]` ; l'améliorer en T2 puis
T3 débloque `tiers[1]` puis `tiers[2]`, en plus des précédents. L'amélioration se paie d'un coup (rendue si on annule
ou si le bâtiment est détruit) et occupe la caserne : sa file attend, le régiment qui sortait finit de sortir.
Chaque caserne a son propre niveau : en bâtir une deuxième repart de T1.

Les unités de chaque faction seront revues plus tard : changer un déblocage = changer un `tiers`.
"""
from __future__ import annotations

from dataclasses import dataclass

from .units import UNITS

TIER_COST = (0.0, 200.0, 350.0)     # TIER_COST[n] : or pour passer du niveau n au niveau n + 1
TIER_TIME = (0.0, 30.0, 45.0)       # idem, en secondes


@dataclass(frozen=True)
class HallDef:
    id: str
    name: str
    faction: str
    tiers: tuple[str, ...]      # identifiant de l'unité débloquée à chaque niveau (units.py), 1 à 3
    desc: str = ""


HALLS: tuple[HallDef, ...] = (
    HallDef("royaume_melee", "Caserne", "royaume", ("spear", "sword", "knight"), "Mêlée et cavalerie."),
    HallDef("royaume_range", "Archerie", "royaume", ("archer", "mage", "cleric"), "Tir, magie, prière."),
    HallDef("nains_melee", "Salle de guerre", "nains", ("warden", "axe", "hammer"), "Mêlée lourde."),
    HallDef("nains_range", "Arquebuserie", "nains", ("gun", "engineer", "cannon"), "Poudre et machines."),
    HallDef("elfes_melee", "Salle des lames", "elfes", ("blade", "stag", "treewarden"), "Mêlée, cavalerie, soin."),
    HallDef("elfes_range", "Pavillon des archers", "elfes", ("watcher", "sentinel", "arcanist"), "Tireurs et mages."),
    HallDef("moderne_infantry", "Quartier d'infanterie", "moderne", ("rifleman", "smg", "hmg"), "Escouades à pied."),
    HallDef("moderne_factory", "Usine de guerre", "moderne", ("sniper", "mortar", "tank"), "Spécialistes et blindés."),
    HallDef("orcs_melee", "Fosse de guerre", "orcs", ("grunt", "wolf", "ogre"), "Mêlée, montures et colosses."),
    HallDef("orcs_range", "Hutte des chasseurs", "orcs", ("javelin", "drummer", "warshaman"),
            "Lanceurs, tambours et chamans."),
    HallDef("undead_bones", "Ossuaire", "undead", ("skeleton", "bonespear", "revenant"), "Mêlée nombreuse."),
    HallDef("undead_crypt", "Crypte", "undead", ("bonearcher", "necromancer", "ghoul"), "Tireurs, magie, goules."),
    HallDef("empire_melee", "Castra", "empire", ("legionary", "commissar", "praetorian"), "Légion et discipline."),
    HallDef("empire_siege", "Champ de siège", "empire", ("auxiliary", "crier", "ballista"), "Tir et propagande."),
    HallDef("steppes_stable", "Écurie", "steppes", ("lightlancer", "horsearcher", "kheshig"), "Cavalerie."),
    HallDef("steppes_hunt", "Camp de chasse", "steppes", ("hunter", "windshaman", "lasso"), "Tireurs à cheval."),
)
TIER_MAX = len(TIER_COST)          # (TIER_COST[0] ne sert pas : le niveau 1 vient avec le bâtiment)

SHOOTERS = {u.id for u in UNITS if u.reach >= 60}   # portée qui touche un volant (la mêlée attend qu'il morde)


def validate(rosters: dict[str, set[str]], halls: tuple[HallDef, ...] = HALLS) -> list[str]:
    """`rosters` : faction -> identifiants de ses troupes ; chacune doit être débloquée par UN modèle de sa faction,
    et chaque faction doit avoir dès le niveau 1 d'une caserne une troupe qui touche les volants."""
    errors = []
    if len({h.id for h in halls}) != len(halls):
        errors.append("identifiants en double")
    for h in halls:
        if not 1 <= len(h.tiers) <= TIER_MAX or not h.name:
            errors.append(f"{h.id} : 1 à {TIER_MAX} niveaux et un nom")
    for f, roster in rosters.items():
        got = [k for h in halls if h.faction == f for k in h.tiers]
        if sorted(got) != sorted(roster):
            errors.append(f"{f} : troupes {sorted(roster)}, débloquées {sorted(got)}")
        if not any(h.tiers and h.tiers[0] in SHOOTERS for h in halls if h.faction == f):
            errors.append(f"{f} : aucune troupe contre les volants au niveau 1")
    return errors
