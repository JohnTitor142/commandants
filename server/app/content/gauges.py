"""JAUGES de régiment (23/12/2026) : une jauge visible par régiment, propre à une faction (enracinement des nains…).

La jauge est un nombre (`World.reg_gauge`) que fait monter et descendre la règle de la faction (content/factions/) ;
chaque seuil franchi donne un CRAN (`World.reg_cran`), et chaque cran ses multiplicateurs. Le client affiche une case
par seuil, sous l'effectif du régiment et sur sa carte. Ajouter une jauge = une entrée ici, puis `gauge="…"` dans les
`UnitDef` concernés (units.py) et une règle qui la fait bouger.
"""
from __future__ import annotations

from dataclasses import dataclass

CRANS = 3                      # nombre maximal de seuils


@dataclass(frozen=True)
class GaugeDef:
    id: str
    name: str                  # nom affiché
    at: tuple[float, ...]      # seuils des crans 1, 2 et 3 (le dernier = jauge pleine)
    colors: tuple[str, ...]    # couleur de chaque case (client), une par seuil
    labels: tuple[str, ...]    # effet en cours, du cran 0 au dernier (infobulle)
    # Multiplicateurs du régiment, du cran 0 au dernier (vide = x 1 partout)
    atk: tuple[float, ...] = ()        # dégâts infligés
    taken: tuple[float, ...] = ()      # dégâts reçus
    reach: tuple[float, ...] = ()      # portée des tireurs
    morale: tuple[float, ...] = ()     # moral PERDU
    speed: tuple[float, ...] = ()      # vitesse
    unit: str = ""             # unité affichée après la valeur dans l'infobulle (« s », « % »)
    low: float = 0.0           # la jauge CLIGNOTE sous cette valeur (munitions) ; 0 = jamais

    def info(self) -> dict:
        return {"id": self.id, "name": self.name, "at": list(self.at), "colors": list(self.colors),
                "labels": list(self.labels), "unit": self.unit, "low": self.low}


FACTORS = ("atk", "taken", "reach", "morale", "speed")

GAUGES: tuple[GaugeDef, ...] = (
    # Nains : s passées sans marcher (content/factions/nains.py)
    GaugeDef("root", "Enracinement", (5.0, 12.0, 22.0), ("#d6a45a", "#f59e0b", "#fde047"),
             ("pas enraciné", "ancré (dégâts reçus x 0,75)", "campé (+ dégâts x 1,25, portée x 1,15)",
              "inébranlable (+ moral perdu divisé par deux)"),
             atk=(1.0, 1.0, 1.25, 1.25), taken=(1.0, 0.75, 0.75, 0.75), reach=(1.0, 1.0, 1.15, 1.15),
             morale=(1.0, 1.0, 1.0, 0.5), unit="s"),
    # Steppes : déplacement récent (content/factions/steppes.py, qui ajoute dégâts reçus x 1,25 à zéro)
    GaugeDef("momentum", "Élan", (50.0, 100.0), ("#7dd3fc", "#f0f9ff"),
             ("pas assez lancé (à 0 : dégâts reçus x 1,25)", "lancé (dégâts reçus x 0,7)",
              "au grand galop (dégâts reçus x 0,7, dégâts x 1,35)"),
             atk=(1.0, 1.0, 1.35), taken=(1.0, 0.7, 0.7), unit="%"),
    # Orcs : fureur, de 0 à 100 (content/factions/orcs.py)
    GaugeDef("fury", "Fureur", (25.0, 60.0, 100.0), ("#f59e0b", "#f97316", "#ef4444"),
             ("à froid (dégâts x 0,85, moral perdu x 1,2)", "échauffé (dégâts x 1,1, vitesse x 1,05)",
              "enragé (dégâts x 1,35, vitesse x 1,15, moral perdu x 0,5)",
              "déchaîné (dégâts x 1,7, vitesse x 1,25, moral perdu x 0,25)"),
             atk=(0.85, 1.1, 1.35, 1.7), speed=(1.0, 1.05, 1.15, 1.25), morale=(1.2, 1.0, 0.5, 0.25)),
    # Armée moderne : munitions, de 100 (plein) à 0 (plus aucun tir) (content/factions/moderne.py)
    GaugeDef("ammo", "Munitions", (33.0, 66.0, 100.0), ("#c9b458", "#d9c46a", "#f0dc8c"),
             ("moins d'un tiers ; à 0, plus aucun tir", "plus d'un tiers", "plus des deux tiers", "plein"),
             unit="%", low=25.0),
    # Empire : 0 à 100, risque de révolte (content/factions/empire.py)
    GaugeDef("tension", "Tension", (40.0, 70.0, 100.0), ("#4ade80", "#fb923c", "#ef4444"),
             ("calme : un Discours ne risque rien", "sous pression : chaque Discours ou Répression risque une révolte",
              "à bout", "prêt à se révolter")),
)
GAUGE_INDEX: dict[str, int] = {g.id: i for i, g in enumerate(GAUGES)}


def validate(gauges: tuple[GaugeDef, ...] = GAUGES) -> list[str]:
    errors = []
    for g in gauges:
        n = len(g.at)
        if not 1 <= n <= CRANS or list(g.at) != sorted(set(g.at)) or g.at[0] <= 0:
            errors.append(f"{g.id} : 1 à {CRANS} seuils croissants")
        if len(g.colors) != n or len(g.labels) != n + 1:
            errors.append(f"{g.id} : une couleur par seuil, un libellé par cran")
        errors += [f"{g.id} : {f} doit avoir {n + 1} valeurs" for f in FACTORS
                   if getattr(g, f) and len(getattr(g, f)) != n + 1]
    return errors
