"""Réglages communs : la base des comptes va dans un dossier temporaire (jamais dans server/data)."""
from __future__ import annotations

import os
import tempfile

os.environ.setdefault("LOBBY", "0")   # le serveur des tests démarre sans salon (tests dédiés : test_lobby)
os.environ.setdefault("DATA_DIR", tempfile.mkdtemp(prefix="commandants-tests-"))
