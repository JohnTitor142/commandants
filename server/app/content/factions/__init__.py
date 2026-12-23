"""Registre des règles de faction : une classe par fichier (voir base.py)."""
from .base import FactionRules
from .nains import Nains
from .orcs import Orcs
from .steppes import Steppes
from .undead import Undead

RULES: tuple[type[FactionRules], ...] = (Nains, Orcs, Steppes, Undead)
RULE_IDS = tuple(r.id for r in RULES)
