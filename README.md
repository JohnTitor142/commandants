# Commandants

RTS coopératif multijoueur dans le navigateur, médiéval-fantastique : jusqu'à 4 commandants défendent une base
commune contre des hordes de monstres, avec des régiments en ligne, du moral et des déroutes (inspiré de
Total War et Cossacks).

**État (11/12/2026)** :
- salon à 4 commandants (les sièges libres sont joués par l'IA), 20 vagues, factions ;
- régiments avec ordres, groupes et sous-groupes ;
- un héros par commandant : sorts sur Q W E R, niveaux, arbre de talents sur T ;
- cartes au choix, et éditeur de cartes. Détail et suite : `CLAUDE.md`, `docs/ROADMAP.md`, `docs/HEROES_DESIGN.md`.

## Créer une carte
Éditeur dans le navigateur : `/editor.html` (lien « Éditeur de cartes » en bas du menu). Mode d'emploi pas à pas :
**[docs/GUIDE_CARTES.md](docs/GUIDE_CARTES.md)**.

## Lancer en local (Windows)
Double-cliquer sur `start-windows.bat`. Il installe le nécessaire, lance le serveur et le client, puis ouvre
http://localhost:5174.

À la main, dans deux invites `cmd` :
```bat
cd server
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8100

cd client
npm install
npm run dev
```
- Caméra : molette pour zoomer, flèches ou bord de l'écran, H pour la vue d'ensemble.
- Éditeur de cartes : http://localhost:5174/editor.html (enregistre directement dans `server/app/maps/`).
- Banc d'essai du rendu : http://localhost:5174/bench.html?engine=pixi&n=5000 (ou `engine=phaser`).
- Mesure du serveur sans navigateur : `cd server` puis `.venv\Scripts\python.exe -m tools.bench`.

## Architecture
- `server/` : Python 3.12, FastAPI et WebSocket. Simulation vectorisée avec numpy, carte de flux avec tcod.
  C'est le serveur qui fait autorité.
- `client/` : PixiJS 8 et Vite. Le client affiche le monde avec 200 ms de retard pour pouvoir interpoler.
- Les détails, mesures et règles de travail sont dans [CLAUDE.md](CLAUDE.md).

## Mise en ligne
En ligne sur https://commandants.212.227.181.202.sslip.io (Coolify, fichier `docker-compose.coolify.yml`).
Un `git push` sur `main` lance GitHub Actions (`.github/workflows/ci.yml`) : les tests serveur et client tournent,
puis Coolify redéploie, et la CI attend que `/health` renvoie le nouveau commit. Cela demande, dans GitHub →
*Settings → Secrets and variables → Actions*, le secret `COOLIFY_TOKEN` et les variables `COOLIFY_URL`,
`COOLIFY_APP_UUID` et `APP_URL`.

Sur un VPS sans Coolify : `docker compose up -d --build` (fichier `docker-compose.yml`, Caddy prend les ports
80/443 et gère le HTTPS ; mettre `DOMAIN=` dans `.env`).
