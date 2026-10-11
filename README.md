# Commandants

Jeu de stratégie en temps réel (RTS) multijoueur dans le navigateur : deux équipes (Bleu / Rouge) de 3 commandants
(humains ou IA), trois couloirs, et un objectif : **détruire le quartier général adverse**.

![Carte « vallee »](docs/maps/vallee.png)

## Jouer en local (Windows)
Double-cliquer sur `start-windows.bat` (installe ce qu'il faut, lance le serveur, le client et le navigateur sur
http://localhost:5174). Seul, vous jouez avec 2 IA alliées contre 3 IA ; chaque humain qui arrive prend la place
(et l'armée) d'une IA.

À la main, dans deux invites `cmd` depuis la racine du projet :
```bat
:: Serveur (port 8100)
cd server
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
set FILL_TO=6
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8100

:: Client (port 5174, relaie /ws vers 8100)
cd client
npm install
npm run dev
```
Pour jouer à plusieurs sur le même réseau : ouvrir http://<ip-du-pc>:5174 depuis les autres machines
(lancer alors Vite avec `npm run dev -- --host`).

## Commandes
| Touche / souris | Action |
|---|---|
| ZQSD, flèches, bord de l'écran, clic sur la mini-carte | déplacer la caméra (molette : zoom) |
| clic gauche, glisser | sélectionner ses unités (Maj : ajouter / retirer) ; clic sur un bâtiment : son panneau |
| clic droit | déplacer, ou attaquer l'ennemi sous le curseur ; avec un bâtiment sélectionné : point de ralliement |
| clic droit sur la mini-carte | envoyer la sélection à cet endroit |
| A puis clic gauche | attaque-mouvement (les unités combattent en chemin) |
| X | stop |
| 1 2 3 4 | construire caserne, archerie, écurie, tour (silhouette verte = possible, rouge = impossible ; Maj : plusieurs) |
| E | former une unité dans le bâtiment sélectionné |
| H | caméra sur son QG · Échap : annuler · M : son |

## Règles (v1)
- Or : +6/s par commandant au départ (200 au début), **+15 % par minute** de partie (plafond ×4) : les armées
  grossissent et la partie finit par se décider.
- Bâtiments, posés à moins de 520 px d'un bâtiment **terminé** de son équipe, avec 64 px d'écart minimum :

| Bâtiment | Coût | PV | Taille | Chantier | Rôle |
|---|---|---|---|---|---|
| Caserne | 150 | 700 | 120 | 8 s | forme des fantassins |
| Archerie | 175 | 600 | 120 | 8 s | forme des archers |
| Écurie | 225 | 700 | 130 | 10 s | forme des cavaliers |
| Tour | 125 | 650 | 64 | 8 s | tire seule (14 dégâts / 1,2 s, portée 240) |
| QG | — | 6000 | 150 | — | se défend (14 / s, portée 230) ; le perdre = défaite |

- Un chantier apparaît tout de suite (attaquable, PV qui montent) mais ne produit / ne tire qu'une fois terminé.
- Unités (plafond : 40 par commandant, file de 5 par bâtiment, payée à la commande) :

| Unité | Coût | Temps | PV | Vitesse | Dégâts | Portée | Particularité |
|---|---|---|---|---|---|---|---|
| Fantassin | 50 | 6 s | 190 | 72 | 15 / 1 s | contact | ×2 contre les bâtiments |
| Archer | 60 | 7 s | 80 | 78 | 11 / 1,4 s | 190 | tire à distance |
| Cavalier | 90 | 9 s | 170 | 135 | 17 / 1,1 s | contact | ×1,6 contre les archers, ×1,2 contre les bâtiments |

- Une unité au repos (ou en attaque-mouvement) attaque l'ennemi le plus proche dans son rayon d'alerte ; attaquée
  au repos, elle riposte. Pas de tir ami. Détruire le QG adverse = victoire ; nouvelle partie 10 s plus tard.
- Tous les réglages sont des constantes en tête de `server/app/game.py`.

## Architecture
- `server/` : Python, FastAPI + WebSocket, physique pymunk, navigation tcod. Serveur **autoritaire** : les clients
  n'envoient que des intentions (déplacer, attaquer, construire, former, rallier, stop), toutes vérifiées.
- `client/` : Phaser 3 + Vite. Affiche l'état reçu (interpolé à t − 120 ms), sélection, commandes, HUD.
- Détails, mesures et règles de travail : [CLAUDE.md](CLAUDE.md). Format des cartes :
  [server/app/map_data/README.md](server/app/map_data/README.md).

## Mise en ligne (plus tard)
Rien n'est publié pour l'instant (dépôt git local seulement). Le jour venu :

1. **Dépôt GitHub** : créer un dépôt vide `commandants` sur github.com (sans README), puis depuis le dossier :
   ```bat
   git remote add origin https://github.com/<vous>/commandants.git
   git push -u origin main
   ```
   La CI (`.github/workflows/ci.yml`) lance alors les tests serveur et client à chaque push.
2. **Coolify** (sur le VPS) : *New Resource* → *Docker Compose* depuis le dépôt GitHub (connecter l'application
   GitHub de Coolify si besoin), branche `main`, fichier `/docker-compose.coolify.yml`. Dans *Configuration*,
   saisir le domaine du service **caddy** (ex. `https://commandants.<ip>.sslip.io`), *Save*, puis *Deploy*.
   Vérifier `https://<domaine>/health`. Les autres services du VPS ne sont pas touchés (aucun port exposé : c'est
   le proxy de Coolify qui route).
3. **Déploiement automatique** (optionnel) : dans GitHub → *Settings → Secrets and variables → Actions*, ajouter
   le secret `COOLIFY_TOKEN` (jeton API Coolify avec la permission *deploy*) et les variables `COOLIFY_URL`,
   `COOLIFY_APP_UUID` (visible dans l'URL de la ressource) et `APP_URL`. Tant qu'ils manquent, l'étape de
   déploiement est simplement ignorée.

Sur un VPS sans Coolify : `docker compose up -d --build` (fichier `docker-compose.yml`, Caddy prend 80/443 et le
HTTPS ; copier `.env.example` en `.env` et y mettre `DOMAIN=`).
