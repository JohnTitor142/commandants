# Héros : conception et architecture (11/12/2026)

Document de CONCEPTION : aucun code écrit à ce stade. À lire avec [CLAUDE.md](../CLAUDE.md) et
[ROADMAP.md](ROADMAP.md). Les idées de personnages de l'utilisateur iront dans `docs/heroes/idees.md`.

## 1. Décisions prises avec l'utilisateur (11/12/2026)
| Sujet | Décision |
|---|---|
| Nature du héros | Un **personnage sur la carte**, déplacé et lancé à la MOBA (déplacement, attaque, sorts). Sélection rapide par raccourci. Les groupes de contrôle (Ctrl + chiffre) seront faits pour toutes les unités |
| Mort | Le héros meurt et **réapparaît** après un délai qui dépend de la manche : de 15 s (manche 1) à 60 s (manche 20) |
| Expérience | **Passive** : vient des monstres tués par le héros ET par ses troupes, créditée même si le héros est mort. Peut aussi venir de son mini-jeu |
| Progression | Repart de **zéro à chaque partie** (niveau 1, arbre vierge). Méta-progrès sur compte possible plus tard (prévoir un crochet, ne rien construire) |
| Lobby | Avant la partie, chaque joueur choisit **héros** et **race** ; le héros n'est pas lié à la race (aucune hypothèse à coder là-dessus, pour pouvoir restreindre plus tard) |
| Sièges sans joueur | L'IA joue **aussi un héros** (choix dans le même catalogue) |
| Sélection du héros | Touche `²` par défaut. **Tous les raccourcis sont modifiables** dans les paramètres et **enregistrés avec le compte** (invité : stockage local). On les lie au code physique de la touche (`KeyboardEvent.code`), pas à la lettre : AZERTY et QWERTY se valent |
| Sorts du héros | Touches `1 2 3 4` par défaut |
| Résurrection | Réapparition immédiate à la fin de la vague (sans attendre le délai) |
| Niveaux | **21 niveaux**, 1 point de talent par niveau ; arbre à concevoir héros par héros (contenu des niveaux : plus tard). Le niveau max doit être atteint avant la fin (vers la vague 15-17) pour en profiter quelques vagues. Les troupes ont aussi des compétences |
| Héros IA | Suit le combat **prudemment** : recule quand ses PV sont à moitié. Ne se sert **pas** de sa mécanique spéciale (Taiko, etc.) pour l'instant, ce qui simplifie l'IA |
| Soin au QG | Tout héros se régénère **doucement à proximité du QG** (bonus de régénération de PV et de mana dans un rayon) : sert à tous les héros, pas seulement à l'IA |
| Contrôles | Groupes : Ctrl + chiffre / chiffre. Sorts sur des lettres. Caméra : flèches, bord d'écran (vitesse réglable), mini-carte cliquable |
| Contenu d'un héros | Statistiques MOBA, sorts, arbre de talents (déblocage et amélioration), et une **mécanique spéciale unique** par héros |

## 2. Principes
1. **Troupes et monstres : numpy, données, pas d'objets.** Le chemin chaud (~3 000 unités, 5 ms par pas) interdit
   une classe par unité. Un type d'unité = une ligne de données (`UnitDef`) ; un comportement spécial (soigneur,
   boss qui se divise) = une fonction vectorisée branchée sur un drapeau du type.
2. **Héros : objets Python** (4 au plus par partie), hors du chemin vectorisé. Composition, pas héritage :
   un héros = données + une mécanique enfichable.
3. **Ajouter un héros ne touche ni le protocole ni `sim.py`** : un fichier serveur, un fichier client, un test
   générique qui les valide.
4. **Le serveur fait autorité.** Pour un mini-jeu d'adresse (Taiko), le client juge la précision (horloge audio
   locale) et envoie un résumé ; le serveur **borne** (score maximal de la partition, cadence maximale) et applique
   l'effet. Principe général : le client joue, le serveur plafonne.

## 3. Organisation du code
```
server/app/content/
  stats.py          Stat (enum), Stats (base + croissance), résolveur de modificateurs
  units.py          UnitDef + registre des troupes / monstres (remplace les constantes éparses de sim.py)
  heroes/__init__.py   registre HEROES (id -> HeroDef) ; chargement automatique du dossier
  heroes/<id>.py       un fichier par héros : HeroDef(stats, spells, talents, mechanic)
  spells.py         SpellDef + briques d'effets génériques (zone, soin, aura, invocation, dash, état)
  talents.py        TalentNode / arbre, validation (graphe sans cycle, prérequis)
  mechanics.py      classe de base HeroMechanic (crochets) ; mécaniques par héros dans heroes/<id>.py
server/app/hero.py  Hero : instance vivante (position, PV, mana, niveau, XP, rangs, recharges, mort / réapparition)
client/src/heroes/<id>.js   interface propre au héros (panneau, touches) ; registre dans heroes/index.js
```

### Statistiques
PV, régén. PV, attaque, armure, résistance magique, portée, vitesse d'attaque, vitesse de déplacement, taux de
critique, dégâts de critique, mana, régén. mana, réduction de recharge, vol de vie, + **aura de commandement**
(rayon et puissance sur les troupes proches). Valeur finale : `(base(niveau) + bonus fixes) x multiplicateurs`,
calculée en un seul endroit ; talents, sorts, effets temporaires n'ajoutent que des **modificateurs** (avec source,
pour pouvoir les retirer). Liste ouverte : on ajoute une `Stat` sans toucher au reste.

### Sorts
`SpellDef` : id, cible (aucune / point / unité / ligne), coût en mana, recharge, rangs, effet. L'effet se compose de
briques génériques ; un sort réellement original est une fonction dédiée dans le fichier du héros.

### Arbre de talents
Graphe de `TalentNode` : id, prérequis, coût en points, effet (modificateur de stat, rang de sort, **modification**
de sort, déblocage d'une capacité de la mécanique). Points gagnés par niveau. Message `{"t":"talent","node"}`,
validé par le serveur (prérequis, points). L'état de l'arbre est dans l'état privé du joueur.

### Mécanique spéciale (le « Taiko »)
Classe `HeroMechanic` : `on_tick(dt)`, `on_cast(spell)`, `on_input(data)`, `state_for_client()`, `grant_xp()`.
Un seul message générique client -> serveur `{"t":"hero_input","data":{…}}` relayé à la mécanique ; un seul message
serveur -> client (état privé, `me.hero`). Le côté client est un module `heroes/<id>.js` qui dessine son panneau
(ex. tambour dépliable en haut) et envoie ses résumés. Les touches sont réglables dans les options.
Exemple Taiko : le client juge les notes, envoie `{combo, score, mode}` toutes les ~0,5 s ; le serveur vérifie la
plausibilité puis applique : moral des troupes proches / or / dégâts selon le mode (lié aux sorts appris).

## 4. Le héros dans la simulation
- **Position** : le héros est une unité du flux binaire (type réservé, drapeau « héros »), donc interpolé et
  affiché gratuitement. **État** (PV, mana, niveau, XP, recharges, effets) : message JSON, public (barres de vie de
  tous les héros, toutes les 0,5 s) et privé (détail pour son propriétaire, dont talents).
- **Ordres** : déplacer, attaquer, attaque-déplacement, lancer un sort (Q W E R + cible). Nouveaux messages
  `hero_move`, `hero_cast`. Sélection : raccourci dédié (à choisir, `H` est pris par la caméra), double appui = caméra.
- **Cible des monstres** : le héros s'ajoute aux sources de la carte de flux (comme les soldats en ligne), avec un
  poids à régler. Il subit mêlée, tirs, zones.
- **Mort / réapparition** : délai `15 + (vague-1) x 45/19` secondes, réapparition au QG ; pendant la mort, l'XP continue.
- **XP** : même attribution que l'or (déjà partagé entre commandants dont les soldats ont frappé) ; courbe de
  niveaux à définir (niveau max ~15-20 pour 20 vagues). Bonus d'XP possible depuis la mécanique spéciale.
- **Lobby** : phase `lobby` avant `game`. Messages `pick {hero, faction}`, `ready`. Départ quand tous prêts (ou
  l'hôte). Siège non pris = IA. Reprise de session par jeton de siège inchangée. Un héros IA : à décider.

## 4b. Sélection mixte et carte de commandes (modèle des RTS existants)
Référence : StarCraft II et Warcraft III (sélection mixte), Age of Empires (une carte par type).
- **Sous-groupes.** La sélection peut mélanger héros et régiments de types différents. Elle est découpée en
  sous-groupes par type, triés par priorité (**héros d'abord**, puis les types d'unités). Le **sous-groupe actif**
  (le premier par défaut) détermine la **carte de commandes** affichée : ses compétences, ses boutons.
- **Changer de sous-groupe** : `Maj+Tab`, ou clic sur son portrait dans la barre de sélection. Ctrl + clic sur
  un régiment sélectionne tous ceux du même type. Maj + clic sur un portrait le retire de la sélection.
- **Ordres communs** (déplacer, attaquer, tracer la ligne) : toujours pour toute la sélection, quel que soit le
  sous-groupe actif.
- **Compétence de troupe** : elle s'applique aux régiments du sous-groupe actif qui peuvent la lancer (un seul à la
  fois pour un sort ciblé : celui dont la recharge est prête et qui est le plus proche ; tous pour un mode ou une
  posture). Les compétences passives ou en bascule (formation, posture) se règlent sur toute la sous-sélection.
- **Le héros échappe à la règle** : ses sorts (`1 2 3 4`) se lancent **sans le sélectionner**, comme dans un MOBA
  (« lancement rapide » : toujours disponibles tant qu'il est vivant). On peut donc avoir toute l'armée sélectionnée
  et lancer un sort du héros. Sa carte de commandes complète apparaît seulement quand il est le sous-groupe actif.
- **Les touches de compétences de troupe** sont sur une grille de touches physiques, la même case pour la même
  position quel que soit le type d'unité, comme dans les RTS.
- **Groupes de contrôle (décidé)** : Ctrl + chiffre crée, chiffre sélectionne, comme dans tous les RTS ; double appui =
  centrer la caméra. Les sorts du héros passent donc sur des **lettres** (voir « Raccourcis par défaut »).

### Raccourcis par défaut (tous modifiables, liés aux codes physiques)
| Fonction | Touches |
|---|---|
| Sorts du héros (lancement rapide) | rangée physique `Q W E R` (soit `A Z E R` en AZERTY) |
| Ordres classiques de RTS (sélection entière) | `M` déplacer, `A` attaque-déplacement (puis clic), `S` stop, `H` tenir la position, `P` patrouille (clic = 1re borne, puis 2e), Maj + ordre = **file d'ordres** ; clic droit = déplacer / attaquer selon la cible |
| Compétences du sous-groupe actif (jusqu'à 4) | rangée physique `Z X C V` |
| Sélectionner le héros | `²` (code `Backquote`) |
| Groupes de contrôle | Ctrl + chiffre (créer), chiffre (rappeler), double appui (centrer) |
| Caméra | **flèches** + **bord de l'écran** (vitesse de défilement réglable) + **mini-carte cliquable** ; clic molette glissé et molette (zoom) inchangés |
| Divers | `Tab` tableau des scores, `Maj+Tab` sous-groupe suivant, Ctrl + `A` tout sélectionner, `Échap` annuler |
`ZQSD` (caméra actuelle) est libéré. Les **ordres classiques** gardent leurs lettres historiques des RTS (`A`, `S`, `H`,
`P`, `M`), les compétences de troupe vont donc sur `Z X C V` (4 par type, à revoir si un type en demande plus).
La mini-carte, prévue à l'étape 5, devient **un prérequis** de ce changement de caméra. **Plein écran** (API
Fullscreen, bouton + touche `F11`) : en plein écran la souris ne peut plus sortir de la fenêtre, donc le défilement au
bord est fiable (verrou de pointeur en plus si besoin) ; hors plein écran, marge de quelques pixels et défilement au
bord désactivable.
Nouveaux ordres côté serveur : attaque-déplacement (le régiment avance et engage ce qu'il croise), stop, **tenir la
position** (ne bouge pas, tire / frappe à portée seulement), patrouille, file d'ordres (liste par régiment). Ils
sont en données (`orders`) et partagés par héros et régiments.
- Le client ne calcule rien : il envoie l'ordre avec la liste des régiments et le serveur choisit qui lance.
- Données : chaque type d'unité déclare ses compétences (`UnitDef.abilities`), qui utilisent les mêmes briques que les
  sorts de héros.
- Raccourcis enregistrés avec le compte : champ `keybinds` (JSON) dans le profil SQLite, route `/api/me` étendue ;
  le client charge les valeurs par défaut puis applique les surcharges ; un invité les garde en `localStorage`.

## 5. Tests prévus
- Générique, sur tout le registre : stats valides, sorts cités existants, arbre de talents sans cycle ni
  prérequis inconnu, fichier client présent, nom et description non vides.
- Résolveur de stats : ordre des modificateurs, retrait d'un modificateur par source.
- Cycle de vie : mort, réapparition selon la manche, XP créditée pendant la mort, montée de niveau et points.
- Mécanique : le serveur rejette un résumé impossible (score ou cadence au-dessus du maximum).
- Protocole : `protocol.js` / `test_sim.py` / `protocol.test.mjs` modifiés ENSEMBLE (règle existante).
- Banc : `tools.bench` avant / après (le héros ne doit pas coûter plus de quelques dixièmes de ms).

## 6. Découpage proposé (chaque étape jouable et testée)
- **H0 — refactor sans changement de comportement** : `content/units.py` (données des types d'unités tirées de
  `sim.py`), registre, tests verts, banc identique.
- **H1 — lobby** : phase, choix héros + faction, prêt, départ.
- **H2 — héros minimal** : une entité contrôlée, sélection par raccourci, attaque de base, cible des monstres, mort
  et réapparition, héros « socle » sans sorts.
- **H3 — statistiques, XP, niveaux** : résolveur, courbe de niveaux, barre de vie / d'XP.
- **H4 — sorts** : cadre + premier héros simple avec ses 4 sorts.
- **H5 — arbre de talents** : données, validation, interface. FAIT le 11/12/2026 (arbre générique du héros socle, 3 branches ; les arbres propres à chaque héros viendront avec eux).
- **H6 — mécanique enfichable** : `HeroMechanic`, `hero_input`, puis le Taiko. FAIT le 12/12/2026 (`HeroMechanic`, `hero_input`, choix du héros au salon, Taiko ; compétences de troupes pas faites : voir CLAUDE.md).
- **En parallèle, indépendant** : groupes de contrôle (Ctrl + chiffre) pour tous les régiments.

## 7. Questions ouvertes
Tranchées le 11/12 : héros IA, touche `²`, résurrection immédiate en fin de vague, 21 niveaux / 1 point par niveau,
sélection mixte (section 4b).
Aussi tranchées : groupes Ctrl + chiffre, sorts sur lettres, caméra aux flèches / bord / mini-carte, niveau max
atteint avant la fin, héros IA prudent sans mécanique spéciale, soin lent près du QG.
1. ~~Attaque-déplacement~~ TRANCHÉ : ordres classiques de RTS (déplacer, attaque-déplacement, stop, tenir la
   position, patrouille, file d'ordres) ; plein écran pour le défilement au bord.
2. **Soin au QG** (accord de principe) : rayon et vitesse (ex. 2 % des PV max par seconde dans 300 px ?) à régler en
   jouant ; le même bonus s'applique aussi aux troupes qui se reforment.
3. **Mini-carte** (accord de principe) : héros et vagues visibles, ping pour les alliés ; taille à régler.
4. **Contenu des 21 niveaux** : par héros (avec l'arbre de talents), quand les idées seront écrites.
5. Idées de personnages : `docs/heroes/idees.md` (à écrire par l'utilisateur).
6. **Courbe d'XP calibrée le 12/12** (3 parties IA, graines 1-3 ; l'XP gagnée vaut ~98 % de l'XP des monstres de la
   vague, répartie sur 4 commandants ; extrapolée au-delà de la vague 16). XP cumulée `XP_LEVELS` = 0, 70, 200, 370,
   590, 860, 1180, 1550, 1970, 2440, 2960, 3530, 4150, 4820, 5530, 6300, 7120, 7980, 8900, 9860, 10880.
   Commandant moyen : niveau 2 (v1), 4 (v3), 7 (v5), 11 (v8), 13 (v10), 16 (v12), 18 (v14), 19 (v15), 21 (v16).
   **À régler en jouant** : la pression est inégale, le centre atteint le niveau 21 vers les vagues 8-9, les flancs
   vers 13-18 (piste : partager une part de l'XP entre tous les commandants).

## 8. Ordre de travail révisé (chaque étape jouable et testée)
Les contrôles changent la caméra, donc les placer **avant** le héros :
- **H0** refactor des données d'unités ; **C1** raccourcis modifiables (module `keybinds`, enregistrés avec le
  compte) ; **C2** caméra (flèches, bord, vitesse réglable) + **mini-carte cliquable** ; **C3** groupes de contrôle ;
  **C4** sous-groupes et carte de commandes (sans compétences au début) ;
- puis H1 lobby, H2 héros minimal (avec soin au QG et IA prudente), H3 stats / XP, H4 sorts, H5 talents,
  H6 mécaniques (Taiko) et compétences de troupes.

## 9. Ce que les premiers héros exigent du cadre (analyse du 11/12/2026)
Héros lus : Taiko, Gambler, Tyran (`docs/heroes/idees.md`). Le cadre `HeroDef + HeroMechanic` tient, mais il faut
ajouter ces **services du monde** que les mécaniques et sorts appellent (jamais de code spécial dans `sim.py`) :
| Service | Besoin (héros) |
|---|---|
| **États (status)** sur héros et régiments : durée, modificateurs, `on_expire` | motivation (Taiko), moral au-dessus du max, « ignore le moral » puis mort de fatigue (Tyran), soins / dégâts |
| **Économie** : donner / retirer de l'or, multiplicateur d'or par tué, par commandant | or du Taiko, mises du Gambler, x2 de l'ultime du Tyran |
| **Projectiles et zones** créés par un héros (dégâts, soins, onde de choc, bombardement retardé) | combos du Taiko, bombardement du Tyran, dé du Gambler |
| **Invocation** avec plafond | garde d'élite du Tyran (1 à la fois) |
| **Hasard serveur** : une graine par partie, tests déterministes | dés, tarot, marchés |
| **Emplacement de sort dynamique** : un slot peut être remplacé par un autre sort jusqu'à usage | tarot du Gambler |
| **Demande entre joueurs** : `prompt` envoyé à un autre commandant (accepter / refuser, délai, un bot accepte toujours) | duel de dés du Gambler |
| **Effets sur alliés ET sur ses propres troupes** (soin ou dégâts de zone sans distinction) | dé du Gambler |
| **Mort volontaire / mutuelle du héros** | duel à 12-12 du Gambler |

Deux familles de mécaniques, à nommer dans `HeroMechanic` :
- **Adresse jugée par le client** (Taiko) : le client note, le serveur borne. La note « parfait » est invérifiable
  exactement : on borne par la partition et la cadence (acceptable : coop, pas de classement).
- **Autorité serveur** (Gambler) : le serveur simule le marché (marche aléatoire à régimes et sauts), envoie les cours,
  exécute achat / vente (c'est de l'or). Le client n'est qu'une interface.

**Point lourd : la rébellion du Tyran.** Des troupes qui deviennent ennemies imposent une notion d'**équipe** dans la
simulation (aujourd'hui : soldats contre monstres). Piste simple à valider : un régiment rebelle est converti en
unités de **type « renégat »** (statistiques du type d'origine, côté monstres, attaquées par les soldats) ; pas de
vraie équipe. À trancher avant d'implémenter ce héros ; les deux autres n'ont pas ce problème.
Taiko et Gambler sont réalisables sans la rébellion : le Tyran vient après les services ci-dessus.

FAIT pour le Gambler le 12/12/2026 : économie, hasard serveur, emplacement dynamique (tarot), demande entre joueurs (`ask`),
mort volontaire / mutuelle. Restent pour le Tyran : états, invocation, bombardement, rébellion.

Ordre de difficulté proposé pour les premiers héros : **Tyran sans rébellion** (états, invocation, bombardement) ->
**Taiko** (mini-jeu client) -> **Gambler** (hasard, marché, prompt) -> rébellion.

## 10. Confort (idées du 11/12/2026)
1. **Icônes de régiment** : une pastille de CLASSE (corps à corps, distance, soutien, tank ; forme ou couleur du
   fond) + une icône propre au TYPE, à côté du drapeau ; **jauge de moral** (verte -> jaune -> rouge, à 0 = déroute)
   sous l'icône. Rendu : sprites de l'atlas (pas de texte), à zoom lointain une icône plus grande reste lisible.
   Donnée : `UnitDef.role` et `UnitDef.icon`.
2. **Sélection plus facile** : aujourd'hui `pickRegiment(regs, x, y, owner, spacing, radius = 40)` (controls.js)
   ne touche qu'autour du centre / drapeau. À faire : cliquer sur **n'importe quel soldat** (distance au soldat le
   plus proche, ou à l'enveloppe du régiment), et sur l'**icône**.
3. **Blocage des régiments** : aujourd'hui `STUCK_WAIT = 3 s` -> le régiment « passe en force » (les soldats
   s'écartent) : c'est le contraire de ce qui est voulu. Nouveau comportement : un régiment **attend** devant un autre
   (indicateur « bloqué »), avec contournement, sans traversée. Exceptions : la **cavalerie bouscule** (pousse le
   régiment gêné de côté, en lui coûtant du moral peut-être) et les **volants** sont sur un autre plan. Risque : les
   blocages mutuels (deux régiments face à face) : résoudre par priorité (celui qui a l'ordre le plus ancien passe, l'autre
   se range) plutôt que par traversée. À tester avec des cas de croisement.
4. **Voix d'acquiescement** : à chaque ordre de déplacement / d'attaque, un cri bref par faction ou par type
   (« Hup ! », « Ha ! », « Grr »), 2-3 variantes, un seul son à la fois et au plus un toutes les ~0,3 s pour ne pas
   saturer ; plus grave pour les gros. Dans `audio.js` (mixeur déjà en place) ; sons CC0 à proposer à l'utilisateur
   avant de télécharger (règle du projet).

## 11. Décisions du 11/12/2026 (suite)
- **Rébellion (Tyran)** : validée avec la piste « renégats » (régiment converti en unités de type renégat, côté
  monstres). Exigence : **elle doit se COMPRENDRE** : avertissement avant (jauge de moral trop élevé qui monte, alerte
  « mutinerie imminente »), signal net au moment du basculement (cri, message dans le fil, couleur de l'équipe qui
  change, icône de régiment barrée / rouge). Reste à décider : définitif ou retour au calme si le moral retombe.
- **Icônes de régiment** : forme = RÔLE (bouclier = tank, épée = mêlée, arc = distance, croix = soutien…) ; couleur =
  JOUEUR (celle du commandant). L'icône propre au type s'ajoute à côté.
- **Héros** : d'autres personnages viendront ; le catalogue doit rester ouvert (un fichier par héros, aucun code
  commun à modifier).
