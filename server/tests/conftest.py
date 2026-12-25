"""Réglages communs : la base des comptes va dans un dossier temporaire (jamais dans server/data)."""
from __future__ import annotations

import os
import tempfile

os.environ.setdefault("LOBBY", "0")   # le serveur des tests démarre sans salon (tests dédiés : test_lobby)
os.environ.setdefault("DATA_DIR", tempfile.mkdtemp(prefix="commandants-tests-"))
# Les tests de mécanique supposent les stats « neutres » des monstres et des vagues : le réglage de difficulté du jeu
# (units.MONSTER_*_MULT, sim.WAVE_BASE / WAVE_GROWTH, 12/12) est neutralisé ici.
os.environ.setdefault("MONSTER_HP_MULT", "1.0")
os.environ.setdefault("MONSTER_DPS_MULT", "1.0")
os.environ.setdefault("WAVE_BASE", "250")
os.environ.setdefault("WAVE_GROWTH", "150")
os.environ.setdefault("MONSTER_SPEED_MULT", "1.0")   # idem pour les vitesses (réglage de jeu du 15/12)
os.environ.setdefault("TROOP_SPEED_MULT", "1.0")
os.environ.setdefault("AI_GOLD_MULT", "1.0")
os.environ.setdefault("AI_HP_MULT", "1.0")
os.environ.setdefault("WAVER_TIME", "0")         # moral à 0 = débandade immédiate ; régiments chancelants : test_waver
os.environ.setdefault("NESTS", "0")              # nids (24/12) : les vagues restent au compte près ; test_nests
os.environ.setdefault("CHAMPIONS", "0")          # mini-boss (25/12) : test_champions
os.environ.setdefault("MOBS", "0")               # monstres à particularité (25/12) : test_mobs
os.environ.setdefault("AI_HELP", "0")            # entraide des IA : test_aihelp
os.environ.setdefault("SEED", "1")               # tirages : toujours les mêmes dans les tests
os.environ.setdefault("BOSS_DRAW", "0")          # boss : toujours ceux de BOSS_WAVES ; tirage : test_colossus
os.environ.setdefault("BASE_INCOME", "0")        # revenu de base (17/12) : les tests comptent l'or au plus près
os.environ.setdefault("START_WORKERS", "0")      # ouvriers (22/12) : pas de récolte, et les casernes de l'armée
os.environ.setdefault("PREBUILT", "1")           # de départ déjà bâties ; les vraies règles : test_workers.py
