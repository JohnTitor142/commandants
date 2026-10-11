# Commandants — contexte pour Claude Code

RTS multijoueur dans le navigateur (vue de dessus 2D) : 2 équipes (Bleu / Rouge) de 3 commandants humains ou IA,
une carte à trois couloirs, objectif : détruire le QG adverse. Construit en repartant de l'architecture de
« Barricade » (jeu du même utilisateur, dépôt séparé : aucune dépendance entre les deux).

## Qui travaille avec toi
Ingénieur QA francophone qui connaît Python mais débute en développement de jeu : code, commentaires, commits et
documentation en FRANÇAIS ; explique brièvement les notions de jeu (tick, interpolation, autorité serveur, carte des
distances…) quand elles apparaissent, et avance par petites étapes testables.

## Le jeu (v2)
- Équipes complétées par des commandants IA jusqu'à 3 contre 3 (`FILL_TO=6`) ; un humain qui arrive rejoint
  l'équipe qui a le moins d'humains et prend la place (et l'armée) d'une IA ; s'il part, une IA reprend son armée.
- Or continu par commandant (+6/s, +15 %/min, plafond ×4). Plafond 40 unités par commandant.
- Bâtiments : caserne, archerie, écurie, tour, atelier de siège, temple, **palissade** (posés près de son camp).
- 13 unités, à coûts croissants par bâtiment : caserne (milicien 30, lancier 55, homme d'armes 120), archerie
  (archer 45, archer long 85, arbalétrier 110), écurie (éclaireur 60, cavalier 100, archer monté 120, chevalier
  175), atelier (bélier 150, catapulte 200 : bâtiments seulement), temple (moine 80 : soigne, n'attaque pas).
- Pierre-feuille-ciseaux par CLASSES (`inf`, `arc`, `cav`, `lourd`, `siege`, `soin`) et bonus cumulés
  (`damage_multiplier`) : lances ×3 contre cavalerie, cavalerie contre archers / engins, flèches ×0,5 contre
  l'armure, carreaux ×2,5 contre l'armure, hommes d'armes ×1,5 contre l'infanterie… Table complète : README.md.
- Palissades : jointives, collées aux obstacles, jamais sur une unité, n'étendent pas le camp, ignorées par le
  ciblage automatique (on les contourne ; on les attaque sur ordre). Refusées si elles coupent les deux QG ou
  enferment un bâtiment (`World._stays_connected` : raccourci « anneau libre », sinon Dijkstra tcod ~3 ms).
- Combat automatique (cible la plus proche dans le rayon d'alerte), pas de tir ami. QG (4500 PV) détruit =
  victoire, écran de fin 10 s, puis nouvelle partie. Pas de brouillard de guerre.
- Couleurs : bleu / rouge francs sur le corps des unités et le toit des bâtiments ; ce qui est À MOI a un anneau
  (unités) ou un contour (bâtiments) blanc ; la forme indique la famille (client/src/sprites.js).
- IA : ordre de construction par place (avec atelier et temple), unité choisie par bâtiment (goût × contres de
  l'armée ennemie × montée en gamme avec le revenu), on économise pour la demande la plus ancienne, engins ≤ 15 %
  et moines ≤ 10 % de l'armée, une « porte » de palissades devant son couloir, vagues d'équipe (16 unités, +6,
  max 60) qui avancent au pas des plus lents.

## Architecture
- `server/` : Python 3.12+, FastAPI + WebSocket, physique **pymunk**, navigation **tcod**. État en mémoire, UN worker.
  - `app/game.py` : toute la logique (économie, construction, production, combat, IA, snapshots). **Aucun I/O**.
    Constantes de gameplay et d'IA en tête de fichier.
  - `app/nav.py` : grille de navigation (cases de 20 px, marge 15 px), bâtiments ajoutés / retirés dynamiquement,
    cartes des distances (Dijkstra tcod + pente précalculée numpy) en cache LRU, **1 calcul max par tick**.
  - `app/maps.py` + `app/map_data/*.json` : cartes en données (format : `app/map_data/README.md`).
  - `app/main.py` : WebSocket, boucle 30 Hz (physique 60 Hz), snapshots 15 Hz, limite 60 messages/s, `/health`.
  - `app/models.py` : validation Pydantic des messages entrants (ne jamais faire confiance au client).
  - `tests/` : pytest (règles, IA, carte, snapshots, WebSocket). `tools/render_map.py` : aperçu PNG d'une carte.
    `tools/simulate.py` : parties IA contre IA sans réseau (durée, perf des ticks, taille des snapshots).
- `client/` : Phaser 3 + Vite.
  - `src/net.js` : WebSocket, `GameState` (application des snapshots, pur), `Track` (interpolation à t − 120 ms).
  - `src/scenes/GameScene.js` : rendu (décor cuit en tuiles ≤ 2048 px, une texture par type d'unité / bâtiment,
    équipe et « à moi ou non »), caméra, sélection, ordres, silhouette de placement, HUD DOM.
  - `src/sprites.js` : dessin des unités / bâtiments (couleurs d'équipe, contour « à moi », silhouettes par type).
  - `src/roster.js` : touches (1-7 construire, E R T Y former), infobulles (stats, contres), ligne de palissades.
  - `src/selection.js`, `src/placement.js`, `src/minimap.js`, `src/audio.js`, `src/roster.js` : logique pure testée
    sous Node (`test/`).
- Le serveur fait AUTORITÉ : les clients n'envoient que des intentions (`join`, `move {ids,x,y,am}`,
  `attack {ids,target}`, `stop {ids}`, `build {kind,x,y}`, `train {building,kind}`, `rally {building,x,y}`).
- Snapshots : seulement ce qui change ; positions des unités en ÉCARTS (id et dx/dy depuis la dernière position
  diffusée), resynchro complète toutes les 5 s. Version de protocole (`PROTOCOL_VERSION` / `PROTOCOL`) : un client
  d'une autre version se recharge tout seul.

## Commandes (Windows, invite `cmd`, depuis la racine du projet)
```bat
:: Tout lancer d'un coup (serveur 8100 + client 5174 + navigateur)
start-windows.bat

:: Serveur seul
cd server
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
set FILL_TO=6
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8100

:: Tests et lint (OBLIGATOIRES avant de conclure une modification serveur)
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\ruff.exe check .

:: Mesures
.venv\Scripts\python.exe tools\simulate.py --seeds 1 2 3 4 5            :: qui gagne, en combien de temps
.venv\Scripts\python.exe tools\simulate.py --seeds 1 2 3 4 5 6 7 8 --jobs 4   :: idem en parallèle (+ unités formées)
.venv\Scripts\python.exe tools\simulate.py --stress --army 240 --minutes 5   :: perf à 240 unités
.venv\Scripts\python.exe tools\render_map.py vallee ..\docs\maps\vallee.png --nav

:: Client
cd client
npm install
npm run dev        :: http://localhost:5174 (le proxy Vite relaie /ws vers :8100)
npm test           :: logique pure (interpolation, snapshots, sélection, placement...)
npm run build
```
Ports : 8100 / 5174 (Barricade utilise 8000 / 5173 : les deux peuvent tourner ensemble).
Réglages serveur par variables d'environnement : `FILL_TO` (commandants au total, IA comprises), `MAP`,
`END_SECONDS`. Dans le navigateur (mode dev), `window.__commandants` = `{ game, net, sound }` ;
`game.scene.getScene('game').frameStats()` donne le coût de notre code par image.

## Règles de travail
- Toute règle de jeu va dans `game.py` avec un test dans `tests/test_game.py`.
- Ne casse pas le protocole sans mettre à jour ensemble `net.js` (+ `PROTOCOL`), `models.py`, `PROTOCOL_VERSION`,
  `tests/test_ws.py` et `client/test/net.test.mjs`.
- Les règles de placement existent en double (serveur `placement_error`, client `placement.js` pour la silhouette) :
  les garder identiques (tests des deux côtés). Seule exception assumée : « bloquerait le passage » (calcul de
  chemin) n'est vérifié que par le serveur, qui renvoie la raison au client.
- Les tables `UNITS` / `BUILDINGS` sont la seule source de vérité : `models.py` en tire les types acceptés et le
  client reçoit les chiffres dans `welcome` (rien à recopier côté client, sauf l'ordre des touches dans roster.js).
- Après un changement d'équilibrage ou d'IA, relancer `tools/simulate.py` (les parties IA doivent finir).
- Après un changement de navigation ou de combat, mesurer les ticks (`--stress --army 240`) : objectif médiane
  < 10 ms et aucun tick > 33 ms.
- Après un changement visuel, dis honnêtement ce que tu as vérifié (lancé dans le navigateur ou non).
- Ne mets pas de calcul de physique côté client : le client affiche, le serveur décide.

## État actuel (mesuré le 11/10/2026 sur le PC de développement, v2)
- Serveur : 69 tests pytest verts (dont une partie IA contre IA complète qui doit utiliser atelier, temple,
  palissades et le haut du roster), ruff propre. Client : 26 tests Node verts, `npm run build` OK.
- Parties IA contre IA (3 contre 3, `tools/simulate.py --jobs`, graines 1 à 36) : toutes finissent par une
  victoire, 19 Bleu / 17 Rouge, en 4 min 41 à 21 min 27 (médiane 12 min 21, 90 % sous 17 min 30). Toutes les
  unités sont formées (surtout lanciers, hommes d'armes, arbalétriers ; engins de siège et moines plafonnés).
- Perf serveur (`--stress --army 240 --minutes 6`, graines 1 à 3) : tick médian 2,7 à 3,7 ms, 99e centile 9,6 à
  14,2 ms ; pire tick en temps PROCESSEUR 13 à 18 ms (aucun > 33 ms). Les pics venaient de la vérification
  « bloquerait le passage » des palissades de l'IA (jusqu'à 28 ms) : vectorisée + mise en cache, ~3 ms désormais.
  Quelques ticks isolés de 40 à 85 ms en temps réel avec 5 à 12 ms de processeur : interruptions du système.
- Bande passante (simulation, JSON réel) : stress à 240 unités 8 à 16 Ko/s par client en moyenne, 32,5 à 34 Ko/s
  sur la pire seconde ; parties normales 4,7 à 7,5 Ko/s, pire seconde 13 à 25 Ko/s. Navigateur : 15 messages/s,
  ≈ 4 à 10 Ko/s à 65-72 unités (en plein combat).
- Client : vérifié dans le navigateur intégré (serveur de test sur 8101 / client sur 5175, les ports habituels
  étant occupés) : couleurs franches et anneau / contour blanc de MES troupes (y compris en mêlée contre le rouge,
  et dézoomé à 0,35-0,4 grâce au grossissement des unités), silhouettes des 13 unités (galerie à zoom 2,4),
  panneaux de production (E R T Y), infobulles, palissades tracées au glisser, traits de soin. Coût de notre code
  par image ≈ 0,2 ms (médiane), 0,7 ms (95e centile) à ~65 unités. Non vérifié : sons, rendu à 240 unités.

## Limites connues / pistes (par ordre d'intérêt)
1. Jouer et équilibrer le nouveau roster (coûts, PV, bonus, part des engins / moines, PV du QG, vagues) : tout est
   en tête de `game.py` ; `tools/simulate.py --jobs` pour vérifier que les parties finissent.
2. Pas de micro : aucun tireur ne recule pour garder ses distances (« kiting »), les archers perdent donc la mêlée
   contre l'infanterie qui les atteint. Pas de formation en marche (l'IA règle seulement le pas de ses vagues).
3. Brouillard de guerre (aujourd'hui tout est envoyé à tous : triche possible), et ne plus envoyer les unités hors
   de vue (bande passante).
4. Groupes de contrôle (Ctrl + chiffre), double-clic = tous les mêmes types, file de commandes (Maj + clic droit),
   annuler une production, portes dans les palissades (ouvertes pour son équipe seulement).
5. IA plus fine : retraite, harcèlement, usage tactique des palissades (aujourd'hui une simple « porte » devant
   son couloir) ; niveaux de difficulté.
6. Écran de salon (choix d'équipe, réglages de partie), scores de fin de partie, sons plus riches, tactile.
7. Déploiement : voir README.md (dépôt GitHub + ressource Coolify `docker-compose.coolify.yml`, CI prête et inerte).
