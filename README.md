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
| 1 à 7 | construire caserne, archerie, écurie, tour, atelier de siège, temple, palissade (silhouette verte = possible, rouge = impossible ; Maj : plusieurs) |
| palissade : glisser | tracer une ligne de palissades (un simple clic en pose une) |
| E R T Y | former la 1re, 2e, 3e, 4e unité du bâtiment sélectionné (survol d'un bouton : coût, stats, contres) |
| H | caméra sur son QG · Échap : annuler · M : son |

**Couleurs** : tout ce qui est bleu est à l'équipe Bleu, tout ce qui est rouge à l'équipe Rouge. Ce qui vous
appartient a un **anneau blanc** (unités) ou un **contour blanc** (bâtiments) ; vos alliés ont la même couleur sans
ce contour. Sur la mini-carte, vos unités sont des points blancs. La forme donne la famille : rond = infanterie,
carré = infanterie lourde, triangle = tireur à pied, losange = cavalier, chariot de bois = engin de siège, rond doré
à croix blanche = moine.

## Règles (v2)
- Or : +6/s par commandant au départ (200 au début), **+15 % par minute** de partie (plafond ×4) : les armées
  grossissent et la partie finit par se décider.
- Bâtiments, posés à moins de 520 px d'un bâtiment **terminé** de son équipe (hors palissades), avec 64 px d'écart
  minimum entre bâtiments (sauf palissades) :

| Bâtiment | Coût | PV | Taille | Chantier | Rôle |
|---|---|---|---|---|---|
| Caserne | 150 | 700 | 120 | 8 s | infanterie : milicien, lancier, homme d'armes |
| Archerie | 175 | 600 | 120 | 8 s | tireurs : archer, archer long, arbalétrier |
| Écurie | 225 | 700 | 130 | 10 s | cavalerie : éclaireur, cavalier, archer monté, chevalier |
| Tour | 125 | 650 | 64 | 8 s | tire seule (14 dégâts / 1,2 s, portée 240) |
| Atelier de siège | 250 | 750 | 130 | 12 s | engins : bélier, catapulte |
| Temple | 175 | 550 | 100 | 10 s | moine soigneur |
| Palissade | 20 | 600 | 40 | 4 s | bloque le passage (voir plus bas) |
| QG | — | 4500 | 150 | — | se défend (14 / s, portée 230) ; le perdre = défaite |

- Un chantier apparaît tout de suite (attaquable, PV qui montent) mais ne produit / ne tire qu'une fois terminé.
- **Palissades** (l'ADN de Barricade) : des pieux de 40 px qu'on aligne en glissant la souris. Elles peuvent se
  toucher entre elles, coller à un bâtiment ou à un obstacle, mais jamais être posées sur une unité, et n'étendent
  pas la zone de construction. Les unités les **contournent** (elles ne les attaquent pas d'elles-mêmes ; clic droit
  sur une palissade pour la faire abattre, les engins de siège s'en chargent bien). Le serveur **refuse** une
  palissade qui couperait les deux QG l'un de l'autre ou enfermerait un bâtiment : on peut fermer un ou deux
  couloirs, jamais les trois.
- Unités (plafond : 40 par commandant, file de 5 par bâtiment, payée à la commande). Dans chaque bâtiment, de la
  moins chère à la plus chère :

| Unité | Bâtiment | Coût | Temps | PV | Vitesse | Dégâts | Portée | Classes | Bonus / particularités |
|---|---|---|---|---|---|---|---|---|---|
| Milicien | Caserne | 30 | 4 s | 90 | 88 | 6 / 1 s | contact | inf | ×2 contre les engins, ×1,5 contre les bâtiments |
| Lancier | Caserne | 55 | 6 s | 170 | 74 | 11 / 1,1 s | allonge (22) | inf | ×3 contre la cavalerie |
| Homme d'armes | Caserne | 120 | 9 s | 340 | 64 | 18 / 1,1 s | contact | inf, lourd | ×1,5 contre l'infanterie, ×1,5 contre les bâtiments |
| Archer | Archerie | 45 | 5 s | 70 | 80 | 9 / 1,3 s | 150 | arc | ×1,3 contre l'infanterie, ×0,5 contre les lourds |
| Archer long | Archerie | 85 | 7 s | 80 | 74 | 18 / 2,4 s | 270 | arc | idem, de très loin |
| Arbalétrier | Archerie | 110 | 8 s | 170 | 58 | 30 / 2,2 s | 170 | arc | ×2,5 contre les lourds |
| Éclaireur | Écurie | 60 | 5 s | 120 | 170 | 8 / 0,9 s | contact | cav | ×2 contre archers, engins et moines |
| Cavalier | Écurie | 100 | 8 s | 210 | 135 | 16 / 1,1 s | contact | cav | ×1,75 contre les archers, ×2 contre les engins |
| Archer monté | Écurie | 120 | 9 s | 140 | 140 | 11 / 1,5 s | 160 | cav | ×1,3 contre l'infanterie, ×0,5 contre les lourds |
| Chevalier | Écurie | 175 | 11 s | 430 | 118 | 28 / 1,2 s | contact | cav, lourd | ×1,5 contre les archers |
| Bélier | Atelier | 150 | 12 s | 500 | 48 | 60 / 2,5 s | contact | siège, lourd | n'attaque que les bâtiments |
| Catapulte | Atelier | 200 | 14 s | 170 | 42 | 75 / 4 s | 330 | siège | n'attaque que les bâtiments, hors de portée des tours |
| Moine | Temple | 80 | 8 s | 90 | 72 | soigne 8 PV / 1,2 s | 110 | soin | soigne l'allié le plus blessé ; n'attaque pas |

Les bonus se **cumulent** selon les classes de la cible (un archer contre un homme d'armes, « inf » et « lourd » :
×1,3 × 0,5 = ×0,65). Les engins de siège ne sont pas soignés.

### Forces et faiblesses (pierre-feuille-ciseaux)
| Famille | Forte contre | Faible contre |
|---|---|---|
| Lanciers | cavalerie, y compris chevaliers et archers montés (×3, allonge) | archers, hommes d'armes |
| Cavalerie (éclaireur, cavalier, chevalier) | archers, engins de siège, moines | lanciers ; le chevalier craint aussi les arbalétriers |
| Archers, archers longs, archers montés | infanterie légère (×1,3), de loin | cavalerie ; armure (×0,5) |
| Arbalétriers | unités lourdes : hommes d'armes, chevaliers, béliers (×2,5) | cavalerie rapide, nombre |
| Hommes d'armes | infanterie (×1,5) ; encaissent les flèches | arbalétriers |
| Miliciens | engins de siège (×2) ; pas chers, nombreux | à peu près tout (peu efficaces) |
| Béliers, catapultes | bâtiments (la catapulte tire de plus loin que les tours) | n'importe quelle unité au contact (cavalerie et miliciens ×2) |
| Moines | soignent l'armée (pas les engins) | éclaireurs (×2), tout ce qui les atteint |

Vérifié par les tests (`tests/test_game.py`, combats à coût voisin) : 4 lanciers battent 2 cavaliers, 3 lanciers
battent 1 chevalier, 2 cavaliers battent 4 archers, 3 arbalétriers battent 3 hommes d'armes, 1 homme d'armes bat
2 lanciers.

- Une unité au repos (ou en attaque-mouvement) attaque l'ennemi le plus proche dans son rayon d'alerte ; attaquée
  au repos, elle riposte (si elle le peut). Pas de tir ami. Détruire le QG adverse = victoire ; nouvelle partie
  10 s plus tard.
- Tous les réglages sont des constantes en tête de `server/app/game.py` (tables `UNITS` et `BUILDINGS`).

## Architecture
- `server/` : Python, FastAPI + WebSocket, physique pymunk, navigation tcod. Serveur **autoritaire** : les clients
  n'envoient que des intentions (déplacer, attaquer, construire, former, rallier, stop), toutes vérifiées.
- `client/` : Phaser 3 + Vite. Affiche l'état reçu (interpolé à t − 120 ms), sélection, commandes, HUD ; les
  chiffres des unités et bâtiments (infobulles) viennent du serveur.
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
