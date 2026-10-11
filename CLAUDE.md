# Commandants — contexte pour Claude Code

RTS multijoueur dans le navigateur (vue de dessus 2D) : 2 équipes (Bleu / Rouge) de 3 commandants humains ou IA,
une carte à trois couloirs, objectif : détruire le QG adverse. Construit en repartant de l'architecture de
« Barricade » (jeu du même utilisateur, dépôt séparé : aucune dépendance entre les deux).

## Qui travaille avec toi
Ingénieur QA francophone qui connaît Python mais débute en développement de jeu : code, commentaires, commits et
documentation en FRANÇAIS ; explique brièvement les notions de jeu (tick, interpolation, autorité serveur, carte des
distances…) quand elles apparaissent, et avance par petites étapes testables.

## Le jeu (v1)
- Équipes complétées par des commandants IA jusqu'à 3 contre 3 (`FILL_TO=6`) ; un humain qui arrive rejoint
  l'équipe qui a le moins d'humains et prend la place (et l'armée) d'une IA ; s'il part, une IA reprend son armée.
- Or continu par commandant (+6/s, +15 %/min, plafond ×4). Bâtiments : caserne, archerie, écurie, tour (posés près
  de son camp, chantier de 8-10 s). Unités : fantassin, archer, cavalier ; plafond 40 par commandant.
- Combat automatique (cible la plus proche dans le rayon d'alerte), pas de tir ami. QG détruit = victoire, écran de
  fin 10 s, puis nouvelle partie. Pas de brouillard de guerre. Tableaux complets dans README.md.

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
  - `src/scenes/GameScene.js` : rendu (décor cuit en tuiles ≤ 2048 px, une texture par type d'unité / bâtiment et
    couleur), caméra, sélection, ordres, silhouette de placement, HUD DOM.
  - `src/selection.js`, `src/placement.js`, `src/minimap.js`, `src/audio.js` : logique pure testée sous Node (`test/`).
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
  les garder identiques (tests des deux côtés).
- Après un changement d'équilibrage ou d'IA, relancer `tools/simulate.py` (les parties IA doivent finir).
- Après un changement de navigation ou de combat, mesurer les ticks (`--stress --army 240`) : objectif médiane
  < 10 ms et aucun tick > 33 ms.
- Après un changement visuel, dis honnêtement ce que tu as vérifié (lancé dans le navigateur ou non).
- Ne mets pas de calcul de physique côté client : le client affiche, le serveur décide.

## État actuel (mesuré le 11/10/2026 sur le PC de développement)
- Serveur : 53 tests pytest verts (dont une partie IA contre IA complète), ruff propre. Client : 21 tests Node verts.
- Parties IA contre IA (3 contre 3, `tools/simulate.py`, graines 1 à 5 et 7 à 12) : toutes finissent par une
  victoire, en 3 min 43 à 11 min 11, des deux côtés (6 Rouge, 5 Bleu).
- Perf serveur (`--stress --army 240` : 240 unités en mêlée puis production continue, QG indestructibles, 6 min) :
  tick médian 2,8 à 3,8 ms, 99e centile 9 à 14 ms ; pire tick en temps PROCESSEUR 12,2 ms (aucun > 33 ms). En temps
  réel, quelques ticks isolés de 40 à 120 ms apparaissent quand le PC est chargé, avec un temps processeur de 2 à
  10 ms : c'est le système qui interrompt le programme, pas le calcul du jeu.
- Bande passante (simulation, JSON réel) : 13 à 16 Ko/s par client en moyenne à ~200 unités, 34 à 39 Ko/s sur la
  pire seconde (240 unités qui bougent + resynchro). Mesuré dans le navigateur : 15 messages/s, ≈ 5 Ko/s à 45 unités.
- Client : vérifié dans le navigateur intégré (menu, saisie du nom, HUD, mini-carte, placement vert / rouge,
  production, ralliement, sélection au rectangle, déplacement, traînées de tir, barres de vie). Coût de notre code
  par image ≈ 0,1 ms (médiane) à ~45-80 unités, 165 images/s. Non mesuré à 240 unités côté navigateur.

## Limites connues / pistes (par ordre d'intérêt)
1. Jouer et équilibrer (coûts, PV, dégâts, revenu, taille des vagues IA) : tout est en tête de `game.py`.
2. Brouillard de guerre (aujourd'hui tout est envoyé à tous : triche possible), et ne plus envoyer les unités hors
   de vue (bande passante).
3. Groupes de contrôle (Ctrl + chiffre), double-clic = tous les mêmes types, file de commandes (Maj + clic droit),
   annuler une production, formations qui gardent leur forme en marche (aujourd'hui en file indienne sur le chemin).
4. IA plus fine : composition d'armée selon l'adversaire, retraite, harcèlement ; niveaux de difficulté.
5. Écran de salon (choix d'équipe, réglages de partie), scores de fin de partie, sons plus riches, tactile.
6. Déploiement : voir README.md (dépôt GitHub + ressource Coolify `docker-compose.coolify.yml`, CI prête et inerte).
