# Créer une carte pour Commandants

Une carte est un petit fichier texte (JSON) rangé dans `server/app/maps/`. Le nom du fichier sert d'identifiant :
`col-du-nord.json` donne la carte `col-du-nord`. Toute carte valide apparaît d'elle-même dans le salon. On peut
l'écrire à la main, mais l'**éditeur** est bien plus simple : on dessine à la souris et le serveur vérifie en direct.

## 1. Ouvrir l'éditeur
- **En local** (conseillé) : lancer `start-windows.bat`, puis ouvrir http://localhost:5174/editor.html. On peut aussi
  passer par le lien « Créer une carte… » sous le choix de carte du salon. En local, « Enregistrer » écrit le fichier
  directement dans `server/app/maps/` (variable `MAP_EDITOR_SAVE=1`, déjà mise par le script).
- **En ligne** : https://commandants.212.227.181.202.sslip.io/editor.html (ou « Créer une carte… » au salon).
  « Enregistrer » garde la carte sur le serveur, à votre compte (connexion dans l'éditeur même) : voir l'étape 5.

## 2. Ce que montre l'écran
- **Le terrain** fait 4 800 x 3 200 px par défaut ; sa taille se règle dans la rubrique « Carte » (Largeur, Hauteur :
  multiples de 160, de 2 400 x 1 600 à 16 000 x 16 000). Le quadrillage est tous les 400 px, et les coordonnées de la
  souris sont affichées en bas à droite. Sur une grande carte, tracez des **chemins de la horde** (voir plus bas) :
  c'est ce qui la rend fluide côté serveur.
- **Le QG** est le rond marron. Autour de lui, trois cercles pointillés :
  - le **blanc** (400 px) : aucun obstacle à l'intérieur ;
  - le **jaune** (700 px) : mettre des gisements à l'intérieur (les ouvriers de tous les commandants y commencent) ;
  - le **rouge** (1 000 px) : aucune arrivée de la horde à l'intérieur.
- **Les 4 secteurs colorés** : chaque commandant (Bleu, Rouge, Vert, Jaune) défend sa part. Une fois la carte vérifiée,
  ses régiments de départ (rectangles), ses emplacements de casernes habituels (carrés : ceux de l'IA ; un joueur bâtit où il veut) et son héros (rond cerclé de blanc) y sont dessinés.
- **Les obstacles** : rectangles vert foncé (forêts, rochers), infranchissables. Ils canalisent la horde.
- **Les plateaux** : terrain en hauteur bordé de falaises, où l'on ne monte que par les rampes. Les tireurs postés en
  haut tirent 25 % plus loin et sont moins blessés par les tirs d'en bas ; les monstres touchés font le tour pour monter.
  Bonne place : à côté d'un chemin de la horde (moins de 250 px), rampe tournée vers le QG.
- **Les gisements d'or** : ronds jaunes avec l'or par seconde qu'y gagnent **4 ouvriers**, trajet jusqu'au QG compris.
  Ils sont communs à tous les commandants et ne s'épuisent jamais ; 8 ouvriers au plus y piochent en même temps.
- **Les arrivées de la horde** : ronds rouges ☠. La zone rouge pâle autour est l'endroit où les monstres
  apparaissent, et le trait pointillé montre leur direction vers le QG (quand aucun chemin ne part de cette arrivée).
- **Les chemins de la horde** (facultatifs) : bandes beiges de la largeur du couloir, pointillés et flèche vers le
  bout. En rouge : un chemin dont le 1er point est à plus de 800 px de toute arrivée (personne ne le prend).

## 3. Les outils
| Outil | Touche | Geste |
|---|---|---|
| Déplacer | V | Glisser un élément. Un clic le sélectionne : ses valeurs s'affichent à gauche et se règlent au chiffre près |
| QG | Q | Cliquer : le QG va à cet endroit (il n'y en a qu'un) |
| Obstacle | O | Glisser pour tracer un rectangle |
| Plateau | P | Glisser pour tracer un terrain en hauteur (320 px de côté au moins) ; ses rampes se règlent dans les propriétés |
| Gisement | G | Cliquer. Une fois sélectionné, on règle sa richesse (or par seconde pour 4 ouvriers) |
| Arrivée horde | A | Cliquer. Près d'un bord, la bouffée s'étale le long de ce bord |
| Chemin horde | C | Cliquer point par point, de l'arrivée vers le QG (le 1er point se colle à l'arrivée la plus proche). Double-clic, Entrée ou clic droit : terminer ; Échap : annuler. Sélectionné : largeur du couloir. Avec Déplacer : glisser un point, ou le couloir pour tout déplacer ; clic droit sur un point : le retirer |

D'autres gestes servent partout :
- **clic droit** : supprimer ;
- **Suppr** : supprimer la sélection ;
- **Ctrl+Z** : annuler ;
- **Échap** : désélectionner.

Tout se cale sur une grille de 20 px.

## 4. Méthode conseillée
1. **Nom et description** (panneau de gauche, rubrique « Carte »). Le nom du fichier se remplit tout seul.
2. **Placer le QG.**
3. **Régler les secteurs** (rubrique « Secteurs des commandants ») :
   - **Ouverture de l'arc** :
     - à 360°, le QG est encerclé et chaque commandant a un côté ;
     - à 130°, tous font face au même côté (comme la carte Classique).
   - **Direction du milieu** : l'endroit vers lequel l'arc est tourné, en degrés : 0 = est (droite), 90 = sud (bas),
     180 = ouest, 270 = nord. Avec 360° et 45°, Bleu est au nord, Rouge à l'est, Vert au sud et Jaune à l'ouest.
   - **Arc étiré en hauteur** : les positions s'écartent davantage vers le haut et le bas (carte Classique).
   - **Orientation des régiments** : 1 = chacun regarde droit devant lui (vers l'extérieur), 0 = tous regardent dans
     la direction du milieu.
4. **Placer les arrivées de la horde** face aux secteurs, idéalement une par commandant pour que chacun ait de quoi
   faire. Elles doivent être hors d'un obstacle et à plus de 1 000 px du QG.
5. **Tracer les obstacles** pour créer des couloirs et des goulets. Ne pas fermer complètement un côté :
   l'avertissement « aucun chemin à pied jusqu'au QG » le signale. Les monstres volants, eux, passent au-dessus.
6. **Tracer les chemins de la horde** (facultatif, conseillé sur une grande carte). Comment la horde s'en sert :
   - chaque monstre sorti d'une arrivée prend un des chemins qui partent d'elle (au hasard s'il y en a plusieurs :
     la horde se partage) et marche dans le couloir à un écart qui lui est propre (la largeur règle l'étalement) ;
   - il ne quitte le couloir que pour attaquer un soldat ou un ouvrier **à moins de 360 px**, ou pour poursuivre un tireur qui l'a touché (il fait le tour s'il le faut), puis le
     reprend ; un gisement loin du couloir (et le trajet jusqu'au QG) est donc plutôt sûr ;
   - au bout du chemin, il va au QG par le plus court ; arrêtez donc le chemin un peu avant les lignes de défense ;
   - la horde ne contourne plus ce qui la gêne : un chemin qui traverse un obstacle bloque ses monstres
     (avertissement « traverse un obstacle »).
   Sans aucun chemin, la carte garde l'ancienne horde « adaptative », qui vise les soldats où qu'ils soient : bien sur
   une carte de taille normale, trop coûteuse au-delà de ~2 fois la surface habituelle.
7. **Poser les gisements**. Une nouvelle carte en a déjà 4 autour du QG, un de chaque côté, à 440 px. La règle est
   « risque contre gain » : un ouvrier tué en route perd sa charge. Habitude, en or/s pour 4 ouvriers :
   - 2 près du QG (à l'abri) : 3 ou 4 gisements **à la même distance**, car les ouvriers des 4 commandants commencent
     aux plus proches, 8 par gisement ;
   - 2,5 un peu plus loin, puis 3,5 devant les lignes ;
   - 4,5 loin, 6 au plus loin et exposé.
   Laisser 64 px entre un gisement et un obstacle, une falaise ou le bord : les ouvriers piochent tout autour.
8. **Lire la rubrique « Vérification »** :
   - **✔ vert** : carte jouable ;
   - **✖ rouge** : erreur bloquante (QG trop près d'un bord, obstacle trop près du QG, arrivée dans un obstacle…) ;
   - **⚠ orange** : jouable, mais à corriger (régiment de départ dans un obstacle ou hors du terrain, horde sans
     chemin, gisement inaccessible ou trop près d'un obstacle, aucun gisement à moins de 700 px du QG, moins de
     20 places de pioche près du QG).

Il est aussi possible de partir d'une carte existante : « Ouvrir une carte… » charge Classique ou Carrefour (à
enregistrer ensuite sous un autre nom : la Classique ne peut pas être remplacée). « Ouvrir un fichier… » recharge un
JSON téléchargé plus tôt.

## 5. Enregistrer et jouer
- **« Enregistrer »**, puis le lien **« ▶ Jouer sur cette carte »** : le jeu s'ouvre et, au salon, choisit la carte
  tout seul. Rien d'autre à faire.
  - En ligne, il faut un compte (bloc « Compte » de l'éditeur : se connecter ou en créer un). La carte est gardée sur
    le serveur (volume de données, 40 cartes au plus) ; vous seul pouvez la remplacer en réenregistrant sous le même
    nom (champ « Fichier »). Une carte du jeu (Grand carrefour…) ne se remplace pas : en l'ouvrant, l'éditeur propose
    d'enregistrer votre version sous `<nom>-perso`.
  - En local, le fichier est écrit dans `server/app/maps/<nom>.json` (il fait alors partie du dépôt).
- **Pour l'ajouter au jeu pour de bon** (carte du dépôt, livrée à chaque déploiement) : « Télécharger le JSON »,
  copier le fichier dans `server/app/maps/`, puis le pousser :
  ```
  git add server/app/maps/<nom>.json
  git commit -m "Nouvelle carte : <nom>"
  git push
  ```
  La CI teste toutes les cartes (une carte invalide bloque le déploiement, avec un message en français), puis déploie.
  Quelques minutes plus tard, la carte est dans le salon du jeu en ligne.

## 6. L'essayer pour de vrai
- **Jouer** : dans le salon, choisir la carte puis « Commencer la partie ». Les sièges libres sont joués par l'IA.
- **Mesurer** (partie complète jouée par l'IA, sans affichage, en quelques minutes) :
  ```
  cd server
  .venv\Scripts\python.exe -m tools.bench --waves 20 --seconds 900 --map <nom>
  ```
  Le résultat donne la vague atteinte, les monstres arrivés au QG et les niveaux des héros à chaque vague. Des niveaux
  proches entre commandants veulent dire une carte équilibrée. Pour comparaison, à la vague 10 : Carrefour 11, 14,
  11, 11 ; Classique 5, 14, 16, 2.

## 7. Le format, pour écrire à la main
Le détail de chaque champ est dans `server/app/maps/README.md` : `size`, `base`, `obstacles`, `plateaus`, `deposits`, `spawns`,
`paths`, `sectors`.

## Limites actuelles
- Taille du terrain : 16 000 x 16 000 px au plus.
- Les obstacles sont des rectangles, sans rotation ni formes rondes.
- Les secteurs sont 4 parts égales d'un arc autour du QG : on ne peut pas placer un commandant à la main.
