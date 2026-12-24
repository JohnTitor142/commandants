# Fiche des unités — à remplir (15/12/2026)

Ce document sert à **fixer les stats de chaque troupe** et à **décrire son actif** (la compétence de la touche Z).
Modifiez directement les cases ; je reporte ensuite les valeurs dans `server/app/content/units.py` et
`content/abilities.py`. Les cases « **Votre valeur** » vides = on garde la valeur actuelle / proposée.

## Comment lire les stats

Toutes les valeurs ci-dessous sont **par soldat, telles que le jeu les applique** (je me charge de la conversion
interne). Un régiment = `Effectif` soldats ; sa force totale = effectif × stats.

| Colonne | Sens |
|---|---|
| **Effectif** | soldats par régiment complet (40 = standard). Moins de soldats = unité d'élite : plus de PV et de dégâts chacun. |
| **PV** | points de vie d'un soldat. |
| **Dégâts/s** | dégâts continus par seconde et par soldat (il n'y a pas de « coup » : tout est lissé). |
| **Portée** | en pixels. Mêlée = moins de 60 px ; **60 px et plus = tireur** (ligne de tir derrière la mêlée). Repères : un soldat occupe ~16 px ; l'archer actuel tire à 180, l'arquebusier à 210 ; la carte fait 2 400 x 1 600 px (classique). |
| **Vitesse** | px/s en solo ; **le régiment marche à 80 % de son plus lent**, et la vitesse affichée est ensuite multipliée par le réglage de partie « vitesse des troupes » (0,8 par défaut). |
| **Prix** | or d'un régiment complet (renforts = au prorata). |
| **Cadence** | secondes entre deux tirs **visibles** (animation seulement : les dégâts restent continus). |
| **Moral** | x1 = normal ; x0,5 = perd deux fois moins de moral par mort (plus solide). |
| **Contres** | multiplicateur de dégâts contre un type de monstre. |
| **Charge** | multiplicateur de dégâts pendant une charge (mêlée qui a marché >= 1,5 s : x3 par défaut, 2 s). |

> Ce que le moteur ne sait PAS faire aujourd'hui (à décider ensemble) : **précision** (aucune notion de tir raté :
> « plus précis » = plus de dégâts / portée), **armure** par troupe (seul le héros en a ; on peut simuler avec les PV),
> **soin** par une troupe (existe pour le chaman monstre seulement), **dégâts de zone** d'une troupe (seulement le
> mage, x0,6 sur 48 px), **projectiles qui traversent**, **sorts ciblés** pour les troupes (les compétences actuelles
> sont des bonus temporaires sur le régiment). Chacun demande un petit développement, signalé « (nouveau) » ci-dessous.

## 1. Royaume (humains) — existant

| Unité | Effectif | PV | Dégâts/s | Portée | Vitesse | Prix | Cadence | Moral | Contres | Actif actuel (Z) | Votre valeur / votre actif |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Épéistes | 40 | 100 | 14 | 22 | 70 | 200 | - | x1 | - | Rempart : 8 s, dégâts reçus x0,5 (recharge 40 s) | |
| Lanciers | 40 | 110 | 11 | 30 | 65 | 200 | - | x1 | orc x1,5 | Piques en avant : 6 s, dégâts x1,6 (35 s) | |
| Archers | 40 | 60 | 7 | 180 | 70 | 250 | 1,2 | x1 | - | Salve rapide : 5 s, dégâts x2 (30 s) | |
| Mages | 15 | 133 | 13,3 | 150 | 60 | 300 | 1,5 | x1 | - | Surcharge arcanique : 5 s, dégâts x2,5 (45 s) ; zone x0,6 sur 48 px | |
| Cavaliers | 15 | 347 | 26,7 | 24 | 115 | 350 | - | x1 | - | Galop : 5 s, vitesse x1,6 (30 s) ; charge x5 | |

## 2. Nains — existant

| Unité | Effectif | PV | Dégâts/s | Portée | Vitesse | Prix | Cadence | Moral | Contres | Actif actuel (Z) | Votre valeur / votre actif |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Gardiens au pavois | 30 | 307 | 9,3 | 24 | 45 | 250 | - | x0,5 | - | Mur de boucliers : 10 s, dégâts reçus x0,35, vitesse x0,5 (40 s) | |
| Brise-fer | 40 | 95 | 22 | 22 | 62 | 250 | - | x1 | orc x1,3 | Coup de tonnerre : dépense les crans, zone et recul (25 s) | |
| Arquebusiers | 30 | 93 | 9,3 | 450 | 55 | 300 | 5 (une balle, puis il recharge) | x1 | orc x2 | Salve : un tir chacun, x1 à x4 selon les crans, puis repart à zéro | |
| Marteliers | 20 | 260 | 18 | 50 | 52 | 380 | - | x0,7 | zone | Onde de choc : ralentit autour d'eux | |
| Ingénieurs | 20 | 120 | 12 | 170 | 58 | 320 | 1,8 | x0,8 | - | Barricade : mur de 160 px posé où l'on clique, 45 s | |
| Canons | 4 | 600 | 110 | 480 (min. 130) | 30 | 500 | 3 | x0,3 | zone | Mitraille : cône de 230 px | |

Tous s'ENRACINENT (docs/FACTIONS.md) : 5 / 12 / 22 s sans marcher. Les canons ne tirent qu'à partir du cran 1.

Une seule compétence par type depuis le 23/12/2026 (« Serrez les rangs », commune à tous, est supprimé). Un régiment mixte n'en a pas.
Caserne et niveau qui débloquent chaque troupe : docs/PLAN.md § 9.

## 3. Elfes — PROPOSITION (petits régiments, forts, distants)

Idée : effectifs de **10 à 20** (contre 40), chaque soldat nettement meilleur ; **portée et dégâts plus hauts**,
mais fragiles au corps à corps et **chers**. Au plafond de 10 régiments, une armée elfe est moins nombreuse mais plus
dense en valeur. « Précision » traduite en dégâts et portée.

| Unité | Rôle | Effectif | PV | Dégâts/s | Portée | Vitesse | Prix | Cadence | Moral | Contres | Idée d'actif (à vous de choisir) | Votre valeur / votre actif |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Sentinelles | archers longs | 20 | 110 | 22 | 260 | 75 | 400 | 1,6 | x1 | volants x1,5 | Tir de précision : un tir à dégâts x4 sur le monstre le plus dangereux (nouveau : tir ciblé) | |
| Gardes-lames | duellistes rapides | 20 | 190 | 26 | 24 | 95 | 350 | - | x1 | - | Danse des lames : vitesse x1,5 et dégâts x1,4 pendant 6 s | |
| Veilleurs | tireurs de couverture | 15 | 150 | 18 | 200 | 80 | 380 | 1,2 | x1 | - | Pluie de flèches : zone au sol, dégâts continus pendant 5 s (nouveau : sort de zone ciblé) | |
| Arcanistes | mages de zone | 10 | 190 | 21 | 180 | 62 | 450 | 1,8 | x1 | - | Nova : explosion autour d'eux, repousse (nouveau : repoussement) | |
| Chevaucheurs de cerf | cavalerie de flanc | 12 | 290 | 30 | 24 | 125 | 400 | - | x1 | - | Charge fantôme : charge x6 sans perdre l'élan au contact | |
| Gardiens de l'arbre (option) | soigneurs | 12 | 140 | 6 | 140 | 70 | 420 | - | x0,8 | - | Bénédiction : soigne les régiments alliés dans 250 px (nouveau : soin de troupe) | |

Garde du QG de l'IA elfe : Sentinelles ; réserve : Sentinelles + Gardes-lames. Maximum 5 types (`ROSTER_MAX`).

## 4. Armée moderne — PROPOSITION (armes à feu, hors-époque assumé)

Idée : **mitraille et cadence** (beaucoup de dégâts continus à portée moyenne), un blindé lent et très solide.
Sprites à trouver (CC0) : à montrer avant tout téléchargement, comme d'habitude.

| Unité | Rôle | Effectif | PV | Dégâts/s | Portée | Vitesse | Prix | Cadence | Moral | Contres | Idée d'actif (à vous de choisir) | Votre valeur / votre actif |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Pistoliers | tireurs légers | 30 | 85 | 12 | 120 | 75 | 250 | 0,8 | x1 | - | Tir en mouvement : tirent sans s'arrêter pendant 6 s | |
| Mitrailleurs légers (SMG) | arrosage mobile | 30 | 90 | 20 | 110 | 72 | 320 | 0,3 | x1 | - | Rafale : dégâts x2, portée réduite, 4 s | |
| Mitrailleurs lourds | appui posé | 15 | 200 | 55 | 240 | 40 | 450 | 0,2 | x1 | - | Mise en batterie : immobile, dégâts x2,5 et portée +25 % pendant 10 s | |
| Grenadiers | zone | 15 | 130 | 25 | 170 | 60 | 380 | 1,8 | x1 | - | Barrage : salve de grenades sur un point (nouveau : zone ciblée) | |
| Chars | blindé | 4 | 1 500 | 70 | 240 | 50 | 700 | 1,5 | x0,4 | orc x1,5 | Blindage renforcé : dégâts reçus x0,4 pendant 8 s, ou tir en zone | |

Notes techniques : un char reste **un soldat de 16 px dans la grille de combat** (même emprise que les autres) ;
pour qu'il paraisse massif, on grossit le sprite (comme le héros, x3,4). Régiment de 4 chars = 4 unités à l'écran.

## 4 bis. Quatre nouvelles factions (15/12/2026) — premiers jets, à régler en jouant

Stats « par soldat telles que le jeu les applique » ; `Effectif` x stats = force du régiment. Tous les actifs sont des
effets temporaires (comme les premiers jets des elfes) ; les mécaniques d'identité sont décrites sous le tableau.

| Faction | Unité | Eff. | PV | Dég./s | Portée | Vit. | Prix | Moral | Actif (Z) |
|---|---|---|---|---|---|---|---|---|---|
| **Horde orque** (`orcs`) | Brutes | 40 | 120 | 16 | 24 | 65 | 220 | x0,7 | Cri de guerre : dégâts x1,4 + 20 moral |
| | Chevaucheurs de loups | 15 | 300 | 28 | 24 | 125 | 350 | x1 | Hurlement : vitesse x1,5, dégâts x1,4 |
| | Lanceurs de javelots | 30 | 80 | 14 | 140 | 65 | 260 | x1 | Volée : dégâts x2 |
| | Ogres | 8 | 700 | 30 | 28 | 50 | 450 | x0,5 | Fracas : dégâts x1,8, reçus x0,7 |
| | Chamans de guerre | 10 | 150 | 20 | 170 | 60 | 420 | x1 | Fureur des esprits : dégâts x2 + moral (zone) |
| **Légions des morts** (`undead`) | Squelettes | 40 | 60 | 10 | 22 | 68 | 150 | x0,25 | Marée d'os : vitesse x1,3, dégâts x1,5 |
| | Archers squelettes | 30 | 45 | 5 | 170 | 66 | 220 | x0,25 | Grêle d'os : dégâts x2 |
| | Lanciers squelettes | 40 | 55 | 9 | 32 | 64 | 170 | x0,25 | Hérissement : dégâts x1,7 (contre orc x1,4) |
| | Goules | 20 | 140 | 16 | 22 | 105 | 300 | x1 | Frénésie : dégâts x1,8, vitesse x1,3, reçus x1,2 |
| | Revenants | 15 | 330 | 14 | 26 | 52 | 380 | x0 | Volonté de fer : reçus x0,4, vitesse x0,7 |
| | Nécromanciens | 10 | 140 | 18 | 190 | 62 | 420 | x1 | Épidémie : dégâts x2,3 (zone) |
| **Empire du Soleil** (`empire`) | Légionnaires | 40 | 130 | 12 | 24 | 60 | 260 | x0,6 | Tortue : reçus x0,3, vitesse x0,5 |
| | Archers auxiliaires | 30 | 60 | 6 | 190 | 68 | 250 | x1 | Volée : dégâts x2 |
| | Balistes | 8 | 400 | 60 | 380 | 40 | 450 | x1 | Traits lourds : dégâts x2,2 |
| | Cataphractaires | 12 | 380 | 28 | 24 | 100 | 420 | x0,8 | Charge d'acier : vitesse x1,5, dégâts x1,5 |
| | Prétoriens | 20 | 200 | 20 | 24 | 58 | 380 | x0,5 | Garde rapprochée : reçus x0,5, dégâts x1,3 |
| **Clans des steppes** (`steppes`) | Chasseurs | 40 | 55 | 5 | 160 | 85 | 220 | x1 | Chasse : dégâts x1,8 |
| | Archers à cheval | 20 | 90 | 12 | 170 | 120 | 350 | x1 | Tir et fuite : vitesse x1,5, dégâts x1,4 |
| | Lanciers légers | 30 | 80 | 11 | 34 | 95 | 230 | x1 | Razzia : vitesse x1,5, dégâts x1,4 |
| | Gardes du khan | 12 | 300 | 26 | 24 | 115 | 400 | x1 | Charge du khan : vitesse x1,5, dégâts x1,5 |
| | Chamans du vent | 10 | 150 | 16 | 170 | 75 | 420 | x1 | Bourrasque : dégâts x2,3 (zone) |

Identités de faction (valeurs = premiers jets, à régler en jouant ; règles dans `sim.py`, types marqués dans `units.py`) :
- **Orcs** : FAIT le 17/12/2026 (RAGE, `tests/test_identities.py`) : chaque monstre tué rend 2 de moral au régiment
  (partagé entre ses tueurs comme l'or) ; au-dessus de 35 % de son moral maximal, un régiment orc ne perd que la moitié du
  moral (morts, flanc, panique), en dessous il en perd le double : il tient, puis s'effondre d'un coup.
- **Morts-vivants** : FAIT le 17/12/2026 (`_raise_dead` dans sim.py, `tests/test_raise.py`) : un squelette, lancier
  squelette, goule ou revenant tombé à moins de 420 px d'un régiment de nécromanciens en ligne de son commandant se relève
  dans son régiment, à 50 % de ses PV (3 par régiment de nécromanciens toutes les 3 s, cadavre gardé 12 s). Valeurs à régler.
- **Empire** : FAIT le 17/12/2026 : 5e formation TORTUE (légionnaires et prétoriens, touche G) : aucun tir reçu de face,
  tirs de côté / de dos x 0,5, coups de mêlée x 0,6, moral de flanc x 0,5 ; marche x 0,4, frappe x 0,6, pas de charge (la
  compétence « Tortue » des légionnaires devient « Volée de pilums » : 4 s, dégâts x 2). DISCIPLINE (tous les types de
  l'Empire) : par régiment allié aligné à côté (un à gauche, un à droite au plus), moral perdu x 0,8 et regagné x 1,5.
  Reste : prêtres soigneurs (il faut d'abord le soin de troupe), IA qui passe en tortue.
- **Steppes** : FAIT le 17/12/2026 : TIR PARTHE (archers à cheval) : arrêtés, ils reculent d'eux-mêmes sans se retourner
  (et en tirant) quand un monstre au sol arrive à 110 px, au plus à 320 px de la position ordonnée ; FLANCS (archers à
  cheval, lanciers légers, gardes du khan) : dégâts x 1,5 contre un monstre frappé à plus de 60° de sa face.

Sprites : dessinés par code (`tools/build_orcs.py`, `tools/build_factions.py`), pixel art original CC0.

## 4 ter. Ouvriers (22/12/2026) — un par faction, récolteur ET bâtisseur

Mêmes stats pour tous (vitesse 100, 80 PV, 50 or, 12 s, ne se battent pas) : Paysans (Royaume), Mineurs nains, Cueilleurs sylvains (elfes),
Sapeurs (moderne), Péons (orcs), Serfs squelettes (morts-vivants), Bâtisseurs (Empire), Nomades (steppes). Les différencier : à décider.

## 5. Héros

Un héros par commandant, défini à part dans `server/app/content/heroes/` (stats par niveau, sorts, talents).
Existants : Socle (Arthax), Taiko (Okomo), Gambler (Zhinja). Dites-moi si vous voulez que cette fiche couvre aussi
leurs stats de base ; sinon je propose des héros par faction (un elfe archer-chasseur, un moderne commandant) après
la fiche des troupes.

## 6. Construction des commandants — questions ouvertes (pour ensuite)

> Réponses du 17/12/2026 : rayon autour du QG ; casernes, tours, murs, atelier ; or au fil du chantier ; casernes de
> départ = bâtiments de départ destructibles. Plan et valeurs proposées : docs/PLAN.md § 5.

Objectif décrit : chaque commandant **construit où il veut**, les bâtiments **se bâtissent petit à petit** et
**consomment de l'or**. Avant de coder, j'ai besoin de vos choix :

1. **Où** : n'importe où sur la carte, ou dans un rayon autour du QG / d'un bâtiment existant (sinon un commandant
   bâtit une caserne au milieu de la horde) ? Interdit sur obstacles et sur les chemins de la horde ?
2. **Quoi** : casernes (une par type d'unité ?), mines (déjà là, aux gisements), tours / murs / palissades ? Un
   « atelier » pour les sorts / améliorations ?
3. **Coût** : or tout de suite, ou **par seconde pendant le chantier** (si on manque d'or, le chantier s'arrête) ?
   Durée de construction par bâtiment, un ouvrier / aucun ?
4. **Dégâts** : les monstres attaquent-ils les bâtiments (comme les mines : PV, détruit = perdu) ? Réparation ?
5. **Déblocage** : une caserne ne produit que son type d'unité, ou le château débloque des types par **recherche**
   (déjà évoqué) ? Un nombre maximum de bâtiments ?
6. **Remplace** les 4 casernes préfaites autour du QG, ou s'ajoute à elles au début ?

Mon conseil pour un premier jet : construction dans un rayon autour du QG, chantier qui consomme l'or en continu
(arrêté si or insuffisant), un bâtiment = une caserne d'un type, PV et destructible comme une mine, les casernes
préfaites remplacées par un bâtiment de départ gratuit par type de l'armée de départ.
