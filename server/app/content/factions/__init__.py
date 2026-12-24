"""Registre des règles de faction : une classe par fichier (voir base.py)."""
from .base import FactionRules
from .elfes import Elfes
from .empire import Empire
from .moderne import Moderne
from .nains import Nains
from .orcs import Orcs
from .royaume import Royaume
from .steppes import Steppes
from .undead import Undead

RULES: tuple[type[FactionRules], ...] = (Nains, Elfes, Moderne, Orcs, Steppes, Undead, Empire, Royaume)
RULE_IDS = tuple(r.id for r in RULES)
