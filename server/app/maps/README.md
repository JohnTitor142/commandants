# Cartes de Commandants

Une carte = **un fichier JSON** dans ce dossier. Le nom du fichier (sans `.json`, en minuscules, chiffres, `-` ou `_`)
est son identifiant. Toute carte valide apparaît d'elle-même dans le **salon** (boutons « Carte : … ») ; au serveur,
la variable d'environnement `MAP` choisit celle du démarrage (défaut : `grand-carrefour`). `classique.json` ne sert plus
qu'aux tests (ses coordonnées sont les constantes de sim.py) : jamais proposée au salon ni dans l'éditeur.

## Le plus simple : l'éditeur
Guide pas à pas : [docs/GUIDE_CARTES.md](../../../docs/GUIDE_CARTES.md).

Page **/editor.html** du jeu (lien « Créer une carte… » dans le salon). On pose le QG, trace les obstacles, pose les
gisements et les arrivées de la horde à la souris ; le serveur vérifie la carte en direct (erreurs en rouge,
avertissements en orange : place d'un commandant dans un obstacle, arrivée sans chemin jusqu'au QG, gisement
inaccessible, trop peu de gisements près du QG) et affiche où se
tient chaque commandant (ligne de départ, casernes, héros).
- « Enregistrer » puis « ▶ Jouer sur cette carte » : la carte est jouable tout de suite (le jeu la choisit au salon).
  En ligne, il faut un compte (connexion dans l'éditeur) : la carte est gardée dans le dossier de données du serveur.
  Serveur local (`start-windows.bat`, ou `MAP_EDITOR_SAVE=1`) : elle est écrite ici.
- Pour la livrer avec le jeu : « Télécharger le JSON », mettre le fichier dans ce dossier et le pousser (git).

## Le terrain
- Taille : champ `size` (défaut **4 800 x 3 200 px**), multiples de 160, de 2 400 x 1 600 à 16 000 x 16 000.
  Origine en haut à gauche, **x vers la droite, y vers le bas**.
- Repères : un régiment fait ~160 px de large ; la ligne de départ est à 620 px (tireurs) et 880 px (mêlée) du QG.

## Format
```json
{
  "name": "Carrefour",
  "desc": "Phrase affichée dans le salon.",
  "size": [4800, 3200],
  "base": [2400, 1600],
  "obstacles": [[x, y, largeur, hauteur], ...],
  "deposits": [[x, y, or_par_seconde_pour_4_ouvriers], ...],
  "spawns": [[x, y, écart_x, écart_y], ...],
  "paths": [{"points": [[x, y], ...], "width": largeur_du_couloir}, ...],
  "sectors": {"facing": 45, "arc": 360, "ellipse": false, "fan": 1.0}
}
```
- **base** : centre du QG (à 400 px au moins des bords).
- **obstacles** : rectangles infranchissables (forêts, rochers) ; ils canalisent la horde. Pas à moins de 400 px du QG.
- **plateaus** (facultatif, 24 au plus) : terrain en hauteur, `{"rect": [x, y, largeur, hauteur], "ramps": [{"side":
  "n"|"e"|"s"|"o", "at": décalage, "width": largeur}]}`, tout en multiples de 64 px, 320 px de côté au moins. Une falaise
  de 64 px fait le tour (infranchissable, même pour frapper) ; une rampe (192 px au moins, `at` compté depuis le coin
  haut ou gauche, hors des coins) la perce. En haut : portée des tireurs et des tours x 1,25, tirs venus d'en bas x 0,7.
- **deposits** : gisements d'or, communs à tous les commandants et inépuisables. Des ouvriers y piochent et rapportent
  l'or au QG ; le 3e nombre est l'or par seconde qu'y gagnent **4 ouvriers**, trajet compris (`ORE_TEAM`,
  `content/workers.py`). 8 ouvriers au plus piochent en même temps, les autres attendent leur tour.
  - Près du QG = sûr ; loin = risqué (un ouvrier tué perd sa charge), donc plus riche. Habitude : 2 près du QG, puis
    2,5, 3,5, 4,5 et 6 au plus loin.
  - Les ouvriers des 4 commandants commencent aux gisements **les plus proches** du QG (à 100 px à pied près) : en
    mettre 3 au moins, 4 de préférence, à la même distance (440 px dans les cartes du jeu).
  - Avertissements de l'éditeur : aucun gisement accessible à moins de 700 px du QG, moins de 20 places de pioche
    près du QG, gisement sans chemin à pied, gisement collé à un obstacle ou au bord (laisser 64 px).
- **spawns** : d'où sortent les « bouffées » de la horde (une au hasard à chaque fois) ; les monstres apparaissent
  autour de `(x, y)`, à ± `écart_x` en x et selon une dispersion `écart_y` en y. À 1 000 px au moins du QG, pas dans
  un obstacle. Les volants foncent ensuite droit sur le QG, les autres suivent le chemin le plus court.
- **paths** (facultatif) : chemins de la horde tracés à la main, de l'arrivée vers le QG (2 à 64 points, largeur du
  couloir 40 à 1 600 px, 240 par défaut ; 32 chemins au plus). Un monstre prend un des chemins dont le 1er point est
  à moins de 800 px de son arrivée, s'y tient à un écart latéral propre, ne le quitte que pour un soldat ou un ouvrier
  à moins de 360 px (ou pour poursuivre un tireur qui l'a touché), puis, au bout, va au QG par le plus court. Une carte AVEC chemins ne recalcule plus jamais sa
  carte de flux en partie (coût indépendant de la taille) ; sans chemins, la horde vise les soldats où qu'ils soient.
- **sectors** : où se tient chaque commandant. L'arc autour du QG est coupé en 4 parts égales, une par commandant
  (Bleu, Rouge, Vert, Jaune dans le sens des aiguilles d'une montre) ; ligne de départ, casernes, place d'armes, héros
  et réserves de l'IA s'y placent.
  - `facing` : direction du milieu de l'arc en degrés (0 = est, 90 = sud, 180 = ouest, 270 = nord) ;
  - `arc` : ouverture en degrés (360 = tout autour du QG ; alors `facing` = 45 met Bleu au nord, Rouge à l'est,
    Vert au sud, Jaune à l'ouest) ;
  - `ellipse` : `true` étire l'arc en hauteur (carte classique) ;
  - `fan` : 0 = tous les régiments regardent vers `facing`, 1 = chacun regarde droit devant lui.

## Méthode
1. Copier `grand-carrefour.json` (ou `carrefour.json`) sous un nouveau nom, changer `name` et `desc`.
2. Placer le QG, puis les arrivées de la horde face aux secteurs, puis les obstacles et les gisements.
3. Vérifier : `cd server` puis `.venv\Scripts\python.exe -m pytest tests/test_maps.py` (chaque carte est validée :
   un message en français dit ce qui ne va pas) ; puis une partie IA complète :
   `.venv\Scripts\python.exe -m tools.bench --waves 20 --seconds 900 --map <nom>` (vague atteinte, monstres arrivés
   au QG, XP des héros par vague).
4. Jouer : lancer le serveur, choisir la carte dans le salon.
