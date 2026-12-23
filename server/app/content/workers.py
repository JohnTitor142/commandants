"""Ouvriers (22/12/2026) : l'unité qui RÉCOLTE l'or et BÂTIT, une par faction, comme le villageois d'Age of Empires ou
le VCS de StarCraft. Données PURES ; les règles sont dans sim.py (World._update_workers).

- RÉCOLTE : un ouvrier va au gisement (commun à tous les commandants), pioche MINE_TIME s, rapporte sa charge au QG et
  recommence. L'or n'est gagné qu'à l'ARRIVÉE au QG : un ouvrier tué en route perd sa charge. MINE_SLOTS ouvriers au
  plus piochent en même temps un gisement (les autres attendent leur tour). Un gisement ne s'épuise pas.
- La charge est calculée pour que ORE_TEAM ouvriers rapportent l'or par seconde inscrit sur la carte (`deposits` :
  [x, y, or/s]), trajet compris : un gisement lointain et riche donne de grosses charges, donc de grosses pertes.
- CHANTIER : un bâtiment ne monte que si au moins un ouvrier y travaille. L'ouvrier est OCCUPÉ jusqu'au bout ; lui dire
  d'arrêter met le chantier en PAUSE (l'avancement est gardé, n'importe quel ouvrier du commandant peut reprendre).
  À plusieurs on va plus vite : vitesse x (n + 2) / 3 (règle d'Age of Empires : 1, 1,33, 1,67, 2…).
"""
from __future__ import annotations

import os

WORKER_COST = 50.0             # or par ouvrier, formé au QG
WORKER_TIME = 12.0             # s de formation (un à la fois par commandant)
WORKERS_MAX = 16               # ouvriers au plus par commandant (vivants + en formation)
TRAIN_QUEUE = 5                # ouvriers en formation au plus
START_WORKERS = int(os.environ.get("START_WORKERS", 5))   # ouvriers de départ, déjà à la récolte (0 dans les tests)

MINE_TIME = 5.0                # s de pioche par charge
MINE_SLOTS = 8                 # ouvriers qui piochent en même temps un même gisement
ORE_TEAM = 4                   # il faut tant d'ouvriers pour tirer d'un gisement l'or/s inscrit sur la carte
HOME_RING = 100.0              # px : les gisements « de la base » = le plus proche du QG, à cet écart près
HOME_DEPOSIT_R = 700.0         # px : au-delà, l'éditeur de cartes prévient qu'aucun gisement n'est à l'abri
SCRAP_REFUND = 0.75            # part de l'or déjà dépensé rendue quand on abandonne un chantier

# Ce que fait un ouvrier (envoyé au client dans `me.workers`)
IDLE, MOVE, TO_ORE, WAIT_ORE, MINING, CARRY, TO_SITE, BUILDING = range(8)
WALKING = (MOVE, TO_ORE, CARRY, TO_SITE)


def build_rate(crew):
    """Vitesse d'un chantier selon le nombre d'ouvriers dessus (0 = à l'arrêt). Accepte un nombre ou un tableau."""
    return (crew + 2) / 3 * (crew > 0)
