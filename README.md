# Commandants

RTS coopératif multijoueur dans le navigateur, médiéval-fantastique : jusqu'à 4 commandants défendent une base
commune contre des hordes de monstres, avec des régiments en ligne, du moral et des déroutes (inspiré de
Total War et Cossacks).

**État : étape 0, prototype de mesure.** On regarde une bataille simulée par le serveur : environ 1 000 soldats
répartis en 24 régiments, face à une horde de 2 000 monstres. Aucun ordre n'est encore possible. Le panneau en
haut à gauche affiche les mesures : images/s, débit réseau, temps de calcul du serveur, état des régiments.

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
- Caméra : molette pour zoomer, glisser pour déplacer, ZQSD ou flèches, H pour la vue d'ensemble.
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
