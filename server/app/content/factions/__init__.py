"""Registre des règles de faction : une classe par fichier (voir base.py)."""
from .base import FactionRules
from .elfes import Elfes
from .nains import Nains

RULES: tuple[type[FactionRules], ...] = (Nains, Elfes)
RULE_IDS = tuple(r.id for r in RULES)
