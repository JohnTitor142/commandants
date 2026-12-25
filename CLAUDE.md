# Commandants — contexte pour Claude Code

RTS coopératif multijoueur dans le navigateur, médiéval-fantastique (rien de futuriste), inspiré de **Total War**
et **Cossacks** : 1 à 4 commandants (IA en complément) défendent une **base commune** contre des **hordes de
monstres** qui déferlent comme un fluide. Vue de dessus 2D. Cible : ~3 000 unités à l'écran.

(Le dépôt a d'abord hébergé un RTS 3 contre 3, abandonné le 10/12/2026 : son code reste dans l'historique git,
jusqu'au commit `796da0a`. Nom, dépôt, CI et déploiement Coolify sont conservés.)

## Qui travaille avec toi
Ingénieur QA qui connaît Python mais débute en développement de jeu : explique brièvement les notions de jeu
quand elles apparaissent, avance par petites étapes testables et **mesure** avant de conclure. On parle français.

## Le concept (décidé avec l'utilisateur)
- Chaque commandant a ses casernes dans la base commune ; elles sortent **vite des soldats un par un** (Cossacks),
  qui se rangent en **régiments en ligne** (bataille rangée « napoléonienne », Total War).
- **Moral** par régiment : il baisse avec les pertes ; à zéro le régiment se **débande** vers le QG, de façon
  désordonnée et incontrôlable. Au QG, les survivants se **reforment** : régiment pur (100 % épéistes, lanciers…)
  ou **mixte** (archers + lanciers… dans la même unité), moins bon en moral et en manœuvre.
- Grande variété d'unités (tanks, mages, soigneurs, dégâts de zone / mono-cible ; races : humains, elfes, nains,
  orcs…) et gros bestiaire (nombreux et fragiles, volants, tanks, gros dégâts, soigneurs, boss…).
- Compte invité + pseudo / mot de passe (progression sauvegardée côté serveur). Sprites : packs **CC0** (montrer
  les candidats à l'utilisateur avant tout téléchargement).

## Où on en est : v1 jouable, habillée, avec comptes — étapes 0, 1, 2 et 3 faites (10/12/2026)
Une partie = 20 vagues contre un QG de 300 PV ; IA seule : défaite à la vague 14. Étape 2 : sprites CC0 en
8 directions, morts et cadavres, flèches et sorts visibles, décor, sons (restes dans docs/ROADMAP.md).
Étape 3 : reprise de session (siège réservé 60 s), comptes SQLite + argon2, profil mis à jour en fin de partie.
Prochaine étape conseillée : **4** (contenu : races, bestiaire) ou **5** (robustesse, salon, confort). Détail des étapes ci-dessous (ordre chronologique) et dans docs/ROADMAP.md.
- Un joueur prend le 1er commandant libre (Bleu, Rouge, Vert, Jaune) ; les autres sont tenus par une IA minimale.
- Contrôles « Total War » : clic gauche = choisir (Maj : ajouter), glisser = rectangle, Ctrl+A = tous, Échap ;
  clic droit GLISSÉ = tracer le premier rang (longueur = largeur, partagée entre les régiments choisis, face
  perpendiculaire : tracé gauche -> droite = face vers le haut) ; clic droit = avancer en gardant la largeur.
  Caméra : clic molette glissé, flèches, bord de l'écran, mini-carte, molette = zoom, H. Touches réglables (C1). Panneau en bas à gauche.
- Le régiment marche EN BLOC (80 % de la vitesse du plus lent, pivote à 1,5 rad/s), prend orientation et largeur à
  l'arrivée. Un régiment débandé DISPARAÎT quand ses fuyards sont rentrés (plus de renfort gratuit).
- Étape 1c : 64 places de régiments (`REG_EMPTY` = libre ; protocole : id en tête, 19 o, seuls les existants),
  10 par commandant. Or par commandant (départ 300) : un monstre tué rapporte (rat 1, gobelin 2, orc 5, vol. 2),
  partagé entre les commandants dont les soldats le frappaient. 4 casernes par commandant autour du QG ;
  recrutement 200 / 200 / 250 / 300, file de 5 ; les recrues sortent une par une (0,25 s) sur la place d'armes.
  Les rescapés vont au DÉPÔT de survivants (par type) ; « Reformer » (gratuit) forme un régiment des 40 plus
  nombreux : pur (même incomplet) ou MIXTE (moral max 70, pas du plus lent, pivot x0,6, mêlée devant ; envoyé avec
  le type 255). Messages `recruit`, `form` ; état privé `me` (or, file, dépôt) toutes les 0,5 s.
  IA : le régiment qui bouche une brèche garde ce poste ; le sien devient vacant ; l'IA reforme (dépôt >= 20) ou
  rachète, et le nouveau régiment occupe le poste vacant.
- Vérifié dans le navigateur intégré : sélection, tracé (silhouettes des objectifs), marche, déroutes au contact.
- Étape 1b : la horde vise le QG ET les soldats en ligne (Dijkstra multi-sources toutes les 0,5 s ; direction =
  pente de la distance, lissée, lue en bilinéaire ; bord des rochers « cher ») et s'écrase sur le front : les
  soldats en ligne forment un MUR (grille d'occupation 4 px, disque de 16 px) le long duquel les monstres glissent.
  Régiments solides : écartement entre soldats de régiments différents, empreintes rectangulaires qui ne se
  recouvrent pas en marche (contournement d'un côté, passage en force après 3 s sans progrès), chemin tcod autour
  des rochers. IA : un régiment de mêlée IA immobile bouche la brèche d'un régiment débandé (< 600 px) puis
  revient à son poste (= dernier ordre).
- RÉSERVE IA (10/12) : chaque commandant IA achète 2 régiments de réserve (lanciers, archers) postés entre ses
  lignes (`AI_RESERVE`, `RESERVE_R`) ; un régiment débandé (mêlée OU tir) est remplacé par la réserve de même
  catégorie la plus proche, puis l'IA rachète la réserve. Elle reforme dès 20 survivants pour un poste de la ligne,
  40 pour une réserve. La ligne de tir de départ est passée de 560 à 620 px : elle bloquait la place d'armes des
  mages du commandant 1 et des archers du commandant 2 (test `test_every_muster_spot_is_clear_at_the_start`).
- Mesures (banc 2 min, PC calme, `--seed 1/2/3`) : ~6,1 ms par pas (5,4 sans les réserves : ~4 régiments de plus),
  carte de flux ~4,9 ms toutes les 10 pas. Monstres arrivés au QG : 54 / 38 / 38 -> **5 / 12 / 5**. Ce sont presque
  tous des CHAUVES-SOURIS (volants : seuls archers et mages les touchent), qui passent quand le centre s'effondre
  vers 80-90 s sous une horde de 2 000 monstres réalimentée sans pause. ~2 500 or gagnés par minute (4 commandants).
- MINES (étape 1c-bis, 10/12 ; REMPLACÉES le 22/12 par les OUVRIERS, voir plus bas) : 6 gisements (`DEPOSITS` dans sim.py : x, y, or/s) : 2 à l'abri derrière le QG
  (+1,5/s), 2 sur les flancs (+3/s), 2 dans le no man's land (+5/s). Mine = 250 or, 2 000 PV, revenu continu à son
  propriétaire ; la carte de flux la vise (comme le QG et les soldats) et les monstres à portée l'attaquent ;
  détruite = plus de revenu, gisement libre. Message `{"t":"build","dep"}` ; état commun `{"t":"mines","mines":
  [[propriétaire|-1, PV %], …]}` à tous toutes les 0,5 s ; gisements dans `hello` (`deposits`, `mine_cost`,
  `mine_r`). Client : clic sur un gisement -> bouton « Construire une mine ». IA : construit sur le gisement libre
  le plus proche du QG (< 900 px, donc à l'abri) quand elle n'a rien à remplacer. Vérifié dans le navigateur :
  construction, revenu, destruction par la horde d'une mine lointaine.
- VAGUES (étape 1e-1, 10/12) : `wave_plan(n)` dans sim.py : 250 monstres + 150 par vague (x `DIFFICULTY`),
  proportions qui glissent des rats / gobelins vers orcs / volants ; NUÉE toutes les 5 vagues, VOLANTS aux vagues
  4, 9, 14, 19 ; pas encore de boss. Pause 20 s puis 15 s ; vague finie quand tout est mort (ou 90 s après le
  dernier lâché). QG 300 PV (rat 1, gobelin 2, orc 5, chauve-souris 3). QG à 0 = défaite, 20e vague tenue =
  victoire ; écran de fin 20 s puis `restart()` sur place (les joueurs gardent leur commandant). Message JSON
  commun `game` (phase, vague, pause, PV du QG, bilan) toutes les 0,5 s ; bandeau + barre de PV côté client.
  `Settings(waves=0)` = ancienne horde sans fin (tests de mécanique, banc par défaut). Variables : `WAVES`,
  `DIFFICULTY`. Correctifs trouvés en simulant : les volants ignorent la poussée de foule et la mêlée frappe un
  volant qui la mord (sinon une chauve-souris restait intouchable et la vague ne finissait jamais).
- IA ET RENFORTS (étape 1e-2, 10/12) : `reinforce(owner, regs)` / message `{"t":"reinforce","regs"}` / bouton
  « Compléter » : les soldats manquants (prix d'un régiment au prorata, 5 à 7,5 or) sortent un par un de la caserne
  de leur type et rejoignent le régiment en ligne (remboursés s'il se débande avant). IA, une fois ses postes
  remplis : complète ses régiments entamés (>= 8 manquants, les plus faibles d'abord), puis, riche (>= 800 or),
  achète 2 régiments d'archers de GARDE DU QG (demi-cercle derrière le QG, contre les volants), puis des mines
  (flancs compris si riche). Réglages : vagues de volants à 35 % de chauves-souris, chauve-souris = 2 PV de QG.
  Partie IA complète (`tools.bench --waves 20 --seconds 2400`) : défaite à la vague 9 (1e-1) -> **vague 16**
  (~32 min, QG intact jusqu'à la vague 14) ; les joueurs doivent faire la différence pour atteindre la vague 20.
  Reste : l'IA du centre accumule de l'or (jusqu'à ~12 000) car elle bute sur le plafond de 10 régiments.
- MORAL ET COMBAT (étape 1d, 10/12) : pression de moral continue par monstre qui frappe de FLANC (60-120° de la
  face : 0,12/s) ou de DOS (> 120° : 0,35/s) ; PANIQUE : une déroute retire 15 de moral (x 1,5 mixte) aux
  régiments à moins de 250 px, une seule fois (chaîne bornée) ; près du QG (< 500 px) le moral remonte 2 fois plus
  vite ; raison de chaque déroute = cause qui a coûté le plus de moral sur ~5 s (pertes / flanc ou dos / panique),
  diffusée dans `game.events` et affichée dans le fil du panneau ; flèche ▲▼ de tendance du moral (client).
  CHARGE : mêlée qui a marché >= 1,5 s (ou arrêtée depuis < 1 s) au contact : dégâts x 3 pendant 2 s, +10 moral.
  MAGES : dégâts de ZONE (x 0,6 sur tous les monstres de la case de 48 px de la cible). Partie IA complète :
  défaite à la vague 14 (16 avant : le moral est plus exigeant et l'IA ne charge pas). ~4,9 ms par pas.
- DIFFICULTÉ (12/12/2026) : l'IA seule ne doit PAS finir la partie, seule l'ingéniosité des joueurs le doit. Monstres : PV x 3,5,
  dégâts x 2,75 (`MONSTER_HP_MULT`, `MONSTER_DPS_MULT` dans content/units.py), vagues de 800 monstres + 400 par vague
  (`WAVE_BASE`, `WAVE_GROWTH` dans sim.py) ; tous réglables par variable d'environnement. Banc `--waves 20` IA seule, graines
  1 et 2 : DÉFAITE à la vague 4 (avant : vague 9+ ; x2 / 500+250 tenait encore la 7, x4 / 900+450 perdait à la 3). Les tests
  neutralisent ce réglage (`tests/conftest.py`). Pas encore vérifié : si des joueurs humains peuvent aller loin avec ces
  vagues (à jouer), le coût par pas avec ~3 000 monstres, la jouabilité humaine à 4 000 monstres.
  CHARGE (13/12, `CAP` 4 096 -> 8 192, `MONSTERS` 2 000 -> 4 000 en ligne ; `Settings` reste à 2 000 pour les tests) : banc horde sans fin, PC
  calme : 4 000 monstres = 4 557 unités, 11 ms/pas (p95 18), 100 Ko/s compressé par client ; 6 000 = 6 155 unités, 13 ms (p95 20), 135 Ko/s.
  Affichage navigateur au-delà de 2 900 unités : mesuré le 21/12 SANS GPU (Chromium sans écran, rendu logiciel, serveur et navigateur sur la
  même machine partagée) : serveur seul (bench) 4 000 monstres = 4 515 unités, 8,2 ms/pas (p95 15), 97 Ko/s compressé ; 6 000 = 5 955 unités, 9,5 ms/pas, 132 Ko/s.
  Coût JavaScript par image (mise à jour + envoi du rendu) à 1 280 x 800 : 720 unités 8-9 ms (p95 11-14) -> ~4 700 unités 12-14 ms (p95 18-19, un pic à 45).
  Budget 16,7 ms à 60 i/s : tient en moyenne, pas en p95 sur cette machine ; images/s réelles AVEC GPU toujours non mesurées.
- PARAMÈTRES DE PARTIE (15/12/2026) : réglés au salon (volet « Paramètres de partie » sous le choix de carte, `client/src/params.js`,
  réglages rapides Détendu / Normal / Difficile) ; message `{"t":"params","values":{…}}` -> `World.set_params` (salon, joueur assis,
  bornes `PARAM_LIMITS`, relance la partie), valeurs et bornes dans `hello.params`. Champs de `Settings` : `monster_hp`, `monster_dps`,
  `monster_speed` (défaut 0,6), `troop_speed` (0,8, héros compris), `ai_gold`, `ai_hp` (IA seulement : or gagné x, dégâts reçus / x ;
  `_gold_mult`, bonus dans le calcul des dégâts), `difficulty` (taille des vagues). `units.KIND_STATS` est BRUT ; la partie lit sa
  copie réglée `World.ks` (`tuned_stats`) : ne jamais lire `KIND_STATS` dans sim.py. Les variables d'environnement (MONSTER_*_MULT,
  *_SPEED_MULT, AI_GOLD_MULT, AI_HP_MULT) ne sont plus que les valeurs par défaut. Banc (1 graine, IA seule) : l'or seul ne change
  rien (défaite vague 4 jusqu'à x5, l'or s'accumule : plafond de 10 régiments) ; monstres 1,5 / 1,2 -> vague 12 ; PV IA x3 -> vague 12
  mais x4 -> défaite vague 8 (bruit ?). Équilibre à régler en jouant. Vérifié dans le navigateur : volet, réglage rapide, relance.
- ELFES ET ARMÉE MODERNE (15/12/2026) : types 19-23 (Sentinelles, Gardes-lames, Veilleurs, Arcanistes, Chevaucheurs de cerf) et 24-28
  (Pistoliers, Mitrailleurs légers / lourds, Grenadiers, Chars), factions `elfes` et `moderne` (`sim.FACTIONS`) ; stats issues de la fiche
  (artefact « Fiche des unités », docs/UNITES.md) : `UnitDef.zone` = dégâts de zone des tirs (mage, arcaniste, grenadier). Portées > 128 px :
  `_nearest_in_reach(..., rings)` lit plus de cases (la portée des arquebusiers est 450). Actifs : premiers jets (`content/abilities.py`),
  mécaniques nouvelles (tir ciblé, zone au sol, soin) à venir. Sprites : planches existantes REPEINTES (`PAINTS`, `repaint` dans atlas.js :
  elfes = tons pastel + vert pâle, moderne = kaki ; la bande d'équipe est exclue) + char dessiné par `tools/build_tank.py`. Atlas
  3 072 x ~3 500 px (4 grandes planches par ligne). Types client 100 / 101 = sprites des héros Taiko / Gambler (ils étaient 19 / 20).
  Sprites volontairement en pixel art uniquement (pas de packs vectoriels). Aspect en jeu PAS vérifié.
- QUATRE FACTIONS DE PLUS (15/12/2026) : `orcs` (Horde orque, types 29-33), `undead` (Légions des morts, 34-38), `empire`
  (Empire du Soleil, 39-43), `steppes` (Clans des steppes, 44-48) : `UnitDef` dans units.py, actifs dans abilities.py,
  `sim.FACTIONS`, `models.Faction`, tableaux du client (`KIND_NAMES` / `KIND_PLURAL` / `KIND_SCALE`, `ALIAS`, `RANGED` / `MAGES`
  dans atlas.js, voix de mort, icônes, cartes de faction). Stats et mécaniques manquantes : docs/UNITES.md § 4 bis (les
  identités — rage des orcs, relève des morts, tortue de l'empire, tir en mouvement des steppes — sont à coder). Sprites
  dessinés par `tools/build_orcs.py` (préfixe `Horde*`, pas `Orc*` : `OrcShaman.png` est le chaman gobelin du bestiaire) et
  `tools/build_factions.py` ; atlas 3 072 x 3 776 (les petites planches sont triées par hauteur pour rester sous 4 096).
  Pas encore de vraie partie jouée avec ces factions. Corrigé ensuite (docs/HANDOVER_FACTIONS.md) : `RecruitMsg.kind` borné
  à 11 (recruter un type >= 12 était ignoré), faction choisie au salon = armée de départ de cette faction (`set_faction`
  relance la partie pas commencée), tables client `SIGIL` et `BLOOD` (une entrée par type, testées dans kinds.test.mjs).
- Défauts connus : la horde suit encore des couloirs (ceux entre les rochers, par nature) et quelques filets le
  long des bords ; une ligne mince (1 rang) cède quand un soldat meurt ; le centre (commandants 1 et 2) prend
  l'essentiel de la pression et s'effondre vers 80-90 s au banc ; une mine lointaine tombe en quelques secondes sans escorte (voulu, à équilibrer).
- **Plan détaillé des étapes suivantes, questions ouvertes et passage de relais : [docs/ROADMAP.md](docs/ROADMAP.md).**
- **Dernier passage de relais (17/12, effets spéciaux, sons, lisibilité) : [docs/HANDOVER_EFFETS.md](docs/HANDOVER_EFFETS.md).**
- DIAGNOSTIC ET DUELS (17/12, soir) : `python -m tools.diag` (partie IA, CSV par commandant toutes les 5 s dans
  `server/data/diag/`, bilan par vague : déroutes par cause, anéantis, fuites par type via `World.leak_kinds`, temps où
  l'IA voulait racheter mais était bloquée par le plafond / l'or) et `python -m tools.duel` (un régiment contre un paquet
  de monstres de même valeur en or, sans IA ni héros ; matrice type x monstre, CSV dans `server/data/duel/`). Les deux
  tournent en priorité basse. Constat : la défaite de l'IA vient des CHAUVES-SOURIS seules (vague de volants) et de la
  pauvreté des flancs, jamais du plafond ni de la panique (détail : docs/PLAN.md § 2).
- SUITES DU DIAGNOSTIC (17/12, soir, décidé avec l'utilisateur) :
  VOLANTS = HARCÈLEMENT de l'arrière, plus la force de frappe : plus de vague de volants, aucun avant la vague 6
  (`FLIER_FIRST`), puis 2 à 4 % d'une vague (`FLIER_SHARE`), jamais dans une nuée ; chauve-souris 150 PV, 10 dps,
  8 or, 4 PV de QG (avant 30 / 5 / 2 / 2) ; elles visent le régiment de TIREURS en ligne le plus proche
  (`World._flier_goals`), à défaut le régiment le plus proche, à défaut le QG. Client : sprite x 1,2.
  MONSTRES COINCÉS : la poussée de foule d'un monstre due aux SOLDATS est plafonnée à `SOLDIER_REPEL` (0,8) x sa
  vitesse (celle due aux autres monstres reste entière) : un traînard seul devant un régiment dense n'est plus tenu hors
  de portée (duels : plus aucun « C », équilibre proche d'avant).
  CARTES : `maps.DEFAULT_MAP` = `grand-carrefour` ; `maps.TEST_MAP` = `classique`, toujours cachée (`hidden()`),
  irremplaçable ; `catalog()` donne `builtin`. Éditeur : « Enregistrer » principal, connexion au compte dans l'éditeur,
  copie `<id>-perso` d'une carte du jeu, lien « ▶ Jouer sur cette carte » = `/?map=<id>` que le jeu applique au salon
  dès qu'on est assis (`applyPendingMap` dans main.js). Vérifié dans le navigateur (local, sans compte : message de
  connexion ; `?map=carrefour` choisi au salon). Diag IA graine 1 : classique vague 6 -> 11 ; Grand carrefour : vague 4
  (percée d'orcs, plus aucune chauve-souris).
- ÉCONOMIE ET CÔTÉS (17/12, nuit) : diag = les flancs ne rachetaient pas faute d'or (pas un bug de décision : ~60 or/min,
  et l'IA ne bâtit une mine que si rien n'est vacant, et jamais au-delà de 900 px). REVENU DE BASE `BASE_INCOME` 2 or/s (0,5 depuis le 22/12)
  à chaque commandant pendant pause et vagues (x `ai_gold` pour une IA ; 0 dans les tests, conftest). CÔTÉ PRINCIPAL :
  chaque vague tire une arrivée (`next_focus`, jamais la même deux fois de suite, `focus_rng` à part pour ne rien
  changer aux autres tirages) d'où sortent `WAVE_FOCUS` 65 % des bouffées ; `game.focus` = {spawn, x, y, dir} annoncé
  pendant la pause (bandeau « surtout par le nord-ouest », barre du haut, anneau rouge sur la mini-carte). Tests
  `tests/test_focus.py`. Carte de l'utilisateur `grand-classic` réduite de moitié (8 000 x 8 000, secteurs face au nord).
  Diag IA graine 1 sur grand-classic : défaite vague 6 -> vague 10 atteinte à 40 min (QG 37 PV), or gagné des flancs
  ~2 000 -> 14 000 à 19 000. Vu dans le navigateur (17/12, nuit) : annonce « surtout par l'ouest » et anneau rouge.
- BÊTES SAUVAGES ET EFFETS CODEX (17/12, nuit, choisis par l'utilisateur sur planches d'aperçu) :
  RAT = vrai rat (PunyMonsters de Shade, CC0, `BeastRat.png` ; la gelée reste pour la gelée mère, `KINDS[50]`).
  LOUP (type 49, id `warg` : `wolf` = chevaucheurs orques) et ARAIGNÉE (50) : monstres spéciaux de `wave_special`,
  dès les vagues 3 / 4, `BEAST_SHARE` 4 % / 6 % de la taille de base de la vague ; loup rapide (125), araignée fragile
  qui mord fort. PunyMonsters : 12 colonnes (0-1 repos, 2-5 marche, 6-9 bond, 10 éclair, 11 grimace), PAS de mort :
  `fall`. Tests `tests/test_beasts.py`. Client : `MONSTER_KINDS` (impacts.js) sert aussi à la mini-carte (le
  bestiaire 13-18 y était dessiné comme des soldats). EFFETS : 18 effets de pixel-vfx-codex (MIT, 888wing) cuits par
  `tools/build_vfxcodex.mjs <clone>` en vue 2.5D -> `cdx-*.png`, entrées `cdx/*` (frappe céleste, tourbillon,
  téléportation, onde du Taiko, compétences de troupe, régénération, soin, cartes du tarot, impacts des mages /
  grenades / obus / gel / acide, retour du héros, relève, mort de boss, niveau, victoire) ; ZONE DE VISÉE animée
  (`vfx.aimSprite`, cercle rouge étiré x 2 en hauteur car dessiné en 3/4). 19 effets pixelfx remplacés retirés
  (`build_pixelfx.mjs`) : mémoire vidéo des effets ~60 Mo. Licence : `client/public/vfx/LICENSE-pixel-vfx-codex.txt`.
  Vu dans le navigateur (Carrefour, zoom 0,4 à 3) : les 18 effets posés à la main, la zone de visée, rats / loups /
  araignées dans la mêlée (loups et araignées affichés en changeant le type côté client : les vraies vagues 3-4 pas vues).

- TORTUE ET IDENTITÉS (17/12/2026 ; tests `tests/test_identities.py`) : les premières identités (rage, tir parthe, flancs, alignement) sont remplacées
  par les règles du 23/12 (`content/factions/<faction>.py`, paragraphes plus bas) ; `_morale_factor()` = `f_morale` seul. Reste d'alors : TORTUE = 5e
  formation (`TESTUDO` = 4, `FORM_TAKEN`, `FORM_SHOT_FRONT`, `FORM_SHOT_BACK`, `_guard_mult` sur les coups des monstres ; disposition = la ligne) pour
  légionnaires et prétoriens (`TESTUDO_FORMS`) ; formation sur 3 bits (3-5) dans l'octet d'état ; client : bouton « Tortue », action `formation5` = touche
  physique G. Pas fait : IA qui passe en tortue.

- CONSTRUCTION C1 (17/12/2026, docs/PLAN.md § 5 ; depuis le 22/12 seuls les OUVRIERS bâtissent, plus de caserne d'office, plusieurs
  casernes par type : voir plus bas) : `content/buildings.py` (`BuildingDef` : coût, durée, PV, rayon ; pour
  l'instant la CASERNE seule, remplacé le 23/12 par des modèles à niveaux : voir CASERNES À NIVEAUX) ; constantes `BUILD_R` 900 (rayon autour du QG), `BUILD_NEAR`
  350 (autour d'un de ses bâtiments terminés), `BUILD_GAP`, `MAX_BUILDINGS` 96. sim.py : tableaux `b_type` (-1 = libre),
  `b_owner`, `b_kind`, `b_x`, `b_y`, `b_hp`, `b_prog`, `b_stall` ; `can_build` (raison du refus, en français), `construct`
  (message `{"t":"construct","b","x","y","kind"}`), `_update_buildings` (or prélevé au fil du chantier : arrêté faute d'or,
  PV qui montent avec l'avancement depuis 10 %), monstres libres qui frappent un bâtiment à portée (`_building_targets`,
  `_hit_buildings`, comme les mines), état commun `buildings_state` toutes les 0,5 s. Casernes de l'ARMÉE DE DÉPART bâties
  d'office à l'anneau d'avant ; recruter / compléter exige la caserne du type (une recrue attend la fin du chantier :
  `me.waiting`, devenu `me.barracks` le 22/12) ; IA : `_ai_barracks` rebâtit ce qui lui manque. `hello` : `buildings`, `build_r`, `build_near`, `build_gap`,
  `musters` (remplace `barracks`). Client : `src/buildings.js` (pur, testé : `placeProblem` = jumeau approché de
  `can_build`), `decor.buildingSprite` ; clic sur le château = liste « Construire » (types sans caserne), fantôme vert / rouge
  + bulle (raison du refus) + cercles de la zone constructible, clic = poser, clic droit / Échap = annuler ; barres
  d'avancement (orange si arrêté) et de PV ; carte de recrutement grisée sans caserne. Tests : `tests/test_buildings.py`,
  `client/test/buildings.test.mjs`. Vérifié dans le navigateur (Royaume : caserne de cavaliers posée, chantier qui avance,
  or prélevé). PAS vu : rebâtir à la main après destruction.
- TOURS C2 (17/12/2026) : `BuildingDef.limit / reach / damage / period` ; Tour (300 or, 25 s, 1 500 PV, portée 320, 66 dégâts
  toutes les 1,2 s, volants compris, 6 par commandant). `World._update_towers` (appelé dans `step` avant les dégâts) : dégâts
  par `spell_dmg` / `spell_by`, donc or et XP au commandant de la tour ; tir visible dans le bloc de tirs avec tireur
  `TOWER_SHOT` (0xFFFF) - place du bâtiment (jamais une unité : le client cherche le bâtiment, `towerShot` dans main.js).
  IA riche : `AI_TOWERS` 2 tours devant son secteur (`_ai_tower`). Client : tour de garde haute de `Tower.png` + fanion à la
  couleur du commandant (`decor.buildingSprite`), bouton « Tour n/6 » dans la liste du château, cercle de portée pendant le
  placement. Vérifié dans le navigateur : deux tours bâties, tirs reçus des deux. Vu aussi : à la vague 2 (nord, joueur seul),
  les 4 casernes du joueur détruites (recrutement coupé) : équilibre à revoir.
- PALISSADES C3 (17/12/2026) : `BuildingDef.wall` ; Palissade (20 or, 4 s, 600 PV par tronçon de 32 px, 200 par commandant).
  `World.construct_wall(owner, b, ax, ay, bx, by)` (message `construct` + `x2`, `y2`) découpe le tracé en tronçons jointifs
  (`WALL_MAX_SEGS` 40, orientation `b_ang`, 10e valeur du message `buildings` en degrés) ; `can_build` n'exige pas d'écart entre
  palissades. `_update_walls` (refait quand `b_version` change) : tronçons TERMINÉS dans `wall_occ` (OU-é avec la grille
  d'occupation des soldats dans le mouvement : les monstres au sol les longent) et `PALISADE_COST` dans `self.cost` (carte de
  flux, cartes sans chemins). Volants et soldats passent. `_building_targets` lit une grille de 32 px (5 x 5 cases).
  `MAX_BUILDINGS` 1 024. Client : `wallPlan` / `wallPreview` (buildings.js, testés), tracé au glisser (Maj = continuer),
  tronçons vert / rouge + bulle, pieux dessinés (`palisadeSprite`, decor.js). Vérifié dans le navigateur : tracé, refus
  partiels annoncés, pieux à l'écran. PAS vu : la horde contre une palissade en vraie partie.
- ATELIER ET RECHERCHES C4 (18/12/2026) : Atelier (400 or, 40 s, 2 000 PV, un par commandant, `BuildingDef.research`) ;
  `content/research.py` (`ResearchDef` : coût, durée, effet `stat` x `mult` sur un `group` de types, prérequis ; numéro =
  position, protocole). Effets : `atk` / `taken` (groupes `all`, `melee` = mêlée + tanks, `ranged` = tireurs sans zone,
  `zone` = tireurs à dégâts de zone ; `sim.RES_GROUPS`), `bld`, `tower`, `mine`. Une recherche à la fois, payée au fil de
  l'avancement (`World.research(owner, i)`, -1 = abandonner ; `can_research` donne la raison d'un refus ; `_update_research`
  après les chantiers : arrêt faute d'or = 1, sans atelier terminé = 2, avancement gardé). Tables `res_atk` / `res_taken`
  [commandant, type], `res_bld`, `res_tower`, `res_mine` lues dans `step` (dégâts, zone, tours, bâtiments frappés, mines) ;
  à 1 tant qu'aucune recherche n'est faite. Message `{"t":"research","r"}`, `me.research` {cur, prog %, stall, done, shop},
  `hello.research`. IA : `_ai_research` (atelier derrière le QG dès `AI_WORKSHOP_AT`, recherches dès `AI_RESEARCH_AT` dans
  l'ordre `AI_RESEARCH`). Client : `src/research.js` (pur, testé), liste « Recherches » (depuis le 22/12 : en choisissant l'atelier),
  atelier = bâtisse de `Barracks.png` + marteau. Tests `tests/test_research.py`, `client/test/research.test.mjs`. Vérifié dans
  le navigateur (Grand carrefour, 1280 x 800) : atelier posé puis terminé, Maçonnerie lancée, avancée et finie (message du
  fil), prérequis grisés, arrêt faute d'or affiché. PAS vu : l'effet des recherches ressenti en partie, l'abandon par le bouton.

- ALERTES (21/12/2026, client seul) : `src/alerts.js` (pur, testé : `test/alerts.test.mjs`) détecte « on m'attaque » par DIFFÉRENCES entre deux
  états (aucun message serveur) : régiment qui perd des soldats, bâtiment (palissades exclues) qui perd >= 3 % de PV ou disparaît,
  mine touchée / perdue, QG touché. Limitées : 10 s par catégorie et par coin de 700 px (graves : 3 s). Effets : cercle rouge qui
  s'étend sur la mini-carte 3,5 s (`minimap.draw(..., pings)`), bip (`Sound.alert`, 2 bips ; grave = 3 plus bas), ligne « ⚠ … » dans
  le fil, touche Retour arrière (`alertJump`, réglable) = la caméra va sur la dernière alerte. Vu dans le navigateur (vraie horde :
  « ⚠ Lanciers attaqués », touche) ; PAS écouté par un humain, cercle de la mini-carte non regardé de près.

- ORDRES CLASSIQUES (21/12/2026) : `World.order_stop(owner, regs, hold)` (message `{"t":"stop","regs","hold"}`) : « Arrêter » =
  le régiment s'immobilise sur place (marche et file abandonnées), « Tenir position » (`reg_hold`) = en plus, plus de recul
  parthe (`_update_kite`) jusqu'au prochain ordre. FILE D'ORDRES : `{"t":"line",…,"queue":true}` (Maj + clic droit, mini-carte
  comprise) -> `order_line(..., queue=True)` : un régiment en marche garde son objectif et le nouveau va dans `reg_queue`
  (`MAX_QUEUE` 8 ; pris par `_march` à l'arrivée) ; un régiment arrêté obéit tout de suite ; un ordre sans Maj vide la file.
  Client : boutons « Arrêter » / « Tenir » dans l'en-tête « Ordres » (`#halts`), touches Maj+S / Maj+H (actions `orderStop`,
  `orderHold`). Tests `tests/test_orders.py`. PAS vu dans le navigateur ; PAS fait : aperçu (fantômes) des ordres en file.

- ATTAQUES DE ZONE DES BOSS (21/12/2026, docs/PLAN.md § 7 V2) : `content/bossattacks.py` (pur) = `BossAttack` (forme circle / ring /
  line / cone, délai `warn` >= 2,5 s, dégâts = part des PV max des soldats touchés, +3 % par vague, plafond 90 %, cadence, portée de
  déclenchement) et `ATTACKS` par type de boss ; `World._update_bosses` : un boss vivant avec un soldat à portée annonce l'attaque
  (message commun `{"t":"aoe"}` par `emit_fx`), forme FIGÉE à l'annonce, dégâts `warn` s plus tard via `aoe_dmg` (ajoutés avant les
  armures). Client : `src/bossaoe.js` (pur) + `drawBossAoes`. Mère-Gelée : Éclaboussure ; Seigneur de guerre : Ruée (ligne,
  `dash=True` : à la chute le boss FONCE sur toute la ligne à `DASH_SPEED` 1 100 px/s, `_boss_dashes`, arrêté par un obstacle ou le
  bord de la carte), Onde de choc (anneau, centre sûr : la mêlée au contact du boss ne craint rien),
  Marque du chef (`chase` : cercle qui SUIT un régiment à 200 px/s ; message `aoe.mark`, positions dans `game.marks`, le client les
  lisse : `bossaoe.setMarks` / `glide`). MESURE D'ESQUIVE : `python -m tools.bossdodge [--wave N] [--kinds sword,knight,warden]`
  (un régiment seul contre une attaque, mêlée du boss coupée : perte si on reste / si on lance sa défense / si on esquive
  tout de suite ou après 1 s de réaction ; pour la marque : un voisin collé, le marqué s'en éloigne ou non). Réglages issus
  de cette mesure (régiment d'épéistes 48 x 144 px marchant à 45 px/s, cavaliers 73, gardiens 29) : Éclaboussure rayon 120 /
  5 s, Ruée largeur 100 / 4 s, Onde 140-320 / 4,5 s, Marque rayon 160 / 5 s ; dégâts x (1 + 0,015 par vague). Vague 18 : on
  reste = 44-56 % des PV perdus, esquive à 1 s de réaction = 0-8 % (épéistes, cavaliers), gardiens (lents) = à encaisser
  (défense : 15-20 %) ; marque : le marqué perd 50 % (vague 18) ou 66 % (vague 45) quoi qu'il fasse, son voisin 0 % s'il
  l'éloigne. Pas encore : nouveaux boss, mini-boss ; équilibrage JAMAIS joué en vraie partie.
- NIVEAU DE COMPTE (21/12/2026, docs/PLAN.md § 7) : `app/progression.py` (pur) : chaque vague tenue rapporte `10 + 3n + n²/4` XP de
  compte (CRESCENDO : plus on va loin, plus ça rapporte), partie gagnée +25 % ; niveau = `80 x (n-1)^1,7` XP, 100 niveaux.
  Colonne `xp` (migration au démarrage), profil `level / xp / xp_level / xp_next`, `gain` à la fin de la partie ; client : barre
  d'XP dans le panneau de compte, ligne « Compte : +N XP » dans le fil. RIEN n'est encore verrouillé par le niveau (héros et
  factions à inventer d'abord). Prévu : parties jusqu'à la vague 100, mini-boss toutes les 3 vagues, boss toutes les 9, boss
  final, attaques de boss avec indicateurs de zone (PLAN § 7).

- PLATEAUX ET POURSUITE (22/12/2026) : `plateaus` dans le JSON d'une carte (`maps.Plateau` : rectangle + rampes, multiples de `CLIFF`
  64 px) ; falaises = murs de `World.blocked` (`MapDef.walls`), grilles `cliff` / `ramp` / `high`. En haut (`_on_high`, une rampe ne
  compte pas) : portée des tireurs et tours x `HIGH_REACH` 1,25, tirs d'en bas x `HIGH_COVER` 0,7. POURSUITE : un monstre touché est
  « en colère » 40 s (`_anger`, `m_angry`, `m_high` = le tireur est en hauteur) et descend une carte des distances à pied
  (`_chase_steer`, `_chase_map`, toutes les 10 pas, jusqu'à `CHASE_R` 2 400 px) : vers les tireurs EN HAUTEUR d'abord, même si une
  autre ligne est plus proche ; palissades = `CHASE_WALL` (elles ne protègent pas). `AGGRO_R` 240 -> 360. Soldats : `_around_cliffs`
  (places rabattues au bord, traînards guidés par la rampe, bloc ralenti `STRAGGLE_SLOW`), `_march` glisse le long des falaises,
  ordre sur une falaise = au bord, en haut (`_off_cliff`, jumeau `plateau.js offCliff`). Client : `src/plateau.js` (pur, testé), falaises
  et escaliers de PunyWorld x 4 (`decor.js`), mini-carte, ⛰ sur la carte d'un régiment en hauteur, outil Plateau (P) de l'éditeur (une
  rampe par côté). 4 plateaux sur `grand-carrefour`. Correctifs au passage : portée du Cracheur (160) enfin respectée, plantage quand un
  boss meurt avant sa 1re attaque. Tests `tests/test_plateaus.py`, `client/test/plateau.test.mjs`. Mesures : 8,4 ms/pas (p95 10,2) à 4 000
  monstres ; 60 orcs au vrai réglage contre 30 archers sur un plateau : il en reste 6 / 0 / 0 / 15 selon le plateau. Vu dans le navigateur :
  montée, horde qui prend la rampe et déloge les archers en vague 1. Équilibre à jouer.
- L'IA SUR LES PLATEAUX (22/12/2026) : `_plateau_posts` choisit dans le secteur de chaque commandant IA le plateau d'où ses
  tireurs (type `guard` de la faction) couvrent le plus de route de la horde (< `AI_HIGH_RANGE` du QG, au moins `AI_HIGH_MIN` px),
  et y met une GARNISON (rang de poste `POST_HIGH`) : tireurs au bord + mêlée en haut de la rampe, À LA PLACE de la réserve. Elle ne
  bouche pas les brèches ; perdue, elle n'est rachetée qu'à la vague suivante (`_ai_garrison`). Orcs et steppes (portée < 190) : jamais
  sur Grand carrefour, la route est trop loin. `AI_HIGH=0` la coupe (comparaisons). Jamais de survivants reformés ni de
  mêlée au poste des tireurs ; plateau sans rampe accessible = réserve habituelle ; calcul gardé en mémoire par carte. Mesures aux
  réglages du jeu, 15 graines avec / sans : durée tenue 633 / 570 s, 10 meilleures et 5 moins bonnes, mais une seule partie (1 453 s
  contre 725) fait l'essentiel de l'écart = à peu près NEUTRE ; garnison EN PLUS de la réserve : moins bon. Vu dans le
  navigateur : archers en poste, gardiens en marche. Double-clic (`doubleClicker`, selection.js) : un 3e clic rapide n'annule plus la
  sélection élargie (cause de l'échec de l'e2e, étape 5).

- OUVRIERS (22/12/2026, docs/PLAN.md § 8) : UNE unité par faction (types 51-58, `WORKER_KINDS`, rôle "worker"), à la fois récolteur et
  bâtisseur ; règles et réglages dans `content/workers.py`, `World._update_workers`. Dans la simulation : `team == 2`, `reg == -1`, tableaux
  `w_*` ; pas un soldat (ni ligne, ni collision, ni densité), mais une proie pour la horde (aggro, carte de flux). Anim 3 = porte de l'or.
  RÉCOLTE : gisements (`deposits` : [x, y, or/s pour `ORE_TEAM` 4 ouvriers]) communs, inépuisables, `MINE_SLOTS` 8 à la fois ; la charge est
  calculée d'après le trajet, l'or n'est crédité qu'AU QG (tué en route = perdu). 4 gisements à l'abri par carte, les autres plus loin et plus riches.
  Maj + clic droit sur un gisement ou le sol = après les chantiers prévus ; reprendre un tronçon = reprendre toute la palissade.
  Départ : `START_WORKERS` 5 par commandant, déjà à la récolte (~2,5 or/s) ; `BASE_INCOME` 2 -> 0,5. Former : 50 or, 12 s, 16 au plus (`train`).
  CHANTIER : `construct(owner, b, x, y, kind, workers, queue)` exige des ouvriers ; il ne monte que si l'un d'eux y travaille ; `order_workers(…, "stop")`
  = PAUSE (avancement gardé, `b_stall` 0 avance / 1 plus d'or / 2 personne) ; à n ouvriers : vitesse x (n + 2) / 3 ; `scrap` = abandonner, 75 % rendus ;
  fini, l'ouvrier retourne à son gisement. Maj = chantiers à la suite ; une palissade se partage entre les bâtisseurs.
  CASERNES : aucune au départ (`PREBUILT=1` dans les tests), autant qu'on veut par type, une FILE CHACUNE (`b_queue[b]`, `b_reg[b]`) : deux casernes = deux
  régiments à la fois. Tout régiment sort en `REG_TIME` 30 s, quel que soit son effectif.
  Messages : `work {do: mine|build|move|stop, u, id|x,y, queue}`, `train {n}`, `scrap {b}`, `construct {…, u, queue}`, `recruit {kind, b?}`, `cancel_recruit {b, i}` ;
  `me.workers`, `me.train`, `me.barracks` ; plus de message `mines` ni `build`. IA : `_ai_workers`, `_ai_barracks` (un chantier à la fois).
  Client : `src/workers.js` (pur, testé) ; `crew` = ouvriers choisis (jamais avec des régiments ; dans un rectangle, l'armée passe d'abord) ; clic droit =
  gisement / chantier / sol ; N = ouvrier sans travail suivant ; panneau de droite selon la sélection (`updateContext` : construction, bâtiment, château,
  gisement, ordres). Sprites : `tools/build_workers.py`. Tests : `tests/test_workers.py`, `test_map_ore.py`, `client/test/workers.test.mjs`, e2e.

- CASERNES À NIVEAUX (23/12/2026, docs/PLAN.md § 9) : `content/halls.py` : 16 MODÈLES de caserne (2 par faction, `HallDef.tiers` = unité débloquée à
  T1, T2, T3 ; numéro = position = ligne de `Halls.png`, ne jamais le changer). Le bâtiment reste `BARRACKS` (rayon 56) ; `b_hall[b]` = modèle (remplace
  `b_kind`), `b_tier[b]`, `b_up[b]` = s d'amélioration écoulées (-1 = aucune). `sim.HALL_OF[type]` = (modèle, niveau) ; `barracks_of(owner, type)` = caserne
  terminée du bon niveau. `upgrade` / `cancel_upgrade` (`TIER_COST` 200 / 350 or, `TIER_TIME` 30 / 45 s) : payée d'un coup, rendue si annulée ou détruite, sans
  ouvrier ; la caserne ne commence plus de régiment pendant ce temps (celui qui sort finit) ; niveau propre à CHAQUE caserne. Messages :
  `{"t":"upgrade","b","cancel"?}`, `construct.kind` = MODÈLE, `buildings` : 8e valeur = modèle, 11e = niveau, 12e = amélioration % ; `me.barracks` =
  [bâtiment, modèle, file de types, reste à sortir, bloquée, type qui sort] ; `hello.halls`, `hello.tiers`. IA : `_ai_kind` (remplaçant débloqué de la même
  catégorie en attendant ; `reg_want` garde le type d'origine du poste, racheté à la mort du remplaçant), `_ai_todo` (postes pas encore servis), `_ai_barracks`
  (bâtit puis améliore ce que son armée demande, jamais la caserne dont une brèche a besoin). Banc IA : même ordre qu'avant (défaite aux vagues 2-4). Tests : casernes au niveau maximal (`PREBUILT=1`) ; `tests/test_halls.py`.
  Client : `recruit.js`, `bldpanel.js` (`troops` : toutes les troupes montrées d'avance, grisées ; `upgrade`), `renderTroops`. Sprites : `tools/build_halls.py`
  + `tools/halls_<faction>.py` -> `Halls.png` / `HallsAlt.png` (cases de 72 px, dessinées x 2, `decor.js`). « Serrez les rangs » SUPPRIMÉ : une compétence par
  type, aucune pour un mixte (peut-être un jour le sort principal d'UNE troupe). Les unités de chaque faction restent à revoir (changer un `tiers` suffit).

- RÉVISION DES FACTIONS (23/12/2026) : plan validé avec l'utilisateur dans **docs/FACTIONS.md** (une boucle de jeu par
  faction ; une fiche validée AVANT de coder chaque faction ; pilote = nains ; sept autres fiches PROPOSÉES dans
  docs/FICHES_FACTIONS.md, validées le 23/12). Étape 1 faite : toute faction touche les
  volants dès le niveau 1 d'une caserne (`halls.validate`) ; type 59 « Archers squelettes » (Crypte T1, nécromanciens T2,
  goules T3, garde IA des morts-vivants) ; `ROSTER_MAX` 6.
- SOCLE DES FACTIONS (23/12/2026 ; mode d'emploi : docs/FACTIONS.md § « Le socle » ; tests `tests/test_faction_rules.py`) : TIR EN MARCHE : un tireur dont
  le régiment marche fait x 0,5 dégâts et tire deux fois moins souvent (`UnitDef.march_fire` ; 1 = steppes, mitrailleurs légers ; 0 = armes lourdes ;
  `World._fire_factor`) ; héros et recul parthe inchangés. JAUGES : `content/gauges.py` (seuils, couleurs, multiplicateurs par cran), `reg_gauge` / `reg_cran`,
  `game.gauges` = {régiment: [valeur, numéro de jauge]}. RÈGLES : une classe par faction dans `content/factions/` (`FactionRules` : `update`, `kills`,
  `ability`, `ai_aim`, `ai`, `state`…), `World.rules`, facteurs `f_*` par régiment remis à 1 à chaque pas. Types 63-72 réservés (ébauches, images
  provisoires). Une nouvelle règle de faction va LÀ, pas dans sim.py.
- NAINS (23/12/2026, étape 2 ; fiche docs/FACTIONS.md ; tests `tests/test_dwarves.py`) : ENRACINEMENT (jauge `root` de gauges.py, `reg_gauge` = s
  sans marcher, `reg_cran` 0-3, `content/factions/nains.py`) : reçus x 0,75, puis dégâts x 1,25 et portée x 1,15, puis moral perdu x 0,5.
  Types 60 Marteliers, 61 Ingénieurs, 62 Canons (`UnitDef.root_min`, `min_reach`, `spread` = écart entre pièces). COMPÉTENCES
  INSTANTANÉES (`TroopAbility.instant` : `spend` dépense les crans, `zone`, `cone`, `salvo`, `wall`, `knock`, `slow`) dans
  `_instant_ability` ; ne coûtent rien si personne n'est touché ; `range` > 0 = visée (message `ability` + `x`, `y`, le régiment prêt le plus
  proche répond). Barricade = bâtiment 4 (`BuildingDef.life` 45 s, jamais bâti par un ouvrier, `WALLS`). Messages : `game.gauges`,
  `hello.gauges`, `hello.spreads`. Client : `gaugeView` (regbadge.js ; trois cases sur l'étiquette et la carte), `aimAbil` / `drawAbilityAim`,
  `abilityShape` (gamefx.js, zone touchée au sol), `gapOf` / `setSpreads` (formations.js). Sprites : `tools/build_dwarves.py`. Vu dans Chromium (partie locale, orcs posés à la main) : jauge,
  barricade, coup de tonnerre, onde de choc, canons. PAS vu : vraie partie jouée ; PAS écouté : sons. Valeurs = premiers jets.
- STEPPES (23/12/2026 ; fiche docs/FICHES_FACTIONS.md § 5 ; `content/factions/steppes.py`, tests `tests/test_steppes.py`) : ÉLAN (jauge `momentum`,
  0-100, suit le déplacement RÉEL : pleine en 6 s, vide en 8 s d'arrêt) : 0 = reçus x 1,25 ; 50 = reçus x 0,7 ; 100 = dégâts x 1,35. Tir parthe et
  flancs ont quitté sim.py pour cette règle ; TOUS les tireurs steppes reculent. HARCELER (message `harass {regs,x,y}`, `World.order_harass`,
  Maj+G) : anneau de points praticables, cap choisi parmi 24 (`_steer`), demi-tour si l'anneau est coupé ; tout autre ordre l'annule (crochet
  `ordered`). Compétences : flèches barbelées, tir et fuite, FUITE FEINTE (appât 10 s, un monstre bloqué renonce), charge du khan (dépense l'élan,
  x 1 à x 3), bourrasque, lasso (type 71). Crochets neufs de `FactionRules` : `ordered`, `aim_monsters`, `steer_monsters`, `strike`. Messages :
  `game.harass / baited / barbed`, `hello.harass`. Client : `src/factions/steppes.js` (pur, testé), `drawSteppes`, `drawHarass`. IA : ses tireurs
  harcèlent la tête de la horde (4 steppes, graines 1 / 2 : 297 / 350 s -> 638 / 786 s). Sprites montés : `tools/build_steppes.py` (4 planches
  branchées, `rider` dans atlas.js). Vu dans Chromium (monstres posés à la main) ; PAS vu : vraie partie ; PAS écouté : sons. À régler : Harceler ne perd
  personne contre la mêlée au sol (contre : cracheurs) ; mêlée à l'arrêt faible.
- HORDE ORQUE (23/12/2026 ; fiche docs/FICHES_FACTIONS.md § 6 ; tests `tests/test_orcs.py`, `client/test/orcs.test.mjs`) : FUREUR (jauge `fury`,
  `content/factions/orcs.py`) REMPLACE la rage : +1,5/s au combat (frapper, même de loin, ou être frappé), +1 par tué partagé comme l'or, 4/s au plus ;
  après 5 s de calme -5/s. Paliers 0 / 25 / 60 / 100 : dégâts x 0,85 / 1,1 / 1,35 / 1,7, vitesse x 1 / 1,05 / 1,15 / 1,25, moral perdu x 1,2 / 1 / 0,5 / 0,25.
  Type 72 Tambours (Hutte T2, chamans en T3) : à < 300 px la fureur baisse 3 fois moins vite. Compétences `rule="orcs"` : Cri de guerre (+25 à < 200 px),
  Hurlement (vitesse, fureur gardée 15 s), Fracas (x 1 à x 3 selon le palier, ne dépense rien), Roulement (montée x 2, 6 s), Saignée (visée : -15 % PV,
  + 1 palier ; `target_at`, jumeau `targetAt`). Réutilisable : crochet `FactionRules.fight(atk, struck)`, `World.ai_lead` (régiment mené par sa règle : ni
  brèche ni retour), `SUPPORT_KINDS` (jamais remplaçant). IA : loups en sortie une fois par vague, tambours en réserve entre les lignes. Client :
  `src/factions/orcs.js` (teinte, vapeur, battement), `game.fury` (1 tambour, 2 hurlement, 3 roulement = cadre de la jauge), `abilityShape` `ring`.
  Mesures : 0 -> 100 en ~28 s (brutes, vraie vague), IA seule 359 s tenues contre 314 (4 graines), règle ~0,09 ms/pas. Sprite `tools/build_drummer.py`
  branché (type client KINDS[70]). Vu dans Chromium (fureur et monstres posés à la main) ; PAS vu : vraie partie ; PAS écouté : sons. Un régiment seul et à froid est faible.
- MORTS-VIVANTS (23/12/2026 ; fiche docs/FICHES_FACTIONS.md § 7 ; `content/factions/undead.py`, tests `tests/test_undead.py`,
  `client/test/undead.test.mjs`) : ÉCONOMIE DES CADAVRES : tout ce qui meurt au sol (sauf volants, boss, héros) laisse un corps 30 s dans UN stock
  commun (`CORPSE_MAX` 800 places, `left` = 0 : libre) ; `spend` = chaque corps ne sert qu'une fois. Remplace la relève du 17/12 (retirée de sim.py).
  RELÈVE : nécromanciens seuls, 3 corps / 3 s, complètent un régiment de SQUELETTES entamé à < 420 px (50 % PV). COMPÉTENCES : Explosion (visée,
  70 par corps, 5 au plus par monstre ; les nouveaux morts attendent le lancer suivant), Festin, Mur d'os (10 corps, `BARRICADE`), Armure d'os (8 corps,
  absorbe 2 000 : crochet `FactionRules.hurt`), Sacrifice (10 squelettes -> 10 corps). IA : garde `AI_KEEP` 15 corps. Messages : privé `corpses`
  (différences ; liste entière toutes les 5 s), `game.bodies` (corps à portée), `game.bone` (% d'armure), `hello.corpse`. Client : `factions/undead.js`,
  cercles vert pâle (`drawCorpseRings`), « ☠ n » sur la carte, `boneWallSprite` (decor.js). Parties IA : vagues 6 / 4 / 6 (Royaume 6 / 5 / 5,
  nains 8 / 8 / 8, sans compétences 3 / 3 / 3). Vu dans Chromium (monstres posés à la main). PAS vu : vraie partie jouée ; PAS écouté : sons ; valeurs =
  premiers jets (Revenants faibles en duel).
- ELFES (23/12/2026 ; fiche docs/FICHES_FACTIONS.md § 4 ; tests `tests/test_elfes.py`, `client/test/elfes.test.mjs`) : MARQUE par monstre (`World.mark_t`,
  8 s, sans cumul, remise à zéro quand le numéro resservira ; `content/factions/elfes.py`) : elfes x 0,85 contre un non-marqué, alliés x 1,1 contre un
  marqué, Sentinelles x 1,5, charge des cerfs x 2. Les flèches des Veilleurs marquent ; EUX visent d'abord un monstre PAS marqué (mesuré : 25-35 marques
  tenues contre 0-7), les autres tireurs elfes un marqué. Compétences (`rule="elfes"`) : Désigner (visée), Tir de précision, Détonation (consomme les
  marques à 260 px), Danse des lames, Charge fantôme (`reg_pass`), Sève. Type 70 Gardiens de l'arbre (Salle des lames T3, soin ; l'IA n'en sort pas).
  Crochets NEUFS de `FactionRules` : `aim` (cibles des tireurs), `zone`, `shots` (dégâts selon la cible : `strike`, commun avec les steppes). Messages :
  `game.marked` (numéros en écarts, < 1 Ko/s ; absent = aucune marque), `{"t":"elf","heal"}`, `hello.elves`. Client : `src/factions/elfes.js` (pur),
  `drawElves` dans main.js. Sprite : `tools/build_treewarden.py`, `KINDS[71]`. Vu dans Chromium (orcs posés à la main) : marques, 6 compétences, Gardiens.
  Ligne avec Sentinelles ou Arcanistes plus forte que le Royaume au banc (Royaume sans compétences), partie IA à peu près neutre : à rééquilibrer.
  PAS vu : vraie partie jouée ; PAS écouté : sons. Valeurs = premiers jets.
- ARMÉE MODERNE (23/12/2026 ; fiche 1 de docs/FICHES_FACTIONS.md ; tests `tests/test_moderne.py`, `client/test/moderne.test.mjs`) : ESCOUADES à composition
  fixe (`content/squads.py` : `SQUADS`, `men_of(type)` ; le type PORTEUR = `reg_kind`, prix, effectif, compétence ; pas un mixte) : Fusiliers 64, Assaut 25,
  Appui 26, Tireurs d'élite 65, Mortiers 66, Chars 28 ; membres 27 grenadier, 63 sergent ; 24 pistolier retiré. Plafond 14 régiments (`FACTIONS[..]["max_regs"]`,
  `World.max_regs(owner)`, `hello.max_regs` par faction). MUNITIONS (jauge `ammo`, `factions/moderne.py`) : dépensées en tirant, 0 = muet ; plein en 8 s à
  l'arrêt à < 300 px du QG ou d'une caserne moderne ; aller-retour `supply {regs, auto?}` (Maj+R, « Auto » d'office), état `game.supply` {régiment: [étape,
  auto]} ; `reg_away` = l'IA ne le rappelle pas. Sergent vivant : munitions x 0,8, moral perdu x 0,7. `UnitDef.settle` (s d'immobilité avant de tirer), `burst`
  (tir par coups : crochets `aim_burst`, `burst`, `fire_step` de `FactionRules`), obus de 1,5 s (fx `modern_shell`). Compétences payées en munitions
  (`TroopAbility.ammo`) : frag, sweep, suppress, headshot, shelling, breakthrough. IA : ravitaillement sous 35 % (80 % en pause), jamais plus d'un tiers absent.
  Client : `src/factions/moderne.js`, `KINDS[72..74]`. Sprites originaux : `tools/build_modern_tank.py`, `build_modern_squads.py`. Mesures : IA seule encore en
  jeu vague 8 à 1 200 s (nains pareil, Royaume battu vague 3-4) ; une escouade isolée se débande en 3 à 14 s (duels). Vu dans Chromium (monstres posés à la
  main). PAS vu : vraie partie jouée ; PAS écouté : sons. Valeurs = premiers jets.
- EMPIRE ET ROYAUME (23/12/2026 ; fiches docs/FICHES_FACTIONS.md § 2-3 ; tests `tests/test_empire.py`, `test_royaume.py`) : EMPIRE
  (`factions/empire.py`) : jauge `tension` ; Discours (Crieurs, 68) +20, Répression (Commissaires, 67) +30, risque de révolte tiré à chaque usage
  (`risk`, affiché AVANT le clic) ; révolte annoncée 3 s, écrasée par une Répression, sinon le régiment passe à l'ennemi : `team` 1, type et stats de
  SOLDAT, `turned`, bit 7 du type (`impacts.js isRebel / isFoe`), ni or ni XP, 1 PV de QG. Pilums, Trait perforant. Alignement supprimé, cataphractaires retirés.
  ROYAUME (`factions/royaume.py`) : deux armes différentes côte à côte (64 px) ou l'une derrière l'autre (96 px) se LIENT (2 au plus) : bonus du voisin,
  moitié de ses compétences, -10 moral s'il tombe ; `game.links / bonds`, `hello.royaume` ; jumeau client `factions/royaume.js linksOf` (aperçu pendant le
  tracé ; `python -m tests.test_royaume` régénère `client/test/links.json`). Clercs (69), Prière. Départ resserré par paires. Réutilisable : crochets
  `start / cast / ai_kind`, facteurs `f_flank / f_cool`, `World.aid_reg`, `reg_steady`, `UnitDef.support` ; client `mapText`, `floatTexts`. Sprites :
  `tools/build_empire.py`, `build_royaume.py`, `KINDS[75..77]`. Mesure IA : Empire ~800 s, Royaume ~730 s (légionnaires 150 PV / 15 dps, balistes au
  départ). Vu dans Chromium (partie locale, monstres posés à la main). PAS vu : vraie partie jouée ; PAS écouté : sons.

## Étape 0 = prototype de MESURE
Objectif : prouver que « beaucoup d'unités » tient en navigateur avant d'investir. Résultats (PC de dev, 10/12/2026) :
- Serveur (`python -m tools.bench --seconds 120`) : ~2 860 unités, **4,5 ms par pas** en moyenne, p95 6,3 ms
  (budget 50 ms à 20 Hz). Pics isolés jusqu'à ~27-50 ms à surveiller (ramasse-miettes / système ?).
- Réseau : snapshots binaires par **différences** = 9 Ko bruts / 5,5 Ko compressés, soit **~55 Ko/s par client**
  (contre 182 Ko/s en envoyant toutes les positions) ; état complet 18 Ko à la connexion.
- Navigateur (panneau intégré VISIBLE, sinon le navigateur bride l'affichage) : jeu complet à 2 900 unités
  ≈ 167 images/s. Banc `bench.html` : 5 000 sprites = plafond de l'écran (165) pour PixiJS et Phaser 4 ;
  20 000 sprites = PixiJS 156 images/s (pire 5 % : 83), Phaser 118 (97). Rendu retenu : **PixiJS 8**.
- Vu à l'écran : la horde forme des files le long des obstacles au lieu d'une marée et passe par les trous de la
  ligne ; à reprendre (carte de flux plus lisse, poussée de foule plus forte, cible = ligne de front).

## Architecture
- `server/` : Python 3.12, FastAPI + WebSocket, **numpy** (tout est vectorisé : une propriété = un tableau),
  `tcod` (Dijkstra pour la carte de flux). État en mémoire, UN seul worker.
  - `app/sim.py` : simulation pure, **aucune I/O**, constantes en tête. Monstres = carte de flux vers le QG
    et les soldats en ligne (volants en ligne droite), mur des lignes (grille d'occupation) ; soldats = slots de formation de leur régiment ; voisinage par grille (9 cases) ;
    écartement de foule par gradient de densité ; moral / déroute / reformation ; encodage des snapshots.
  - `app/content/units.py` (étape H0, 11/12/2026) : registre des types d'unités (`UnitDef` : stats, prix, or,
    dégâts au QG, charge, moral, contres, rôle) ; construit les tableaux numpy lus par `sim.py` (`KIND_STATS`,
    `REG_COST`, `BONUS`…). Ajouter un type = un `UnitDef` à la FIN de `UNITS` (numéro = position, protocole).
    Tests : `tests/test_content.py`. Héros, sorts, talents iront dans `app/content/` (docs/HEROES_DESIGN.md).
  - `app/main.py` : WebSocket, boucle 20 Hz, snapshot tous les 2 pas (10/s) : keyframe aux nouveaux venus, deltas
    aux autres. `/health` renvoie le commit (la CI attend que le site serve le bon).
  - `app/seats.py` (pur) : jeton de SIÈGE par joueur ; après une coupure, son commandant lui reste réservé 60 s
    (régiments sur leurs derniers ordres, pas d'IA) ; même siège ouvert ailleurs = l'ancienne connexion est fermée
    (code 4000, le client ne se reconnecte pas).
  - `app/accounts.py` : comptes dans SQLite (`DATA_DIR`, volume Docker `/data` en ligne, `server/data` en local,
    ignoré par git) ; argon2 ; jeton de connexion (empreinte SHA-256 en base, 60 jours) ; `Limiter` (5 échecs par
    pseudo, 30 essais par adresse `X-Real-Ip`, 10 min) ; profil (`record_game` en fin de partie).
  - `tests/` : pytest (`test_sim.py` contient un décodeur de référence miroir du client ; `conftest.py` met la base
    des tests dans un dossier temporaire). `tools/bench.py` : mesure.
- RACCOURCIS (étape C1, 12/12/2026) : `client/src/keybinds.js` (pur, testé : `test/keybinds.test.mjs`). Touches
  liées au code PHYSIQUE (`e.code`, "Ctrl+KeyA"), 2 par action ; actions `mnemonic` (A = All, M = son, H) : le
  défaut suit la LETTRE du clavier du joueur (`navigator.keyboard.getLayoutMap`, sinon QWERTY) ; les autres
  (futurs sorts Q W E R, grille Z X C V) gardent leur place. On n'enregistre que les surcharges : invité =
  `localStorage['commandants.keybinds']`, compte = colonne `keybinds` (JSON, ajoutée au démarrage aux bases
  anciennes) via `GET /api/me` / `PUT /api/keybinds` (forme validée par `models.Keybinds`) ; un nouveau compte
  adopte les réglages de l'invité. Menu : section « Raccourcis clavier ». Caméra : flèches seules (ZQSD libéré).
- CAMÉRA (étape C2, 12/12/2026) : `client/src/camera.js` (pur, testé : `test/camera.test.mjs`) : défilement au bord
  (8 px, réglable au menu : activé + vitesse, `localStorage['commandants.camera']`), limites (la carte ne sort pas
  de l'écran au-delà de 160 px), plein écran (bouton ⛶ + action `fullscreen`, F11). `client/src/minimap.js` :
  mini-carte 180 x 120 dans la barre du bas, redessinée ~8 fois/s (monstres en rouge selon la densité, soldats,
  régiments aux couleurs des commandants, les miens cerclés de blanc, mines, cadre de la vue) ; clic / glisser =
  centrer, clic droit = message `line` à longueur nulle (avancer) pour la sélection. Pas encore : pings alliés.
  Héros (H2) : losange à la couleur du commandant.
- GROUPES DE CONTRÔLE (étape C3, 12/12/2026) : `client/src/groups.js` (pur, testé : `test/groups.test.mjs`) ;
  Ctrl + chiffre = créer, Ctrl + Maj = ajouter au groupe, chiffre = rappeler (double appui < 350 ms = centrer),
  Maj + chiffre = ajouter à la sélection ; touches de base réglables (actions `group1`…`group0`, modificateurs
  par-dessus). Client seul (le serveur ne reçoit que des ordres) ; gardés en `sessionStorage` avec le commandant ;
  régiments disparus retirés À CHAQUE IMAGE (les numéros de régiments sont réutilisés). Badges dans le panneau.
- SÉLECTION MIXTE (étape C4, 12/12/2026) : `client/src/selection.js` (pur, testé : `test/selection.test.mjs`) :
  sous-groupes par type (héros d'abord quand `hero`, mixtes à la fin), sous-groupe ACTIF (Maj+Tab, clic sur
  un portrait ; Maj+clic = retirer, Ctrl+clic = ne garder que lui) ; Ctrl+clic sur la carte = tous mes régiments
  du même type. Carte de commandes : cases Z X C V (actions `ability1..4`, places physiques) dans l'en-tête
  « Ordres », grisées tant qu'aucun type n'a de compétence (H6). Barre du bas : 150 px.
- SESSION DE JEU (17/12/2026, remplace le salon à minuterie de H1) : phase `lobby` avant chaque partie (`Settings(lobby=True)`,
  variable `LOBBY`, 1 par défaut ; 0 dans les tests sauf `tests/test_lobby.py`). Le salon n'a AUCUNE minuterie : rien ne
  bouge, on y choisit faction, héros et carte. Message `{"t":"session","action":"start"|"stop"|"restart"}` (un joueur
  assis suffit) : `World.start_game` (salon -> partie, pause de 20 s avant la vague 1), `stop_game` (partie en cours ou
  terminée -> `restart()` = retour au salon, mêmes joueurs, factions, héros, carte), `restart_game` (partie neuve tout de
  suite). L'écran de fin (victoire / défaite) ATTEND le choix « Rejouer » / « Retour au salon » (sans salon : relance
  automatique après `END_PAUSE`, pour les tests et le banc). Faction, héros et carte ne se changent qu'au salon
  (`World.picks_open()`) ; un joueur qui arrive en cours de partie prend la faction et le héros de l'IA qu'il remplace.
  Partie abandonnée (plus aucun joueur assis pendant `EMPTY_RESET` = 30 s) : retour au salon, pour que le suivant ne
  tombe pas au milieu d'une vague. `game` n'envoie plus `ready` / `go`. Client : bouton « Commencer la partie » (menu et
  bandeau), « Recommencer » / « Arrêter la partie » (menu, avec confirmation), « Rejouer » / « Retour au salon » (bandeau de
  fin) ; les cartes de faction et de héros ne s'affichent qu'au salon.
- EFFECTIFS VARIABLES (17/12/2026) : `UnitDef.size` = soldats d'un régiment complet : 40 par défaut ; cavaliers et mages 15 ;
  gardiens et arquebusiers 30 (valeurs à régler dans `content/units.py`). Pour garder la force du régiment, PV et dégâts
  de chaque soldat sont multipliés par 40 / size (`KIND_STATS`), la perte de moral par mort aussi, le prix d'un soldat
  de renfort = prix du régiment / effectif. `World.reg_cap` = effectif du régiment (40 pour un MIXTE, qui se forme avec
  plusieurs types au dépôt ; un seul type au dépôt = régiment pur à l'effectif de ce type) ; `hello.reg_sizes` ;
  client `regCap(r)` dans main.js. Tests : `test_sim.py` (effectifs, renforts, formation).
- FORMATIONS (16/12/2026) : `content/formations.py` (pur, testé : `tests/test_formations.py`), jumeau client `src/formations.js`
  (`test/formations.test.mjs`, vecteurs d'encombrement communs). Ligne (rangs pleins), COIN (triangle pointé vers l'avant puis
  rangs de `files`, rangs à 0,87 x SPACING), COLONNE (4 de large), CARRÉ (deux anneaux carrés, soldats répartis régulièrement).
  `slot_offsets` (vectorisé) place chaque soldat ; `extent` = largeur / profondeur / pointe, utilisé par `_obb` (gêne en marche),
  la part de ligne d'un clic (`order_line`) et le client (`outline` = contour, `inBox`, `middle`). `World.reg_form` ;
  `UnitDef.formations` (la 1re = défaut ; vide = selon le rôle : mêlée / tank ligne-colonne-carré, tir ligne-colonne) ;
  cavalerie (`CAVALRY`) en coin par défaut ; mixte ligne / colonne ; héros ligne seule. `KIND_FORMS`, `KIND_FORM` (units.py),
  `hello.formations` (noms, libellés, descriptions, permises par type). Message `{"t":"formation","regs","form"}` ->
  `World.set_formation` (régiments à lui, en ligne ou en rassemblement, formation permise). Protocole : bits 3-5 (3 bits depuis la tortue du 17/12) de l'octet
  d'état du régiment (`protocol.js` : `reg.form`). Effets (premiers jets, `FORM_*` dans formations.py) : attaque (colonne x 0,8,
  carré x 0,9), part du bonus de charge (coin x 1,4, colonne x 0,7, carré 0 = ne charge pas), moral de flanc / dos (coin et
  colonne x 1,5, carré 0), vitesse de marche du bloc (colonne x 1,25, carré x 0,5). Client : pastilles dans l'en-tête « Ordres »
  (seulement les formations permises à la sélection), touches `formation1..4` = rangée physique A S D F (Q S D F en AZERTY) ;
  emprise et silhouette d'objectif à la forme de la formation. Un rang incomplet est maintenant CENTRÉ (avant : calé à gauche).
  L'IA garde la formation par défaut. Les effectifs (`reg_alive`) sont comptés dès la création du monde (au salon, aucun pas).
- SIGLES (17/12/2026, début de HEROES_DESIGN § 10) : pastille de taille constante à l'écran à la couleur du commandant au-dessus
  du drapeau de chaque régiment (`drawSigil` dans main.js : épée, lance, arc, étoile, chevrons, bouclier, hache, arquebuse,
  losange = mixte) ; héros : sprite ~3 fois plus grand (`KIND_SCALE[12]` = 3.4), anneau à la couleur du commandant sous les
  pieds et losange de taille constante au-dessus de la barre de vie. Clic sur le sigle = sélectionne le régiment (`pickSigil` / `sigilAt` dans controls.js, testé ; vérifié dans le navigateur) ; cliquer sur n'importe quel soldat marchait déjà (emprise). La jauge de moral reste sous le drapeau, pas sous l'icône.
- COMPÉTENCES DE TROUPE (étape H6, 2e moitié, 17/12/2026) : `content/abilities.py` (`TroopAbility` : recharge, durée, x attaque,
  x dégâts reçus, x vitesse, moral instantané ; `TROOP_ABILITIES` par identifiant de type ; `KIND_ABILITIES` dans units.py).
  Case 1 (touche physique Z) : propre au type (épéistes Rempart, lanciers Piques en avant, archers Salve rapide, mages
  Surcharge arcanique, cavaliers Galop, gardiens Mur de boucliers, brise-fer Fureur, arquebusiers Tir groupé)  ;
  plus rien en case 2 depuis le 23/12 (« Serrez les rangs » supprimé), un mixte n'a pas de compétence. Un seul effet temporaire à la fois par régiment.
  `World.use_ability(owner, regs, slot)` (message `{"t":"ability","regs","slot"}`), `_update_abilities` reporte les
  multiplicateurs du régiment sur `u_atk` / `u_taken` / `u_speed` de ses soldats (les héros gardent les leurs) et sur la
  vitesse de marche du bloc ; ne coûte rien sans effet en cours. Recharges dans `me.abil` ({régiment: [4 recharges, effet]}),
  catalogue dans `hello.abilities`. Client : `src/troops.js` (pur, testé), cases cliquables ou touches dans « Ordres » avec
  décompte et surbrillance de l'effet. Vérifié : clic sur Rempart, recharge de 40 s décomptée. L'IA les utilise
  (`_ai_abilities` : case 1 dès >= 8 monstres à < 160 px ; banc 5,6 ms/pas).
  EFFETS VISUELS (12/12) : `client/src/vfx.js` (pur, testé : `test/vfx.test.mjs`) : effets en données (`EFFECTS` : ring,
  burst, buff, beam ; étincelles à graine déterministe), `spawn` / `primitives` / `prune`, dessinés dans `drawSpells` (main.js) ;
  déclenchés par le message `fx` (burst) et par une nouvelle entrée de `game.buffs` (buff). Ajouter un effet = une entrée.
  Vérifié dans le navigateur intégré (volet visible).
  ANIMATIONS CC0 (12/12) : packs PVFX Foundry 1.3.0 (nerijs) et Free Pixel Effects (cs5475), tous deux CC0, 27 animations
  choisies dans `tools/build_vfx.py` (relancer avec le dossier des packs extraits) -> `client/public/vfx/` (feuilles +
  `index.json`, 220 Ko, CREDITS.md). Effet `anim` de vfx.js (catalogue `setCatalog`, `animFrame`, `SPELL_ANIMS` : sort -> animation) ;
  `src/vfxlayer.js` = couche Pixi (stock de Sprites, mode additif). Un sort du héros joue son animation ; une compétence de
  troupe pose une aura qui suit le régiment tant que son effet dure (`buffAnim` dans troops.js : Fureur, attaque, défense,
  vitesse). Les ~10 000 autres fichiers du pack Foundry (variantes, ambiance, eau, glace, foudre...) restent à puiser.
  Vérifié : animations créées et dessinées sans erreur ; leur taille à l'écran (zoom de départ 0,17) reste à régler en jouant.
  PIXELFX (17/12/2026) : effets de github.com/patch-gg/pixelfx (MIT, 244 effets écrits en code) CUITS en feuilles par
  `tools/build_pixelfx.mjs <clone>` (liste `PICKS` : fenêtre de temps, cadence, palette, `half` = demi-résolution) ->
  `public/vfx/pfx-*.png` + entrées `pfx/*` fusionnées dans index.json (`build_vfx.py` les garde), `blend: "normal"` (vraies
  couleurs, fumée). Dessinés VUS DE CÔTÉ : garder ceux qui montent ou ont un anneau en ellipse. Branchés : sorts smite, rally,
  taiko_morale, gambler_ultimate ; impacts grenade (27), obus (28), cracheur (15). 8 effets = 2,8 Mo, ~25 Mo de mémoire vidéo.
  RELÈVE DES MORTS (17/12) : remplacée le 23/12 par l'économie des cadavres (voir MORTS-VIVANTS).
  EFFETS D'ÉVÉNEMENTS (17/12, 2e lot) : 29 effets pfx (~46 Mo de mémoire vidéo). `client/src/gamefx.js` (pur, testé : `test/gamefx.test.mjs`
  vérifie que chaque animation existe dans index.json et chaque son a sa recette) = animation + taille + SON par événement : compétence de
  troupe (message fx `ability` diffusé par `World.use_ability`, avec atk / taken / speed / morale -> famille arcanes `pfx/arcane`, attaque
  `pfx/power`, défense `pfx/shield`, vitesse `pfx/dust`, moral `pfx/blessing`), héros (niveau `pfx/level_up` « NIVEAU ! », mort `pfx/soul`,
  retour `pfx/respawn` : différences de `game.heroes`), régénération du cri (`pfx/regen`), mort d'un boss (`pfx/boss_death`) ou d'un
  troll / char (`pfx/big_death`), mine construite / détruite (`pfx/coins` / `pfx/mine_down`, différences du message `mines`), victoire
  (feux d'artifice autour du QG) / défaite (`pfx/defeat`). Sorts : Tourbillon `pfx/whirl`, onde du Taiko `pfx/slam`, or `pfx/coins`, duel
  `pfx/power`, cartes Pièce / Étoile = petit éclat sur le héros. SONS : `audio.js CUE_RECIPES` (25 recettes synthétisées, `Sound.cue(nom,
  pan, près, fort)`, une même recette au plus toutes les 0,12 s, gains `CUE_GAIN` mesurés hors ligne : ~0,04-0,1 RMS). PAS écouté par un
  humain : volumes et timbres à régler en jouant.
  RETOUCHES (17/12) : Bond (renommé TÉLÉPORTATION) -> `pfx/blink_out` au
  départ + `pfx/blink_in` à l'arrivée (l'ancienne planche Foundry montrait un petit bonhomme étranger) ; `vfx.fxAnim(msg)`
  choisit l'effet au sol d'un message `fx` (null = rien : `QUIET_SPELLS` dont la mécanique envoie ses propres effets, ou
  r = 0). Crochet `HeroMechanic.aim(sp)` -> `Hero.target_of` = cible effective d'un sort (dans `me.hero.spells`, utilisée par `World.cast`).
  Halo : `game.buffs` ({régiment: [x attaque, x dégâts reçus, x vitesse]}, public) ; contour pulsant autour de l'emprise,
  `buffColor` dans troops.js (rouge attaque, bleu défense, jaune vitesse). Pas fait : sorts de zone ciblés pour les troupes, valeurs à régler en jouant.
- HÉROS (étape H2, 12/12/2026) : chaque commandant (joueur ou IA) a UN héros = un RÉGIMENT D'UN SEUL HOMME de type
  12 (`hero` dans `content/units.py`, rôle "hero", pas de prix : 95 px/s, 900 PV, 30 dps, portée 26, charge et
  contres neutres, `morale_taken` 0), dans une place réservée après l'armée de départ (`HERO_REGS + commandant`,
  places 24-27), marquée `reg_hero`, recréée à chaque partie (`restart()`), HORS du plafond de 10 régiments
  (`_used_regs`). Il passe donc dans le flux binaire (interpolé, sélectionnable), reçoit l'ordre `line` (il ne
  prend pas de part de la ligne : il va au point cliqué, ou 40 px derrière le milieu d'un tracé avec des régiments ;
  aucun régiment ne le gêne en marche, et un héros qui marche n'est pas ralenti par le corps à corps) ; la horde le
  vise comme un soldat en ligne. Jamais de déroute ni de panique, jamais au dépôt, ni « Compléter », ni
  « Reformer », ignoré par l'IA des régiments et par `regs_lost`. Mort : son régiment RESTE (état `REG_REFORM`,
  0 vivant) et il réapparaît près du QG (`hero_spawn`, 230 px, milieu du secteur) après `hero_respawn_delay(vague)`
  = 15 + (vague - 1) x 45 / 19 s (pause avant la vague 1 = vague 1), ou tout de suite à la fin de la vague (ou de
  la partie). Soin : 2 % des PV max par seconde à moins de 300 px du QG (`HERO_REGEN`, `HERO_REGEN_R`). Héros IA
  (`_update_hero_ai`, au rythme `AI_EVERY`) : 120 px derrière le milieu de ses régiments en ligne (la garde du QG
  ne compte pas), rentre au QG sous 50 % de PV et y reste jusqu'à 90 %. État public : `game.heroes` = par
  commandant `{owner, reg, hp, hp_max, dead, respawn}`. Client : sprite MiniWorld « Arthax » (tunique bleue
  repeinte à la couleur du commandant, `tintMask` dans `atlas.js`), échelle 1,7 ; `protocol.js` marque `hero` les
  régiments de type 12 (portrait en tête de la sélection) ; barre de vie au-dessus de lui (rien s'il est mort),
  panneau « Héros · PV x / y » ou compte à rebours ; mini-carte : losange (cerclé de blanc pour le mien) ; action
  `selectHero` (`Backquote` = ², place physique), deux appuis < 350 ms = caméra dessus. Tests :
  `tests/test_hero.py`, `client/test/hero.test.mjs`. Banc `--waves 20 --seconds 600`, avant / après alternés : 7,09 / 6,93 puis
  6,21 / 5,92 ms par pas (pas de surcoût mesurable) ; vague 6 atteinte dans les deux cas, QG intact.
- SPRITES DES HÉROS (12/12/2026) : le serveur envoie toujours le type 12 ; le client choisit l'image selon le héros du commandant
  (`heroSprite(heroPicks[owner])` dans atlas.js) : Paladin = Arthax + écu (bleu repeint), Taiko = Okomo (orange repeint, lignes gauche /
  droite inversées par rapport à Arthax : `rowMap`), Gambler = Zhinja (6 x 9 cases, écharpe rouge repeinte). Types client 19 / 20
  = `ALIAS` vers `KINDS[13]` / `KINDS[14]`. Vérifié : planche composée et orientations (test de pixels + rendu de l'atlas) ;
  PAS vérifié en partie (le volet du navigateur bridait l'affichage : 1 image/s).
- TAMBOUR CENTRÉ (12/12/2026) : le tambour du Taiko est TRANSLUCIDE, la cible au centre de l'écran de jeu (CSS `#taiko`), notes qui arrivent
  de la droite.
- HÉROS : STATS, XP, NIVEAUX (étape H3, 12/12/2026) : `app/content/stats.py` (pur, testé : `tests/test_stats.py`) :
  `Stat` (liste ouverte : PV, régén., attaque, armure, résist. magique, portée, vitesse d'attaque / de déplacement,
  critiques, mana, recharge, vol de vie, aura), `Stats` (niveau 1 + croissance par niveau), `Modifiers` (`add(source,
  stat, flat, mult)`, `remove(source)`) ; valeur finale = `(base(niveau) + bonus fixes) x multiplicateurs`, calculée
  dans `Modifiers.apply` seulement. `app/content/heroes.py` : héros « socle » (PV 900 +60, attaque 30 +2,5, armure 25
  +1,5, régén. 2 +0,3 PV/s, vitesse 95) et courbe `XP_LEVELS` (21 niveaux, XP cumulée, 10 880 au niveau 21).
  `app/hero.py` : `Hero` (un objet par commandant, recréé à chaque partie) : niveau, XP, points de talent (+1 par
  niveau ; dépense en H5), modificateurs, stats résolues. Dans `sim.py` (chemin vectorisé intact) : multiplicateurs PAR
  UNITÉ `u_atk`, `u_taken` (= 100 / (100 + armure)), `u_speed`, à 1 sauf pour les héros (`_apply_hero_stats`, remis
  à 1 par `_spawn`) ; montée de niveau = PV actuels + gain de PV max ; régén. permanente + soin près du QG. XP :
  `UnitDef.xp` (défaut = l'or), partagée EXACTEMENT comme l'or dans `_share_gold` (troupes ET héros), créditée même
  héros mort, IA comprises (`World.grant_xp`). Messages : `game.heroes[*]` gagne `level` (`hp_max` suit le niveau) ;
  `me.hero` = `{level, xp, xp_level, xp_next (null au max), points, stats}`. Client : `src/herostats.js` (pur, testé
  dans `test/hero.test.mjs`) ; panneau : « Niveau N », barre d'XP violette, points de talent, infobulle des stats ;
  numéro de niveau (Pixi Text réutilisé) à gauche de la barre de vie ; montée de niveau de MON héros = son
  `waveCleared` + « Votre héros passe niveau N » dans le fil. `tools.bench` affiche niveaux et XP à chaque vague.
  Calibrage (3 parties IA) : l'XP d'une vague ≈ 98 % de l'XP de ses monstres (wave_plan) ; commandant MOYEN niveau 21
  à la fin de la vague 16, mais le CENTRE (commandants 1-2) y est vers la vague 8-9 et les flancs vers 13-18
  (pression inégale, voir docs/HEROES_DESIGN.md § 7).
- SORTS DU HÉROS (étape H4, 11/12/2026) : `content/spells.py` = `SpellDef` (cible none/point, mana, recharge, rayon,
  portée, délai, niveau requis) + briques `Damage` / `Rally` / `Dash` / `Play` (un sort de `Play` est joué par la mécanique du héros).
  `World.cast(owner, slot, x, y, reg, to)` valide (vie, niveau, recharge, mana, portée, case praticable) ; `reg` = régiment désigné, `to` = fin d'un
  tracé. Les dégâts passent par `spell_dmg` au pas suivant ; un monstre tué par un sort sans soldat dessus rapporte or + XP au lanceur
  (`_spell_kills`). Mana : stat MANA / MANA_REGEN, + soin près du QG, plein à la réapparition. Messages : `cast {slot, x, y, reg?, x2?, y2?}` ;
  réponse diffusée `fx` (effet visuel). Client : `spells.js` (pur), barre flottante, touches physiques Q W E R, visée (clic = lancer,
  clic droit / Échap = annuler, même touche = lancer sous la souris). L'ancien héros de base (Tourbillon, Cri, Téléportation, Frappe céleste) ne vit
  plus que dans `tests/classic_hero.py`, pour tester les briques génériques.
- PALADIN (24/12/2026, REMPLACE le héros de base, id `socle` conservé ; fiche docs/heroes/FICHES_REWORK.md § 2 ; `heroes/paladin.py`, tests
  `tests/test_paladin.py`, `client/test/paladin.test.mjs`) : héros par défaut et héros des IA. FERVEUR (0-100) : monte avec les dégâts encaissés, 2 fois plus
  vite pour ceux pris à la place d'un allié, redescend après 8 s de calme ; à 50, le prochain sort (sauf l'ultime) la dépense et part BÉNI ;
  `hero_input {op:1, on:0}` = la garder (bouton, touche `keepFervor` = Maj+Q physique). Sorts : `paladin_bash` (cône, recul, PROVOCATION 4 s),
  `paladin_oath` (Serment sur un régiment allié, `cast.reg` : 40 % de ses dégâts vont au Paladin, réduits par son armure), `paladin_wall` (Mur de lumière tracé
  au glisser : monstres au sol arrêtés, soldats et tirs passent), `paladin_stand` (niv. 6 : 8 s immobile et immortel, régiments à < 260 px protégés, puis explosion
  qui repousse, +25 % PV, Ferveur pleine). Sauve un régiment chancelant à 240 px (160 pour les autres). Réutilisable dans sim.py : `taunt_units`,
  `light_walls` (barrières), `mend_units` / `mend_reg`, `troop_regs` ; crochets neufs de `HeroMechanic` : `on_loss` (modifie les dégâts du pas, si `guards`),
  `on_factors`, `thorns`, `rescue_r`, `ai_back`, `ai_cast` (réflexes propres du héros IA). Client : `heroes/paladinfx.js` (pur ; `wallLine` = jumeau de
  `wall_line`, vecteurs `client/test/wall.json`), cible du Serment = `biteTarget`. Sprite : Arthax + écu (`tools/build_paladin.py`).
  Mesures (héros mené par l'IA) : 2 régiments contre 70 monstres renouvelés, le premier cède en 32 s sans héros, ~42 s avec lui au niveau 6, ~49 s au 12 (ancien
  héros : 34 / 40 s) ; seul contre une horde ~1 100 / 1 850 dégâts/s aux niveaux 6 / 16 (ancien : 1 819 / 3 168) ; 4 IA Royaume, Grand carrefour, 6 graines : 385 s tenues
  contre 360 (354 à 415 contre 341 à 372), pas de surcoût mesurable par pas. Vu dans Chromium (partie locale, orcs posés à la main) : salon, 4 sorts, Ferveur gardée ou bénie.
  PAS vu : vraie partie jouée ; PAS écouté : sons (recettes existantes) ; valeurs = premiers jets.
- CARTES EN DONNÉES (11/12/2026) : un JSON par carte dans `server/app/maps/` (format et méthode : `maps/README.md`),
  chargé et validé par `content/maps.py` (`MapDef` : QG, obstacles, gisements, arrivées de la horde `spawns`, secteurs
  `facing/arc/ellipse/fan`). Toute la géométrie de sim.py (ligne de départ, casernes, place d'armes, réserves, garde,
  héros, arrivées) passe par `self.map` / `self.bx, self.by` ; les constantes `BASE_X`, `OBSTACLES`, `DEPOSITS` = carte
  classique (tests). Taille par carte (voir GRANDES CARTES). Cartes : `grand-carrefour` (défaut depuis le 17/12, env `MAP`), `classique` (TESTS seulement, jamais proposée), `carrefour` (QG au centre, horde
  des 4 côtés : XP des héros équilibrée, niveaux [11, 14, 11, 11] à la vague 10 contre [5, 14, 16, 2] en classique).
  Salon : message `map {map}` -> `World.set_map` (joueur assis, salon seulement) relance la partie sur cette carte et
  renvoie `hello` à tous ; `hello.maps` = catalogue. Banc : `tools.bench --map <nom>`.
- ÉDITEUR DE CARTES (11/12/2026) : page `client/editor.html` + `src/editor.js` (canvas 2D, outils V/Q/O/G/A, Ctrl+Z,
  clic droit = supprimer), logique pure `src/mapedit.js` (tests `test/mapedit.test.mjs`). API : `GET /api/maps`,
  `GET /api/maps/{id}`, `POST /api/maps/check` (erreurs + avertissements + places des commandants via
  `sim.map_preview` ; chemin horde -> QG : `maps.reachable`), `PUT /api/maps/{id}` seulement si `MAP_EDITOR_SAVE=1`
  (serveur local ; en ligne : télécharger le JSON et le pousser).
- CARTES ENVOYÉES EN LIGNE (13/12/2026) : un joueur CONNECTÉ à un compte envoie sa carte depuis l'éditeur (`PUT /api/maps/{id}`,
  jeton `Bearer`) ; elle est gardée dans `DATA_DIR/maps/` (volume Docker, `maps.user_dir`) avec un fichier `.author`, et
  jouable tout de suite au salon, sans redéploiement. Les cartes du dépôt priment (pas d'écrasement), seul l'auteur remplace /
  supprime (`DELETE /api/maps/{id}`, refusé pour la carte de la partie en cours), 40 cartes et 400 Ko au plus. Variable
  `HIDDEN_MAPS=classique` : cache des cartes du salon (elles restent chargeables) ; `MAP=<id>` : carte par défaut.
- INTERFACE DES ORDRES (13/12/2026) : `client/src/icons.js` (pur, testé : `test/icons.test.mjs`) = icônes pixel art 12 x 12 écrites en
  texte pour chaque compétence de troupe et sort de héros (`ICONS`, `TINTS` = couleur de fond), en `background-image` des
  cases « Ordres » (78 x 96 px) et de la barre de sorts (78 x 84 px) ; une icône inconnue prend l'étoile arcanique (ajouter un
  sort = une entrée). « Reformer » n'apparaît plus qu'en CLIQUANT LE CHÂTEAU (`pickedHq`, anneau blanc), « Construire une
  mine » qu'en cliquant un gisement ; le bouton « Compléter » est retiré (le message `reinforce` reste côté serveur). Vérifié
  dans le navigateur (1280 x 720) ; à 800 px de large la barre du bas est trop étroite.
- SONS D'ATTAQUE ET IMPACTS (16/12/2026, client seul) : `src/attackvoices.js` (pur, testé) = une signature sonore par type de
  troupe (`ATTACK_VOICE` : recette, hauteur, volume ; 23 recettes jouées par `Sound.attackRecipe` dans audio.js, toutes
  derrière un passe-bas) ; `pickAttack` : ~4 sons/s au plus, un même type au plus toutes les 0,9 s, pondéré par la racine du
  nombre d'attaquants visibles et x2,5 pour MES types. Gains `RECIPE_GAIN` mesurés (OfflineAudioContext) : 0,05-0,10 RMS, la
  lame enregistrée de la mêlée = 0,085 ; aucune recette plus aiguë que l'arc / le choc existants. `battle` ne compte plus que
  la mêlée des monstres ; `arrows` n'est plus appelé. `src/impacts.js` (pur, testé) : à l'arrivée de chaque tir visible et des
  sorts de héros qui blessent (`DAMAGE_SPELLS`), les unités du camp visé dans le rayon CLIGNOTENT en rouge (`HIT_TINT`, 0,16 s ;
  grille `UnitGrid` construite seulement quand un impact tombe) ; tireurs de zone et sorts : disque coloré AU SOL (effet `zone`
  de vfx.js, couche `groundFx` sous les unités), explosion animée (`IMPACTS` : grenade, obus, gel, feu, poison, onde), brûlure
  (`scorch`), détonation sourde (`Sound.explosion`) ; grenades lancées en cloche ; projectiles et explosions gardent une taille
  minimale à l'écran (`screenFloor`, 14 px). Vérifié dans le navigateur (tirs simulés + vraie partie) ; PAS écouté par un humain :
  volumes et timbres à régler en jouant. Ports de dev alternatifs : `client-2` / `serveur-2` (5175 / 8101) dans launch.json.
- CARTES ET ÉTIQUETTES DE RÉGIMENT (17/12/2026, client seul) : `client/src/regbadge.js` (pur, testé : `test/regbadge.test.mjs`) :
  `MoraleTrend` (pente du moral sur 1,5 s, clé id + commandant + type car les numéros sont réutilisés), `trendLevel` = 1 à 3 flèches
  (seuils `TREND_STEPS` 0,4 / 3 / 8 par s : régénération / pertes / débâcle), `cardData`. Panneau de sélection = une CARTE par
  régiment (portrait, effectif, flèches, jauges d'effectif et de moral ; déroute = clignote en rouge ; héros = PV, mana, XP, niveau) ;
  clic = ne garder que lui, Maj+clic = retirer, double clic = caméra ; HTML réécrit seulement s'il change. Terrain : `drawBadge`
  (main.js) sous le drapeau : effectif (texte Pixi par place, `regTexts`), jauges, flèches ▲ / ▼. Vérifié dans le navigateur intégré
  (cartes, clic, double clic, carte du héros, niveaux de tendance pendant une vraie vague) ; l'aspect des étiquettes à l'écran est petit
  dans le volet, à juger en jouant. Plan de travail refait : docs/PLAN.md.
- HALOS PAR SOLDAT (13/12/2026) : `client/src/halos.js` (pur, testé : `test/halos.test.mjs`) remplace le cercle / l'anneau autour du
  régiment : chaque soldat d'un régiment dont une compétence est en cours (`game.buffs`) porte sa petite lueur (`drawHalos` dans
  main.js, Graphics additif `halos`) : rouge + étincelle qui monte (rage), bleu + bulle (défense), jaune + trait (vitesse), éclat
  pendant 0,8 s au départ. Le soldat est reconnu par commandant + type + position dans l'emprise (`inFormation`, le flux binaire
  n'a pas de numéro de régiment par soldat) ; la lueur ne descend pas sous ~3,5 px d'écran (voile continu de loin). Les anciennes
  animations d'aura (feuilles CC0) et l'anneau `buff` ne sont plus lancés (`buffAnim` / `EFFECTS.buff` restent, inutilisés).
  Vérifié dans le navigateur (Rempart, Piques, Surcharge) ; coût à 4 000 unités non mesuré (une passe sur les unités seulement
  quand un effet est en cours).
- NATURE (24/12/2026, client seul, remplace le décor Puny World du 13/12) : `client/src/scenery.js` (pur, déterministe, testé :
  `test/scenery.test.mjs`) : `paintGround` = sol peint une fois par carte (1 px de sol = 4 px de carte, tramage de Bayer, nappes
  d'herbe grasse / sèche, terre aux bords irréguliers, sous-bois, terres corrompues à moins de ~600 px des arrivées de la horde) ;
  `plant` = où pousse quoi. FLORE basse partout (on marche dessus) ; GRANDS éléments (bosquets, ruines, menhirs, cristaux,
  champignons géants) seulement en zone sauvage : > 80 px des chemins / gisements, hors du rayon constructible. Un arbre par
  case dans les obstacles. RIEN ne bloque hors des obstacles du serveur : un grand élément devient translucide (0,4) quand une unité
  passe dessus, invisible sous un bâtiment. `client/src/nature.js` = affichage par carrés de 640 px (seuls ceux à l'écran),
  vent (`skew`), lueurs, papillons, lucioles, lapins et cerfs qui fuient les troupes, oiseaux, ombres de nuages SOUS les unités ;
  menu : « Décor animé » (`localStorage['commandants.scenery']`). Sprites originaux : `tools/build_nature.py` (Pillow) ->
  `public/sprites/Nature.png` + `src/nature.json`. Ajouter une plante = un dessin + son nom dans `plant`.
  PLATEAUX : falaises et escaliers restent dans `decor.js` (couche `plateauLayer`, herbe des tuiles retirée : `bareCliffs`) ; le sol
  peint est plus clair en haut, rien ne pousse sur falaises et rampes, aucun grand élément en haut. NUIT : lucioles et lueurs
  renforcées, pas de papillons ni d'oiseaux (`darkness`). Un nid cache les arbres qu'il recouvre.
  Mesuré (navigateur sans carte graphique) : `Nature.update` 0,3 à 0,7 ms médian par image, p95 2 ms ; images/s sur un vrai PC : PAS mesurées.
- GRANDES CARTES ET CHEMINS DE LA HORDE (12/12/2026) : champ `size` [l, h] (multiples de 160, 2 400 x 1 600 à
  16 000 x 16 000) ; sim.py dimensionne ses grilles par monde (`self.w, self.h, self.cols…`) et envoie `pos_scale`
  (positions en 1/pos_scale px : 8 jusqu'à 8 191 px, 6 à 9 600, 4 à 16 000) dans `hello`. Champ facultatif `paths`
  (`{"points": [[x, y]…], "width"}`, `MapDef.paths`, `path_starts`, `path_warnings`) : un monstre prend un chemin qui
  part de son arrivée (< `PATH_SNAP` 800 px), suit le couloir à son écart (`m_seg`, `m_lane`, `PATH_LOOK`), AGGRO à
  `AGGRO_R` 240 px (soldats en ligne, mines, en vue), puis carte FIXE vers le QG au bout. `paths_mode` : plus AUCUN
  recalcul de la carte de flux (sans chemins : horde adaptative d'avant, inchangée). Densité de foule lue seulement aux
  cases occupées (même résultat que `np.gradient`, coût indépendant de la surface). Mesures (240 s, horde 2 000) :
  Grand carrefour 9 600 x 6 400 avec chemins 11,4 ms par pas, p95 16, max 32 (avant : 12,9 / 26 / 48) ; 16 000 x
  16 000 avec chemins 9,7 ms, p95 13 (avant : flux 116 ms). `hello.paths` : terre battue au sol, chemins sur la
  mini-carte (qui garde les proportions de la carte). Éditeur : taille (Largeur/Hauteur), outil Chemin (C).
  Tests : `tests/test_paths.py`, `test_maps.py` (taille, flux à l'échelle), `client/test/mapedit.test.mjs`.
- BESTIAIRE ET BOSS (étape 4c, 12/12/2026) : types 13-18 à la suite du héros (`content/units.py`, champs `splash`, `morale_hit`,
  `heal`, `boss`, `splits_into`) : Chaman gobelin (soigne 6 %/s les monstres à < 140 px, jamais un boss), Troll briseur (700 PV,
  coup de zone 45 px, -2,5 moral/s au régiment frappé), Cracheur (portée 160, tirs visibles : `_visible_shots` sert aussi aux
  monstres), Mère-Gelée (boss 12 000 PV, zone 70 px, meurt en 8 gelées sur le même chemin), Gelée mère, Seigneur de guerre (boss
  9 000 PV). `wave_special(n)` (sim.py) s'ajoute à `wave_plan` sans le changer : chamans dès la vague 3, cracheurs dès 2,
  trolls dès 6, boss aux vagues 5 / 10 / 15 / 20 (`BOSS_WAVES`) ; file `wave_queue` lâchée par paquets (boss en premier), la
  vague ne finit qu'une fois la file vide ; pas de spéciaux aux vagues de volants. `game.bosses` = [[type, % PV]] -> barres
  rouges sous celle du QG (`bosses.js`). SPRITES (12/12) : MiniWorld Monsters (CC0) : chaman = OrcShaman, troll = Yeti, cracheur = ArcherGoblin, Mère-Gelée = SlimeBlue,
  Seigneur de guerre = ArmouredRedDemon (`KINDS[15..19]` dans atlas.js, pointés par `ALIAS`) ; seule la gelée mère emprunte encore la gelée verte
  (teinte). Vérifié : rendu des planches dans les 4 directions (navigateur) ; PAS vérifié en partie : échelles (`KIND_SCALE` 13-18), mort du troll / boss (bascule).
  Tests : `tests/test_bestiary.py`, `client/test/bosses.test.mjs`. Banc IA 600 s : vague 6 atteinte, QG intact, boss de la
  vague 5 battu, 10,8 ms/pas (PC non calme, 1 479 unités en moyenne). PAS vérifié : l'aspect à l'écran, les vagues 10+ (boss
  plus gros), l'équilibre à 20 vagues (partie IA complète à relancer), valeurs de PV / zone / soin à régler en jouant.
- ÉTAPE H5 TALENTS (11/12/2026) : `content/talents.py` (`TalentNode` : branche, niveau requis, rangs, prérequis
  déclarés avant ; effets `StatBonus` via le résolveur, `SpellBonus` qui modifie un sort ; `validate`). Paladin :
  3 branches (Bouclier, Serment, Lumière), 18 talents dont ~8 changent une règle. `Hero.learn/can_learn/auto_learn`, `Hero.spells` =
  sorts EFFECTIFS (à utiliser à la place de `defn.spells`). `World.learn_talent` (message `talent`), héros IA : achat
  automatique (`HeroDef.ai_talents`, un identifiant par rang). Arbre dans `hello.talents[<héros>]`, rangs dans
  `me.hero.talents`. Client : `src/talents.js` (pur), panneau ouvert par T ou le bouton « Talents » de la barre de sorts.
- ÉTAPE H6 MÉCANIQUE ENFICHABLE + HÉROS TAIKO (12/12/2026) : `content/heroes/` est un PAQUET (un fichier par héros :
  `paladin.py`, `taiko.py`… ; `base.py` = `HeroDef`, courbe d'XP ; `__init__.py` = registre `HEROES`, `DEFAULT_HERO`).
  `content/mechanics.py` = classe `HeroMechanic` (crochets `on_cast(world, owner, sp, play, level)`, `on_input`,
  `on_tick`, `on_death`, `state_for_client` -> `me.hero.mech`), branchée par `HeroDef.mechanic` ; brique de sort
  `Play(mode, power)` (spells.py) qui l'appelle ; `SpellBonus.damage` = + puissance du mode. Services du monde pour
  les mécaniques (sim.py) : `hero_position`, `nearest_monster`, `zone_damage`, `grant_gold`, `rally_zone`, `emit_fx`
  (liste `fx_out` vidée par main.py à chaque pas). CHOIX DU HÉROS : messages `{"t":"hero","hero"}` et `join.hero`
  (`World.set_hero` : salon ou pause avant la vague 1 ; `hero_pick` gardé par `restart()` ; siège libéré au salon =
  retour au socle ; les IA gardent le socle), `players.heroes`, `hello.heroes` (nom, rôle, description, sorts) et
  `hello.talents` pour tout le registre. Message générique `{"t":"hero_input","data":{…entiers…}}` (`World.hero_input`).
  TAIKO : refait le 24/12, voir le paragraphe TAIKO.
- TAIKO (REFAIT le 24/12/2026, fiche docs/heroes/FICHES_REWORK.md § 3 ; `heroes/taiko.py`, tests `tests/test_taiko.py`, `client/test/taiko.test.mjs`) : chaque
  sort est une PHRASE de 4 notes (2,5 s, 96 bpm, J / K), toujours la même ; chaque note juste agit TOUT DE SUITE ; une phrase lancée pendant une autre
  s'enchaîne sur la mesure d'après (une en cours + une annoncée au plus, `refuses`). TRANSE 0-4 : + 1 par phrase à 3/4 de notes justes, - 1 ratée ou silence
  (10 s, puis 5 s), 0 à la mort ; + 20 % par cran. Sorts : `taiko_shot` (onde droit devant), `taiko_gold` (zone de butin : l'or des monstres qui y MEURENT
  augmente, `World.loot_zones`, `_mark_loot`, plafonné), `taiko_morale` (moral, puis `f_atk` / `f_speed` 8 s), `taiko_ultimate` = SOLO LIBRE (niv. 6 : 12 battements à
  120 bpm sans notes imposées, J blesse, K soutient, crescendo 0-12 ; puis 2 s à marteler, explosion selon les frappes). Le CLIENT juge (parfait +-50 ms, bon
  +-130), le SERVEUR n'accepte que le possible (chaque note une fois, autour de son heure ; roulement plafonné). Messages : privé `{"t":"drum", sid, mode, bpm,
  beats, notes, lead, ticks, roll, cap}` (mode null = tout s'arrête), réponse `hero_input {sid, i, q}` / `{sid, b, k}` / `{sid, m}` / `{sid, r}` ; fx `taiko_play / wave /
  loot / song / beat / blast`. Réutilisable : `World.lift_regs`, `charge_regs`. Client : `heroes/taiko.js` (jugement, voie de notes), `taikomusic.js` (un instrument de
  plus par cran de Transe), `taikofx.js` (dessins, `BasileLayer`) ; Réglages : décalage du son (casque Bluetooth, on tape sur 10 bips), rythme facile
  (`localStorage['commandants.taiko']`). Mesure (héros seul, dégâts/s niveau 6 / 16) : robot parfait 1 722 / 3 023, moyen 1 051 / 1 808 (avant, parfait : 1 858 /
  1 957). Vu dans Chromium (partie locale, robot qui joue, monstres posés à la main) : phrases, enchaînement, solo, roulement, réglages. PAS vu : vraie partie
  jouée, main humaine au clavier ; PAS écouté : musique ; valeurs = premiers jets. L'IA ne le joue pas.
- GAMBLER (REFAIT le 24/12/2026, fiche docs/heroes/FICHES_REWORK.md ; `heroes/gambler.py`, autorité SERVEUR ; tests `tests/test_gambler.py`,
  `client/test/gambler.test.mjs`, `gamblerfx.test.mjs`) : savoir s'arrêter. JETONS (0-10 : 2 par malchance, 1 par 15 tués). DÉ `gambler_dice` (visé) : roule
  1 s, reste POSÉ `DOUBLE_TIME` 2 s, puis explose ; rappuyer (`hero_input {op:3}`) = doubler (mêmes dégâts x 2, 2 fois au plus, 1-2 = tout est perdu, recharge
  doublée). Il ne blesse plus les troupes ; 6 = soin. CARTES : `gambler_draw` (main de 3, publique) puis `gambler_play` abat TOUTE la main : paire x 2,5, brelan
  x 5 (`combos`, jumeau client). ULTIME : d12 contre le plus gros monstre, 2 jetons = + 2, seul un DOUBLE 12 tue le héros. MARCHÉ : aucune
  tendance affichée (la flèche = les 10 dernières s), RUMEURS vraies 2 fois sur 3 (verdict envoyé après coup seulement), or placé plafonné (300 + 25 par
  niveau), frais 1 % ; simulé : au hasard ~0, à l'écoute ~+88 or/min (~+18 %). DUEL = bouton du marché (`op:4, k: commandant, q: mise`), mises BLOQUÉES
  pendant le lancer (`World.refund_gold`). Messages `fx` : `gambler_die` {stage}, `gambler_hand`, `gambler_roll`. Réutilisable : `World.regs_in_zone`,
  `troops_zone(owner, x, y, r, part)` (soin, compté dans les scores), services `gold_of`, `spend_gold`, `strongest_monster`, `hit_unit`, `notify`, `ask` /
  `answer_prompt` (messages privés `notice` / `prompt`). Client : `DiceTable` (gamblerfx.js, dés au sol), main et jetons au-dessus de la barre de sorts, la touche
  du dé devient « DOUBLER ». Mesure (héros seul, dégâts/s niveau 6 / 16) : ~1 500 / 3 000 sans doubler, ~2 200 / 3 000 en doublant
  (avant 181 / 341). Vu dans Chromium (partie locale, dés et cartes choisis, monstres posés à la main). PAS vu : vraie partie jouée, duel entre deux
  humains ; PAS écouté : sons (recettes existantes) ; valeurs = premiers jets. L'IA ne le joue pas.
- HÉROS DRAKE (22/12/2026, `heroes/drake.py`, tests `tests/test_drake.py`) : dragon qui VOLE (`HeroDef.flies` -> `reg_fly`, `u_fly`) :
  trajet droit au-dessus des obstacles, ne bouche pas la ligne ; les soldats alliés sous lui s'écartent (`_ruffle`, `RUFFLE_*`). Sorts :
  `drake_fire` (couloir : dégâts puis sol en feu 5 s), `drake_roar` (attaque et vitesse x 0,5 pendant 5 s ; talent `cri_embrase` = brûlure),
  `drake_soar` (en l'air = intouchable, 420 px/s, fracas + recul, sauf boss), `drake_ultimate` (niv. 6 : 3 s immobile et muet, puis 50
  météorites en 15 s ; mort pendant le souffle = annulé ; talent `lave`). Les messages `fx` de la mécanique sont `drake_trail / cry / flight /
  land / breath / meteor` (identifiants distincts de ceux des sorts, que `cast` diffuse aussi). États NEUFS par unité dans sim.py,
  réutilisables : `slow` / `slow_t`, `burn_*`, `kb_*` (recul), `u_air`, `u_mute` ; services `slow_units`, `ignite_units`, `knock_units`,
  `hold_hero`, `carry_hero`… Client : planche À PART (pas dans l'atlas, déjà à 3 776 px) `Drake.png` / `DrakeAlt.png` dessinée par
  `tools/build_drake.py` ; `heroes/drakefx.js` (pur, testé : poses, trajet de l'envol, flammes, météorites, marques), dessin dans main.js
  (`placeDrake`, `drawDrake`). Vérifié dans Chromium (partie locale, monstres posés à la main) : salon, 4 sorts, mort, survol des troupes et
  d'une forêt, sélection. PAS vu : vraie partie jouée ; PAS écouté : sons `roar`, `fireball`, `wings`, `meteor` ; valeurs = premiers
  jets. L'IA ne le joue pas.
  ENDURANCE DE VOL : `WING_TIME` 8 s au-dessus des cases `World.perch` (obstacles + endroits que la horde à pied n'atteint pas, comme
  derrière les longs murs du Grand carrefour), remonte de `WING_REST` 1 s/s ailleurs, pleine à la mort ; vide = il plane jusqu'au terrain libre
  le plus proche (`_tire`, `nearest_ground`, après son souffle s'il crache), ordre en cours oublié, `notice` au joueur. L'Envol n'en consomme
  pas en l'air. `me.hero.mech` : `wing`, `wing_max`, `wing_rate` ; barre cyan sous la barre de vie de MON Drake (`wings` dans drakefx.js),
  cachée quand elle est pleine, orange clignotante sous 30 %.
  SONS DU FEU (22/12) : `crackle` (audio.js, braises irrégulières) à la fin de `meteor` (refait : claquement + déflagration + grave) et de
  `fireball` (aussi Basile et Helior) ; `CUE_VOICES` = 6 places de plus pour les sons d'événement (la mêlée en faisait sauter) ; son et
  clignotement de la météorite calés sur l'image (`DRAKE_DELAY`). Mesurés hors ligne, PAS écoutés par un humain.
- HÉROS BOUTEFEU (22/12/2026, `heroes/boutefeu.py`, tests `tests/test_boutefeu.py`) : artificier ORIGINAL (nom, dessin et explosifs du projet).
  Sorts : `boutefeu_keg` (baril à ses pieds, mèche 2,2 s, explosion en CROIX dont les bras s'arrêtent aux rochers, réaction en chaîne ; 1 baril
  à la fois, + 1 par rang de `ceinture` / `charrette`, 5 au plus), `boutefeu_roll` (roulade toujours sur toute la portée, dégâts + recul, arrêtée
  par le terrain), `boutefeu_frost` (gel 3 s ; boss ralenti x 0,5), `boutefeu_ultimate` (niv. 6, mèche 3,5 s, dégâts x 0,4 au bord). Messages `fx` :
  `boutefeu_drop / blast / rush / flask / ice / charge / boom`. Aucun explosif ne blesse les soldats ; ils sautent même si le héros est mort.
  Nouveau et réutilisable : crochet `HeroMechanic.refuses(sp)` (un seul sort refusé, avant de payer), services `World.freeze_units`,
  `clear_run`, tableaux `ice_t` / `slow_m` (`slow` = valeur effective, 0 si gelé). Client : `Boutefeu.png` dans l'atlas (type client 103),
  `BoutefeuBits.png` à part (roulade, barils, fiole, charge, glace), dessinés par `tools/build_boutefeu.py` ; `heroes/boutefeufx.js` (pur, testé),
  `drawBoutefeu` et `drawShapes` dans main.js. Cadavre d'un héros = image du héros choisi (avant : toujours Arthax). Vérifié dans Chromium
  (partie locale, monstres posés à la main) : salon, 4 sorts, mort. PAS vu : vraie partie jouée ; PAS écouté : sons `fuse`, `keg`, `tumble`,
  `freeze`, `boom` ; valeurs = premiers jets. L'IA ne le joue pas. Banc 60 s : 4,6-5,1 ms/pas (4,9-5,9 avant).
- HÉROS BASILE L'HERBORISTE (22/12/2026, `heroes/basile.py`, tests `tests/test_basile.py`) : demandé comme « Mario », réalisé en personnage
  ORIGINAL (ni nom, ni apparence, ni objets de Nintendo). Sorts : `basile_ember` (graine : explosion de zone + 2 rebonds, talent `ricochet` =
  rebonds ; un rebond hors carte est perdu), `basile_frost` (cône, `freeze_units` ; talents taille / durée ; pas de dégâts), `basile_giant` (10 s : PV max
  et actuels x 2, puis rendus en proportion ; zones x 1,6, dégâts x 1,3), `basile_prism` (niv. 6, halo : dégâts au contact toutes les 0,5 s, 15 s ou
  RÉSERVE `HALO_BUDGET` 12 000 + 1 200/niveau, comptée en PV vraiment retirés ; INVULNÉRABLE tant qu'il brille : `u_safe`, `World.shield_hero`). Messages `fx` : `basile_seed / burst /
  frost_cone / grow / halo / halo_end`. Services ajoutés à sim.py : `monsters_in_cone`, `refresh_hero(owner, hp_mult)`, `hit_units` avec un montant
  par unité ; `freeze_units` (commun avec Boutefeu) renvoie les gelés ; un gelé n'attaque ni soldat, ni mine, ni bâtiment et le mur des soldats ne
  l'éjecte plus ; `_spawn_monsters` remet à zéro gel / ralenti / brûlure / recul (un nouveau monstre en héritait). Client :
  `heroes/basilefx.js` (pur, testé) + `basilelayer.js` ; `aimFar` = sort de direction ; blocs de glace = `Frozen` de boutefeufx.js.
  CORRIGÉ pour TOUS les héros : le clic gauche ne lançait pas le premier sort ciblé (`if (aiming)` avec le numéro 0). Mesure (héros seul, vrais PV) :
  le halo dure 3 à 9 s dans une grosse mêlée, 15 s contre rats / gobelins ; 80 à 150 tués, jamais 400. L'IA ne le joue pas ; valeurs = premiers jets.
- JOUR ET NUIT, HÉLIOR ET DRACULA (22/12/2026, tests `tests/test_daytime.py`, `test_tide.py`, `client/test/dayclock.test.mjs`, `tide.test.mjs`) :
  `content/daytime.py` (pur) : heure `t` 0-1 (0 aube, 0,25 midi, 0,5 crépuscule, 0,75 minuit), 2 vagues de jour puis 2 de nuit, la pause appartient à
  la vague SUIVANTE ; `World._update_day` (après `_update_waves`) : compte à rebours, puis part des monstres éliminés, sans jamais reculer ;
  `game.day` ; horde sans fin = 0. Client : `src/dayclock.js` (horloge à miniature sous la barre du haut, à droite du compteur de vague ;
  lumière : `nightVeil` multiplie le terrain + même teinte sur les calques d'unités `DAYLIT` ; effets, zones de boss et repères gardent leurs couleurs),
  annonce dans le fil. La nuit ne change AUCUNE règle sauf la puissance de ces deux héros.
  Héros `heroes/helior.py` (« Excanor » à l'écran depuis le 23/12, id `helior` ; ORIGINAL, à la place d'Escanor qui est protégé) et `dracula.py`, base commune `tide.py` (`tide(t, night)`, `STRONG`, `WEAK`,
  `PEAK`) : la puissance multiplie attaque, sorts, armure (au carré), un peu la vitesse. Messages `fx` `helior_* / dracula_*`, formes dans
  `heroes/tidefx.js` (dessin : `BasileLayer`), sprites `tools/build_tide.py`, types client 105 / 106. Réutilisable : `HeroMechanic.public_state()`
  -> `game.heroes[o]` ; vol de vie des héros (`Stat.LIFESTEAL` -> `u_leech`), `World.heal_hero`. Corrigé pour tous : un héros en l'air
  (Envol du Drake, brume) n'est plus blessé par les zones de boss. Atlas : 4 096 px de large, 5 grandes planches par ligne. Mesures :
  docs/heroes/idees.md. Vu dans Chromium (partie locale, monstres posés à la main) : salon, 8 sorts de jour et de nuit, horloge, crépuscule.
  PAS vu : vraie partie jouée ; PAS écouté : sons (recettes existantes) ; valeurs = premiers jets. L'IA ne les joue pas.
- EXCANOR ET DRACULA REVUS (23/12/2026 ; `tests/test_tide.py`, `client/test/tide.test.mjs`, `bite.test.mjs`) : le nom affiché = 2e argument du
  `HeroDef(…)`. EXCANOR : hache (planche en cases de 32 px, corps au milieu : l'arme déborde), coups de base EN ARC toutes les 1,6 s joués
  par la mécanique (`HeroMechanic.own_blows` -> `u_atk` 0, fx `helior_swing`), Soleil captif qui brûle sur son passage, Fendoir solaire
  (`helior_slam`, direction, fx `helior_cleave` ; taille x `grow(power)`, jumeau `sizeFor`), mirage du Rayonnement (`TideFx.heat` fait onduler les
  sprites). DRACULA : nuée + 3 talents débloquants (recul, ralenti, saignement), `dracula_mist` = chauve-souris 3 s (`mechanic.flying`, `u_air` : ni
  visé ni touché ; retour `dracula_rise` = recul + vulnérables), Morsure aussi sur un régiment ALLIÉ (`cast.reg`, crochet `pick` qui
  vérifie la cible avant de payer), ultime 15 s SANS puissance de minuit. Services : `weaken_units` (`vuln_t`), `strike_units`,
  `ally_in_reach`, `bleed_reg`, `replan_hero`. Client : `heroes/bite.js` (pur) choisit UNE cible, la même pour le surlignage et pour le clic ;
  `TideMarks` (ralenti, saignement, vulnérable sur les monstres). LUMIÈRE : couleurs d'origine toute la journée, jaune clair seulement au lever et
  au coucher (`dayclock.js warmth`). PAS vu : vraie partie jouée ; PAS écouté : sons ; valeurs = premiers jets.
- VAMPIRES ET NUÉE TRIPLE (23/12/2026 ; `tests/test_vampires.py`, `client/test/tide.test.mjs`) : un monstre qui meurt sous les coups, sorts ou
  saignements de DRACULA (pas de ses tours ni de ses vampires) a 10 % de chances (`VAMP_CHANCE`, tirages à part `vamp_rng`) de se relever en VAMPIRE :
  équipe `VAMPIRE` = 3 dans `team`, `v_owner` / `v_t` / `v_goal`, naissance en FIN de pas (`v_born`), 10 s, incontrôlable, se rue sur le monstre le
  plus proche, traverse les lignes alliées ; les monstres l'attaquent. Dégâts x 4, résistance x 2 (`VAMP_ATK`, `VAMP_TOUGH` : à x 1, 5 vampires ne
  tuaient que 0,2 monstre). Ses victimes paient or et XP à Dracula ; il ne compte ni dans la vague, ni comme cible. Réutilisable : crochet
  `HeroMechanic.on_kills` (si `counts_kills`), `World.raise_vampires`, `_credit`. Protocole : bit 7 du TYPE d'une unité (`KIND_VAMPIRE`,
  `protocol.js VAMPIRE` / `KIND_MASK`) : `state.kind` le garde, donc `MONSTER_KINDS` exclut les vampires ; MASQUER avant d'indexer un tableau.
  NUÉE : tous les 3 lancers, 3 vagues (0,45 s d'écart) qui soignent 10, 20 puis 30 % des PV pris ; compteur sur la case (`swarmPips`).
  PAS vu : vraie partie jouée ; valeurs = premiers jets.
- `client/` : PixiJS 8 + Vite. `src/protocol.js` (décodage + lecture différée de 200 ms et interpolation),
  `src/decor.js` (décor bâti MiniWorld), `src/nature.js` (sol et nature), `src/audio.js` (sons synthétisés, touche M), `src/atlas.js` (atlas composé au chargement depuis `public/sprites/`, packs CC0 Puny Characters et MiniWorld de
  Shade, voir `public/sprites/CREDITS.md` ; 8 directions, pas de rotation ; couleur du commandant repeinte), `src/main.js` (rendu, caméra, mesures),
  `bench.html` + `src/bench.js` (banc PixiJS / Phaser). `test/` : tests Node du protocole.
- Le serveur fait AUTORITÉ ; le client affiche (aucun calcul de jeu côté client).

- HAUT D'ÉCRAN, ANNONCE DES VAGUES, BESTIAIRE (22/12/2026) : plaque au centre en haut (`client/src/wavehud.js`, pur, testé) : numéro de vague,
  ennemis restants (`game.left`) et barre, ou compte à rebours ; barres des boss dessous ; QG à gauche. Le bandeau central ne sert plus
  qu'au salon et à la fin ; les cases d'ordres vides ne sont plus dessinées.
  COMPOSITION PAR ARRIVÉE : `World._draw_roster(vague)` tire PENDANT LA PAUSE combien de monstres de chaque type sortent de chaque arrivée
  (`next_base`, `next_queue` = (type, arrivée) des spéciaux) et `_release` lâche exactement cela (avant : tirage bouffée par bouffée, donc
  impossible à annoncer) ; `game.incoming` = [{spawn, x, y, dir, main, n: [[type, nombre]…]}] pendant la pause seulement, `game.next[1]` =
  total, spéciaux compris. Client : une vignette (miniatures + nombres) par arrivée, posée dessus ou au bord de l'écran avec une flèche
  (`placeBoxes` : sans recouvrement, évite la plaque et la barre de sorts), rouge = attaque principale, clic = y aller.
  BESTIAIRE : `content/bestiary.py` -> `hello.bestiary` (stats RÉGLÉES de la partie), `client/src/bestiary.js` (pur, testé : particularités
  tirées de la fiche, un conseil par monstre dans `TIPS`) ; touche I (action `bestiary`), bouton du haut, menu. Un monstre jamais rencontré
  = silhouette et « ??? » (caché à l'écran seulement : la fiche est dans `hello`). Rencontré = vivant sur le champ de bataille
  (`game.present`) pendant qu'on tient un commandant. Compte : colonne `bestiary` (liste JSON d'identifiants), écrite par le SERVEUR
  (`record_bestiary` dans main.py, seulement aux découvertes) ; invité : `localStorage['commandants.bestiary']`, adopté par un compte neuf
  (`PUT /api/bestiary`). Ajouter un monstre = son `UnitDef` + un conseil dans `TIPS`. Tests : `tests/test_roster.py`,
  `client/test/wavehud.test.mjs`, `bestiary.test.mjs`. Vérifié dans Chromium (partie locale, vagues 1, 6 et 10 forcées) : compteur, vignettes,
  découvertes, compte relu depuis un autre navigateur. PAS vu : partie jouée en entier.
- COOPÉRATION S1 (23/12/2026, docs/PLAN.md § 10 ; tests `tests/test_rooms.py`, `client/test/rooms.test.mjs`, `teamping.test.mjs`) :
  SALONS : `app/rooms.py` (pur) = `Room` (monde, connexions, sièges, comptes) et `Rooms` ; salon PUBLIC (code '') permanent,
  les autres via `POST /api/rooms {name, public}` (code de 5 signes), listés par `GET /api/rooms` s'ils sont publics ;
  `/ws?room=CODE` (inconnu = fermeture 4004), page `/?room=CODE` ; une boucle 20 Hz PAR salon (`main.game_loop(room)`), salon
  vide supprimé après 180 s ; `MAX_ROOMS` 3 (un seul processus : mesuré dans la session cloud, début de vague 1 : 1 salon 9 ms
  par tour, 2 = 18,5 ms, 4 = 38 ms, p95 62 ms > budget 50 ; PAS mesuré sur le VPS ni en fin de partie ; ~14 Mo et 155 ms de
  création par monde). Les salons sont perdus au redéploiement. `main.world` = monde du salon public.
  DON D'OR : `{"t":"give","to","amount"}` -> `World.give_gold` (vers un joueur ou une IA, pendant la partie) ; bouton « Don d'or ».
  PINGS : `{"t":"ping","x","y","kind": here|help|attack|defend}`, rediffusé au salon (`ping`, avec `owner`), 4 au plus par 3 s
  et par commandant ; client : Alt + clic gauche / droit (carte, mini-carte), touches L P O Maj+O, Retour arrière = y aller.
  Un invité sans pseudo porte le nom de sa couleur. Vérifié dans Chromium (deux joueurs en salon privé) ; PAS joué entre
  humains ; sons non écoutés ; Alt + clic peut être pris par le bureau sous Linux (les touches marchent).

- MENU EN DEUX ÉCRANS (23/12/2026 ; remplace la fenêtre à ascenseur, « Rejoindre la partie », `renderLobby` / `buildFactions` d'avant ; tests
  `client/test/lobby.test.mjs`, `codex.test.mjs`, `server/tests/test_rooms.py`, `test_sheets.py`, e2e étape 1) : `#menu[data-screen]` = `games` (cartes des
  parties, créer, code), `lobby` (préparer), `pause` (Échap en jeu), `settings` ; `lobby.js screenFor` (pur) décide. PRÉPARATION : 1 la COULEUR = la
  place autour du QG (carte cliquable + 4 cases ; `join.owner`, refus si prise = `you.owner` null ; en changer au salon = `{"t":"seat","owner"}` ->
  `World.move_commander`, qui emporte faction, héros, compte et jeton de siège) ; 2 deux cases, personnage et faction ; 3 carte et difficulté. Cliquer une case
  ouvre `#picker` (`openPicker`, UN volet à la fois : vignettes, fiche, bouton « Choisir » qui valide). Bataille déjà lancée : on choisit une place
  libre et on reprend son armée. FICHES : textes dans `client/src/codex.js` (style, forces, faiblesses, une note par troupe), chiffres du serveur
  (`content/sheets.py` -> `hello.troops`, `hello.heroes[].stats / kit`). Changer une faction, une troupe ou un héros = corriger `codex.js` puis
  `python -m tests.test_sheets` (régénère `client/test/codex.json`). `GET /api/maps/<id>/view` = carte en petit (`map_view`) ; `drawTerrain` (minimap.js) la
  dessine. `setHtml` n'écrit que si le HTML change (les clics aboutissent) ; l'état du menu est déclaré AVANT `connect()`. Vu dans Chromium
  (1 280 x 800 et 1 440 x 810, deux joueurs) ; PAS vu : petit écran, téléphone.
- RÉGIMENT CHANCELANT (23/12/2026, docs/PLAN.md § 10 S3.1 ; tests `tests/test_waver.py`, `client/test/waver.test.mjs`) : à moral 0 un régiment ne se
  débande plus tout de suite : `WAVER_TIME` 6 s (`reg_waver`) où il recule vers le QG (dégâts donnés x 0,5, reçus x 0,5, ordre de marche en attente). SAUVÉ par
  un héros quelconque à < 160 px, 10 de moral rendu, ou un régiment solide devant lui (< 170 px) : moral 35 et SURSAUT de 8 s (x 1,25 / x 0,7) ; un
  seul sauvetage par 45 s (`reg_saved`), sinon déroute directe. La panique ne part qu'à la vraie déroute. Héros IA : il y court (`AI_RESCUE_R` 600 px).
  `WAVER_TIME=0` = ancienne règle (les tests, conftest). Messages : `game.waver` {régiment: s}, `{"t":"waver","stage":start|saved,"how","by"}`,
  `hello.waver`. `waver_saves` = sauvetages par commandant (pour le futur tableau de fin). Client : `src/waver.js` (pur), cercle orange + « CHANCELLE n ».
  Mesure IA seule, tout Royaume, 5 graines, durée tenue : sans la règle ~705 s, avec ~600 s (500 à 900 selon la graine : écart non
  concluant) ; premier jet sans repli protégé ni sursaut ~525 s : il mourait sur place au lieu de se reformer. Vu dans Chromium (moral forcé). PAS vu : vraie partie.
- SURVIVANTS (24/12/2026, docs/PLAN.md § 10 S3.3-S3.4 ; tests `tests/test_survivors.py`, `client/test/survivors.test.mjs`) : ils ATTENDENT au château, rien ne
  part sans ordre (un retour automatique au front, essayé le même jour, est retiré : l'utilisateur ne veut pas de soldats envoyés mourir un par un). COMPLÉTER :
  `World.refill(owner, regs)` (message `refill {regs}`) : régiment choisi, à < `REFILL_R` 500 px du château, aucun ennemi à < `ENGAGED_R` 300 px, gratuit ; s'il
  s'éloigne ou qu'un ennemi arrive, le reste rentre au dépôt. FORMER un neuf : `form(owner, kind)` (message `form {kind?}`) : un type = pur (ou escouade), 255 = mixte,
  absent = au mieux (IA). `reg_free` = `reg_todo` gratuit : rayé, il retourne au dépôt, jamais en or. Un mixte FORMÉ avec >= 60 % d'un type (`MIXED_CORE`,
  `reg_core`, `me.cores`) garde sa compétence ; `World.reg_loose` = les autres. États privés : `me.refill` {régiment: [combien, empêchement, niveau après]},
  `me.form` {why, opts}. Client : `src/survivors.js` (pur) ; bouton « Compléter +n » à côté des compétences (grisé : la raison est écrite), cercle vert du château,
  « ✚ n survivants » sur la carte ; « Former un régiment… » ouvre la fiche du château (une carte par régiment possible).
- EXPÉRIENCE DES RÉGIMENTS (24/12/2026, remplace les « vétérans » du plan ; `content/veterans.py`, tests `tests/test_veterans.py`) : une valeur par régiment
  (`reg_xp`, `reg_lvl` 1 à 5, paliers 80 / 220 / 480 / 900) : XP des monstres tués, partagée comme l'or, + 10 + 5 x vague pour une vague tenue avec l'ennemi à
  < 300 px (`reg_met`, troupes de soutien comprises). Par niveau : dégâts +4 %, reçus -3 %, moral perdu -5 % (facteurs `f_*`). Chaque nouveau venu DILUE (`join_xp` :
  survivants, renforts payés, squelettes relevés) ; débandade = perdue ; pertes seules = gardée : fuir ne rapporte jamais rien. Pas les héros. Messages :
  `game.levels` {régiment: [niveau, %]}, privé `level`, `hello.levels`. Client : galons dorés sur l'étiquette, « N3 » et barre violette sur la carte.
  Mesure IA seule, tout Royaume, 5 graines (paliers 100 à 1 500) : ~721 s tenues, niveau 3 au plus. PAS vu : vraie partie jouée ; valeurs = premiers jets.
- AUGMENTATIONS (24/12/2026, docs/PLAN.md § 10 S5 ; `content/augments.py`, tests `tests/test_augments.py`, `client/test/augments.test.mjs`) : après les vagues
  3, 6, 9… 18, la pause s'ouvre sur un choix : 1 carte personnelle parmi 3 (une par famille : armée, économie, héros ; définitive) puis un VOTE des joueurs
  pour 1 carte commune parmi 3 (égalité = sort). Pause portée à `DRAFT_PAUSE` 40 s, ramenée à la normale dès que tous ont fini ; sans réponse, tirage au sort ;
  les IA choisissent au hasard et ne votent pas. Acquises pour la partie, jamais deux fois la même, jamais une carte inutile (`_useful`). `AUGMENTS` = catalogue
  (18 personnelles, 8 communes) ; `Draft` = `World.aug` : choix et effets (tables `res_*`, facteurs `f_*`, petites fonctions lues par sim.py). AUCUNE carte
  n'améliore les survivants d'une déroute. Prix : lire `World.reg_cost` et `World.building_cost(type)`, plus `REG_COST` ni `.cost`. `AUGMENTS=0` les coupe.
  Messages : `augment {id, team?}`, `game.augs` {own, team, vote?}, `me.augs` {offer, mods}, fx `augment` / `breath`, `hello.augments`. Client : `src/augments.js`
  (pur) ; panneau réductible (Échap, pastille), bouton « Cartes » ; `applyMods` corrige les prix et temps affichés. Ajouter une carte = une ligne du
  catalogue + son effet dans `Draft` + `CARD_ICON`. Mesure IA seule, tout Royaume, 4 graines : ~977 s tenues contre ~876 sans
  (642 -> 938, 1124 -> 1041, 773 -> 946, 965 -> 983). Vu dans Chromium (deux joueurs, fin de vague forcée). PAS vu : vraie partie jouée ; valeurs = premiers jets.
- NIDS DE MONSTRES (24/12/2026, docs/PLAN.md § 10 S4 ; `content/nests.py`, tests `tests/test_nests.py`, `client/test/nests.test.mjs`) : un nid naît après
  les vagues 2, 5, 8… à 1 200-2 100 px du QG, à l'écart de la route de la horde et des bâtiments (`Nests.sites`). Il ajoute 4, 7 puis 10 % de la vague (couvée
  lâchée par lui, comptée dans la vague), puis ÉCLOT au début de la vague naissance + 4 : reine araignée (type 74, mini-boss, meurt en 10 araignées). RASÉ : or
  (150 + 15 par vague) et XP pour CHAQUE commandant, le reste de la couvée est perdu. Le nid (type 73) est un monstre immobile sans attaque : armes, sorts et
  tours le touchent sans règle spéciale ; `World._horde()` = monstres de la vague SANS nids ni gardes (à utiliser pour compter). GARDES (`Nests.guard`,
  `steer`) : sortent à < 330 px, ou à < 900 px dans les 6 s après un coup reçu ; rejoignent la horde quand le nid disparaît. Les IA n'y vont PAS. Ordre :
  `raid {regs, nest}` -> `World.order_raid` / `Nests.raid_spots` (mêlée au contact, tireurs à 0,75 de portée). Messages : `game.nests`, `{"t":"nest","stage":
  born|razed|hatch}`. `NESTS=0` les coupe (tests, conftest). Client : `src/nests.js` (pur), `drawNests` / `nestMessage` dans main.js, sprite `Nest.png`
  (`tools/build_nest.py`, 3 âges), vignette au bord de l'écran, œuf violet sur la mini-carte, clic droit (carte ou mini-carte) = attaquer.
  Mesures sans la horde (3 graines, vrais PV) : épéistes + archers rasent un nid jeune en ~50-60 s (10-20 % de pertes) ; né vague 8 : trois régiments
  ~60 s (22 %) ; un régiment d'épéistes seul échoue. IA seule, tout Royaume, 4 graines (nids jamais rasés) :
  960, 522, 1 500+, 737 s tenues contre 938, 1 041, 946, 983 sans nids : même ordre, très dispersé ; coût par pas inchangé.
  Vu dans Chromium (partie locale, fin de vague et régiments posés à la main) ; PAS vu : vraie partie jouée ; sons PAS écoutés ; valeurs =
  premiers jets. Pas fait : corruption au sol.
- RELIQUES (24/12/2026, docs/PLAN.md § 10 S6 ; `content/relics.py`, tests `tests/test_relics.py`, `client/test/relics.test.mjs`) : objets pour les HÉROS,
  distincts des cartes d'augmentation parce qu'ils se ramassent et se PASSENT. Un boss (types `IS_BOSS`, pas la reine araignée) en lâche 2 où il meurt, un nid rasé 1 fois
  sur 2 une ; 12 reliques, chacune une seule fois par partie. Le héros d'un JOUEUR la prend en passant dessus (`PICK_R` 45 px, `SLOTS` 2) ; il la POSE où il
  veut (`relic {id}` ; il doit s'éloigner pour la reprendre) ou la DONNE au château (`relic {id, to}`, < 500 px, à un joueur ou une IA). Une IA n'en ramasse
  jamais, un héros mort garde les siennes. `Relics` = `World.relics` : `step` (ramassage, auras toutes les 0,5 s), `factors`, `cast`, `kills`, `blade` ; statistiques =
  `Relic.stats` par `Modifiers`. Messages : `game.relics` {own, ground}, `{"t":"relic","stage": drop|pick|put|give}`, `hello.relics / relic_slots`. Client :
  `src/relics.js` (pur), `drawRelics` / `renderRelic` dans main.js : deux cases à droite des talents, fiche au clic (raison écrite si grisé, « Envoyer mon
  héros la chercher »), losange doré sur la mini-carte, vignette au bord, porteurs dans « Cartes ». Ajouter une relique = une ligne du catalogue + son effet + une icône
  `relic_<id>`. Vu dans Chromium (partie locale, boss tué à la main) ; PAS vu : vraie partie jouée ; sons PAS écoutés ; valeurs = premiers
  jets. Pas fait : étiquettes de combos (S2 en attente).
- BOSS TIRÉS AU SORT ET COLOSSE DE PIERRE (24/12/2026, docs/FICHES_BOSS.md étape 1 ; tests `tests/test_colossus.py`, `client/test/colossus.test.mjs`) :
  `draw_bosses` tire les boss de la partie (`World.boss_waves` ; vague 5 : Mère-Gelée ou Colosse ; `BOSS_DRAW=0` = l'ancienne liste, tests).
  `settings_from_env` donne une graine au hasard à chaque salon (`SEED` pour la fixer). VICTOIRE : la dernière vague n'est gagnée qu'une fois ses
  boss morts (`_final_boss_alive`, plus de délai) ; arrivé au château, un boss final reste et le frappe toutes les 4 s (`_besiege`). Un boss encore
  vivant continue ses attaques pendant la pause. COLOSSE (type 75) : `BossBody` (bossattacks.py) = dégâts x 0,5 de face, x 1,75 dans le dos (120°),
  rotation 0,5 rad/s, bâtiments x 3, marche x 2,2 sans soldat à < 900 px. `BossAttack.stuck` (coincé 5 s après le Poing), `count` (3 cercles sur 3 régiments).
  D'où vient le coup : `_boss_side` (régiment, héros, tour) ; compétences de troupe et vampires = neutre. Message `aoe` : `u`, `stuck`, `n` ;
  `game.final` = types à tuer pour gagner. Client : `src/colossus.js` (pur : gestes tirés de `aoe`, ruines, arc du dos), planche à part
  `Colossus.png` (`tools/build_colossus.py`, 8 directions x 9 poses), rochers (`boulders`), annonce pendant la pause sous le compteur
  (`bossNotice`, un conseil par boss dans `HINTS`, silhouette tant qu'il n'est pas rencontré). Nouveau boss = `UnitDef` + `ATTACKS` + `BODIES` + `HINTS` + `TIPS`.
  Esquive (bossdodge, vague 5) : poing 48 % des PV si on reste, 7 % si on s'écarte après 1 s ; éboulement 27-38 % contre 0-2 %.
  Mesure IA seule (tout Royaume, monstres 1,5 / 1,2, 2 graines) : Colosse et Mère-Gelée tiennent ~250 s sur le terrain, même vague atteinte à la même heure.
  Vu dans Chromium (partie locale, Colosse posé à la main). PAS vu : vraie partie jouée ; sons (existants) PAS écoutés ; valeurs = premiers jets.
- VER DES SABLES (24/12/2026, docs/FICHES_BOSS.md étape 2 ; type 76, `content/sandworm.py`, tests `tests/test_sandworm.py`,
  `client/test/sandworm.test.mjs`) : tirage : vague 10 = Seigneur de guerre ou Ver, vague 15 = les deux boss pas encore sortis. `World.worms` = cycle under / rise / out.
  SOUS TERRE = équipe `UNDER` (4) dans `team` : rien ne le vise ni ne le blesse, sans règle spéciale ; `World._foes()` = tous les monstres vivants, lui compris
  (à utiliser pour COMPTER) ; animation 3 = bosse de terre côté client. Il file vers le plus gros régiment de tireurs qui n'est ni sur un plateau, ni sous un
  bâtiment (`Worms.solid`, palissades exclues), annonce l'Émergence (`BossAttack.burrow` : hors de `ROTATION`), reste 14 s dehors (`BossBody.march` 0 = `ROOTED`,
  ne marche jamais), crache deux jets, replonge. Sous 30 % de PV il reste tant qu'un soldat est à < 600 px ; plus aucun régiment : il va au château.
  `World.announce_aoe` = annonce commune des attaques de boss ; `game.bosses` : 3e valeur 1 = sous terre. Client : `src/sandworm.js` (pur : gestes, trou refermé, mottes,
  acide), textes sous lui (« Il sort ici dans n s », « Il replonge dans n s »), anneau sable sur la mini-carte. Planche `Sandworm.png` (`tools/build_sandworm.py`).
  Esquive (`tools.bossdodge --boss sandworm --wave 10`) : Émergence 57 % si on reste, 0 % si on s'écarte après 1 s (arquebusiers, lents : 19 %) ; jet 43 % contre 1 à 10 %.
  Vu dans Chromium (partie locale, ver posé à la main). PAS vu : vraie partie jouée ; sons (existants) PAS écoutés ; valeurs = premiers jets.
- ROI-LICHE (24/12/2026, docs/FICHES_BOSS.md étape 3 ; type 77, `content/lich.py`, tests `tests/test_lich.py`, `client/test/lich.test.mjs`) : vague 15 = lui
  seul une fois sur deux (4 reliques), sinon les deux boss pas encore sortis. `World.liches` : 3 RELIQUAIRES (type 78, 8 000 PV, 10 gardes) naissent avec lui et
  meurent avec lui ; il reçoit x 0,4 / 0,6 / 0,8 / 1 dégâts selon le nombre debout (`SHIELD`, reposé à chaque pas dans `u_taken`, `vuln` d'un sort gardée à part).
  Réutilisable : `Nests.camps()` = tous les objectifs à raser (nids + reliquaires : gardes, contact, `raid`), `Nests.camp / guards_for / anger / release`,
  tableau `CAMPS` (types immobiles sans attaque : à tester au lieu de `NEST`). LEVER LES MORTS toutes les 12 s : 15 corps à < 380 px pris dans le stock des
  morts-vivants (`rules["undead"]`, actif aussi tant qu'un Roi-liche vit) ; squelettes relevés (type 79) sans corps. Fauche (anneau 130-300) et Marque de mort
  dans bossattacks.py. Messages : `game.lich` [{u, taken, raise, bodies, r, shrines}], `{"t":"lich","stage": arrive|broken|fade|raise}`. Client : `src/lich.js`
  (pur), `drawLiches` / `raidable` dans main.js (fil d'âme, clic droit, vignettes, cristal vert sur la mini-carte), planches `Lich.png`, `Phylactery.png`
  (`tools/build_lich.py`, moteur 3D de `build_colossus.py`). Esquive (vague 15) : Fauche 54 % si on reste, 5 % (épéistes) après 1 s, arquebusiers 22 %, gardiens
  44 % (au contact : 0 %) ; Marque 48 %, voisin 0 % si on s'éloigne. Reliquaire brisé sans la horde : cavaliers ~30 s, archers ~58 s, épéistes + archers ~45 s,
  épéistes seuls ~125 s. Vu dans Chromium (partie locale, roi posé à la main). PAS vu : vraie partie jouée ; sons (existants) PAS écoutés ; valeurs = premiers jets.
- DRAGON DE CENDRE (24/12/2026, docs/FICHES_BOSS.md étape 4 ; type 80, `content/dragon.py`, tests `tests/test_dragon.py`, `client/test/ashdragon.test.mjs`) :
  boss final, SEUL boss de la vague 20. `World.dragons` = cycle come / air (20 s) / land / ground (25 s, reçoit x 1,3) ; EN VOL : `u_air` + `u_fly`, la mêlée ne le vise
  pas (`low` dans `step`), tireurs, tours et sorts oui ; animation 3. Traînée de feu le long du rang visé (30 % des PV, puis sol en feu 8 s, 2,5 %/s) ; au sol Souffle
  (cône 28°, devant) et Coup de queue (derrière, recul). Sous 50 % de PV : FUREUR (vols de 14 s, deux traînées croisées). Sans régiment : à pied au château.
  `BossAttack.script` = attaque hors de `ROTATION`, lancée par sa règle (« en vol » / « au sol » au bestiaire), `knock` = recul à la chute ; `World.hold_taken` = dégâts
  reçus d'un boss (commun avec le Roi-liche). Messages : `game.dragon` [{u, phase, left, fury}], `{"t":"dragon","stage": arrive|fury|leg|fire|land|up}`. RÈGLE
  testée : portée d'un boss <= sa taille (`BossBody.size`) + la plus courte portée de mêlée, sinon il mord sans qu'on puisse le toucher (`size` Ver et Liche -> 36).
  Client : `src/ashdragon.js` (pur : hauteur, trajets `leg` rejoués avec 0,2 s de retard, flammes), `placeAshDragon` / `drawDragons` dans main.js (ombre au sol),
  planche `AshDragon.png` (208 px, `tools/build_dragon.py`). Esquive (vague 20, on reste / 1 s de réaction) : Traînée 30-40 / 0 % ; Souffle épéistes 54 / 3 %, arquebusiers
  14 %, gardiens 32 % ; Queue épéistes 43 / 8 %, arquebusiers 15 %, gardiens 28 %. Vu dans Chromium (partie locale, dragon posé à la main). PAS vu : vraie partie jouée ;
  sons (existants) PAS écoutés ; valeurs = premiers jets.
- SCORES ET JOURNAL (24/12/2026 ; `content/scores.py`, `app/journal.py`, tests `tests/test_scores.py`, `client/test/scoreboard.test.mjs`) :
  `World.scores` = tableaux [commandant, source] (type de soldat, héros = coups + sorts + vampires, ou tours `TOWER_SRC`) : tués, dégâts, encaissés,
  soins, morts. Dégâts = PV vraiment retirés ; un tué se partage selon les dégâts du pas de sa mort (l'or garde sa propre règle, `_share_gold`).
  Test de conservation : somme attribuée = PV perdus par les monstres. NOUVEAU DÉGÂT = le déclarer : `hit_units / hit_unit(…, src=type)` (sans `src` : le
  régiment dont la compétence est en cours, `hit_src`, sinon le héros) ; écrire dans `spell_dmg` à la main = appeler `_blame`. NOUVEAU SOIN =
  `scores.healed`, ou `reg_healer` avec `reg_regen`. Rien n'est compté après la fin. Message commun `scores` 1 fois/s (~0,5 Ko compressé, ~0,1 ms/pas).
  Client : `src/scoreboard.js` (pur) ; TAB MAINTENU = panneau, bouton « Scores » = épinglé, ouvert tout seul en fin de partie (distinctions, « Retour au
  salon ») ; clic sur un commandant = ses troupes, titres = tri. Sous-groupe suivant : Maj+Tab (Tab avant), sens inverse sans touche. JOURNAL : un JSON
  par partie finie ou arrêtée (>= 1 vague) dans `DATA_DIR/games` (300 au plus, AUCUN nom de joueur) : relevé cumulé par vague, réglages, cartes, fuites ;
  lisible par `GET /api/games` et `/api/games/<id>`. Pas compté : soins de vol de vie du héros, soldats sacrifiés par une compétence.
  Vu dans Chromium (partie locale accélérée, défaite forcée). PAS vu : vraie partie jouée.
- PILOTES « BON JOUEUR » (24/12/2026 ; `server/tools/pilots.py`, tests `tests/test_pilots.py`) : une partie entre IA mesure ce que l'IA sait jouer, pas ce qu'un humain
  tirerait d'une faction : NE PAS équilibrer sur `tools.balance` seul. `python -m tools.pilots --faction X --seed N [--ai]` : siège 0 tenu par le pilote (ou l'IA),
  trois alliés toujours les mêmes (IA Royaume), entraide active ; `--report` = durée, vague, part des dégâts. Le pilote garde l'IA pour l'économie, les achats, les
  compétences et le héros ; il range la ligne face à l'attaque annoncée, prête des régiments, retire ceux qui vont casser, fait reculer les tireurs (2 ordres par 0,5 s au
  plus) + gestes de faction (`special`). Écrits : nains, royaume, elfes, moderne. Règle visée : <= 20 % d'écart avec la moyenne entre factions bien jouées.
- NUIT, NIDS PAR DEUX ET CORRUPTION, CHÂTEAU QUI SOIGNE, BOUTEFEU (24/12/2026, retours de l'utilisateur ; tests `test_nests.py`, `test_boutefeu.py`,
  `client/test/creep.test.mjs`) : NUIT (`World.night`) : monstres x 1,15 de vitesse (`NIGHT_SPEED`), or des tués x 1,25 (`NIGHT_GOLD`, par `loot`), ni PV ni dégâts.
  NIDS : naissances toutes les 2 vagues dès la 2, par 2 puis par 3 dès la 8 (`BIRTHS`, 7 debout au plus) ; chacun est plus petit : 1 400 PV, couvée 3 / 4 / 6 %,
  butin 100 + 10 par vague, relique 1 fois sur 4. CORRUPTION (`Nests.creep`, `Creep`) : cercle de 90 px qui gagne 1,3 px/s jusqu'à 650 (il atteint alors la route de
  la horde), x 1,3 de vitesse pour les monstres au sol (`Nests.pace`), se retire à 25 px/s quand le nid disparaît ; `game.creep` [[id, x, y, r]] ; client
  `src/creep.js` (pur : champ de rayons par pixel, bord irrégulier), une image par tache sous les cadavres. CHÂTEAU : 5 % des PV et du mana max par seconde
  à < 400 px (avant 2 % à 300, dont 180 de château : passait inaperçu) ; `hello.hero_rest`, cercle vert et « ✚ PV et mana ». BOUTEFEU : départ faible, la branche
  Poudre fait grandir le baril : bras 80 -> 170 px, mèche 4 -> 1,9 s (talent `meche`), recharge 7 -> 2 s, 1 -> 5 barils ; 30 mana, réserve 180 (+ 3/s) ; fiole 60 px ->
  120 à 130 ; ULTIME = bombe : 5 s immobile à la poser à ses pieds (bouger annule et rend le mana, `World.hero_marches`), explosion 15 s après, comptes à rebours sur la
  carte. Vu dans Chromium (partie locale, nids et niveau posés à la main). PAS vu : vraie partie jouée ; sons PAS écoutés ; valeurs = premiers jets.
  Décidé : PAS de tutoriel (l'utilisateur explique lui-même) ; équilibrage des factions en pause, on attend les retours des joueurs.
- ARQUEBUSIERS QUI RECHARGENT (24/12/2026 ; tests `tests/test_dwarves.py`) : ils passent aux tirs PAR COUPS (`UnitDef.burst`) : une balle, puis 5 s à recharger
  (avant : dégâts continus et un tir affiché toutes les 2,2 s) ; 10 -> 7 dps, soit une balle de 35 au lieu de 22 (x 40 / effectif). `World._reload` : sans cible, l'arme se
  recharge quand même et reste prête, départ étalé sur 0,8 s ; en marche, il recharge deux fois moins vite, balle entière. `UnitDef.own_aim` = la règle de la
  faction choisit la cible (tireurs d'élite, mortiers), sinon le monstre le plus proche. Duels (120 or) : battaient tout sauf les cracheurs avec <= 2 % de pertes ;
  maintenant 24 % contre les rats, 50 % contre les trolls. PAS vu dans le navigateur.
- MORTIERS ET CAISSES DE MUNITIONS (24/12/2026 ; `content/factions/moderne.py`, tests `tests/test_moderne.py`) : mortier : portée 700 -> 560, `settle` 2 -> 5 s
  (pilonnage compris ; `game.setup` {régiment: s} = « en place dans n s »), obus 160 -> 130. Chaque plein puise dans une réserve par commandant
  (`Moderne.crates`, `cap` 20 + 5 par caserne moderne, `LOAD` 1 à 3 caisses par type) : pleine hors des vagues, + 1 / 10 s en vague, livraison payée
  (`{"t":"ammo"}` -> `World.order_ammo` : 10 caisses, 250 or, 15 s) ; `_fill` sert dans l'ordre d'arrivée (`turn`), sans condition de tir ; réserve vide : on repart
  dès 30 munitions. IA : commande sous 6 caisses si >= 600 or. État privé `me.crates` {n, cap, eta} (null : autre faction), `hello.supply.loads / delivery`. Client :
  `crateView` (factions/moderne.js), compteur `#crates` à côté de l'or. Vu dans Chromium (compteur, livraison, mise en place). PAS vu : vraie partie jouée.
- MURAILLES ET PORTES (25/12/2026 ; `content/ramparts.py`, tests `tests/test_ramparts.py`, `client/test/rampart.test.mjs`) : un JOUEUR bâtit où il veut, chemins de la
  horde compris (elle détruit ce qui la bloque) ; l'IA les évite toujours (`_ai_can_build`). Palissade -> MURAILLE (type 5 : 40 or le tronçon, 12 s, 2 400 PV, sans
  ouvrier, tout l'ouvrage ou un seul tronçon) -> PORTE (type 6 : 3 tronçons alignés, 90 or, 8 s, neuve = ouverte, PV partagés). MUR : on y monte par l'INTÉRIEUR seulement (côté
  château à la construction ; `flip` retourne tout l'ouvrage si personne n'est dessus) ; dessus = hauteur d'un plateau (portée x 1,25, tirs d'en bas x 0,7), et la mêlée du
  dehors ne touche que le mur (`sheltered`). Il arrête AUSSI les alliés (la palissade, non) : ils font le tour ou passent par une porte ouverte (`_find_walk`) ; sans
  passage, le régiment d'un joueur attend (`reg_shut`, message), celui d'une IA passe par des échelles (`reg_climb`) ; fuyards, volants et ouvriers ne sont jamais bloqués. PORTE
  ouverte : la horde s'y engouffre sans la frapper ; elle ne se ferme pas si un soldat, un ouvrier ou un monstre est dans le passage (`busy`). Un ordre donné sur un mur y range le
  régiment, face au dehors (`garrison`, jumeau client dans `rampart.js`, vecteurs `client/test/garrison.json`). Message `{"t":"wall","b","do": raise|gate|cancel|open|close|flip|
  raze,"one"?}` ; `buildings` : 13e et 14e valeurs d'un tronçon de porte = état (0 percement, 1 fermée, 2 ouverte, 3 occupée) et 1er tronçon. Client : `src/rampart.js`
  (pur : fiche, garnison, dessin par colonnes de pixels à tout angle). Vu dans Chromium (partie locale, murs et orcs posés à la main) : archers sur le mur, orcs arrêtés, porte.
  RACCORDS : deux bouts de murs à moins de 36 px, à tout angle, sont soudés par un arrondi, à l'écran ET dans les grilles (`Ramparts.joints` / `_weld`, jumeau `wallJoints`, vecteurs
  `client/test/joints.json`). MÊLÉE : `_wall_shelter` passe en DERNIER (après provocation, boss, règles de faction) et vaut aussi pour les coups de zone : rien ne traverse un mur ;
  un homme en haut n'est frappé que par un monstre monté ou au pied de l'escalier. Restent possibles : cracheurs, volants, attaques annoncées des boss.
  Un soldat resté dehors contre un mur le longe jusqu'à l'ouverture la plus proche (`Ramparts.skirt`) : nouveau type de mur = le repasser par ce test. Mesure (horde sans fin, 116 tronçons
  posés à travers les lignes, le pire cas) : 14 ms/pas (p95 19) contre 4,6 sans mur ; mur autour de l'armée : 6,5.
  PAS vu : vraie partie jouée ; l'IA ne bâtit ni mur ni porte ; valeurs = premiers jets.
- CHAMPIONS (25/12/2026 ; `content/champions.py`, tests `tests/test_champions.py`, `client/test/champions.test.mjs`) : mini-boss des vagues 3, 6, 9, 12, 18 (toutes les 3, sauf
  boss) : 1, puis 2 dès la 9, 3 dès la 18. Monstre connu (gobelin, orc, troll) en plus gros + UN pouvoir (`TRAITS`) : véloce (horde à < 260 px x 1,35 de vitesse), cuirassé (tirs
  directs et tours x 0,5 ; magie, mêlée et sorts entiers), guérisseur (4 %/s à < 220 px, ni boss ni champion). PV (700 + 130 par vague) et dégâts (24 + 1) x réglages de la partie ; or et XP
  par `prize` (60 + 10 par vague). PAS un boss : gel, recul, provocation marchent. `World.champions` : `trait[u]` (-1 = ordinaire, remis à -1 par les deux fonctions
  d'apparition), `max_hp(units)` à lire au lieu de `ks[.., HP]` pour un monstre, `u_atk` compte aussi pour les monstres. Tiré avec la vague (`incoming[].champs`), sort quand un quart est
  lâché (`due`, compté par `World._waiting`). Messages : `game.champs`, `{"t":"champion","stage": arrive|down}`, `hello.champions`. `CHAMPIONS=0` les coupe (tests, conftest). Client :
  `src/champions.js` (pur), `drawChampions`. Nouveau pouvoir = une ligne de `TRAITS` + son effet + une entrée de `LOOK`. Mesures (vrais réglages) : contre épéistes + archers, 40 s en vague
  3, 67 s en vague 9 ; épéistes seuls ~140 s. IA seule, tout Royaume, graines 1 / 2 : 425 / 721 s tenues contre 522 / 543 sans (non concluant). Vu dans Chromium (posés à la main). PAS vu : vraie
  partie jouée ; sons (existants) PAS écoutés ; valeurs = premiers jets. Bestiaire à venir : docs/FICHES_BESTIAIRE.md (étapes 1 à 3 faites, voir plus bas).
- MONSTRES À PARTICULARITÉ (25/12/2026, docs/FICHES_BESTIAIRE.md étape 1 ; types 81-83, `content/mobs.py`, tests `tests/test_mobs.py`, `client/test/mobs.test.mjs`) : PORTE-PAVOIS (dès la
  vague 4) : tirs directs et tours x 1/3 de face (± 60°), x 0,5 pour ceux qui le suivent à < 70 px, qui règlent leur pas sur le sien (`behind`, refait tous les 5 pas) ; tirs de ZONE, mêlée et
  sorts passent (`Mobs.cover`). SANGLIER (5) : gratte 1 s, charge droit sur 380 px en bousculant 16 hommes au plus (`aoe_dmg` + `knock_units`), 8 s de repos ; lanciers à pied de face
  (`PIKES`) = -35 % PV et assommé 3 s ; troupe lourde, tortue, carré ou obstacle (`World.solid_at`) = assommé ; gel ou recul = charge brisée. TROLL DES MARAIS (9) : +4 % PV/s après 2 s sans
  coup, pas pendant 6 s après une brûlure. Ils REMPLACENT des rats et gobelins de même valeur en or (`mobs.counts`, `wave_plan(…, mobs=True)`) ; possibles champions dès la vague 6. `MOBS=0` les
  coupe (tests, conftest). Messages : `{"t":"boar","stage": scratch|rush|spears|stopped|wall}`, `game.mobs` {grow, stun}. Client : `src/mobs.js` (pur). Sprites
  (`tools/build_bestiary.py` -> MobPavise, MobBoar, MobSwampTroll : 32 px, 8 directions x 10 poses : repos, 4 marche, 3 attaque, 2 chute ; `mob()` et `KINDS[78..80]` dans atlas.js).
  Lignes de ces planches = direction du serveur dans l'ordre (`straight`, corrigé le 25/12 : elles étaient dessinées tournées).
  ATLAS PLEIN à ~94 % (4 096 x 4 032) : les prochaines planches vont dans la 2e image (`page: 1`).
  Duels (120 or) : le pavois bat les archers, perd contre cavaliers et mages ; le sanglier met 12 s à débander des épéistes, 38 s des lanciers. Coût : ~+0,2 ms/pas. Vu dans Chromium (posés
  à la main). PAS vu : vraie partie jouée, effet sur la difficulté d'une partie entière ; valeurs = premiers jets.
- MONSTRES CONTRE LES MURAILLES (25/12/2026, docs/FICHES_BESTIAIRE.md étape 2 ; types 84-86, `content/raiders.py`, tests `tests/test_raiders.py`, `client/test/raiders.test.mjs`) : SAPEUR GOBELIN
  (dès la vague 6, id `gobsapper`) : ignore les soldats, court à l'ouvrage terminé le plus proche (< 900 px, sinon le château), mèche 1,5 s puis - 800 PV ; tué, son baril saute quand même (moitié
  de dégâts s'il est au pied de l'ouvrage) et blesse aussi la horde ; un homme sur un mur est épargné. RÔDEUR (7, `prowler`) : cherche les TIREURS en ligne, bondit de 160 px par-dessus les rangs
  (toutes les 8 s), jamais par-dessus une muraille ; retombé, il reçoit x 1,5 dégâts 5 s. BALISTE ORQUE (13, `orcballista`) : à 500 px, un carreau toutes les 6 s annoncé 2 s avant (300 à l'ouvrage,
  15 % des PV des hommes dans 50 px) ; les ouvrages d'abord, puis les régiments immobiles ; ni à moins de 150 px, ni avec un soldat à moins de 60 px (elle reste alors sur place). Coupés aussi par
  `MOBS=0`. Messages : `sapper {stage: fuse|boom}`, `prowl`, `bolt`. Réutilisable dans sim.py : `hit_building`, `_fell_buildings`, `clear_view`. Client : `src/raiders.js` (pur). Sprites
  originaux (`tools/build_bestiary.py` : MobSapper, MobProwler, MobBallista en cases de 48 px) sur une 2e IMAGE d'atlas : `page: 1` et `size` dans `KINDS` (atlas.js), `atlas.pages[f.page]` ;
  mettre là les prochaines planches, la 1re est pleine. Duels aux vrais réglages : 10 sapeurs sur un mur sans personne = - 4 800 PV, archers dessus = 0 ; 12 rôdeurs : 14 archers sur 30 perdus s'ils sont seuls, 8 avec des épéistes au contact, 0
  sur un mur ; 2 balistes : 29 épéistes immobiles sur 40 perdus en 60 s, 0 cavalier perdu en les chargeant. Vu dans Chromium (posés à la main). PAS vu : vraie partie jouée ; valeurs = premiers jets.
- SPECTRES ET CHEVALIERS NOIRS (25/12/2026, docs/FICHES_BESTIAIRE.md étape 3 ; types 87-88, `content/dark.py`, tests `tests/test_dark.py`, `client/test/dark.test.mjs`) : SPECTRE (dès la vague 8, NUIT
  seulement : `mobs.NIGHTLY`) : va et vient à travers le régiment le plus proche (< 700 px) sans jamais s'arrêter, son contact ôte du moral (`morale_hit`) ; passe les palissades, pas les murailles ni les
  murs de lumière ; armes ordinaires et tours x 1/3 (`DULL`), magie, tirs de zone, héros et sorts entiers. CHEVALIER NOIR (12) : blocs de 12 (`mobs.PACK`, même arrivée, nés déjà rangés sur le même chemin : `Dark.arrive`),
  6 de front, même pas ; coups directs venus de la face DU BLOC (± 60°) x 0,5 ; il pivote à 0,45 rad/s et ne se retourne pas tant qu'il a un ennemi devant ; à 5 hommes, rompu pour de bon. Possible champion
  dès la vague 12. `game.blocks` [[x, y, face, nombre]] -> arc d'acier au sol (`client/src/dark.js`). Coupés par `MOBS=0`. Duels aux vrais réglages : 8 spectres débandent un régiment
  d'épéistes ou d'archers seul, et meurent en ~15 s contre des mages (1 perte) ; un bloc bat épéistes + archers, laisse 13 hommes sur 55 à épéistes + mages, 35 sur 55 à épéistes + cavaliers DE FLANC
  (cavaliers derrière la ligne : tout est perdu). Sprites originaux : `tools/build_bestiary.py` (MobSpectre, MobDarkKnight, `KINDS[84..85]`, 2e image). Vu dans Chromium (posés à la main). PAS vu :
  vraie partie jouée ; valeurs = premiers jets.
- MODE « CONTINUER », ÉTAPE 1 (25/12/2026 ; docs/FICHE_CONTINUER.md ; `content/endless.py`, tests `tests/test_endless.py`, `client/test/endless.test.mjs`) : partie GAGNÉE -> bouton
  « Continuer » (`session {action: "continue"}` -> `World.continue_game`) : tout est gardé, château à 300 PV, pause de 60 s, `World.endless`. Vagues de 6 000 monstres, composition de la vague 20
  (`el.TOP`), plus de nuée ; force `el.growth` : PV x 1,04, dégâts x 1,02 par vague, portée par `World.ks` (`_grow`). Un dégât ou des PV de monstre écrits à la main = `w.mob_hp` / `w.mob_dps`, pas
  `w.s.monster_*`. Boss toutes les 5 vagues (`el.draw`, deux dès la 40), à tuer pour finir la vague, + 30 PV au château. `Settings.waves` reste la vague de la VICTOIRE. PROFIL inscrit à la fin de CHAQUE
  vague (`_report`, `extra` = pas une partie de plus) ; RECORD par nombre de joueurs (colonne `records`), seulement aux réglages Normal ou plus durs (`el.ranked`). Client : `src/endless.js` (pur). Le
  bilan de fin ne se réécrit plus (`scoresFinal`) : ses boutons rataient des clics. Mesure IA seule : ~20 ms/pas, perd à la vague 40 avec 80 000 or en caisse. Vu dans Chromium (victoire et vagues
  forcées). PAS vu : vraie partie jouée. À FAIRE : étape 3 = Éclipse, vague 60 ; plus tard : sauvegarde de partie.
- FORGE SANS FIN (25/12/2026, étape 2 ; `content/forge.py`, tests `tests/test_forge.py`, `client/test/forge.test.mjs`) : partie continuée seulement, cinq améliorations sans dernier rang,
  par commandant (`World.forge`, `rank` [commandant, amélioration]) : Armes (dégâts x 1,05 : troupes, héros, sorts), Armures (reçus x 0,97), Discipline (moral, soins), Fortifications (tours, murs),
  Intendance (or, sortie des régiments). Prix + 3 % par rang. Message `forge {id, n}` ; privé `me.forge` [[rang, prix 1, prix 5, effets, effets suivants]] ; `hello.forge`. NOUVEAU DÉGÂT : par
  `hit_units / hit_unit / zone_damage / ignite_units`, les Armes s'appliquent toutes seules ; `raw=True` pour un montant déjà en part des PV du monstre ; écrit à la main = `x forge.force(owner)`. Coup de
  monstre en PART des PV max = `x forge.share(unités)` (les Armures ne l'affaiblissent pas). Cartes : une personnelle toutes les 5 vagues (`EVERY_ON`), sans vote. L'IA achète (`Forge.ai`). Mesures IA
  (1,5 / 1,2) : vague 40 perdue avec 8 rangs, tenue avec 20 ; vagues 60 et 80 tenues à 43 et 53 rangs. Vu dans Chromium (victoire forcée). PAS vu : vraie partie jouée, réglage Normal.
- RETOURS DE PARTIE (24/12/2026 ; tests `tests/test_aihelp.py`, `client/test/mouselock.test.mjs`) : ENTRAIDE DES IA (`content/aihelp.py`, `World.support`) : besoin d'un
  secteur = PV des monstres à < 2 600 px du QG / dégâts par seconde de ses défenseurs ; une IA calme prête jusqu'à 3 régiments (`support.to`) au secteur qui plie, puis
  les reprend ; un ping « à l'aide » / « défendez » (`support.call`) les fait venir. `AI_HELP=0` la coupe (tests, conftest). SOURIS GARDÉE DANS L'ÉCRAN
  (`client/src/mouselock.js`) : en plein écran, menu fermé, Pointer Lock + curseur dessiné ; chaque événement de souris est rejoué sous ce curseur (survol = classe `.vhover`,
  infobulles, molette) : `setPointerCapture` échoue sous verrou, le mettre dans un `try`. Clic droit : menu du navigateur coupé partout sauf champs de texte. GAMBLER :
  l'effet écrit sur les cartes vient du serveur (`card_text`, même calcul que le sort). `python -m tools.balance` = une partie IA -> JSON, `--report` = bilan par troupe.
  Vu dans Chromium (un seul écran, déplacements de souris simulés). PAS vu : deux vrais écrans, vraie partie jouée ; effet de l'entraide sur la durée tenue : mesure en cours.
- LUMIÈRES (24/12/2026, client seul ; `client/src/lighting.js` pur, `lightlayer.js` Pixi, tests `client/test/lighting.test.mjs`) : deux textures hors écran par image
  (`mask` = ombres, `lamps` = lampes, la nuit seulement) puis UN rectangle plein écran en mode `multiply` entre le terrain et les unités (shader GLSL : ciel x ombre x nuages
  + lampes). OMBRES PORTÉES qui tournent avec l'heure (`skyAt`) : soldats, bâtiments, boss, et tout Sprite de décor d'au moins 24 px de haut posé par `drawMap`
  (`lamps.setDecor` : un nouvel arbre a son ombre sans rien ajouter). NUIT plus sombre, éclairée par 8 torches autour du château, fenêtres des casernes (`EMISSIVE`),
  brasiers des tours, lanternes des régiments, sorts, tirs, feu, nids, reliques (`lightsNow` dans main.js) ; les unités prennent la lumière par leur teinte (`LightGrid`) et
  gardent un minimum (`UNIT_LIFT`) : lisibles dans le noir. Le jour garde les couleurs d'origine (`dayclock.js light`), testé. ONDE DE CHOC : filtre sur `world`, 3 au plus,
  posé seulement pendant une grosse explosion. Nouvelle lumière = une entrée de `ANIM_LIGHTS` (effet animé) ou `FLASHES` (sort). Réglages > Image : deux cases
  (`localStorage['commandants.graphics']`) ; décochée, l'ancien rendu revient. Mesures SANS GPU, 4 549 unités, médiane JavaScript par image : ~+0,5 ms le jour, +1 à 2 ms la nuit.
  AVEC LE DÉCOR (nature.js) : `setNature` = ombres des arbres par carré de carte, créées quand on les voit ; cristaux et champignons (`GLOW`) éclairent la nuit ;
  lumières actives = nuages du shader, `nature.shade` cachée (jamais les deux).
  Vu dans Chromium sans GPU (partie locale) : matin, midi, soir, nuit, forêt, plateau, combat, onde. PAS vu : images/s avec un vrai GPU, vraie partie jouée, lumières de chaque
  boss et héros une par une.
- AMBIANCE (24/12/2026, client seul ; `client/src/ambience.js` pur, `ambiencelayer.js` Pixi, tests `client/test/ambience.test.mjs`) : BRUME (shader, sur le terrain, SOUS les
  unités) : `mistAt(heure)`, pleine à l'aube, levée le matin, légère la nuit, absente autour du château ; violette aux arrivées de la horde et sur les nids. ALLÉGÉE le 25/12 (retour de
  l'utilisateur : elle cachait le terrain) : opacité au plus `MIST_MAX` 0,24 / `HAZE_MAX` 0,28 (avant 0,52 / 0,55), ombres de nuages `CLOUD` 0,09 (avant 0,17) ; ne pas remonter. FUMÉES ET BRAISES sans
  liste à tenir : la position d'une bouffée est une fonction du temps et de sa source (`SOURCES`, `puffs`) ; cheminées des casernes (`VENTS`, en pixels de Halls.png), torches, nids, feu
  des dragons, nuage après une grosse explosion (`BOOMS`). SIGNAL UTILE : bâtiment ou château sous 60 % de PV = fumée noire, sous 30 % = il brûle et éclaire (`hurt`). Nouvelle fumée = une
  entrée de `SOURCES`. HALO des sorts (`drawHalo`) : lueur autour des effets seulement, leurs pixels restent nets ; ESSAI, DÉCOCHÉ par défaut (Réglages > Image). Brume et fumées suivent la
  case « Décor animé ». Mesures SANS GPU, 4 600 unités, carte entière à l'écran ou presque, médiane JavaScript par image : tout coupé 6-7 ms, lumières 7,4-8,2 le jour et 8,2-10,1 la nuit,
  avec l'ambiance 7,2-8,3 et 9,6-12,1. Vu dans Chromium (partie locale) : aube, jour, nuit, forêt, arrivée, bâtiments en feu, 12 effets avec et sans halo. PAS vu : GPU réel, vraie partie jouée,
  halo sur les sorts dessinés par les héros, spores des nids, feu des dragons.
- LISIBILITÉ (17/12/2026) : plus de rectangle d'emprise autour des régiments ni d'anneau de couleur sous le héros ; un régiment
  choisi = petit anneau blanc sous chaque soldat (`SELECT_STYLE` de halos.js, passe de `drawHalos`), héros choisi = anneau aplati.
  Drapeau, sigle et étiquette suivent la position INTERPOLÉE du régiment (`protocol.js regPose`, `pcx/pcy/pface` gardés du snapshot
  précédent) : plus de saccades à 10 Hz. Étiquette (`drawBadge`) grande et OPAQUE pour tous : 54 px d'écran, jauges de 6 px, effectif
  en 17 px, flèches de tendance plus grosses ; un peu réduite très dézoomé (chevauchements). Barre de vie du héros 64 x 9 px.
- CRI DE RALLIEMENT = RÉGÉNÉRATION (17/12) : `Rally(morale, heal, duration=8)` : moral tout de suite, `heal` (part des PV max) rendu peu
  à peu pendant `duration` (`reg_regen`, `reg_regen_t`, `World._update_regen`, gratuit sans régénération en cours) ; `game.buffs` a une
  4e valeur = s de régénération restantes (halo vert à croix qui montent, `REGEN_STYLE`).
- APERÇU DES ORDRES (17/12/2026) : plus de trait blanc. Pendant le clic droit (glissé ou non) et pendant la marche des
  régiments choisis, chaque soldat est dessiné à sa place d'ARRIVÉE, dans la formation de son régiment, avec un chevron
  devant (`drawGhosts` dans main.js). `formations.js slotOffsets / slotPoints` (jumeau de `slot_offsets`) et `controls.js
  planLine` (jumeau de `World.order_line`, arrondi au pair de Python compris) ; vecteurs communs `client/test/slots.json`,
  `plan.json` vérifiés par `server/tests/test_client_twins.py` (`python -m tests.test_client_twins` les régénère).
  Vérifié dans le navigateur (ligne, colonne, carré, pendant le tracé et la marche).

## Protocole (binaire, petit-boutiste) — décrit en détail dans `sim.py` (World.snapshot) et `protocol.js`
En-tête 16 o, régiments 18 o chacun (état — bits 0-1 état, bit 2 en marche, bits 3-5 formation —, moral, effectifs, commandant, type, orientation, largeur, centre et
objectif) ; keyframe = unités de 8 o (id, x, y en 1/8 px, type, flags) ; delta = masque
des vivants + nouvelles unités (8 o) + (dx, dy, flags) sur 3 o par unité ; puis, dans les deux, un bloc de TIRS
VISIBLES (u16 + 6 o par tir : tireur, point visé en px ; seuls les deltas en contiennent). SAUT (17/12) : une unité qui a
bougé de plus de ±127 (bond du héros) est renvoyée en entier dans le delta avec le bit 7 des flags (`FLAG_JUMP`) : le client
la place d'un coup sans la compter morte (avant : elle glissait ~2 s). Toute modification se fait ENSEMBLE dans
`sim.py`, `protocol.js`, `tests/test_sim.py` (classe Client) et `client/test/protocol.test.mjs`.
Client -> serveur (JSON, validé par `app/models.py`) : `{"t":"join","name","seat"?,"auth"?,"faction"?,"hero"?,"owner"?}` (réponse
`{"t":"you","owner","seat"}` + `players` à tous, avec `away` = joueurs déconnectés au siège réservé et `factions` =
faction de chaque commandant), `{"t":"faction","faction"}` (changer de faction au salon : la partie pas encore commencée
est relancée avec l'armée de départ de cette faction), `{"t":"recruit","kind"}` (un type de SA faction),
`{"t":"auth","token"?}` (connexion / déconnexion d'un compte en cours de partie), `{"t":"leave"}` (quitter depuis le menu : le
commandant retourne tout de suite à l'IA), en fin de partie le serveur
envoie `{"t":"profile"}` aux joueurs connectés à un compte. HTTP : `/api/register`, `/api/login` (corps
`{name,password}`), `/api/me`, `/api/logout` (en-tête `Authorization: Bearer …`). Client : `src/account.js`.
Interface (11/12/2026) : menu principal (`#menu` : rejoindre / reprendre / quitter, compte, volumes général-musique-
effets) ; barre du haut (or, vague, QG, joueurs) ; barre de commandes en bas (sélection, casernes, ordres) ; F3 =
mesures. Musique : `public/music/` (Suno, voir CREDITS.md), lue en boucle par `audio.js` (mixeur à 3 bus).
`{"t":"line","regs":[…],"ax","ay","bx","by"}`. La géométrie des régiments côté client est dans `src/controls.js`.
Factions (étape 4a, 11/12/2026) : `sim.FACTIONS` (casernes, armée de départ, réserve et garde de l'IA). Types :
0-3 Royaume, 4-7 monstres (numéros inchangés), 8 cavalier, 9 gardien, 10 brise-fer, 11 arquebusier, 12 héros
(H2 : format binaire INCHANGÉ ; héros mort = régiment à l'état 2 avec 0 vivant ; PV et compte à rebours dans le
JSON `game.heroes`) ; `hello` envoie `costs` par type (13), `factions` (casernes de chaque faction), `roster_max` (5 casernes par commandant) ;
`me.depot` a une case par type. Particularités par type : `KIND_CHARGE`, `MORALE_TAKEN`,
`BONUS[attaquant, cible]` (contres). Le serveur réel mélange les factions des IA (`FACTIONS=royaume,nains,…`) ;
`Settings()` reste « tout Royaume » pour les tests. Sprites des nouvelles troupes : MiniWorld (cases de 16 px,
4 directions, voir `atlas.js`).

## Commandes (Windows, depuis la racine du projet)
```bat
start-windows.bat                     :: serveur 8100 + client 5174 + navigateur

cd server
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8100
.venv\Scripts\python.exe -m pytest -q          :: OBLIGATOIRE avant de conclure une modification serveur
.venv\Scripts\python.exe -m pytest -q -n 4 --dist worksteal     :: la même suite en parallèle (comme la CI ; pytest-xdist)
.venv\Scripts\ruff.exe check .
.venv\Scripts\python.exe -m tools.bench --seconds 120 [--monsters 3000]

cd e2e             :: test de bout en bout (vrai serveur + vrai client + Chromium) : npm ci, npx playwright install chromium, npm test

cd client
npm run dev        :: http://localhost:5174 (bench : /bench.html?engine=pixi&n=5000)
npm test
npm run build
```
Ports 8100 / 5174 (Barricade : 8000 / 5173). Réglage serveur : `MONSTERS` (taille de la horde, 4000).
Dans le navigateur (dev) : `window.__commandants` = `{ app, state, net }`.

## Règles de travail
- Toute règle de jeu va dans `sim.py` avec un test ; garder la simulation vectorisée (pas de boucle Python par
  unité dans le chemin chaud) et relancer `tools.bench` après un changement de simulation.
- Après un changement visuel, dis honnêtement ce que tu as vérifié (lancé dans le navigateur ou non) ; pour des
  images/s, le panneau du navigateur doit être visible.
- Déploiement : `git push` sur main = tests puis redéploiement Coolify (voir README). Ne jamais toucher aux autres
  services du VPS.

## Prochaines étapes
1. v1 (suite, voir ROADMAP) : 1d moral plus riche (flancs,
   charge, encerclement) ; 1e vagues, défaite / victoire, IA des commandants ; reconnexion à une partie en cours.
2. Sprites CC0 animés (choisir avec l'utilisateur), comptes + sauvegarde (SQLite sur volume Docker).
3. Races, bestiaire complet, soigneurs, volants, boss ; équilibrage.
