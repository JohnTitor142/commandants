"""Registre des règles de faction : une classe par fichier (voir base.py)."""
from .base import FactionRules
from .moderne import Moderne
from .nains import Nains

RULES: tuple[type[FactionRules], ...] = (Nains, Moderne)
RULE_IDS = tuple(r.id for r in RULES)
