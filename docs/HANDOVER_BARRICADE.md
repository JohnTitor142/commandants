# Handover : remplacer Barricade (zombies) par un jeu de boss en coop

Écrit le 24/12/2026 depuis le dépôt `commandants`, pour la session Claude Code qui travaillera sur
`JohnTitor142/barricades`. Ce document se suffit à lui-même. Il contient ce qui est **décidé** (§ 1), ce qui est
**proposé** (§ 3 à 6, à valider) et ce qui reste **ouvert** (§ 9).

## 1. La demande

- On efface le jeu actuel de Barricade (infection zombie, barricades) et on met à sa place un **jeu PvE en coop,
  1 à 4 joueurs, contre des boss uniquement**.
- Références : **Dark Souls** et **Realm of the Mad God** (patterns d'esquive très exigeants), **Monster Hunter**
  (combat lourd : on prévoit ses combos et les attaques du boss).
- Chaque joueur contrôle **un seul personnage**. Ce n'est pas un RTS.
- 2D ou 3D : **pas décidé**. L'utilisateur veut des **prototypes** et une proposition de conception.
- Utilisateur : ingénieur QA, connaît Python, débute en développement de jeu. Parler français, expliquer brièvement les
  notions de jeu, avancer par petites étapes testables, mesurer avant de conclure.

## 2. L'existant et comment effacer sans rien casser

| | Barricade aujourd'hui |
|---|---|
| Serveur | Python 3.12, FastAPI, WebSocket, pymunk, port **8000**, 1 worker |
| Client | Phaser 3 + Vite, servi par Caddy |
| En ligne | https://barricade.212.227.181.202.sslip.io |
| Déploiement | push sur `main` → GitHub Actions (tests) → API Coolify → attente que `/health` renvoie le commit |
| Coolify | ressource « Docker Compose », `/docker-compose.coolify.yml`, application `x13ca9t7ijnk6neojsqi71j3` (dans `ci.yml`) |
| Données | aucun volume dans le compose Coolify : pas de comptes ni de scores à sauver |

Lire le `CLAUDE.md` et le `README.md` actuels avant d'effacer.

**Règle principale : un push sur `main` remplace le jeu en ligne.** Donc :

1. Marquer l'ancien jeu avant tout : étiquette git `zombies-final` sur `914ad57` (ou noter ce commit dans le nouveau
   `CLAUDE.md`, comme Commandants l'a fait avec son ancien RTS).
2. Travailler sur une branche. Ne rien pousser sur `main` sans l'accord de l'utilisateur.
3. **Garder** : le nom du dépôt, `.github/workflows/ci.yml` (déploiement), les deux `docker-compose`, le `Caddyfile`,
   la route `/health` avec `SOURCE_COMMIT`, l'en-tête `no-cache` sur `index.html`, la version de protocole qui fait
   recharger un client périmé.
4. **Effacer** : le code du jeu, les cartes, les tests du jeu, `docs/maps`.
5. Si le serveur change de langage (§ 4), adapter en même temps : `Dockerfile`, le `healthcheck` du compose (il lance
   `python`), le `Caddyfile`, les jobs de la CI. Construire l'image et tester `/health` en local avant de fusionner.

L'état réel de Coolify n'a pas été vérifié (pas d'accès depuis la session d'écriture).

## 3. Conception proposée

### 3.1 La tension à trancher en premier
Les références ne vont pas naturellement ensemble :
- **Souls / Monster Hunter** : chaque action engage. Une attaque lancée ne s'annule pas, l'endurance limite les
  roulades, on lit peu d'attaques mais elles sont grosses.
- **ROTMG** : déplacement libre, tir continu, des dizaines de projectiles à éviter.

Un personnage cloué par une grosse attaque sous un rideau de balles, c'est de la frustration. **Proposition** : base
Souls / MH (engagement, endurance, attaques annoncées), et les patterns de projectiles façon ROTMG réservés à
certaines phases, où la roulade invincible traverse les projectiles. À confirmer par le prototype.

### 3.2 Combat (valeurs de départ, à régler en jouant)
- Chaque attaque = **préparation / active / récupération** (en ms, en données). C'est ce qui donne le poids.
- Roulade : ~500 ms, dont ~250 ms **d'invincibilité** (« i-frames »), coûte de l'endurance.
- Mémoire d'entrée de ~150 ms (un appui un peu tôt n'est pas perdu), arrêt bref à l'impact (~80 ms, « hitstop »),
  secousse de caméra, son net.
- Combos courts à fenêtres d'enchaînement : léger, léger, lourd ; lourd chargé.
- Boss : parties visables (tête, queue, pattes), **parties cassables** qui suppriment ou changent une attaque,
  jauge de **déséquilibre** qui ouvre une fenêtre de punition, 2 ou 3 phases.

### 3.3 Coop (1 à 4)
- Un boss choisit sa cible selon la menace ; les autres punissent. PV du boss selon le nombre de joueurs.
- Joueur à terre : un autre le relève (action longue, donc risquée).
- Vies partagées par l'équipe (comme les 3 « évanouissements » de MH) plutôt que mort définitive (ROTMG).
- 4 armes à terme (ex. : grande épée, épée et bouclier, arc, soutien). **En commencer une seule.**

### 3.4 Un premier boss type (exemple)
| Attaque | Annonce | Parade du joueur |
|---|---|---|
| Balayage en arc | 700 ms, épaule en arrière | rouler vers l'intérieur |
| Saut écrasant + onde en anneau | 900 ms, ombre au sol | sortir de l'ombre, rouler à travers l'onde |
| Charge en ligne | 1 000 ms, grattement | s'écarter ; contre un mur, le boss s'assomme |
| Phase 2 : couronne de projectiles | cri, motif fixe | passer dans les trous ou rouler |

Personnages, noms et dessins **originaux** : aucune copie des jeux de référence.

## 4. Architecture : ce qui change par rapport aux deux jeux précédents

**Les réseaux de Barricade et de Commandants sont inadaptés ici.** Ils affichent le monde avec 100 à 200 ms de retard
et attendent le serveur pour tout. Acceptable pour un RTS, injouable pour une roulade à 250 ms d'invincibilité.

Proposé :
- **Prédiction côté client** : mon personnage bouge et roule tout de suite ; le serveur confirme, le client corrige
  (« réconciliation », avec des numéros de séquence sur les entrées).
- **Attaques de boss en chronologie** : le serveur envoie « attaque X, commence au tick T, cible, graine » ; client et
  serveur calculent les mêmes formes et projectiles avec la même fonction. Aucun projectile ne passe sur le réseau.
- **Qui décide qu'on est touché ?** Proposition : le client de la victime (« ce que j'ai vu est ce qui compte »), le
  serveur vérifiant que c'est plausible. Triche possible, sans importance en coop entre amis. L'alternative (le serveur
  remonte le temps) est plus juste contre la triche et plus complexe.
- Serveur à 60 ticks/s, états à ~30/s, **JSON** au départ (4 joueurs et 1 boss : le protocole binaire de Commandants
  serait du travail inutile). WebSocket ; ne chercher autre chose que si la mesure l'exige.
- **Simuler la latence dès le premier jour** (50, 100, 200 ms, avec gigue et pertes) : c'est le test central.

**Langage (à valider avec l'utilisateur).** La prédiction exige les mêmes règles des deux côtés.
- *Recommandé* : **TypeScript** partout, un dossier `shared/` (simulation pure) utilisé par le client et par un serveur
  Node. Une règle écrite une fois. Coût : l'utilisateur connaît Python, pas TypeScript.
- *Sinon* : serveur Python + copie en JavaScript des déplacements et des formes, avec des vecteurs de test communs.
  Commandants l'a fait (`client/test/*.json`, `server/tests/test_client_twins.py`) : ça marche, mais chaque règle
  dupliquée s'écrit et se débogue deux fois.

## 5. 2D ou 3D : décider sur prototypes

Point clé : la **logique peut rester sur un plan** (cercles, cônes, rectangles, comme vu de dessus) quel que soit le
rendu. Tant qu'on ne veut ni saut ni combat vertical, 2D et 3D partagent la même simulation.

| | 2D vue de dessus (PixiJS) | 3D vue haute (Three.js) | 3D à l'épaule (Souls) |
|---|---|---|---|
| Lisibilité des zones | excellente | bonne | difficile |
| Impression de poids | dépend des sprites | bonne (animations de squelette) | la meilleure |
| Travail | le plus faible | moyen | élevé (caméra, verrouillage) |
| Images | grands boss animés CC0 rares : souvent à dessiner par code | packs CC0 animés (ex. KayKit, Quaternius) | idem, qualité plus visible |

Recommandation : prototyper les **deux premières colonnes**. Ne tenter la troisième que si la 3D haute plaît sans
suffire. Montrer les candidats d'images à l'utilisateur **avant** de les télécharger.

## 6. Étapes et critères de sortie

| Étape | Contenu | On passe à la suite quand… |
|---|---|---|
| **P0** | Hors ligne, 2D, formes simples : déplacement, roulade, léger / lourd, un mannequin boss avec 3 attaques, affichage des zones de touche (touche de débogage) | l'utilisateur dit que ça « pèse » et que les coups reçus sont justes |
| **P0 bis** | Même simulation, rendu 3D vue haute | 2D ou 3D choisi |
| **P1** | Serveur, 2 joueurs, prédiction, latence simulée | à 100 ms, la roulade se sent comme hors ligne |
| **P2** | Un boss complet (phases, parties cassables, déséquilibre), 4 joueurs, salon, mise en ligne | des parties jouées à plusieurs |
| **P3** | 2e arme, 2e boss, comptes et progression | |

P0 peut être mis en ligne seulement si l'utilisateur veut déjà remplacer les zombies ; sinon Barricade reste en ligne
jusqu'à P1 ou P2.

## 7. Leçons de Commandants

À garder :
- Serveur maître ; simulation **pure** (aucune entrée-sortie) et testée ; contenu **en données** (une attaque de boss =
  forme, délai, dégâts, cadence : `server/app/content/bossattacks.py`) ; un fichier par héros avec des crochets
  communs (`content/heroes/`, `content/mechanics.py`).
- **Mesurer** avec des outils dédiés. `tools/bossdodge.py` mesurait si une attaque est esquivable : ici, en faire un
  test automatique (un robot à 250 ms de temps de réaction doit pouvoir éviter **chaque** attaque).
- Une touche de débogage qui montre la vérité (zones de touche, i-frames, latence). Très utile à un QA.
- Touches liées à la **position physique** (AZERTY) et réglables : `client/src/keybinds.js`.
- Dire honnêtement ce qui a été vu à l'écran, entendu, ou non.

À ne pas refaire :
- **Le contenu a avancé plus vite que le jeu réel** : 16 casernes, une dizaine de héros, et beaucoup de « PAS vu en
  vraie partie », « PAS écouté », « valeurs = premiers jets ». Ici : **un boss fini et joué avant d'en commencer un 2e**.
- Fichiers géants (`sim.py` 5 400 lignes, `main.js` 3 400). Découper dès le départ (combat, boss, réseau, rendu, saisie).
- `CLAUDE.md` devenu un journal de 850 lignes. Le garder court (règles, architecture, état) ; l'historique dans `docs/`.
- Régler l'équilibre avec une IA seule ne dit pas ce que vivent les joueurs.

## 8. Code réutilisable

`commandants` est public : `git clone https://github.com/JohnTitor142/commandants` (lecture seule, dossier à part).

| Besoin | Fichiers | Remarque |
|---|---|---|
| Salons à code, plusieurs parties | `server/app/rooms.py`, boucle dans `main.py` | Python : à transposer si TypeScript |
| Reprise après coupure (siège gardé 60 s) | `server/app/seats.py` | idem |
| Comptes (SQLite + argon2) | `server/app/accounts.py`, `client/src/account.js` | ajouter un volume `/data` au compose |
| Raccourcis réglables, caméra | `client/src/keybinds.js`, `camera.js` | |
| Effets et sons synthétisés | `client/src/vfx.js`, `audio.js` | 2D seulement pour les effets |
| Dégâts de formes annoncées | `content/bossattacks.py`, `client/src/bossaoe.js` | à reprendre comme idée de format |
| Test de bout en bout | `e2e/` (vrai serveur + Chromium) | |

Vérifier la licence de chaque image ou son repris (`CREDITS.md`, `LICENSE-*`).

## 9. Questions à poser au début

1. TypeScript partout (recommandé) ou rester en Python (§ 4) ?
2. Clavier-souris, manette, ou les deux ? (Ça change la visée et la caméra.)
3. Univers : médiéval-fantastique comme Commandants, ou autre ?
4. Mort : vies d'équipe (proposé) ou plus sévère ?
5. Durée visée d'un combat (proposé : 8 à 12 min) et progression entre les combats (équipement façon MH, ou juste
   la maîtrise) ?

## 10. Premier message suggéré pour la nouvelle session

> Lis le handover dans `commandants` (`docs/HANDOVER_BARRICADE.md`, branche `claude/happy-ritchie-bg5cbg`) et le
> `CLAUDE.md` de ce dépôt. Pose-moi les questions du § 9, puis construis le prototype P0 sur une branche, sans toucher
> à `main`.
