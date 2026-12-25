# Fiche du mode « Continuer » (VALIDÉE le 25/12/2026 ; étapes 1 et 2 faites)

Suite de [PLAN.md](PLAN.md), V1, points 3 et 4. Tous les chiffres sont des premiers jets.

**Principe** : la vague 20 reste LA victoire. « Continuer » est un défi en plus : on garde tout et on voit jusqu'où on tient.

## Ce que disent les mesures d'aujourd'hui
- **Une vague dure environ 2 minutes** (parties entre IA, vagues 1 à 10). La vague 20 tombe donc vers 40 minutes, et la
  vague 100 arriverait après **3 h 20** de jeu sans coupure.
- **Le nombre de monstres ne peut plus monter** : 11 000 à la vague 20, 53 000 à la vague 100 avec la formule actuelle. Il
  n'y en a jamais plus de 4 000 à la fois sur la carte : plus nombreux, ils font seulement durer la vague.
- **L'or s'accumule** : 66 000 or non dépensés à la vague 10 pour quatre IA. Un humain dépense mieux, mais lui aussi bute sur
  le plafond de régiments.
- **Les joueurs cessent de progresser** vers la vague 20 : héros au niveau 21, recherches finies, dernière carte à la vague 18.

## 1. Le bouton
- Écran de victoire : **Continuer**, Rejouer, Retour au salon. La victoire et l'expérience de compte sont enregistrées tout de
  suite : continuer ne peut rien faire perdre.
- Un seul joueur assis suffit pour lancer, comme pour les autres boutons. Qui veut s'arrêter quitte, et l'IA prend sa place.
- On garde armée, bâtiments, or, cartes et reliques. Le château revient à 300 PV, et la première pause dure 60 s.

## 2. Des vagues plus dures, pas plus nombreuses
- Taille bloquée à **6 000 monstres** par vague (celle des vagues 14-15). La nuée toutes les 5 vagues disparaît : elle ne
  ferait qu'allonger.
- Les monstres deviennent plus forts à chaque vague : **PV + 4 %, dégâts + 2 %**, cumulés. Boss, champions et nids aussi.

| Vague | PV | Dégâts | Durée totale de la partie |
|---|---|---|---|
| 20 | x 1 | x 1 | 40 min |
| 30 | x 1,5 | x 1,2 | 1 h |
| 40 | x 2,2 | x 1,5 | 1 h 20 |
| 60 | x 4,8 | x 2,2 | 2 h |
| 100 | x 23 | x 4,9 | 3 h 20 |

- Les attaques annoncées des boss retirent une part des PV : elles suivent leur propre règle (+ 1,5 % par vague, 90 % au plus).
- La composition reste celle de la vague 20, avec tous les monstres du bestiaire. Champions : 3 toutes les 3 vagues.

## 3. La forge : dépenser son or (FAITE, `content/forge.py`)
Bouton « Forge » en haut de l'écran, dès qu'on continue. Cinq améliorations **sans dernier rang**, achetées par chaque
commandant pour lui seul, effet immédiat :

| Amélioration | Effet par rang | 1er rang |
|---|---|---|
| Armes | dégâts x 1,05 : troupes, héros, sorts, compétences | 900 or |
| Armures | dégâts reçus x 0,97 : troupes et héros | 900 or |
| Discipline | moral perdu x 0,95, soins reçus x 1,05 | 500 or |
| Fortifications | tours x 1,07, dégâts reçus par murs et bâtiments x 0,94 | 500 or |
| Intendance | or des ouvriers + 6 %, sortie des régiments x 0,95 (6 s au moins) | 500 or |

- Chaque rang coûte 3 % de plus que le précédent. Un rang d'Armes et d'Armures vaut un peu plus qu'une vague de montée des
  monstres : rang n = de quoi affronter la vague 20 + n. Le panneau dit « vous suivez » ou « en retard ».
- Les attaques annoncées (boss, baliste orque) retirent une part des PV : les Armures ne les affaiblissent pas.
- Une carte d'augmentation personnelle toutes les 5 vagues, tant qu'il en reste ; plus de vote.

**Mesures** (IA seule, réglages 1,5 / 1,2, Grand carrefour, une partie par ligne) : or gagné par vague 20 000 à 32 000 à quatre.

| Vague jouée | Or de départ par commandant | Rangs d'Armes | Résultat |
|---|---|---|---|
| 40 | 20 000 | 8 | château détruit |
| 40 | 60 000 | 20 | tenue, château intact |
| 60 | 180 000 | 43 | tenue, château intact |
| 80 | 260 000 | 53 | tenue, château intact |

L'or de départ est une estimation de ce qu'on aurait mis de côté en route. Aux réglages Normal (monstres plus de deux fois plus
forts), rien n'est mesuré : l'IA n'y arrive pas à la vague 20.

## 4. Les boss
- Toutes les 5 vagues, un boss tiré au sort parmi les six existants, jamais deux fois de suite le même.
- Dès la vague 40, deux boss différents. Le Dragon ne sort jamais avec le Ver des sables : l'un en l'air et l'autre sous
  terre, la mêlée n'aurait personne à frapper.
- Un boss vaincu rend 30 PV au château. Il doit mourir pour que la vague se termine, comme à la vague 20.

## 5. Le boss final : l'Éclipse
**La question** : savez-vous frapper **ensemble** ? C'est le seul boss qui demande à plusieurs joueurs d'agir au même moment.

1. **La nuit tombe** : l'horloge s'arrête et la horde arrive de tous les côtés. L'Éclipse flotte au-dessus de la route, intouchable.
2. **Les éclats** : un éclat d'ombre par joueur (deux au moins), chacun de son côté de la carte et gardé. Il faut les briser à
   **moins de 20 s d'intervalle**, sinon les premiers se reforment. Un compte à rebours s'affiche dès que le premier tombe.
3. **La chute** : tous brisés, l'Éclipse s'écrase et devient vulnérable 40 s. Sa seule attaque est le **Rayon noir** : une ligne
   qui balaie lentement un quart de cercle, annoncé 5 s avant. On s'en écarte, ou on passe derrière.
4. Il remonte et tout recommence, avec un ancien boss affaibli en renfort. Il faut environ **trois chutes** pour l'abattre.

L'abattre, c'est la « victoire totale » : écran à part, et la partie s'arrête là.

## 6. Le record
- Meilleure vague **par nombre de joueurs** (1, 2, 3 ou 4), affichée au profil et au salon à côté du nom.
- Il ne compte qu'aux réglages Normal ou plus durs, sinon il suffirait d'affaiblir les monstres.
- Plus tard, si tu veux : un tableau des dix meilleures parties du serveur.

## Un risque à connaître
La partie n'existe que dans la mémoire du serveur. **Une mise en ligne pendant une partie la détruit**, et une partie de 2 h a
bien plus de chances de tomber dessus. Le plus simple : le déploiement attend qu'aucun joueur ne soit en partie. Sauvegarder une
partie entière est un gros chantier, que je ne propose pas maintenant.

## Ordre de travail
1. Bouton, vagues, tirage des boss, record.
2. Forge et cartes.
3. L'Éclipse : règles, aperçu du dessin, puis intégration.

Ce que je ne peux pas mesurer : l'IA seule n'atteint pas la vague 20. Je peux faire démarrer des parties à la vague 21 avec une
armée complète, mais le bon rythme de montée se jugera en jouant.

## Décidé avec l'utilisateur (25/12/2026)
1. L'Éclipse sort à la vague **60**.
2. **La forge doit tout couvrir, sans fin** : les troupes d'abord, pas seulement le héros, sinon elles se font massacrer et le
   héros seul ne sauve rien. Les deux améliorations du § 3 sont donc un minimum : étudier aussi moral, bâtiments, murs et tours,
   soins, ouvriers, sorts et compétences à dégâts fixes. À mesurer : une armée à jour doit suivre les monstres.
3. L'Éclipse garde l'idée de frapper ensemble.
4. Pas de garde au déploiement pour l'instant (pas encore de joueurs). **Plus tard : une sauvegarde de partie**, pour reprendre
   après une coupure ou une mise en ligne.

## Première mesure sans forge (IA seule, réglages 1,5 / 1,2, armée neuve, 20 000 or chacune)
Départ direct aux vagues 21 et 25 : la vague tient. À la vague 40 (PV x 2,2, deux boss) : château détruit en 2 minutes, avec
80 000 or inutilisés en caisse. C'est exactement ce que la forge doit changer.
