# Révision des factions : identité et profondeur

## Contexte
Aujourd'hui, les factions diffèrent surtout par les chiffres : presque toutes les compétences sont un multiplicateur
temporaire. Objectif : **reconnaître une faction à sa façon de jouer**.

Principes validés : une faction = une boucle de jeu avec une faiblesse ; une unité = un comportement ; la profondeur vient
du placement et des combinaisons ; armées asymétriques.

**Règle ajoutée : chaque faction doit pouvoir toucher les volants** (portée >= 60), dès le niveau 1 d'une caserne.
Seuls les morts-vivants ne la respectent pas (nécromanciens au niveau 2) : ils reçoivent des archers squelettes au
niveau 1. Un test dans `content/halls.validate` garantit la règle.

## Les 8 boucles (chiffres = premiers jets)

### Royaume : l'ordre de bataille
Deux régiments **d'armes différentes** côte à côte se protègent. Chaque arme donne son propre bonus au voisin :

| Le voisin est | Le régiment gagne |
|---|---|
| Lanciers | dégâts reçus x 0,8 (rempart de piques) |
| Épéistes | moral perdu x 0,7 |
| Archers / mages | dégâts x 1,15 (tir d'appui) |
| Cavaliers | charge renforcée |

- Deux voisins au plus ; deux fois la même arme ne cumule pas. Il faut donc composer sa ligne.
- Un trait à l'écran relie les régiments liés.
- Réutilise le calcul d'alignement de l'Empire (`_update_discipline` dans `sim.py`).

### Nains : l'enracinement
- Un régiment immobile monte en 3 crans (environ 20 s) : solidité, puis portée et dégâts, puis moral perdu divisé par deux.
- Bouger remet à zéro.
- Deux unités à ajouter (ils n'en ont que 3) : un canon de zone à mise en place, et une unité à définir sur la fiche.

### Elfes : marquer des cibles
Une **marque** est un signe visible posé sur un monstre pendant quelques secondes. Elle ne fait rien seule : les autres
unités l'exploitent.
- **Qui marque** : les Sentinelles en tirant, ou un ordre « Désigner » (on clique une zone, les monstres qui s'y trouvent
  sont marqués).
- **Qui exploite** : les tireurs visent les marqués en priorité ; les Arcanistes font exploser la marque en zone ; les
  Cerfs chargent les marqués avec un bonus ; les Gardes-lames se soignent en les tuant.
- Exemple de jeu : je désigne un groupe de trolls, mes archers concentrent leur tir, mes mages font sauter les marques.

### Armée moderne : escouades et munitions
- Un régiment devient une **petite escouade** (8 à 12 soldats) à composition fixe. Exemple « Fusiliers » : un sergent
  (SMG), 2 fusils d'assaut, un grenadier, un fusil-mitrailleur (LMG). D'autres compositions : assaut (SMG), appui (LMG),
  tireurs d'élite, mortiers.
- **Spécialistes** : le LMG doit rester immobile 1 s avant de tirer ; le tireur d'élite vise le plus gros monstre ; le
  mortier tire loin, en zone, avec un délai et une portée minimale.
- **Munitions** : une jauge par escouade. Vide, elle ne tire plus. Elle se recharge au QG ou près d'une de ses casernes.
  Bouton « Se ravitailler », plus un retour automatique qu'on peut activer.
- Plafond de régiments relevé (10 -> 14), sinon l'armée serait minuscule.
- **Char redessiné** : je te montre un aperçu avant de l'intégrer.
- Base technique : les régiments « mixtes » savent déjà réunir plusieurs types ; il faut leur ajouter des compositions
  nommées.

### Orcs : la fureur qui monte
- Une jauge par régiment monte tant qu'il se bat et retombe hors combat. Ses crans donnent dégâts puis vitesse.
- Faiblesse : mous à l'engagement. Le joueur cherche à ne jamais les laisser refroidir.

### Morts-vivants : les cadavres
- Les cadavres sont une ressource : les relever (existe déjà), les sacrifier (explosion), s'en nourrir (goules).
- Faiblesse : tout dépend des nécromanciens.

### Empire : propagande et répression
- Des unités dédiées (crieurs, commissaires) stimulent les régiments proches :
  - **Discours** : dégâts, vitesse et moral pendant quelques secondes.
  - **Répression** : moral rendu et déroute impossible, au prix de quelques soldats.
- Chaque usage monte la **jauge de tension** du régiment, qui redescend lentement au repos.
- À chaque usage, **risque de révolte** selon la tension (0 sous 40 %, jusqu'à environ 35 % au maximum).
- Une révolte est annoncée 3 s à l'avance (on peut encore l'écraser par une répression). Ensuite le régiment devient
  **ennemi** de tous jusqu'à sa destruction.
- L'Empire garde la tortue ; la discipline d'alignement passe au Royaume.

### Steppes : tout en kite
- (« Kite » = frapper en reculant pour ne jamais être touché.)
- Toutes les unités montées et capables de tirer en marchant.
- Ordre « Harceler » : le régiment tourne autour d'une zone en tirant.
- Fuite feinte : un régiment qui recule attire la horde vers une autre ligne.
- Une jauge d'élan récompense le mouvement ; à l'arrêt, ils sont fragiles.

## Briques techniques communes (construites au fil des factions, jamais d'avance)
- Mécanique de faction enfichable (`server/app/content/factions/`), sur le modèle de `content/mechanics.py`
  (`HeroMechanic`).
- Jauge par régiment envoyée en JSON comme `game.buffs` (format binaire inchangé), affichée sur l'étiquette et la carte
  du régiment (`regbadge.js`).
- Compétences de troupe visées au sol : réutiliser la visée des héros (`World.cast`, `client/src/spells.js`).
- Nouveaux types d'unités ajoutés à la fin de `UNITS` ; déblocages dans `content/halls.py` ; nouvelles planches de sprites
  à part (l'atlas est presque plein).
- Calculs vectorisés dans `sim.py`, comme l'exige le projet.

## Ordre de travail
1. Règle anti-air et archers squelettes (petit, livrable tout de suite).
2. **Nains** (pilote) : mécanique simple, qui met en place le socle et l'affichage des jauges.
3. **Armée moderne** : le plus gros chantier (escouades, munitions, sprites).
4. **Empire puis Royaume** : la discipline passe de l'un à l'autre.
5. **Elfes**, puis **steppes**, puis **orcs**, puis **morts-vivants**.

Pour chaque faction : **fiche** (unités, niveaux de caserne, compétences, chiffres), que tu valides ; code et tests ; IA
(elle doit au moins ne pas subir sa mécanique, par exemple se ravitailler) ; tu joues ; on corrige.

## Choix par défaut, à corriger si besoin
- Pilote : les nains.
- On peut remplacer ou retirer des unités existantes quand elles font doublon.
- Ravitaillement moderne : manuel, avec retour automatique en option.
- Une révolte dure jusqu'à la destruction du régiment.
- La tension de l'Empire est propre à chaque régiment.

## Vérification (à chaque faction)
- `cd server && .venv/bin/python -m pytest -q` et `.venv/bin/ruff check .` : un test par règle.
- `cd client && npm test && npm run build`, puis `cd e2e && npm test`.
- `python -m tools.bench --seconds 120` : le coût par pas reste du même ordre (environ 6,7 ms).
- `python -m tools.duel` et `tools.diag` : chaque faction tient face aux monstres, volants compris.
- Essai dans Chromium avec captures, puis une vraie partie jouée par toi (ce que les tests ne disent pas).

---

## Avancement

- [x] Étape 1 (23/12/2026) : règle anti-air (`content/halls.validate`) et archers squelettes (type 59, niveau 1 de la
  Crypte ; nécromanciens au niveau 2, goules au niveau 3 ; garde du QG de l'IA morte-vivante). Plafond de 6 types par
  faction (`ROSTER_MAX`).
- [x] Étape 2 (23/12/2026) : nains codés (fiche ci-dessous) ; types 60 Marteliers, 61 Ingénieurs, 62 Canons. **Reste : que
  l'utilisateur les joue** et qu'on règle les chiffres.
- [x] Fiches des sept autres factions **validées le 23/12/2026** : [FICHES_FACTIONS.md](FICHES_FACTIONS.md).
- [x] Socle commun (23/12/2026) : tir en marche, jauges de régiment, règles enfichables (voir « Le socle »).
- [x] Steppes codées (23/12/2026). **Reste : les jouer** (Harceler est peut-être trop fort contre la mêlée au sol).
- [x] Orcs codés (23/12/2026). **Reste : les jouer.**
- [x] Morts-vivants codés (23/12/2026). **Reste : les jouer** (les Revenants, 380 or, perdent en duel même contre les rats).
- [x] Elfes codés (23/12/2026). **Reste : les jouer.**
- [x] Armée moderne codée (23/12/2026). **Reste : la jouer.**
- [x] Empire et Royaume codés (23/12/2026). **Reste : les jouer.**

## Le socle : où écrire une faction

| Quoi | Où |
|---|---|
| La règle (état, effets, IA, compétences spéciales) | `server/app/content/factions/<faction>.py`, une classe `FactionRules` (crochets décrits dans `base.py`), à ajouter à `RULES` |
| La jauge : seuils, couleurs, libellés, effet de chaque cran | une entrée de `server/app/content/gauges.py`, puis `gauge="…"` sur les `UnitDef` |
| Une compétence | `content/abilities.py` ; `rule="…"` = exécutée par la règle, `range` = visée, `radius` = cercle montré |
| Tir en marche | `UnitDef.march_fire` : x 0,5 par défaut, 1 = tire en courant, 0 = muet en marche |
| Affichage de la jauge | rien à faire : étiquette et carte du régiment lisent `game.gauges` et `hello.gauges` |

La simulation remet à 1 puis applique à chaque pas `f_atk`, `f_taken`, `f_reach`, `f_morale`, `f_speed`, `f_fire` (un nombre par
régiment) : une règle les **multiplie** dans `update`. Les types 63 à 72 sont réservés, avec des chiffres et des images
provisoires, et ne sont dans aucune caserne.

## Fiche pilote : les nains (validée et codée ; chiffres à régler en jouant)

**Enracinement** : un régiment sans ordre de marche s'enracine. Un nouvel ordre de déplacement remet à zéro (être
bousculé par la horde ne compte pas).

| Cran | Après | Effet (cumulé) |
|---|---|---|
| 1 Ancré | 5 s | dégâts reçus x 0,75 |
| 2 Campé | 12 s | dégâts x 1,25, portée des tireurs x 1,15 |
| 3 Inébranlable | 22 s | moral perdu x 0,5 |

**Profondeur** : certaines compétences **dépensent** les crans. Faut-il garder la position ou lâcher la puissance
maintenant ?

| Caserne | Niveau | Unité | Comportement | Compétence (Z) |
|---|---|---|---|---|
| Salle de guerre | 1 | Gardiens | mur : bloque la horde | Mur de boucliers (existante) |
| | 2 | Brise-fer | tueurs de gros monstres | **Coup de tonnerre** : dépense les crans, frappe de zone et recul, plus forte par cran |
| | 3 | Marteliers (nouveau) | zone au corps à corps, contre les nuées | **Onde de choc** : ralentit autour d'eux |
| Arquebuserie | 1 | Arquebusiers | très longue portée, anti-volants | **Salve** : un seul tir massif, x 1 à x 4 selon les crans, puis repart à zéro |
| | 2 | Ingénieurs (nouveau) | posent des barricades devant les lignes | **Barricade** : on clique où la poser |
| | 3 | Canons (nouveau) | 4 pièces, zone, portée minimale, ne tirent qu'à partir du cran 1 | **Mitraille** : cône à courte portée, leur défense |

L'IA naine garde ses postes (elle s'enracine donc naturellement) et lance ses compétences quand la horde est au contact.
