# Commandants — passage de relais et plan des étapes suivantes

Écrit le 10/12/2026, après l'étape 1a. À lire avec [CLAUDE.md](../CLAUDE.md), qui donne l'architecture, les
commandes et les règles de travail.

## 1. Passage de relais : où on en est

### Le jeu visé
RTS coopératif multijoueur dans le navigateur, en vue de dessus 2D, médiéval-fantastique (rien de futuriste).
1 à 4 commandants (complétés par des IA) défendent une **base commune** contre des **hordes de monstres**
désorganisées, qui avancent comme un fluide. Inspirations : **Total War** (régiments en ligne, moral, déroute) et
**Cossacks** (des casernes qui sortent des soldats un par un, très vite). Cible : ~3 000 unités à l'écran.

### Décisions déjà prises avec l'utilisateur
| Sujet | Décision |
|---|---|
| Mode | Coop contre les hordes (pas de joueur contre joueur en v1) |
| Joueurs | 1 à 4 commandants, base commune, chacun ses casernes et régiments |
| Échelle | ~3 000 unités |
| Réseau | Serveur qui fait autorité (Python + numpy), snapshots binaires par différences, **pas de lockstep** |
| Rendu | PixiJS 8 (préféré à Phaser 4 après mesure) |
| Sprites | Packs **CC0** : montrer les candidats à l'utilisateur AVANT tout téléchargement |
| Comptes | Invité + pseudo / mot de passe, progression sauvegardée côté serveur |
| Moral | À zéro, déroute désordonnée et incontrôlable vers le QG, puis reformation en régiment **pur** ou **mixte** (le mixte est moins bon en moral et en manœuvre) |
| Dépôt | On garde le nom « commandants », le dépôt GitHub, la CI et l'application Coolify. Le RTS 3 contre 3 abandonné reste dans l'historique git (jusqu'à `796da0a`) |

### Ce qui existe (commit `de6165b`, EN LIGNE le 10/12/2026 — tout est poussé)
- **Étape 0, mesure** : 4 commandants × 6 régiments de 40 soldats (épéiste, lancier, archer, mage) contre une horde
  de 2 000 monstres (rat, gobelin, orc, chauve-souris volante), réalimentée en continu. Mesures sur le PC de dev :
  serveur ~5 ms par pas (budget 50 ms), ~48 Ko/s par joueur, ~165 images/s à 2 900 unités.
- **Étape 1a, ordres** : chaque joueur prend un commandant libre. Sélection (clic, rectangle, Ctrl+A), ligne de
  front tracée au clic droit glissé (longueur = largeur, face perpendiculaire), clic droit = avancer. Marche en
  bloc ; moral, déroute, reformation au QG puis retour au dernier objectif.
- **Étape 1b, mouvement crédible** (commits `a580af0` à `6b441c8`, PAS encore poussés) : horde multi-sources
  lissée qui s'écrase sur le front, mur des lignes, régiments solides qui se contournent et contournent les
  rochers, IA qui bouche les brèches. 980 -> ~10 monstres au QG en 2 min (banc). EN LIGNE (`f9c8055`).
- **Étape 1c, casernes / or / survivants** (commits `2dc50f7` à `f49d172`, en ligne) : régiments
  dynamiques (64 places), or partagé entre frappeurs, 4 casernes par commandant, recrutement en file, dépôt de
  survivants et reformation pure / mixte, IA qui remplace ses régiments perdus. Détail dans CLAUDE.md.
- **Équilibrage + étape 1c-bis, mines** (10/12/2026) : réserve IA qui bouche toute brèche (fuites au QG 54 -> ~5) ;
  6 gisements, mines à construire (revenu / s) que la horde attaque. Détail dans CLAUDE.md.
- **Étape 1e, une vraie partie** (`fa45437`, `bd011fa`) : 20 vagues, PV du QG, défaite / victoire, nouvelle partie ;
  renforts « Compléter » ; IA qui dépense (renforts, garde du QG, mines). `tools.bench --waves 20 --seconds 2400`
  joue une partie IA complète (à relancer après tout changement de règles : elle a déjà attrapé 2 bugs).
- **Étape 1d, moral riche** (`de6165b`) : flanc / dos, panique bornée, charge, zone des mages, fil des déroutes.
  Partie IA seule : défaite à la vague 14 (~27 min).
- Tests : 31 pytest + 7 Node, ruff propre. `python -m tools.bench` mesure la simulation sans réseau.
- En ligne : https://commandants.212.227.181.202.sslip.io. Un `git push` sur `main` lance tests, puis
  redéploiement Coolify, puis vérification de `/health`. Réparé le 10/12 : Coolify 4.7 exige un **POST** sur
  `/api/v1/deploy`.

- **Casernes à niveaux** (23/12/2026) : 2 bâtiments par faction, une troupe débloquée par niveau T1 / T2 / T3 (docs/PLAN.md § 9).
- **Ouvriers** (22/12/2026) : récolte sur des gisements communs, bâtiments bâtis à la main, une file par caserne ; les mines ont
  disparu (docs/PLAN.md § 8).

### Défauts connus
1. (1b) La horde suit encore les couloirs entre les rochers et quelques filets le long des bords de la carte
   (étalement mesuré 0,44 -> 0,54 cases par monstre) ; pistes : apparition étalée sur tout le bord, cohésion.
2. (1b) Une ligne d'un seul rang cède quand un soldat meurt (trou de ~45 px le temps que les rangs se resserrent).
3. (1c) ~~Plus de monstres au QG (54 en 2 min au banc)~~ RÉGLÉ le 10/12 : le diagnostic a montré que les fuites
   étaient des chauves-souris (pas des monstres au sol passant par les trous), lâchées quand les régiments de
   TIREURS tombaient sans être remplacés. Réserve IA (lanciers + archers) qui bouche toute brèche : 54 / 38 / 38
   -> 5 / 12 / 5 selon la graine (`tools.bench --seed N`). Reste : le centre s'effondre vers 80-90 s sous la
   horde continue du banc (à revoir avec les vraies vagues de 1e). ~6,1 ms par pas.
4. Combat simplifié : une seule cible candidate par case de 32 px, dégâts continus, pas de projectiles visibles,
   les mages ne font pas encore de dégâts de zone.
5. Pics de temps serveur isolés (jusqu'à ~27-50 ms, ramasse-miettes ou système ?) à surveiller.
6. Sprites provisoires dessinés en code, pas d'animation de mort ni de cadavres.

### Reprendre en 5 minutes
```bat
cd "C:\code perso\barricade_game\commandants"
start-windows.bat                                  :: serveur 8100 + client 5174
cd server && .venv\Scripts\python.exe -m pytest -q && .venv\Scripts\ruff.exe check .
.venv\Scripts\python.exe -m tools.bench --seconds 60
cd ..\client && npm test && npm run build
```
Dans le navigateur intégré de Claude Code : configurations `rts-server` / `rts-client` du `.claude/launch.json` de
Barricade (non commité). **Le panneau du navigateur doit être visible**, sinon les images/s sont fausses. Penser à
arrêter ces serveurs avant que l'utilisateur lance `start-windows.bat` (sinon « port 5174 déjà utilisé »).

## 2. Réponses de l'utilisateur (10/12/2026)
| Question | Décision |
|---|---|
| Fin de partie | **20 vagues** puis victoire ; défaite si le QG tombe. Choix de la difficulté plus tard |
| Économie | L'or vient des **monstres tués** et des **bâtiments de minage** (à construire) |
| Régiments mixtes | Formés avec les **survivants** : les rescapés de régiments débandés, réunis au QG, se reforment ensemble (d'où le mélange possible) ; les recrues des casernes forment des régiments purs |
| Progression sauvegardée | **Simple profil** pour l'instant (statistiques, meilleure vague, parties jouées) |
| Races | Chaque commandant **choisit sa race en début de partie** |

## 3. Plan des étapes suivantes
Chaque étape doit rester jouable, testée et mesurée : pytest + ruff + `tools.bench` côté serveur, tests Node + build
côté client, vérification dans le navigateur, puis push (= déploiement).

### Étape 1b : mouvement crédible (régiments solides, horde fluide) — FAITE le 10/12/2026
**But** : des lignes qui tiennent et ne se traversent pas ; une horde qui déferle en nappe et s'écrase sur le front.
- **Horde** :
  - remplacer la descente « 8 voisins » par une carte de flux lissée (direction interpolée entre les cases, ou
    gradient de la distance) ;
  - prendre comme cible les soldats les plus proches **et** le QG (Dijkstra à plusieurs départs, comme les bots
    de Barricade), recalculée toutes les ~0,5 s ;
  - écartement par densité plus fort, plus une légère cohésion, pour une nappe plutôt que des files.
- **Régiments** :
  - les soldats d'autres régiments se repoussent (densité appliquée entre régiments différents) ;
  - le centre d'un régiment en marche contourne les obstacles grâce à un chemin `tcod` sur la grille.
- **Front** : un monstre au contact d'un soldat de mêlée est stoppé (il ne passe plus à travers la ligne) ; les
  rangs arrière comblent les trous (déjà amorcé par la renumérotation des places).
- **IA minimale** : un commandant sans joueur garde sa position et bouche les brèches proches.
- **Tests** : la horde ne traverse pas une ligne pleine ; deux régiments qui se croisent ne se superposent pas
  (distance minimale entre soldats) ; un régiment contourne un obstacle ; `tools.bench` toujours < 10 ms en moyenne.
- **Terminé quand** : une capture d'écran montre une marée qui bute sur la ligne, et le nombre de monstres arrivés
  au QG est proche de zéro avec une ligne fermée.

### Étape 1c : casernes, recrutement, reformation pure ou mixte — FAITE le 10/12/2026 (sauf mines : 1c-bis)
**But** : le cœur Cossacks + Total War, c'est-à-dire produire, encadrer, reformer.
- Chaque commandant a des casernes dans la base commune (emplacements fixes au début), une par type (épéistes,
  lanciers, archers, mages).
- **Économie** : de l'or pour chaque monstre tué (partagé entre les commandants dont les régiments ont frappé, ou
  au tueur ; à trancher en jouant) + **mines** à construire sur des gisements de la carte (revenu par seconde ;
  elles sont exposées aux monstres, donc à défendre). Ajouter les gisements aux données de carte.
- File de recrutement : les recrues sortent une par une, très vite, et forment un régiment **pur** de leur type
  (Cossacks), qui se range devant la caserne puis attend les ordres.
- **Survivants** : les rescapés d'un régiment débandé rentrent au QG et rejoignent le **dépôt de survivants** du
  commandant. Bouton « Reformer » : les survivants du dépôt forment un nouveau régiment ; s'ils sont de types
  différents, il est **mixte** : moral maximum réduit (par exemple 70), vitesse du plus lent, pivot plus lent,
  seuls ses tireurs tirent. Un dépôt d'un seul type donne un régiment pur (mais incomplet). Option : compléter le
  régiment avec des recrues.
- Protocole : messages `recruit`, `form` ; validation `models.py` ; état du dépôt dans un message JSON par
  joueur (pas dans le snapshot commun).
- **Tests** : or des tués et des mines ; coûts et file ; régiment pur depuis la caserne ; reformation mixte
  depuis le dépôt de survivants avec ses pénalités ; mine détruite = plus de revenu.
- **Fait** : tout sauf les mines et l'option « compléter avec des recrues ». Or partagé entre frappeurs (décision
  du 10/12). **1c-bis FAITE le 10/12** : gisements (constante `DEPOSITS`, pas encore de fichier de carte), mines à
  construire (revenu / s), attaquées par les monstres ; tests « mine détruite = plus de revenu ». Reste l'option
  « compléter un régiment avec des recrues ».

### Étape 1d : moral riche et combat lisible — FAITE le 10/12/2026 (sauf projectiles visibles et cibles multiples)
Fait : flanc / dos, panique bornée, calme près du QG, raison des déroutes (fil), tendance du moral, charge, zone des
mages. Reporté à l'étape 2 (habillage) : flèches et sorts VISIBLES (demande un ajout au protocole binaire) ;
plusieurs cibles candidates par case. L'IA ne charge pas encore.
**But** : rendre les déroutes compréhensibles et tactiques.
- Moral modifié par les attaques de flanc et de dos (angle du coup par rapport à la face), les charges (bonus
  d'impact au contact après une course), la panique (régiment voisin qui se débande), les pertes rapides et la
  proximité du QG.
- Combat : vrais dégâts de zone pour les mages, flèches et sorts visibles (effets légers côté client, décidés par
  le serveur), plusieurs candidats par case pour répartir les coups.
- Interface : tendance du moral (flèche qui monte ou descend), raison de la déroute dans le fil d'événements.
- **Tests** : un coup de dos coûte plus de moral qu'un coup de face ; panique en chaîne bornée ; bonus de charge
  seulement après une course.

### Étape 1e : vagues, défaite, IA des commandants — FAITE le 10/12/2026 (1e-1 vagues / fin ; 1e-2 renforts / IA)
Partie IA seule : défaite à la vague 16 (~32 min). Restes : l'IA riche bute sur le plafond de 10 régiments (or
inutilisé : don aux joueurs ? plafond plus haut ?) ; elle n'escorte pas ses mines (elle ne bâtit qu'à l'abri ou
sur les flancs) ; pas de boss ; reconnexion d'un joueur à son commandant (étape 3). Choix de la race : étape 4.
**But** : une vraie partie, avec un début, une progression et une fin : **20 vagues** puis victoire, défaite si
le QG tombe.
- Vagues composées (nuée, volants, tanks, boss toutes les N vagues), courte pause entre les vagues, difficulté
  qui monte avec la vague et le nombre de joueurs.
- Écran de début de partie : chaque commandant **choisit sa race** (humains seulement tant que l'étape 4 n'est pas
  faite) ; réglage de difficulté prévu plus tard.
- PV du QG, défaite et victoire à la vague 20, écran de fin avec score (vague atteinte, monstres tués, régiments perdus).
- IA des commandants : tient un secteur, recrute, reforme, renforce les points faibles.
- **Tests** : une partie entièrement IA se termine ; la difficulté croît ; reconnexion d'un joueur en cours de
  partie (il reprend son commandant).

### Étape 2 : habillage (sprites CC0, animations, sons)
**2a FAITE le 10/12/2026** : Puny Characters + MiniWorld (Shade, CC0, choisis avec l'utilisateur) ; soldats et
gobelins/orcs en 8 directions (marche, attaque), gelée (ex-rat) et dragonnet (ex-chauve-souris, 4 directions) ;
teinte d'équipe repeinte à la couleur du commandant. Banc : 20 000 sprites = 160 images/s (avant 156).
**2b FAITE le 10/12/2026** : le décodeur signale les unités disparues (`WorldState.gone`) ; le client joue la mort
(Puny : 3 images, gelée : éclatement, dragonnet : chute) puis cuit cadavre + sang dans une RenderTexture de la
carte (pas de cadavre dans le cercle du QG : fuyards rentrés, monstres arrivés). Effacée à la nouvelle partie.
**2c FAITE le 10/12/2026** : flèches et sorts visibles, décidés par le serveur (`SHOT_PERIOD` : 1 tir / 1,2 s
par archer, 1,5 s par mage, ± 25 %) et envoyés à la fin du delta (6 o par tir, quelques centaines d'o/s).
Client : flèche en cloche, orbe puis éclat de la taille de la zone. Purement visuel (dégâts toujours continus).
**2d FAITE le 10/12/2026** : décor MiniWorld (`src/decor.js`) : herbe olive répétée, rochers et sapins sur les
obstacles, donjon + 4 tours au QG, casernes et hangars de mine au toit du commandant, filons d'or.
**2e FAITE le 10/12/2026** : sons synthétisés (`src/audio.js`, Web Audio comme Barricade), AGRÉGÉS sur ce qui
est à l'écran : brouhaha + chocs de mêlée selon le nombre de combattants visibles, flèches / sorts / morts limités
à quelques sons par seconde, cor + tambours en début de vague, cor de déroute, fanfare / glas ; touche M.
Reste : cri de charge (le client ne sait pas qu'un régiment charge : à ajouter au protocole) ; musique ; couleur d'équipe peu visible
sur certains soldats (plumet seul).
- Chercher des packs CC0 vue de dessus ou 3/4 avec marche, attaque et mort, et **présenter les candidats à
  l'utilisateur avant tout téléchargement** (nom, source, licence, taille).
- Atlas réel à la place de `atlas.js` ; animation de mort ; cadavres et sang « cuits » dans une RenderTexture
  (technique déjà éprouvée dans Barricade) ; teintes de commandant.
- Sons (Web Audio, comme Barricade) : cris de charge, chocs, cors de déroute, vagues.
- **Vérifier** le rendu à 3 000 unités (images/s) après le changement de sprites.

### Étape 3 : comptes et persistance — FAITE le 10/12/2026
**3a** reprise de session (`seats.py` : jeton de siège en sessionStorage, commandant réservé 60 s, second onglet =
l'ancien est fermé) ; **3b** comptes (`accounts.py` : SQLite, argon2, jeton en localStorage, routes `/api/*`,
limitation des essais, message `auth` pour se connecter sans quitter la partie) ; **3c** profil (tués par
commandant, bilan en fin de partie, message `profile`) ; **3d** volume Docker `commandants_data:/data`.
Restes : race préférée toujours « humains » (étape 4) ; les tués des sorts de zone ne sont pas crédités ; un joueur
arrivé à la dernière vague compte une partie entière ; pas de changement de mot de passe ni de suppression de
compte ; la limite par adresse se contourne dans la variante autonome (Caddy en frontal ne réécrit pas X-Real-Ip).
- Invité immédiat, puis création de compte pseudo / mot de passe (haché avec argon2) sans perdre sa partie.
- SQLite sur un volume Docker persistant (déclaré dans `docker-compose.coolify.yml`, à vérifier dans Coolify).
- Jeton de session : rafraîchir la page = reprendre son commandant dans la partie en cours.
- Sauvegarde = **simple profil** : parties jouées, victoires, meilleure vague, monstres tués, race préférée.
- **Tests** : création, connexion, mauvais mot de passe, limitation des essais, reprise de session.

### Étape 4 : contenu (races, roster, bestiaire)
**Plan validé le 11/12/2026** : 4 factions, un héros par faction (4 sorts sur temps de recharge, sans mana).
- **Royaume** : épéiste, lancier (bonus contre les gros), archer, mage, cavalier. Héros : la Porte-Étendard
  (Ralliement, Charge héroïque, Pluie de flèches, Bénédiction).
- **Nains de la Forteresse** (race qui construit) : gardien au pavois, brise-fer, arquebusier, ingénieur (palissades,
  tours, pièges), canonnier. Héros : le Maître des Forges (Rempart, Secousse, Tir de baliste, Tonneau de bière).
- **Elfes sylvains** : archer long, danselame, druide (soins), chevaucheur de cerf, sentinelle. Héroïne : la
  Gardienne des Bois (Racines, Marque du chasseur, Brume, Sève).
- **Veilleurs de la Cendre** : flagellant, acolyte (vol de vie), squelettes relevés, porte-peste. Héroïne : la
  Nécromancienne (Relever les morts, Peste, Terreur, Moisson).
- Monstres : chaman gobelin (soigne), troll briseur (frappe de zone, moral), cracheur (distance), boss toutes les
  5 vagues (Mère-Gelée qui se divise).
- Découpage : 4a factions en données + Cavalier + Nains sans construction ; 4b héros (Q W E R) ; 4c chamans, trolls,
  boss ; 4d construction naine ; puis Elfes, Veilleurs, outil de simulation.

**4a FAITE le 11/12/2026** : `sim.FACTIONS` ; types 8-11 (cavalier : charge x5 ; gardien : moral 2 fois plus
solide ; brise-fer : gros dégâts ; arquebusier : portée 210, x2 contre les orcs) ; lancier x1,5 contre les orcs ;
5 casernes par commandant (la 5e rassemble sur la place de reformation) ; choix de la faction dans le menu
principal (on rejoint de préférence un commandant de cette faction ; on peut en changer en jeu). Sprites MiniWorld
(déjà téléchargés à l'étape 2) : SwordsmanRed/Cyan (gardien), Axeman (brise-fer), Musketeer (arquebusier),
Knight (cavalier) ; pas d'animation de mort : le soldat bascule. L'arquebusier remplace provisoirement
l'arbalétrier (pas de sprite d'arbalète). Restes : 5 bâtiments de caserne dessinés même pour les Nains (3 troupes) ;
les nains MiniWorld ont la taille d'humains (pas de vrais sprites de nains) ; l'IA n'achète jamais de cavaliers.

- Races (humains, elfes, nains…), **choisies par chaque commandant en début de partie**, chacune avec ses casernes
  et des rôles : tank, soigneur, mage de zone, tireur sur
  une seule cible, cavalerie de charge.
- Bestiaire : nuées, volants, tanks, gros dégâts, soigneurs (chaman), tireurs (cracheurs), briseurs de lignes,
  boss. Bestiaire consultable en jeu.
- Équilibrage avec un outil de simulation (comme l'ancien `tools/simulate.py`) : des parties IA qui finissent,
  des contres vérifiés par des tests.

### Étape 5 : robustesse et confort
- Test de charge réseau avec 4 vrais clients (outil `tools/netload.py`), budget de débit par client.
- Enquête sur les pics de temps serveur (`gc.freeze` déjà en place ; profiler).
- Salon (choix du commandant, réglages de partie), mini-carte, groupes de contrôle (Ctrl + chiffre), file
  d'ordres (Maj + clic droit), tactile éventuel.

## 4. Points d'infrastructure
- Coolify mémorise les variables d'environnement au premier déploiement, et elles priment sur les valeurs par
  défaut du compose. La variable `MONSTERS` est nouvelle ; les anciennes (`FILL_TO`, `END_SECONDS`) sont inertes.
- Le VPS héberge d'autres services : ne jamais toucher aux ports 80/443 ni aux autres conteneurs, et la RAM est
  serrée. Problèmes de sécurité signalés et non corrigés (attendre l'accord de l'utilisateur) : voir la mémoire
  « Déploiement VPS Coolify ».
- Barricade : le même correctif de CI (POST) est commité (`914ad57`) mais pas poussé.
