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

Choix faits (docs/UNITES.md § 6) : on bâtit dans un RAYON autour du QG (ou d'un bâtiment à soi déjà debout), jamais
sur un obstacle ni sur un chemin de la horde ; bâtiments : CASERNES par type, TOURS de défense, MURS / palissades,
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
  Pas fait : portes, IA qui bâtit des palissades, sprite tiré d'un pack (pieux dessinés en aplats).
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
