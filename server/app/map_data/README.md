# Cartes de Commandants

Une carte = un fichier JSON ici (`<nom>.json`), choisi avec la variable d'environnement `MAP=<nom>` (défaut : `vallee`).
La physique, la navigation des unités et l'affichage se déduisent du fichier : **rien d'autre à régler**.

## Créer ou modifier une carte
1. Décrire la carte en langage naturel (bases, couloirs, forêts, passages) à Claude.
2. Claude écrit le JSON, puis le vérifie :
   ```bat
   cd server
   .venv\Scripts\python.exe tools\render_map.py vallee ..\docs\maps\vallee.png         :: aperçu
   .venv\Scripts\python.exe tools\render_map.py vallee vallee_nav.png --nav            :: + cases bloquées (rouge)
   .venv\Scripts\python.exe -m pytest -q                                                :: QG atteignables, repères libres
   .venv\Scripts\python.exe tools\simulate.py --seeds 1 2 3                              :: l'IA finit-elle ses parties ?
   ```
3. On regarde l'aperçu, on joue, on ajuste.

## Format
Coordonnées en pixels du monde, origine en haut à gauche, x vers la droite, y vers le bas.

```jsonc
{
  "name": "vallee",                     // = nom du fichier
  "description": "…",                   // la description d'origine (pour mémoire)
  "size": [4800, 2800],                 // largeur, hauteur ; les bords sont des murs automatiques
  "base": "grass",                      // sol par défaut
  "symmetry": "mirror_x",               // optionnel : on ne décrit QUE la moitié gauche (x <= largeur / 2) ;
                                        // la moitié droite et la base rouge sont générées par symétrie
  "bases": [{"team": 0, "hq": [380, 1400]}],        // QG bleu (le rouge : par symétrie, ou {"team": 1, ...})
  "lanes": {                            // repères de couloirs pour l'IA, du camp BLEU vers le camp rouge
    "haut": [[490, 760], [700, 320], [2400, 320], [4100, 320], [4310, 760]],
    "milieu": [[900, 1400], [2400, 1300], [3900, 1400]]
  },
  "areas": [                            // décor seulement (couleur du sol), dessinées dans l'ordre
    {"id": "base", "rect": [110, 1040, 780, 1760], "ground": "base"},
    {"id": "clairiere", "poly": [[1500, 980], [1720, 600], [1900, 640], [1700, 1060]], "ground": "dirt"}
  ],
  "blockers": [                         // INFRANCHISSABLES, polygones CONVEXES (sinon : erreur au chargement)
    {"kind": "forest", "poly": [[680, 620], [1400, 590], [1500, 990], [1260, 1160], [740, 1130]]},
    {"kind": "rock", "rect": [0, 640, 280, 1000]}
  ],
  "obstacles": [                        // cercles infranchissables
    {"kind": "rock", "at": [1100, 190], "r": 50},
    {"kind": "tree", "at": [900, 520], "r": 34}
  ]
}
```

| Champ | Valeurs |
|---|---|
| `ground` | grass, road, dirt, base, sand, stone |
| `kind` (blockers) | forest (dessinée en arbres), rock, water |
| `kind` (obstacles) | tree, rock |
| `team` | 0 = Bleu, 1 = Rouge |

## Règles pratiques
- Une zone infranchissable doit être **convexe** (pas de creux). Pour une forme en L ou en U, la découper en
  plusieurs morceaux qui se touchent.
- Passages : au moins **150 px** de large (la grille de navigation garde 15 px de marge de chaque côté
  de chaque obstacle, et un groupe passe mieux quand c'est large).
- Laisser de la place autour des QG : les bâtiments se posent jusqu'à 520 px d'un bâtiment terminé de son équipe,
  avec 64 px d'écart entre bâtiments. L'IA cherche ses emplacements tout autour de son camp.
- Les repères `lanes` doivent tomber sur des cases libres (vérifié par les tests) ; le premier repère de chaque
  couloir sert de point de rassemblement à l'IA.
- Si la carte n'est pas symétrique, les couloirs de l'équipe rouge sont les mêmes parcourus à l'envers.
