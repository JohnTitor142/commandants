"""Registre des règles de faction : une classe par fichier (voir base.py)."""
from .base import FactionRules
from .nains import Nains

RULES: tuple[type[FactionRules], ...] = (Nains,)
RULE_IDS = tuple(r.id for r in RULES)
