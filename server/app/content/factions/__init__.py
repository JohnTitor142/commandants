"""Registre des règles de faction : une classe par fichier (voir base.py)."""
from .base import FactionRules
from .empire import Empire
from .nains import Nains

RULES: tuple[type[FactionRules], ...] = (Nains, Empire)
RULE_IDS = tuple(r.id for r in RULES)
