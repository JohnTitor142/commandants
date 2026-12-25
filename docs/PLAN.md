# Plan de travail — refait le 17/12/2026

Le plan du 16/12 avait été écrit dans un dossier temporaire d'un autre PC et il est perdu. Celui-ci le remplace et vit
dans le dépôt. Il couvre l'interface (faite aujourd'hui), le diagnostic de la défaite à la vague 4, les identités de
faction et des tests d'équilibrage qui ne saturent pas le PC de dev.

## 0. Ce qui avait été dit le 16/12 (reconstitué d'après le hand-over)

- Journée de conception, sans code. Docs relues (ROADMAP, UNITES, HANDOVER_FACTIONS, HEROES_DESIGN).
- **Identités de faction** : l'utilisateur est d'accord avec celles de docs/UNITES.md § 4 bis (rage des orcs, relève
  des morts, tortue de l'Empire, tir en mouvement des steppes). Rien n'est codé.
- **Équilibrage** : l'utilisateur veut le faire, mais sans moyen de test qui sature ce PC. Il faut proposer des tests
  légers (voir § 4).
- **Plafond de 10 régiments** : l'utilisateur trouvait étrange que « l'or s'accumule à cause du plafond ».
  Réponse vérifiée dans le code : `World._used_regs` (sim.py) compte TOUS les régiments qui existent, en ligne, en
  déroute ou en rassemblement. Seul le héros est exclu. Un régiment en déroute garde donc sa place jusqu'à ce que ses
  fuyards soient rentrés. Mais la défaite de l'IA à la vague 4 n'a jamais été diagnostiquée : « plafond plein » est une
  hypothèse, pas un constat (§ 2).

## 1. Fait le 17/12 : régiments lisibles « à la Total War »

- Panneau de sélection : une CARTE par régiment avec portrait, effectif restant, flèches de tendance du moral, jauge
  d'effectif (bleue) et jauge de moral (verte -> rouge) dans la même case. Un régiment en déroute clignote en rouge,
  un régiment qui se rassemble est en pointillés. Le héros a ses PV, sa mana, son XP et son niveau.
  Clic = ne garder que ce régiment, Maj+clic = le retirer, double clic = caméra dessus.
- Sur le terrain, sous le drapeau : effectif écrit, deux jauges (effectif, moral), et 1 à 3 flèches ▲ / ▼ selon la
  vitesse du moral. 1 flèche = régénération (1/s), 2 = pertes (≥ 3/s, une mort toutes les 2 s), 3 = débâcle (≥ 8/s).
- Code : `client/src/regbadge.js` (pur, testé : `test/regbadge.test.mjs`) ; `drawBadge` et `renderSelection` dans main.js.
- Suites possibles : survol d'une carte = surbrillance du régiment sur la carte ; cartes sur une seule rangée qui
  défile à l'horizontale (Total War) ; taille des étiquettes réglable au menu.

## 2. Diagnostiquer la défaite de l'IA à la vague 4 (avant de rééquilibrer)

Il faut regarder ce qui casse au lieu de deviner. Un outil `tools/diag.py` (sur la base de `tools/bench.py`) écrirait
toutes les 5 s de jeu une ligne CSV par commandant avec :
- le nombre de régiments en ligne, en déroute et en rassemblement, et `_used_regs` comparé au plafond ;
- l'or, la file de recrutement, le dépôt de survivants ;
- les déroutes et leur cause (`game.events` : pertes, flanc / dos, panique) ;
- les monstres arrivés au QG, par type.

Une partie IA seule s'arrête vers la vague 4, donc ~6 à 7 min de jeu simulées, en une seule passe sur une graine.
Hypothèses à confirmer ou écarter :
1. **Plafond rempli de régiments en déroute** : l'IA veut racheter mais 10 places sont prises par des fuyards.
   -> Si c'est confirmé, on décide ensemble : ne pas compter les régiments en déroute, ou les faire rentrer plus vite.
2. **L'IA ne dépense pas** (l'or monte alors qu'il reste des places) : bug de décision dans `_update_ai`.
3. **Chaîne de panique** : une déroute en entraîne d'autres (`PANIC_HIT`).
4. **Les vagues sont simplement trop fortes** (PV x3,5, dégâts x2,75) : voulu, puisque l'IA seule ne doit pas gagner,
   mais la défaite devrait alors venir progressivement, pas d'un coup.

### Résultat du 17/12 (soir) : `python -m tools.diag`, graines 1 et 2, tout Royaume, horde 2 000

`tools/diag.py` existe : CSV toutes les 5 s par commandant (`server/data/diag/`), bilan par vague et par commandant,
priorité basse (~1 à 2 min de calcul par partie). Constats :

| | graine 1 | graine 2 |
|---|---|---|
| Défaite | vague 6 (900 s) | vague 4 (436 s ; QG 300 -> 0 en 83 s) |
| PV du QG perdus | 300 / 300 par des CHAUVES-SOURIS | 304 / 300 par des CHAUVES-SOURIS |
| Fuites de monstres au sol | 0 | 0 |
| Temps bloqué par le plafond | 0 s | 0 s |
| Déroutes pertes / flanc / panique | 107 / 0 / 0 | 46 / 0 / 2 |
| Or gagné cdt 0 / 1 / 2 / 3 | 1 539 / 9 317 / 6 436 / 2 425 | 843 / 3 667 / 3 433 / 194 |

1. **Plafond : écarté.** Jamais atteint.
2. **L'IA ne dépense pas : confirmé, mais sur les FLANCS et par pauvreté.** Les commandants 0 et 3 restent bloqués
   par l'or toute la partie (« bloqué or » = 100 % du temps), avec un or maximum de 300 = l'or de départ. Ils achètent
   la réserve de lanciers (200), il leur reste 100, et la réserve d'archers (250) ne vient jamais : le flanc ne tue
   presque rien (194 or gagnés en 7 min). Tant qu'un poste est vacant, `_update_ai` ne construit PAS de mine
   (`if self.vacant[owner] or pending: continue`) alors qu'une mine à l'abri (250 or, +1,5/s) serait remboursée en
   moins de 3 min. Spirale : moins de régiments -> moins de tués -> moins d'or. Graine 1 : le commandant 0 reste 300 s
   avec 1 régiment, 111 or et 10 survivants au dépôt (il en faut 20 pour reformer).
3. **Panique, flanc : écartés.** Les déroutes viennent toutes des pertes.
4. **Les vagues sont trop fortes, mais d'une seule façon : les VOLANTS.** La défaite vient d'un coup, à la vague de
   volants (4 : 35 % de chauves-souris, ~700 sur 2 000). Seuls archers et mages les touchent, et la garde du QG
   anti-volants n'est achetée que si l'IA a >= 1 050 or et rien à remplacer : jamais.

Duels (`tools/duel.py`, Royaume, paquets de 120 or de monstres, réglage de partie) : contre 24 orcs, 8 trolls ou
40 cracheurs, TOUS les types de régiment se débandent (40 à 47 % de pertes) ; contre 60 chauves-souris, la mêlée se
débande en ~10 s. Les rats et gobelins sont battus. Défaut vu en passant : un monstre peut rester COINCÉ contre la ligne,
hors de portée, sans jamais attaquer (résultat « C » des duels) : une vague peut alors attendre `WAVE_TIMEOUT`.

Décidé et fait le même soir (voir CLAUDE.md, SUITES DU DIAGNOSTIC) : volants rares, tardifs, résistants, qui
harcèlent les tireurs ; monstres coincés corrigés ; Grand carrefour carte par défaut (la classique ne sert plus qu'aux
tests). L'économie de l'IA n'est pas une priorité pour l'utilisateur.

## 3. Identités de faction (accord du 16/12) — ordre conseillé

Chaque mécanique = une règle vectorisée dans sim.py + un test + un duel (§ 4) pour la mesurer.
1. **Orcs, rage** : moral +X par monstre tué par le régiment ; perte de moral par mort réduite tant que le moral est
   haut, puis effondrement d'un coup. C'est simple et ça réutilise les compteurs de morts déjà là.
2. **Steppes, tir en mouvement** : rien dans sim.py n'empêche déjà un tireur de tirer en marchant. L'identité serait
   donc le TIR PARTHE : les tireurs montés reculent d'eux-mêmes pour garder leur distance quand la horde approche.
   S'y ajoute un bonus de flanc.
3. **Empire, tortue** : nouvelle formation (formations.py : 5e forme ? le protocole a 2 bits = 4 formes, il faudrait
   donc un bit de plus) qui ignore les tirs de face ; bonus de moral des régiments alignés côte à côte.
   Prêtres soigneurs après le soin de troupe.
4. **Morts-vivants, relève** : les nécromanciens relèvent des soldats tombés près d'eux. Le plus lourd : il faut une
   trace des cadavres côté serveur.

## 4. Tests d'équilibrage légers (sans saturer le PC)

- **Niveau 1, duels** (`tools/duel.py`, FAIT le 17/12 : ~2 s par duel, `--faction all`, `--reps`, `--neutral`) : un régiment contre N monstres d'un type, terrain
  plat, sans IA ni carte de flux de toute la carte. On mesure le temps pour tuer, les pertes, la déroute ou non, et l'or
  dépensé par monstre tué. Matrice type de troupe x type de monstre, une faction à la fois, résultat en CSV. Ça suffit
  à comparer les factions entre elles et à voir l'effet d'une identité.
- **Niveau 2, partie IA réduite** : horde plus petite (`--monsters`, `difficulty`), une graine, durée bornée
  (`--seconds`), processus en priorité basse (`start /low`), un seul à la fois.
- **Niveau 3, ailleurs que sur ce PC** : un workflow GitHub Actions déclenché à la main (`workflow_dispatch`) qui lance
  les duels et la partie IA et publie les CSV en pièce jointe. Ça tourne chez GitHub, pas sur ce PC ni sur le VPS.
- **Niveau 4, parties humaines** avec les réglages rapides du salon (Détendu / Normal / Difficile).

## 3 bis. Identités de faction : FAIT le 17/12 (nuit)

Rage des orcs, tir parthe et flancs des steppes, tortue et discipline de l'Empire (détail : CLAUDE.md, IDENTITÉS DE
FACTION ; docs/UNITES.md § 4 bis). Duels avec / sans (2 graines, paquets de 120 or, réglage de partie) :
- tir parthe : archers à cheval contre 60 gobelins = déroute à 45 % de pertes -> victoire sans perte ; contre
  40 cracheurs, 3 fois plus de tués ;
- flancs : gardes du khan contre gobelins, 2 fois plus de tués ; effet faible dans un duel de face ;
- tortue : légionnaires contre cracheurs, tiennent 55 s au lieu de 17 s (mais tuent moins vite les gobelins) ;
- rage : à double tranchant. Contre un paquet qu'ils ne battent pas (orcs, trolls), les orcs tiennent plus longtemps puis
  sont ANÉANTIS (60-68 % de pertes -> 80-100 %) ; quand ils tuent, ça les sauve (loups contre gobelins : déroute ->
  victoire). L'effondrement à x 2 sous 35 % est peut-être trop dur : à régler en jouant.
Pas mesuré : la discipline (il faut plusieurs régiments côte à côte : partie IA, pas duel).

## 5. Construction des commandants — plan (choix de l'utilisateur le 17/12)

> Remplacé en partie par le § 8 (22/12/2026) : seuls les ouvriers bâtissent, aucune caserne au départ, plusieurs casernes
> par type, chacune avec sa file.

Choix faits (docs/UNITES.md § 6) : on bâtit dans un RAYON autour du QG (ou d'un bâtiment à soi déjà debout), jamais
sur un obstacle (sur un chemin de la horde : permis depuis le 25/12) ; bâtiments : CASERNES par type, TOURS de défense, MURS / palissades,
ATELIER (recherches) ; le chantier prend l'or AU FIL DE LA CONSTRUCTION (arrêté sans or, reprend dès qu'il y en a) ;
les casernes préfaites deviennent des BÂTIMENTS DE DÉPART (une caserne gratuite par type de l'armée de départ),
destructibles comme les mines.

Valeurs proposées (premiers jets, à confirmer / régler en jouant) :

| Bâtiment | Prix | Chantier | PV | Effet |
|---|---|---|---|---|
| Caserne (d'un type de sa faction) | 150 | 20 s | 1 500 | permet de recruter ce type ; les recrues sortent de sa porte |
| Tour de défense | 300 | 25 s | 1 500 | tire sur le monstre le plus proche (portée ~260 px, ~ un régiment d'archers à demi) |
| Palissade (par segment de 32 px) | 20 | 4 s | 600 | bloque la horde au sol (les monstres la frappent) ; les soldats ne la traversent pas |
| Atelier | 400 | 40 s | 2 000 | ouvre les RECHERCHES (or au fil de la recherche, comme un chantier) |

Règles proposées : rayon de construction 900 px autour du QG, ou 350 px autour d'un de ses bâtiments terminés ;
une seule caserne par type (plusieurs = file parallèle, à voir plus tard) ; une caserne détruite bloque ce type jusqu'à
sa reconstruction (la file attend) ; un chantier a des PV qui montent avec l'avancement (attaqué, il peut tomber).

Étapes (chacune testée et jouable à part) :
- **C1 Bâtiments et chantiers** : `content/buildings.py` (données), tableaux de bâtiments dans sim.py (propriétaire, type,
  position, PV, avancement), validation du placement, or prélevé par seconde, monstres qui frappent les bâtiments à leur
  portée (comme les mines, qu'on pourra ensuite fondre dans les bâtiments), destruction ; casernes de départ = bâtiments
  (remplacent l'anneau fixe `self.barracks`) ; recrutement lié à la caserne ; message `{"t":"build","what","x","y"}` et
  état commun `buildings` toutes les 0,5 s. IA : rebâtit les casernes perdues. Client : clic sur le château = menu
  « Construire », fantôme vert / rouge qui suit la souris, barre d'avancement et de PV ; sprites MiniWorld déjà là
  (`Barracks.png`, `RedBarracks.png`, `Tower.png`, `Keep.png`).
  **FAIT (17/12)** : message `{"t":"construct","b","x","y","kind"}` (et non `build`, déjà pris par les mines). Une caserne
  par type de l'ARMÉE DE DÉPART est bâtie au départ (à l'anneau d'avant) ; les autres types de la faction (cavaliers du
  Royaume, balistes et cataphractaires de l'Empire…) demandent de bâtir leur caserne. Les emplacements de l'anneau restent
  constructibles même serrés (l'IA y rebâtit). Coût mesuré : ~0,2 ms par pas (profilage) ; le banc varie de 10 à 15 ms
  d'un passage à l'autre sur ce PC, avec ou sans.
- **C2 Tours** : tir des bâtiments (cible la plus proche à portée, tirs visibles par le bloc de tirs existant).
  **FAIT (17/12)** : `BuildingDef` gagne `limit`, `reach`, `damage`, `period` ; Tour = 300 or, 25 s, 1 500 PV, portée 320,
  66 dégâts / 1,2 s (~55 dps ; une compagnie d'archers ~210), volants compris, 6 au plus par commandant (premiers jets).
  `World._update_towers` : tours x monstres proches du QG, dégâts par `spell_dmg` / `spell_by` (butin et XP au commandant
  de la tour par `_spell_kills`) ; tir visible : tireur = `TOWER_SHOT` (0xFFFF) - place du bâtiment, le client le fait
  partir du sommet de la tour. IA riche (>= AI_RICH + 300) : `AI_TOWERS` 2 tours devant son secteur (`_ai_tower`).
  Vu en partie (vague 2 venue du nord, joueur seul au nord) : les 4 casernes du joueur détruites, QG à 123 / 300 ;
  perdre ses casernes coupe tout recrutement : à équilibrer (PV des casernes, monstres qui les visent moins).
- **C3 Murs / palissades** : tracé au glisser comme une ligne de régiment, segments ; grille `blocked` + carte de flux
  recalculée (cartes sans chemins) ; sur une carte à chemins, interdits sur le couloir, mais l'aggro doit les contourner.
  **FAIT (17/12)** : Palissade = 20 or et 4 s par TRONÇON de 32 px (un bâtiment chacun, 600 PV, 200 par commandant),
  tracé de 40 tronçons au plus (`World.construct_wall`, message `construct` avec `x2`, `y2` ; les tronçons refusés sont
  sautés et le joueur est prévenu). Terminée, elle entre dans la grille d'occupation des monstres au sol (`wall_occ`, même
  mur qu'une ligne de soldats : ils la longent) et rend ses cases chères dans la carte de flux (`PALISADE_COST` 40 : la
  horde cherche une ouverture, sinon force le passage) ; les volants passent ; les SOLDATS la traversent (pas de portes).
  `MAX_BUILDINGS` 96 -> 1 024 ; bâtiments frappés lus dans une grille de 32 px (`_building_targets`, 5 x 5 cases autour du
  monstre) au lieu d'une boucle par bâtiment. Coût mesuré : < 0,05 ms par pas avec 82 tronçons et 2 000 monstres.
  **MURAILLES ET PORTES FAITES (25/12)**, et construire sur le chemin de la horde est permis : CLAUDE.md, « MURAILLES ».
  Pas fait : IA qui bâtit des palissades, sprite tiré d'un pack (pieux dessinés en aplats).
- **C4 Atelier et recherches** : `content/research.py` (ex. armures +10 % PV d'un type, forge +10 % dégâts, débloquer un
  5e type…), effets par le résolveur de multiplicateurs (`u_atk`, `u_taken`).
  **FAIT (18/12)** : Atelier = 400 or, 40 s, 2 000 PV, un par commandant (`BuildingDef.research`). `content/research.py` :
  10 recherches (premiers jets) — Forge / Acier trempé (mêlée et tanks +10 % chacune), Empennage / Arcs composites (tireurs
  sans dégâts de zone +10 %), Grimoires (tireurs de zone +15 %), Cottes de mailles / Armures de plates (dégâts reçus x 0,9
  chacune), Maçonnerie (bâtiments : dégâts reçus x 2/3), Balistique (tours +25 %), Prospection (mines +20 %) ; prérequis
  (`requires`). UNE recherche à la fois, payée au fil de l'avancement (arrêtée sans or, en attente sans atelier terminé,
  avancement gardé ; abandon = or perdu). Effets = tables par commandant (`World.res_atk` / `res_taken` [commandant, type],
  `res_bld`, `res_tower`, `res_mine`), refaites à chaque recherche finie (`_research_tables`) et lues dans le calcul des
  dégâts — PAS par `u_atk` / `u_taken`, que les compétences de troupe réécrivent. Message `{"t":"research","r"}` (-1 =
  abandonner), `me.research`, `hello.research`. IA riche : atelier derrière le QG (>= AI_RICH + 400, après ses tours), puis
  recherches dans l'ordre `AI_RESEARCH` (défense d'abord). Client : liste « Recherches » dans la boîte du château (qui
  défile : elle dépassait déjà la barre du bas avec la liste « Construire »), bouton en cours = barre d'avancement (orange
  si arrêtée), clic = abandonner (confirmation). Pas fait : débloquer un type d'unité, recherches propres à une faction.

## 6. Corrections de jouabilité et HUD de construction (19/12/2026) — PLAN, pas encore codé

Demandé par l'utilisateur : 5 points. Ordre conseillé : d'abord ce qui casse le jeu (A, B), puis les contrôles (E, D),
puis l'interface (C), qui demande une maquette validée avant tout code.

### A. Casernes détruites en vague 2 (bug de jouabilité)
Constat à la lecture du code (à reproduire d'abord, avec un test) :
- `recruit` exige une caserne TERMINÉE du type (`barracks_of`, sim.py) : sans elle, plus aucune recrue.
- Une recrue DÉJÀ PAYÉE reste dans `queue[owner]` tant qu'il n'y a pas de caserne (`_update_recruits` fait `continue`) :
  l'or est perdu sans remboursement et la file reste bloquée jusqu'à la reconstruction.
- Reconstruire coûte 150 or et 20 s : le joueur ne peut pas refaire sa file immédiatement.
- Vague 2 venue du nord : la caserne est sur l'anneau d'avant, donc à portée des monstres au sol et des volants.
Reproduction : test qui détruit une caserne avec 3 recrues en file (attendu : pas de perte d'or silencieuse) ; `tools.diag`
pour compter les casernes perdues par vague sur la graine 1.
Propositions (décision à confirmer) :
1. **Rembourser la file** de la caserne détruite (message au joueur) — recommandé.
2. Mieux protéger les casernes : PV plus hauts, ou monstres qui les visent moins (à mesurer avant).
3. Reconstruction d'urgence : la caserne de départ se rebâtit à moindre coût (à discuter).

### B. Obstruction qui bloque l'apparition des troupes (bug, à corriger sans condition)
Cause probable (`_update_recruits`, sim.py ~3138) : une recrue ne sort que si son emplacement de sortie (`_muster`) est libre
à 70 px de TOUT régiment (`MUSTER_CLEAR`). Un régiment qui attend ses ordres sur cet emplacement, un régiment en déroute ou
un groupe de survivants bloque donc toute la file de ce type, indéfiniment. Autre cas : `_new_regiment` renvoie -1 quand les
64 places sont prises, et le `break` bloque alors les autres types.
Correction proposée — invariant : **une recrue payée sort toujours** :
- emplacement occupé = la recrue sort au plus proche emplacement libre de l'anneau de la place d'armes (recherche par
  angle), sinon derrière le QG, sans jamais attendre ;
- `break` remplacé par `continue` ; plus de place du tout = message clair au joueur et remboursement (cas extrême) ;
- état visible dans l'HUD (« sort à côté : emplacement occupé ») pour que le joueur comprenne.
Tests : emplacement occupé par un régiment immobile -> la recrue apparaît dans les N secondes, à moins de X px de la
caserne ; 64 places prises -> remboursement ; aucune recrue payée ne reste dans la file plus de N secondes sans sortir.

### C. HUD façon StarCraft II (menus de construction)
Problème : la construction est cachée derrière un clic sur le QG. Demandé : l'interface des classiques (StarCraft II).
- **Barre du bas permanente, trois zones** : (1) sélection / portraits (existant) ; (2) grille de commandes (ordres,
  formations, compétences, Reformer, Compléter) ; (3) **grille de construction** à onglets : Casernes / Défense (tours,
  palissades) / Économie (mines) / Atelier (recherches). Ces onglets remplacent la liste « Construire » du château.
- **Icônes, pas de liste** : une case par bâtiment, grisée quand c'est refusé, infobulle = coût, durée, et la RAISON du
  refus (réutilise `can_build` côté serveur et `placeProblem` côté client).
- **Clic sur une icône = mode placement** (fantôme vert / rouge, clic droit ou Échap = annuler), comme SC2.
- **Clic sur un bâtiment construit = son panneau** : file de recrutement pour une caserne, progression pour l'atelier,
  bouton Reformer pour le QG (aujourd'hui « Reformer » n'apparaît qu'en cliquant le château).
- **Raccourcis SC2** : touche de catégorie puis touche de la case (B puis lettre), réglables dans `keybinds.js`
  (mnémonique au clavier du joueur, comme le reste).
- **Étape 0 : maquette** (page HTML de test, captures 1280 x 800 et 1920 x 1080) validée par l'utilisateur AVANT le code.
  À 800 px de large, la barre du bas devient trop étroite : prévoir un repli (déjà vu au point « Ordres »).
- Fichiers : `client/index.html` (zones), `main.js` (`renderBuild` vers la ligne 1039, panneau du château, `renderSelection`),
  `style.css`, `buildings.js` (logique pure, testée), `keybinds.js`.
Tests : `client/test/` pour la logique (raisons de refus, catégories, raccourcis) ; navigateur pour le rendu.

### D. Double-clic = même type à l'écran (raccourci classique)
- Double-clic sur un régiment (ou un soldat) sur le terrain = sélectionner TOUS mes régiments du même type dont des
  soldats sont dans la vue (comme SC2). Le héros est à part : il n'est pris que s'il est lui-même double-cliqué.
- Existant à GARDER : Ctrl+clic sur la carte = tous mes régiments du même type (sur toute la carte) ; double-clic sur
  une carte du panneau = caméra (`hud dblclick`, main.js ~1251). Le double-clic sur le terrain ne doit pas la déclencher.
- Logique pure dans `selection.js` : `sameTypeInView(regs, rect)`, testée (`test/selection.test.mjs`).
- Décision à confirmer : Ctrl+double-clic = tous du type sur la carte, double-clic = à l'écran ?

### E. Pan de caméra à la souris sur plusieurs écrans (bug)
Constat : le glisser molette (main.js ~361-409) n'écoute que `pointermove` / `pointerup` sur `window`. Dès que le curseur
passe sur un AUTRE écran, les événements s'arrêtent et `pointerup` n'arrive souvent pas : le pan reste collé ou s'arrête.
De plus `pointerleave` met la souris à -1 (défilement au bord coupé).
Correction proposée :
1. `setPointerCapture` au début du pan : les événements continuent hors de la fenêtre jusqu'au relâchement.
2. Option recommandée : **Pointer Lock** pendant le glisser (curseur masqué, déplacement relatif illimité, Échap relâche),
   avec repli sur la capture si le navigateur le refuse.
3. Le calcul du déplacement reste dans `camera.js` (pur, testé) ; l'événement est seulement branché autrement.
Vérification : Playwright ne reproduit pas le multi-écran. On teste la logique (delta, relâchement) et c'est
l'utilisateur qui valide sur ses deux écrans.
Décision à confirmer : curseur masqué pendant le glisser (Pointer Lock) ou seulement capturé ?

### Ordre et vérification
1. Reproduire A et B (tests pytest + `tools.diag` graine 1, vague 2) ; corriger B et A côté serveur.
2. Le serveur reste mesuré : `tools.bench` avant / après (pas de hausse sensible du temps par pas).
3. E (pan), puis D (double-clic) : petits changements client, testés en Node.
4. C : maquette validée, puis code en trois morceaux (barre et grille, panneau de bâtiment, raccourcis).
Chaque étape : `pytest`, `ruff`, `npm test`, `npm run build`, puis navigateur (captures à deux échelles), puis l'utilisateur.

### Décisions (19/12, réponses de l'utilisateur)
1. **A : rembourser la file** d'une caserne détruite. AJOUT : clic DROIT sur une recrue en file (ou sur sa case dans la
   file de la caserne) = annuler UNE recrue de cette file, remboursée ; la file décroît d'un. Clic droit sur une case de
   caserne sans file = rien. Test : annulation remboursée, file décrémentée, pas d'annulation d'une recrue déjà sortie.
2. **B : sortie au plus proche emplacement libre**, sans attente (décidé).
3. **E : curseur** : l'utilisateur n'a pas bien compris la question et s'en remet à mon choix. Choix retenu : Pointer Lock
   pendant le glisser molette (curseur masqué pendant le pan, Échap le relâche), avec repli sur la capture de pointeur si le
   navigateur refuse. À confirmer en jouant sur les deux écrans.
4. **D : double-clic sur une troupe = sélectionner toutes les troupes SIMILAIRES** (même type). Interprété comme à l'écran
   (comportement SC2), donc seules les troupes visibles. Ctrl+clic inchangé (tous les régiments du type sur la carte).
   À confirmer si l'utilisateur voulait toute la carte.
5. **C : maquette HUD d'abord**, validée avant le code.

### Avancement (19/12, session de code)
- A + B FAITS (serveur) : file remboursée à la destruction de la caserne, `cancel_recruit` (clic droit sur la carte du type,
  client), sortie au plus proche emplacement libre (`World._free_muster`), remboursement si plus de place. Tests dans
  `test_buildings.py` / `test_sim.py`. Banc avant / après : 6,75 -> 6,11 ms/pas (pas de régression).
- E FAIT : Pointer Lock pendant le glisser molette + repli capture (`camera.panDelta`). Multi-écrans PAS validé par un humain.
- D FAIT : double-clic sur un régiment = mêmes types visibles à l'écran (`selection.sameKindInView`).
- C, 1er morceau FAIT : panneau « Bâtir » permanent dans la barre du bas (onglets Bâtir / Recherches, cartes avec raison du
  grisé), « Reformer » permanent sous les casernes ; plus besoin de cliquer le château. Barre portée à 166 px.
- C, 2e morceau FAIT : raccourcis de construction (B tour, Maj+B palissade, Y atelier, Maj+Y caserne manquante ; réglables).
- C, 3e morceau FAIT : clic sur un de mes bâtiments = son panneau (PV, chantier, file de la caserne avec Recruter / Annuler, recherche de l'atelier), `src/bldpanel.js`.
- C, 4e morceau FAIT : repli sous 1150 px (media query : colonnes et cartes réduites, plus de débordement jusqu'à 800 px). Plan 19/12 : TERMINÉ.

## 7. Progression méta, 100 vagues et boss (décisions du 21/12/2026, à coder par étapes)

Décidé avec l'utilisateur après la question « qu'est-ce qui manque pour que ce soit amusant ? » :

### M1. Niveau global du compte — FAIT (21/12)
`server/app/progression.py` (pur, `tests/test_progression.py`) : chaque vague TENUE rapporte `10 + 3n + n²/4` XP de compte
(vague 1 : 13 ; 5 : 31 ; 20 : 170 ; 100 : 2 810), donc la prime CROÎT avec la vague ; partie gagnée +25 %. Niveau = f(XP
totale) : `80 x (niveau-1)^1,7` pour l'atteindre, 100 niveaux (une partie jusqu'à la vague 20 ~ niveau 6 ; jusqu'à 40 ~ 15).
Colonne `xp` (migrée au démarrage), profil `level / xp / xp_level / xp_next`, `gain` {xp, levels} envoyé en fin de partie
(fil « Compte : +N XP »), barre d'XP dans le panneau de compte. Rien n'est encore VERROUILLÉ par le niveau.

### M2. Verrous par niveau — À FAIRE, bloqué par le contenu
Verrouiller des civilisations et des HÉROS derrière des niveaux. L'utilisateur veut beaucoup de héros très ORIGINAUX
(aujourd'hui 3 : Socle, Taiko, Gambler) et y réfléchit : il faudra une liste de héros (idées dans docs/heroes/idees.md)
avant de choisir les paliers. Aussi des « atouts » de départ à débloquer (nécessaires pour tenir jusqu'à la vague 100).

### V1. Au-delà de la vague 20 (décidé le 25/12/2026, remplace « 100 vagues »)
La victoire reste à la vague 20 ; l'écran de fin propose alors « Continuer » (même base, mêmes régiments), pour le record.
1. **Champions** (mini-boss entre les boss) — FAIT le 25/12 (réglages et mesures : CLAUDE.md, « CHAMPIONS »).
2. **Bestiaire** : fiches validées, [FICHES_BESTIAIRE.md](FICHES_BESTIAIRE.md) ; étape 1 codée (porte-pavois, sanglier, troll des marais), étape 2 codée (sapeur, rôdeur, baliste orque), étape 3 codée (spectre, chevaliers noirs).
3. **« Continuer »** : nombre de monstres plafonné, PV et dégâts qui montent à chaque vague ; un boss toutes les 5 vagues tiré
   parmi les existants, deux dès la vague 40 ; boss final à inventer. Fiche PROPOSÉE : [FICHE_CONTINUER.md](FICHE_CONTINUER.md). À FAIRE.
4. **Record** par compte (meilleure vague), au profil et au salon. À FAIRE.

### V2. Boss à spécialités — SOCLE FAIT (21/12), catalogue à faire
FAIT : `content/bossattacks.py` (formes circle / ring / line / cone, `BossAttack`, `ATTACKS` par type, `inside`, `aim`,
`damage_for` : part des PV max des soldats touchés, +3 % par vague, plafond 90 %, avertissement >= 2,5 s) ; `sim.py
_update_bosses` : un boss à portée d'un soldat annonce l'attaque (message `{"t":"aoe",name,shape,x,y,p,dur}`), forme figée,
chute `dur` s plus tard ; client `src/bossaoe.js` (pur, testé) + `drawBossAoes` (main.js : contour rouge, remplissage qui
grandit, flash blanc à la chute, ligne « ⚠ nom ! » et bip). Branché sur la Mère-Gelée (Éclaboussure, cercle) et le Seigneur de
guerre (Ruée = ligne, Onde de choc = anneau, centre sûr). Tests `tests/test_bossattacks.py`, `client/test/bossaoe.test.mjs`.
La Ruée (`dash`) fait FONCER le boss sur la ligne annoncée (arrêt devant un obstacle). MARQUE FAITE (21-22/12, sur le Seigneur de guerre en attendant le Colosse) et MESURÉE avec `tools.bossdodge` : la marque suit
un régiment (200 px/s), qui ne peut donc pas la semer et doit l'ENCAISSER (Rempart / Mur de boucliers divisent la perte par 2),
mais qui doit s'éloigner de ses voisins : voisin collé 20-27 % de pertes, 0 % si le marqué part. Constat qui a tout réglé :
un régiment est LENT et LARGE (épéistes 45 px/s, 144 px de large), donc 2,5 s d'annonce ne suffisaient jamais (rester = esquiver) ;
rayons et durées ont été revus en conséquence (voir CLAUDE.md). Cavalerie : esquive tout ; gardiens : jamais, ils encaissent.
PAS fait : flaques persistantes ; cocon ;  cocon
(Reine des nuées) ; phylactères ; nouveaux boss (types + sprites) ; mini-boss = lieutenants ; équilibrage (dégâts, cadences)
jamais joué ; rendu de la ligne et du cône vu seulement en injectant des attaques à la main (Chromium sans GPU).
Catalogue proposé (8 boss + L'Éclipse, vague 100) : voir la conversation du 21/12 ; ordre prévu : Mère-Gelée 9, Seigneur de guerre
18, Colosse de pierre 27, Reine des nuées 36, Roi-liche 45, Dragon de cendre 54, Ver des sables 63, Prêtre du chaos 72.

Fiches de quatre nouveaux boss, validées : [FICHES_BOSS.md](FICHES_BOSS.md) (24/12). Fait : les quatre étapes (Colosse de pierre, Ver des sables, Roi-liche, Dragon de cendre) ; reste à les jouer et à les régler.

#### (conception initiale)
Chaque boss a sa spécialité et ses ATTAQUES AU SOL avec INDICATEUR de zone (cercle / cône / ligne qui se remplit : on esquive
ou on se prépare à encaisser). Cela demande : des attaques de zone programmées côté serveur (délai, forme, dégâts), un message
d'avertissement vers les clients, le dessin des indicateurs. Le bestiaire actuel (6 boss / spéciaux, `BOSS_WAVES` 5/10/15/20)
est à remplacer par un catalogue plus grand ; à inventer avec l'utilisateur (un boss = un thème + 2 à 3 attaques).

### C. Entraide (angle proposé)
Aujourd'hui chaque commandant a son or, ses casernes, ses régiments : on peut jouer chacun dans son coin. Pistes (à choisir) :
1. les attaques de boss imposent de se coordonner (marque sur un commandant, zone à encaisser par un tank pendant que les autres
   frappent) : c'est le meilleur levier et il vient avec V2 ;
2. don d'or entre commandants ;
3. des capacités de faction qui aident les ALLIÉS (soin, aura de discipline étendue aux régiments voisins des autres).

## 8. Ouvriers, chantiers et casernes à file propre (22/12/2026) — FAIT

Demande : retrouver l'économie d'un RTS classique (villageois d'Age of Empires, VCS de StarCraft). Règles dans
`server/app/content/workers.py` et CLAUDE.md (« OUVRIERS »).

| Réglage | Valeur | Où |
|---|---|---|
| Ouvriers de départ | 5 par commandant | `START_WORKERS` |
| Former un ouvrier | 50 or, 12 s, 16 au plus | `WORKER_*` |
| Gisement | 5 s de pioche, 8 ouvriers à la fois, or/s de la carte pour 4 ouvriers | `MINE_TIME`, `MINE_SLOTS`, `ORE_TEAM` |
| Entraide sur un chantier | vitesse x (n + 2) / 3 | `build_rate` |
| Abandon d'un chantier | 75 % de l'or dépensé rendu | `SCRAP_REFUND` |
| Sortie d'un régiment | 30 s, quel que soit l'effectif | `REG_TIME` (sim.py) |

La suite demandée (plusieurs types d'unités par caserne) est le § 9.

À régler en jouant : valeurs ci-dessus, richesse des gisements lointains, exposition des ouvriers à la horde.

## 9. Casernes à plusieurs troupes et niveaux T1 / T2 / T3 (23/12/2026) — FAIT

Demande : une caserne forme plusieurs types ; l'améliorer débloque une troupe plus forte à chaque niveau, visible d'avance mais
grisée ; de vrais bâtiments, plus imposants et de formes diverses ; plus de compétence de moral commune à toutes les troupes.

| Faction | Bâtiment | T1 | T2 | T3 |
|---|---|---|---|---|
| Royaume | Caserne | Lanciers | Épéistes | Cavaliers |
| | Archerie | Archers | Mages | |
| Nains | Salle de guerre | Gardiens au pavois | Brise-fer | |
| | Arquebuserie | Arquebusiers | | |
| Elfes | Salle des lames | Gardes-lames | Chevaucheurs de cerf | |
| | Pavillon des archers | Veilleurs | Sentinelles | Arcanistes |
| Moderne | Quartier d'infanterie | Pistoliers | Mitrailleurs légers | Mitrailleurs lourds |
| | Usine de guerre | Grenadiers | Chars | |
| Orcs | Fosse de guerre | Brutes | Chevaucheurs de loups | Ogres |
| | Hutte des chasseurs | Lanceurs de javelots | Chamans de guerre | |
| Morts-vivants | Ossuaire | Squelettes | Lanciers squelettes | Revenants |
| | Crypte | Goules | Nécromanciens | |
| Empire | Castra | Légionnaires | Prétoriens | Cataphractaires |
| | Champ de siège | Archers auxiliaires | Balistes | |
| Steppes | Écurie | Lanciers légers | Archers à cheval | Gardes du khan |
| | Camp de chasse | Chasseurs | Chamans du vent | |

Choix faits (réglables dans `server/app/content/halls.py`) : T2 = 200 or et 30 s, T3 = 350 or et 45 s, payés d'un coup, rendus si on annule ou si
le bâtiment tombe ; pas d'ouvrier ; la file attend pendant l'amélioration ; chaque caserne a son propre niveau.

À faire ensuite : revoir les unités de chaque faction (5 au plus aujourd'hui, 3 chez les nains, d'où les cases vides) ; un troisième bâtiment
(écurie, siège) quand il y aura assez de troupes ; peut-être « Serrez les rangs » comme sort principal d'une seule troupe.

## 10. Coopération et identité du jeu (23/12/2026) — décidé avec l'utilisateur

But : « on tient la ligne ensemble, ou elle cède ». Les idées ci-dessous sont RETENUES. Les réglages marqués
« proposition » restent à valider avant de coder. Aucune valeur n'est mesurée.

### S1. Socle social — FAIT le 23/12 (don d'or, pings, salons)
- **Don d'or** : d'un commandant à un autre (joueur ou IA), pendant la partie.
- **Pings** : « ici », « à l'aide », « attaquez », « défendez » ; vus par tout le salon, sur la carte et la mini-carte.
- **Salons** : plusieurs parties en même temps, privées (code) ou publiques (listées). Un seul processus : le nombre de
  parties qui calculent est borné ; au-delà, il faudra un processus par partie.

### S2. Combos entre joueurs
Les états existent (gel, brûlure, recul, ralenti, vulnérable). Premiers candidats : un monstre GELÉ se brise sous une
charge ; un cri attise un sol en FEU ; un RECUL sur des lanciers en « Piques » fait des dégâts ; un VULNÉRABLE compte
pour tous les joueurs. Chaque combo : une règle vectorisée, un test, un effet visible et le nom des deux joueurs.

### S3. Déroute et ralliement (proposition)
Aujourd'hui les fuyards courent au QG, alimentent le dépôt, et un régiment reformé mixte n'a pas de compétence : se
reformer vaut peu.
1. **Chancelant avant la débandade** — FAIT le 23/12 (réglages et mesures : CLAUDE.md) : à moral 0, ~6 s où le régiment recule lentement et se bat mal. Il est SAUVÉ si
   un héros (le sien ou un allié) arrive à portée, si un sort de ralliement le touche, ou si un régiment (allié compris)
   passe devant lui. Sinon, déroute comme aujourd'hui. C'est le moment de coopération.
2. (FAIT le 24/12) **Expérience par régiment**, 5 niveaux, à la place des grades donnés aux fuyards (ils auraient poussé à faire fuir ses troupes) :
   gagnée au combat, diluée par les nouveaux venus, perdue en déroute. Réglages : CLAUDE.md.
3. (FAIT le 24/12) **Survivants** : ils attendent au château ; on choisit un régiment entamé, on le ramène et on le complète, ou on
   choisit au château le régiment à former. Jamais de départ automatique vers le front.
4. (FAIT le 24/12) Un mixte à au moins 60 % d'un type garde la compétence de ce type.

### S4. Nids de monstres — FAIT le 24/12 (réglages et mesures : CLAUDE.md, « NIDS ») ; corruption au sol FAITE le même jour (« NUIT, NIDS PAR DEUX »)
Problème à éviter : des camps en nombre fixe font finir la partie quand ils sont tous détruits.
- Les nids NAISSENT au fil des vagues (à partir d'une vague, puis toutes les 3 ou 4), hors de la base, annoncés.
- Un nid MÛRIT en 2 ou 3 vagues : non détruit, il grossit la horde de ce côté, puis fait éclore un mini-boss.
- Détruit : butin (or, XP, parfois une relique). Un autre naîtra plus tard : la victoire reste « tenir jusqu'au boss final ».
- La pause n'est pas rallongée : le raid se fait PENDANT la vague, avec une partie de l'armée. C'est le choix à faire.
- Plus tard : une corruption au sol autour des nids (façon Zergs) qui accélère les monstres et étouffe les gisements.

### S5. Augmentations (façon roguelike) — FAIT le 24/12 (cartes et réglages : CLAUDE.md, « AUGMENTATIONS »)
Réalisé : toutes les 3 vagues plutôt qu'après chaque boss (il n'y en a que 4). Idée d'origine :
Après chaque boss ou mini-boss : UNE augmentation personnelle (1 parmi 3, pour chaque joueur) puis UNE commune (vote
entre 3, parfois avec un prix : « +1 gisement, mais les nids mûrissent plus vite »). Données dans un catalogue
(`content/augments.py`), effets par les multiplicateurs existants. Le jeu ne s'arrête pas : choix pendant la pause,
tiré au sort si personne ne répond.

### S6. Reliques de boss — FAIT le 24/12 (12 reliques ; règles et réglages : CLAUDE.md, « RELIQUES »), sauf les étiquettes de combos (S2 en attente)
Un boss lâche 1 à 3 reliques à répartir entre les héros (stats ou effet spécial), échangeables près du QG. Chaque relique
porte des étiquettes (feu, gel, moral, or…) pour que les combos se calculent par étiquette et non paire par paire.
Commencer par 8 reliques simples. Dépend de V2 (boss) et profite de S2.

### S7. La nuit — FAIT le 24/12 (+15 % de vitesse, +25 % d'or ; CLAUDE.md, « NUIT »)
Ne pas renforcer PV ni dégâts des monstres la nuit : Excanor, déjà faible la nuit, serait pénalisé deux fois.
Monstres un peu plus RAPIDES la nuit (+15 %) et butin un peu plus riche (+20 %) : un risque et une récompense pour tous.

### S8. Maître de la horde
Un 5e joueur choisit d'où et quoi envoyer, avec un budget par vague. Après S4 (il se servira des nids).

### S9. Mesurer et accueillir — tableau des scores et journal FAITS le 24/12 (CLAUDE.md, « SCORES ET JOURNAL »)
Pas de tutoriel (refusé par l'utilisateur : trop invasif). Reste : rejeu, et exploiter les journaux pour régler le jeu.
Tableau de fin de partie (dons, sauvetages, combos, monstres tués), journal des parties humaines (comme `tools.diag`),
rejeu (graine + ordres, à condition que la simulation soit déterministe).

Ordre proposé : S1, S3.1, S2, S5, S4, S6, S7, S8 ; S9 au fil de l'eau (le journal avant de régler quoi que ce soit).
