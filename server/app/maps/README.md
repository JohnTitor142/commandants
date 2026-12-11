# Cartes de Commandants

Une carte = **un fichier JSON** dans ce dossier. Le nom du fichier (sans `.json`, en minuscules, chiffres, `-` ou `_`)
est son identifiant. Toute carte valide apparaît d'elle-même dans le **salon** (boutons « Carte : … ») ; au serveur,
la variable d'environnement `MAP` choisit celle du démarrage (défaut : `classique`).

## Le plus simple : l'éditeur
Guide pas à pas : [docs/GUIDE_CARTES.md](../../../docs/GUIDE_CARTES.md).

Page **/editor.html** du jeu (lien « Créer une carte… » dans le salon). On pose le QG, trace les obstacles, pose les
gisements et les arrivées de la horde à la souris ; le serveur vérifie la carte en direct (erreurs en rouge,
avertissements en orange : place d'un commandant dans un obstacle, arrivée sans chemin jusqu'au QG) et affiche où se
tient chaque commandant (ligne de départ, casernes, héros).
- **Serveur local** (`start-windows.bat`, ou `MAP_EDITOR_SAVE=1`) : bouton « Enregistrer sur le serveur » ; la carte
  est écrite ici et apparaît aussitôt dans le salon.
- **En ligne** : « Télécharger le JSON », puis mettre le fichier dans ce dossier et le pousser (git) pour le déployer.

## Le terrain
- Taille fixe pour l'instant : **4 800 x 3 200 px**. Origine en haut à gauche, **x vers la droite, y vers le bas**.
- Repères : un régiment fait ~160 px de large ; la ligne de départ est à 620 px (tireurs) et 880 px (mêlée) du QG.

## Format
```json
{
  "name": "Carrefour",
  "desc": "Phrase affichée dans le salon.",
  "base": [2400, 1600],
  "obstacles": [[x, y, largeur, hauteur], ...],
  "deposits": [[x, y, or_par_seconde], ...],
  "spawns": [[x, y, écart_x, écart_y], ...],
  "sectors": {"facing": 45, "arc": 360, "ellipse": false, "fan": 1.0}
}
```
- **base** : centre du QG (à 400 px au moins des bords).
- **obstacles** : rectangles infranchissables (forêts, rochers) ; ils canalisent la horde. Pas à moins de 400 px du QG.
- **deposits** : gisements d'or (une mine y rapporte `or_par_seconde`). Habitude : 1,5 près du QG, 3 au milieu,
  5 loin et exposé.
- **spawns** : d'où sortent les « bouffées » de la horde (une au hasard à chaque fois) ; les monstres apparaissent
  autour de `(x, y)`, à ± `écart_x` en x et selon une dispersion `écart_y` en y. À 1 000 px au moins du QG, pas dans
  un obstacle. Les volants foncent ensuite droit sur le QG, les autres suivent le chemin le plus court.
- **sectors** : où se tient chaque commandant. L'arc autour du QG est coupé en 4 parts égales, une par commandant
  (Bleu, Rouge, Vert, Jaune dans le sens des aiguilles d'une montre) ; ligne de départ, casernes, place d'armes, héros
  et réserves de l'IA s'y placent.
  - `facing` : direction du milieu de l'arc en degrés (0 = est, 90 = sud, 180 = ouest, 270 = nord) ;
  - `arc` : ouverture en degrés (360 = tout autour du QG ; alors `facing` = 45 met Bleu au nord, Rouge à l'est,
    Vert au sud, Jaune à l'ouest) ;
  - `ellipse` : `true` étire l'arc en hauteur (carte classique) ;
  - `fan` : 0 = tous les régiments regardent vers `facing`, 1 = chacun regarde droit devant lui.

## Méthode
1. Copier `carrefour.json` (ou `classique.json`) sous un nouveau nom, changer `name` et `desc`.
2. Placer le QG, puis les arrivées de la horde face aux secteurs, puis les obstacles et les gisements.
3. Vérifier : `cd server` puis `.venv\Scripts\python.exe -m pytest tests/test_maps.py` (chaque carte est validée :
   un message en français dit ce qui ne va pas) ; puis une partie IA complète :
   `.venv\Scripts\python.exe -m tools.bench --waves 20 --seconds 900 --map <nom>` (vague atteinte, monstres arrivés
   au QG, XP des héros par vague).
4. Jouer : lancer le serveur, choisir la carte dans le salon.
