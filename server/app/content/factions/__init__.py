"""Registre des règles de faction : une classe par fichier (voir base.py)."""
from .base import FactionRules
from .nains import Nains
from .steppes import Steppes

RULES: tuple[type[FactionRules], ...] = (Nains, Steppes)
RULE_IDS = tuple(r.id for r in RULES)
