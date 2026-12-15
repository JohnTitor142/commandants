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
| Brise-fer | 40 | 95 | 22 | 22 | 62 | 250 | - | x1 | orc x1,3 | Fureur : 8 s, dégâts x1,6, reçus x1,3 (40 s) | |
| Arquebusiers | 30 | 93 | 13,3 | 210 | 55 | 300 | 2,2 | x1 | orc x2 | Tir groupé : 4 s, dégâts x2 (35 s) | |

Tous : case 2 (X) = « Serrez les rangs » (+30 moral, recharge 45 s). Un régiment mixte n'a que celle-là.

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

## 5. Héros

Un héros par commandant, défini à part dans `server/app/content/heroes/` (stats par niveau, sorts, talents).
Existants : Socle (Arthax), Taiko (Okomo), Gambler (Zhinja). Dites-moi si vous voulez que cette fiche couvre aussi
leurs stats de base ; sinon je propose des héros par faction (un elfe archer-chasseur, un moderne commandant) après
la fiche des troupes.

## 6. Construction des commandants — questions ouvertes (pour ensuite)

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
