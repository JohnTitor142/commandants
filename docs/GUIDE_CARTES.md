# Créer une carte pour Commandants

Une carte est un petit fichier texte (JSON) rangé dans `server/app/maps/`. Le nom du fichier sert d'identifiant :
`col-du-nord.json` donne la carte `col-du-nord`. Toute carte valide apparaît d'elle-même dans le salon. On peut
l'écrire à la main, mais l'**éditeur** est bien plus simple : on dessine à la souris et le serveur vérifie en direct.

## 1. Ouvrir l'éditeur
- **En local** (conseillé) : lancer `start-windows.bat`, puis ouvrir http://localhost:5174/editor.html. On peut aussi
  passer par le lien « Créer une carte… » sous le choix de carte du salon. En local, le bouton « Enregistrer sur le
  serveur » écrit le fichier directement dans `server/app/maps/` (variable `MAP_EDITOR_SAVE=1`, déjà mise par le
  script).
- **En ligne** : https://commandants.212.227.181.202.sslip.io/editor.html. Il n'y a pas d'enregistrement direct :
  on télécharge le fichier JSON (voir l'étape 5).

## 2. Ce que montre l'écran
- **Le terrain** fait toujours 4 800 x 3 200 px. Le quadrillage est tous les 400 px, et les coordonnées de la souris
  sont affichées en bas à droite.
- **Le QG** est le rond marron. Autour de lui, deux cercles pointillés :
  - le **blanc** (400 px) : aucun obstacle à l'intérieur ;
  - le **rouge** (1 000 px) : aucune arrivée de la horde à l'intérieur.
- **Les 4 secteurs colorés** : chaque commandant (Bleu, Rouge, Vert, Jaune) défend sa part. Une fois la carte vérifiée,
  ses régiments de départ (rectangles), ses casernes (carrés) et son héros (rond cerclé de blanc) y sont dessinés.
- **Les obstacles** : rectangles vert foncé (forêts, rochers), infranchissables. Ils canalisent la horde.
- **Les gisements d'or** : ronds jaunes avec l'or par seconde qu'y rapporte une mine.
- **Les arrivées de la horde** : ronds rouges ☠. La zone rouge pâle autour est l'endroit où les monstres
  apparaissent, et le trait pointillé montre leur direction vers le QG.

## 3. Les outils
| Outil | Touche | Geste |
|---|---|---|
| Déplacer | V | Glisser un élément. Un clic le sélectionne : ses valeurs s'affichent à gauche et se règlent au chiffre près |
| QG | Q | Cliquer : le QG va à cet endroit (il n'y en a qu'un) |
| Obstacle | O | Glisser pour tracer un rectangle |
| Gisement | G | Cliquer. Une fois sélectionné, on règle l'or par seconde |
| Arrivée horde | A | Cliquer. Près d'un bord, la bouffée s'étale le long de ce bord |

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
6. **Poser les gisements**. Habitude :
   - 1,5 or/s près du QG ;
   - 3 au milieu ;
   - 5 loin et exposé (risque contre gain).
7. **Lire la rubrique « Vérification »** :
   - **✔ vert** : carte jouable ;
   - **✖ rouge** : erreur bloquante (QG trop près d'un bord, obstacle trop près du QG, arrivée dans un obstacle…) ;
   - **⚠ orange** : jouable, mais à corriger (régiment de départ dans un obstacle ou hors du terrain, horde sans
     chemin).

Il est aussi possible de partir d'une carte existante : « Ouvrir une carte… » charge Classique ou Carrefour (à
enregistrer ensuite sous un autre nom : la Classique ne peut pas être remplacée). « Ouvrir un fichier… » recharge un
JSON téléchargé plus tôt.

## 5. Enregistrer et jouer
- **En local** : « Enregistrer sur le serveur ». Le fichier est écrit dans `server/app/maps/<nom>.json`. Dans le jeu
  (http://localhost:5174), la carte est au choix dans le salon : « Carte : … ».
- **En ligne ou pour la garder** : « Télécharger le JSON », copier le fichier dans `server/app/maps/`, puis le
  pousser :
  ```
  git add server/app/maps/<nom>.json
  git commit -m "Nouvelle carte : <nom>"
  git push
  ```
  La CI teste toutes les cartes (une carte invalide bloque le déploiement, avec un message en français), puis déploie.
  Quelques minutes plus tard, la carte est dans le salon du jeu en ligne.

## 6. L'essayer pour de vrai
- **Jouer** : dans le salon, choisir la carte puis « Prêt ! ». Les sièges libres sont joués par l'IA.
- **Mesurer** (partie complète jouée par l'IA, sans affichage, en quelques minutes) :
  ```
  cd server
  .venv\Scripts\python.exe -m tools.bench --waves 20 --seconds 900 --map <nom>
  ```
  Le résultat donne la vague atteinte, les monstres arrivés au QG et les niveaux des héros à chaque vague. Des niveaux
  proches entre commandants veulent dire une carte équilibrée. Pour comparaison, à la vague 10 : Carrefour 11, 14,
  11, 11 ; Classique 5, 14, 16, 2.

## 7. Le format, pour écrire à la main
Le détail de chaque champ est dans `server/app/maps/README.md` : `base`, `obstacles`, `deposits`, `spawns`,
`sectors`.

## Limites actuelles
- La taille du terrain est fixe : 4 800 x 3 200 px.
- Les obstacles sont des rectangles, sans rotation ni formes rondes.
- Les secteurs sont 4 parts égales d'un arc autour du QG : on ne peut pas placer un commandant à la main.
