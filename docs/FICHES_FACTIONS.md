# Fiches des sept factions restantes (VALIDÉES le 23/12/2026, avec tous les choix par défaut)

Suite de [FACTIONS.md](FACTIONS.md) (principes, fiche des nains déjà codée). Tous les chiffres sont des premiers jets.

**Lire les tableaux** : « T1 / T2 / T3 » = niveau de caserne qui débloque l'unité. PV et dégâts par seconde (dps) sont
donnés **par soldat**. « (n) » = unité nouvelle. Une unité sans chiffres garde les siens.

## Vue d'ensemble

| Faction | Ce que fait le joueur | Sa jauge | Sa faiblesse |
|---|---|---|---|
| 1. Moderne | fait tourner ses escouades entre le front et le ravitaillement | munitions | à sec, une escouade ne vaut plus rien |
| 2. Empire | pousse ses troupes à bout sans aller trop loin | tension | la révolte |
| 3. Royaume | compose sa ligne régiment par régiment | aucune (des liens) | un maillon tombe, les voisins faiblissent |
| 4. Elfes | désigne des cibles, puis les fait payer | aucune (des marques) | peu nombreux, faibles sans marque |
| 5. Steppes | ne s'arrête jamais | élan | ne sait pas tenir une position |
| 6. Orcs | garde ses troupes au combat | fureur | mous au début de chaque vague |
| 7. Morts-vivants | gère un stock de cadavres | cadavres à portée | rien au début, tout dépend des nécromanciens |

## Une décision qui touche toutes les factions : tirer en marchant

J'ai mesuré l'état actuel : **tous les tireurs du jeu tirent déjà en marchant, presque à pleine puissance**. Tant que
c'est vrai, « tirer en mouvement » ne peut être l'identité de personne.

**Règle (validée et codée)** : en marche, un tireur fait **x 0,5** dégâts, et tire deux fois moins souvent. Exceptions : pleine puissance pour les steppes et les
pistolets-mitrailleurs ; aucun tir pour les armes lourdes (fusil-mitrailleur, tireur d'élite, mortier, baliste ; les
canons nains ont déjà cette règle). Les héros ne changent pas.

---

## 1. Armée moderne : escouades et munitions

**Boucle** : tirer, surveiller les munitions, relever l'escouade avant qu'elle soit à sec, revenir.
**Faiblesse** : peu d'hommes, et une escouade vide ne se défend plus.

### Règles
- **Escouade** : 3 à 10 soldats, de plusieurs types, avec une composition fixe. Plafond de **14** régiments (10 pour les
  autres factions).
- **Munitions** : jauge de 100 à 0, consommée **seulement en tirant**. À 0, plus aucun tir. Sous 25 %, la jauge clignote.
- **Se ravitailler** : à moins de 300 px du QG ou d'une caserne moderne terminée, à l'arrêt, de 0 à 100 % en 8 s. Bâtir
  une caserne près du front en fait donc un dépôt avancé, qu'il faut défendre.
- **Caisses (24/12/2026)** : les pleins puisent dans une réserve commune par commandant : 20 caisses + 5 par caserne moderne ;
  pleine pendant les pauses, + 1 toutes les 10 s en vague ; livraison de 10 caisses pour 250 or en 15 s. Un plein complet coûte
  1 caisse (Fusiliers, Assaut, Appui), 2 (Tireurs d'élite, Chars) ou 3 (Mortiers). Première arrivée, première servie, même
  sous le feu : rester à la base ne donne plus des munitions sans fin.
- **Bouton « Se ravitailler »** : l'escouade va au dépôt le plus proche, puis **revient à son poste**. Une case « auto »
  par escouade déclenche ce trajet à 0 %.
- **Armes lourdes** : le fusil-mitrailleur attend 1 s d'immobilité avant de tirer, le mortier 5 s (2 s jusqu'au 24/12).
- **Sergent** : tant qu'il vit, l'escouade consomme 20 % de munitions en moins et perd 30 % de moral en moins.
- **Pertes** : « Compléter » remplace les spécialistes morts. « Reformer » recrée une escouade à partir des survivants.

### Les soldats

| Soldat | PV | dps | Portée | Particularité |
|---|---|---|---|---|
| Sergent (n) | 160 | 18 | 120 | pistolet-mitrailleur ; bonus d'escouade |
| Fusilier (n) | 150 | 22 | 220 | fusil d'assaut, polyvalent |
| Mitrailleur léger | 180 | 30 | 110 | pistolet-mitrailleur, tire en courant |
| Fusil-mitrailleur (LMG) | 170 | 45 | 240 | 1 s d'immobilité ; remplace le mitrailleur lourd |
| Grenadier | 150 | 25 | 170 | dégâts de zone |
| Tireur d'élite (n) | 120 | 80 (un tir de 280 toutes les 3,5 s) | 480 | vise le monstre qui a le plus de PV |
| Servant de mortier (n) | 120 | 32,5 (un obus de 130 toutes les 4 s ; 160 et 700 px jusqu'au 24/12) | 250 à 560 | zone de 60 px ; l'obus met 1,5 s à tomber |

### Les escouades

| Caserne | Niv. | Escouade | Composition | Or | Tir continu | Compétence (Z) |
|---|---|---|---|---|---|---|
| Quartier d'infanterie | T1 | **Fusiliers** | 2 sergents, 4 fusiliers, 2 grenadiers, 2 LMG | 220 | 45 s | **Grenades** : on clique, zone de 90 px, coûte 15 munitions |
| | T2 | **Assaut** | 1 sergent, 7 mitrailleurs légers, 2 grenadiers | 280 | 30 s | **Nettoyage** : 4 s, dps x 2, vitesse x 1,3, coûte 20 |
| | T3 | **Appui** | 1 sergent, 3 fusiliers, 4 LMG | 320 | 35 s | **Tir de barrage** : 5 s, les monstres devant avancent deux fois moins vite, coûte 25 |
| Usine de guerre | T1 | **Tireurs d'élite** | 6 tireurs | 380 | 60 s | **Cible prioritaire** : un tir chacun, dégâts x 3, coûte 20 |
| | T2 | **Mortiers** | 1 sergent, 3 fusiliers, 4 mortiers | 450 | 40 s | **Pilonnage** : on clique, 8 obus en 4 s, coûte 30 |
| | T3 | **Chars** | 3 chars (1 500 PV, 70 dps) | 600 | 60 s | **Percée** : fonce tout droit sur 250 px, écrase les petits, repousse les autres |

Les Pistoliers disparaissent (le sergent les remplace). « Fusiliers » suit ton exemple, doublé : deux équipes de cinq.

**IA** : ravitaillement automatique, jamais plus d'un tiers des escouades absentes à la fois.
**Visuel** : char redessiné (aperçu montré avant), 5 soldats dessinés ou retouchés, traînée d'obus, caisse sur les dépôts.
**À construire** : régiments à composition nommée, munitions, aller-retour au dépôt.

**À trancher**
1. « Auto » activé d'office sur une nouvelle escouade ? *Décidé : oui, tu avais demandé qu'elles rentrent à sec.*
2. À sec, zéro dégât ou coups de crosse (x 0,15) ? *Décidé : zéro, sinon la jauge ne fait pas peur.*

---

## 2. Empire : propagande et répression

**Boucle** : stimuler les troupes quand il le faut, puis les laisser souffler avant qu'elles craquent.
**Faiblesse** : chaque coup de fouet rapproche d'une révolte.

### Règles
- **Tension** : jauge de 0 à 100, propre à chaque régiment.

| Événement | Tension |
|---|---|
| Discours reçu | + 20 |
| Répression subie | + 30 |
| Hors combat depuis 5 s | - 2 par seconde |

- **Risque de révolte**, tiré à chaque Discours ou Répression reçu, une fois la hausse comptée :

| Tension atteinte | 40 ou moins | 60 | 80 | 100 |
|---|---|---|---|---|
| Risque | 0 % | 12 % | 23 % | 35 % |

- **Le risque est affiché** sur la carte du régiment avant de cliquer : c'est un pari, pas une punition cachée.
- **Révolte** : annoncée 3 s à l'avance (régiment rouge clignotant, son, message). Une Répression pendant ces 3 s l'écrase
  au prix de 20 % des soldats. Sinon le régiment passe à l'ennemi : ses soldats attaquent tout le monde, comme la horde,
  jusqu'à leur mort. Il est perdu et sa place est libérée. Tuer un révolté ne rapporte rien.
- **Loyaux** : Prétoriens, Crieurs et Commissaires n'ont pas de tension et ne se révoltent jamais.
- La tortue reste. L'alignement passe au Royaume.

### Unités

| Caserne | Niv. | Unité | Rôle | Compétence (Z) |
|---|---|---|---|---|
| Castra | T1 | Légionnaires | la ligne, avec la tortue | **Volée de pilums** : un jet de zone devant le premier rang |
| | T2 | **Commissaires** (n) : 8, 180 PV, 20 dps, 62 px/s, 300 or | derrière la ligne ; voisins à 200 px : moral perdu x 0,8 | **Répression** : le régiment visé (300 px) perd 10 % de ses hommes, moral au maximum, déroute impossible 10 s |
| | T3 | Prétoriens | élite loyale ; dégâts x 1,5 contre les révoltés | **Garde rapprochée** (existante) |
| Champ de siège | T1 | Archers auxiliaires | tir, anti-volants | **Volée** (existante) |
| | T2 | **Crieurs** (n) : 8, 120 PV, pistolet 8 dps à 120 px, 60 px/s, 320 or | propagande ; ne se battent presque pas | **Discours** : 8 s, tous les régiments à 250 px : dégâts x 1,4, vitesse x 1,15, + 15 moral |
| | T3 | Balistes | gros monstres, longue portée | **Trait perforant** : traverse tout sur une ligne de 380 px |

Les Cataphractaires disparaissent : ils doublent les cavaliers des autres factions, et l'Empire devient une armée à pied.
L'armée de départ contient un régiment de Crieurs et un de Commissaires, pour que la mécanique soit là dès le début.

**IA** : Discours seulement si aucun régiment touché ne dépasserait 40 ; Répression si le moral passe sous 25 %.
**Visuel** : estrade et bannières des Crieurs, manteaux sombres des Commissaires, jauge de tension du vert au rouge.
**À construire** : tension, tirage, conversion d'un régiment en ennemis.

**À trancher**
1. Le Discours agit-il aussi sur les régiments des **alliés** (avec leur tension) ? *Décidé : non. Provoquer la révolte
   de l'armée d'un ami serait drôle une fois.*
2. Les révoltés peuvent-ils attaquer le QG ? *Décidé : oui, comme tout monstre (1 PV par soldat arrivé).*

---

## 3. Royaume : l'ordre de bataille

**Boucle** : placer côte à côte des armes différentes, garder les liens, remplacer un maillon avant qu'il cède.
**Faiblesse** : un lien rompu coûte cher ; seul, un régiment est ordinaire.

### Règles
- **Lien** : deux régiments royaux d'**armes différentes**, de même orientation, bord à bord (écart de 64 px au plus)
  **ou l'un derrière l'autre** (96 px au plus). Mon ajout : sans le « derrière », des archers placés derrière des lanciers
  ne compteraient pas, alors que c'est la formation la plus naturelle.
- Deux liens au plus par régiment. Deux fois la même arme ne cumule pas. Ça marche entre joueurs du Royaume.
- Un trait doré relie les régiments liés ; l'aperçu de l'ordre montre les liens **avant** de relâcher la souris.

| Mon voisin est | Je gagne |
|---|---|
| Lanciers | dégâts reçus x 0,8 |
| Épéistes | moral perdu x 0,7 |
| Archers | dégâts x 1,15 |
| Mages | recharge de ma compétence x 0,75 |
| Cavaliers | plus aucune perte de moral quand on me prend de flanc ou de dos |
| Clercs | mes soldats regagnent 1 % de leurs PV par seconde |

- **Ordre partagé** : quand un régiment lié lance sa compétence, ses voisins en reçoivent **la moitié**. C'est la vraie
  profondeur : le Rempart des épéistes protège aussi les archers derrière eux.
- **Rupture** : si un voisin se débande ou meurt, - 10 moral pour ceux qui lui étaient liés. Un départ sur ordre ne coûte
  rien, et le bonus dure encore 4 s (les cavaliers chargent, puis reviennent).

### Unités

| Caserne | Niv. | Unité | Compétence (Z) |
|---|---|---|---|
| Caserne | T1 | Lanciers | **Piques en avant** : 6 s, dégâts x 1,6 |
| | T2 | Épéistes | **Rempart** : 8 s, dégâts reçus x 0,5 |
| | T3 | Cavaliers | **Galop** : 5 s, vitesse x 1,6 |
| Archerie | T1 | Archers | **Salve rapide** : 5 s, dégâts x 2 |
| | T2 | Mages | **Surcharge arcanique** : 5 s, dégâts x 2,5 |
| | T3 | **Clercs** (n) : 12, 130 PV, 8 dps à 140 px, 60 px/s, 380 or | **Prière** : rend 20 % de leurs PV en 6 s |

Les compétences actuelles restent de simples multiplicateurs exprès : partagées, elles se combinent. L'arme d'un régiment
mixte est inconnue : il ne se lie pas.

**IA** : sa ligne de départ est déjà composée ; un remplaçant est choisi parmi les armes qui rétablissent le lien.
**Visuel** : traits dorés, icône de l'arme voisine sur la carte du régiment, sprite des Clercs.
**À construire** : liens (à partir de l'alignement de l'Empire), compétence partagée, aperçu.

**À trancher**
1. Les **Clercs** : une sixième unité de soin, ou on reste à cinq ? *Décidé : on les ajoute.*

---

## 4. Elfes : la marque

**Boucle** : désigner un groupe, concentrer les tirs, puis faire éclater les marques.
**Faiblesse** : peu nombreux, chers et fragiles. Contre un monstre sans marque, dégâts **x 0,85**.

### Règles
- **Marque** : un signe vert au-dessus d'un monstre, pendant 8 s. Elle ne se cumule pas ; la reposer la prolonge.
- **Tous les tireurs elfes visent d'abord un monstre marqué** à portée : désigner, c'est donner un ordre de tir.
- Une marque profite à tous les elfes, quel que soit leur commandant.
- Plus le groupe est marqué, plus l'éclatement est fort, mais **éclater retire les marques** : tirer encore, ou tout
  faire sauter maintenant ?

### Unités

| Caserne | Niv. | Unité | Avec les marques | Compétence (Z) |
|---|---|---|---|---|
| Pavillon des archers | T1 | Veilleurs | leurs flèches **posent** la marque | **Désigner** : on clique, marque tout dans 120 px (portée 350) |
| | T2 | Sentinelles | dégâts x 1,5 sur un marqué | **Tir de précision** : un tir chacune, dégâts x 4, seulement sur des marqués |
| | T3 | Arcanistes | leurs tirs touchent aussi les marqués voisins | **Détonation** : toutes les marques à 260 px éclatent, zone de 40 px chacune |
| Salle des lames | T1 | Gardes-lames | tuer un marqué rend 8 % de ses PV au soldat | **Danse des lames** : 6 s, + 0,5 s par marqué tué (12 s au plus) |
| | T2 | Chevaucheurs de cerf | charge x 2 sur un marqué | **Charge fantôme** : traversent la mêlée sans s'arrêter jusqu'aux marqués |
| | T3 | **Gardiens de l'arbre** (n) : 10, 160 PV, 8 dps à 140 px, 65 px/s, 420 or | chaque marqué qui meurt à moins de 250 px soigne les elfes proches | **Sève** : 5 s, soin de zone autour d'eux |

Changement par rapport au principe validé : je confie la marque aux **Veilleurs** plutôt qu'aux Sentinelles, et je les
garde en T1. La mécanique existe ainsi dès la première caserne, et chaque unité a un rôle : l'une marque, l'autre tue.

**IA** : désigne le plus gros groupe à portée ; détonation à partir de 12 marques.
**Visuel** : signe vert au-dessus des marqués, éclats en chaîne, sprite des Gardiens de l'arbre.
**À construire** : marque par monstre (envoyée au client), priorité de cible, éclatement.

**À trancher**
1. Les marques profitent-elles aussi aux alliés **non elfes** (+ 10 % de dégâts) ? *Décidé : oui, les elfes deviennent
   un vrai soutien en coopération.*

---

## 5. Clans des steppes : l'élan

**Boucle** : tourner autour de la horde en tirant, l'attirer vers les lignes des alliés, frapper, repartir.
**Faiblesse** : à l'arrêt, ils fondent. Ils ne protègent pas le QG tout seuls.

### Règles
- **Toute l'armée est montée.**
- **Élan** : jauge de 0 à 100, pleine après 6 s de marche, vide après 8 s d'arrêt.

| Élan | Effet |
|---|---|
| 0 | dégâts reçus x 1,25 |
| 50 et plus | dégâts reçus x 0,7 |
| 100 | dégâts x 1,35 |

- **Tir en marche à pleine puissance** (voir la décision commune en haut).
- **Harceler** : nouvel ordre pour les tireurs. On clique une zone ; le régiment tourne autour, à la limite de sa portée,
  et s'écarte si la horde approche. Il reste sur cet ordre jusqu'au suivant.
- Le recul automatique des archers à cheval est étendu à tous leurs tireurs.

### Unités

| Caserne | Niv. | Unité | Rôle | Compétence (Z) |
|---|---|---|---|---|
| Camp de chasse | T1 | Éclaireurs (les Chasseurs, désormais à cheval : 25, 85 PV, 8 dps, 115 px/s) | tir léger, anti-volants | **Flèches barbelées** : 6 s, les monstres touchés vont deux fois moins vite |
| | T2 | Chamans du vent | zone | **Bourrasque** : repousse de 120 px tout ce qui poursuit |
| | T3 | **Lanceurs de lasso** (n) : 12, 160 PV, 10 dps à 90 px, 110 px/s, 380 or | contrôle des gros | **Lasso** : immobilise 4 s le plus gros monstre à portée (un boss : ralenti) |
| Écurie | T1 | Lanciers légers | appât | **Fuite feinte** : les monstres à 250 px les prennent pour cible pendant 10 s |
| | T2 | Archers à cheval | le cœur de l'armée | **Tir et fuite** : 5 s, vitesse x 1,5, tir x 1,4 |
| | T3 | Gardes du khan | coup de grâce | **Charge du khan** : dépense l'élan, dégâts de charge x 1 à x 3 selon la jauge |

**IA** : ses tireurs harcèlent la route de la horde ; les lanciers légers jouent l'appât quand un allié a une ligne derrière.
**Visuel** : poussière selon l'élan, cercle de l'ordre Harceler, deux sprites montés à dessiner.
**À construire** : élan, ordre Harceler, appât (la poursuite des tireurs existe déjà dans le jeu).

**À trancher**
1. Départ avec 200 px de palissade offerts pour compenser leur mauvaise défense ? *Décidé : non, on regarde d'abord en
   jouant ; c'est la faiblesse qui fait la faction.*

---

## 6. Orcs : la fureur qui monte

**Boucle** : engager tôt, rester au combat, amener la fureur jusqu'au moment décisif.
**Faiblesse** : mous à froid ; une pause entre deux vagues fait tout retomber.

### Règles
- **Fureur** : jauge de 0 à 100. **+ 1,5 par seconde** au combat, **+ 1 par monstre tué** par le régiment (4 par seconde au
  plus au total). Après 5 s hors combat : - 5 par seconde.

| Cran | Fureur | Dégâts | Vitesse | Moral perdu |
|---|---|---|---|---|
| À froid | 0 | x 0,85 | x 1 | x 1,2 |
| Échauffé | 25 | x 1,1 | x 1,05 | x 1 |
| Enragé | 60 | x 1,35 | x 1,15 | x 0,5 |
| Déchaîné | 100 | x 1,7 | x 1,25 | x 0,25 |

- Il faut environ 25 à 65 s de combat pour arriver en haut, selon les victimes.
- Remplace la règle actuelle (moral solide au-dessus de 35 %, fragile en dessous) : une seule chose à comprendre.

### Unités

| Caserne | Niv. | Unité | Rôle | Compétence (Z) |
|---|---|---|---|---|
| Fosse de guerre | T1 | Brutes | la masse | **Cri de guerre** : + 25 de fureur aux orcs à 200 px |
| | T2 | Chevaucheurs de loups | entretiennent la fureur en allant chercher la horde | **Hurlement** : 5 s, vitesse x 1,5 ; leur fureur ne baisse pas pendant 15 s |
| | T3 | Ogres | brise-ligne | **Fracas** : zone et recul, x 1 à x 3 selon le cran (ne dépense rien) |
| Hutte des chasseurs | T1 | Lanceurs de javelots | tir, anti-volants | **Volée de javelots** : 4 s, dégâts x 2 |
| | T2 | **Tambours de guerre** (n) : 8, 150 PV, 8 dps à 80 px, 60 px/s, 300 or | à 300 px d'eux, la fureur baisse trois fois moins vite | **Roulement** : 6 s, la fureur monte deux fois plus vite |
| | T3 | Chamans de guerre | zone | **Saignée** : le régiment visé perd 15 % de ses PV et monte d'un cran |

**Différence avec les nains** : les nains gagnent leurs crans en **attendant**, les orcs en **se battant**.

**IA** : avance ses loups au contact au début d'une vague ; garde les tambours au milieu de la ligne.
**Visuel** : teinte rouge et vapeur qui montent avec le cran, tambour qui bat, sprite des Tambours.
**À construire** : fureur, effets par cran (même chemin que les nains).

**À trancher**
1. La fureur survit-elle à la pause de 15 s entre deux vagues ? *Avec ces chiffres, un régiment déchaîné retombe à 50 ;
   près des tambours, il garde environ 83. Mon choix : garder, c'est ce qui rend les tambours utiles.*

---

## 7. Morts-vivants : l'économie des cadavres

**Boucle** : laisser mourir (l'ennemi comme les siens), puis choisir quoi faire des corps.
**Faiblesse** : rien à dépenser au début d'une vague, et tout s'arrête si les nécromanciens tombent.

### Règles
- **Tous les morts au sol laissent un cadavre**, monstres compris (aujourd'hui : seulement les morts-vivants), pendant
  30 s. Exceptions : volants et boss. Un seul stock, partagé entre commandants morts-vivants.
- La carte d'un régiment indique le nombre de **cadavres à portée**.
- Chaque cadavre ne sert **qu'une fois**. C'est tout le choix :

| Usage | Qui | Coût | Effet |
|---|---|---|---|
| Relever | Nécromanciens (automatique) | 1 | complète un régiment de squelettes entamé à 420 px |
| Faire exploser | Nécromanciens | tous ceux de la zone visée | zone de 50 px par corps |
| Dévorer | Goules | 1 par goule | PV rendus, frénésie |
| Bâtir | Lanciers squelettes | 10 | mur d'os |
| S'armer | Revenants | 8 | bouclier |

- Différence avec aujourd'hui : on relève des corps de **monstres** en squelettes. Un régiment déjà plein ne grossit pas.

### Unités

| Caserne | Niv. | Unité | Rôle | Compétence (Z) |
|---|---|---|---|---|
| Ossuaire | T1 | Squelettes | chair à canon, et matière première | **Sacrifice** : un quart du régiment tombe, + 10 cadavres au moins |
| | T2 | Lanciers squelettes | tiennent le terrain | **Mur d'os** : comme la barricade naine, 10 cadavres |
| | T3 | Revenants | élite sans moral | **Armure d'os** : 8 cadavres, absorbe 2 000 dégâts pendant 12 s |
| Crypte | T1 | Archers squelettes | tir, anti-volants | **Grêle d'os** : 4 s, dégâts x 2 |
| | T2 | Nécromanciens | le cœur : relèvent en continu | **Explosion de cadavres** : on clique, rayon 150, portée 300 |
| | T3 | Goules | rapides, se soignent en mangeant | **Festin** : chacune dévore un corps : + 40 % PV, 6 s de dégâts x 1,6 |

Aucune unité nouvelle : les six existent, elles gagnent un rôle.

**IA** : garde 15 cadavres pour relever, fait exploser au-delà si la horde est dessus.
**Visuel** : corps utilisables cerclés de vert pâle, explosions en chaîne, mur d'os.
**À construire** : stock commun de cadavres, dépenses ; la relève et le mur existent déjà.

**À trancher**
1. Les cadavres de **soldats alliés** (d'autres factions) sont-ils utilisables ? *Décidé : oui, sans pénalité pour
   l'allié.*

---

## Les décisions, en une liste

Validé par l'utilisateur le 23/12/2026 : « mon choix » partout.

| N° | Question | Mon choix |
|---|---|---|
| 0 | Tir en marche réduit de moitié pour tout le monde, sauf exceptions | oui |
| 1a | Moderne : ravitaillement automatique activé d'office | oui |
| 1b | Moderne : zéro dégât à sec | oui |
| 1c | Moderne : retirer les Pistoliers | oui |
| 2a | Empire : le Discours touche aussi les alliés | non |
| 2b | Empire : les révoltés attaquent aussi le QG | oui |
| 2c | Empire : retirer les Cataphractaires | oui |
| 3a | Royaume : ajouter les Clercs | oui |
| 3b | Royaume : les liens comptent aussi devant / derrière | oui |
| 4a | Elfes : les alliés profitent un peu des marques | oui |
| 4b | Elfes : les Veilleurs marquent, à la place des Sentinelles | oui |
| 5a | Steppes : palissade offerte au départ | non |
| 5b | Steppes : les Chasseurs montent à cheval | oui |
| 6a | Orcs : la fureur retombe pendant la pause | oui |
| 7a | Morts-vivants : les cadavres alliés sont utilisables | oui |

## Pour coder en parallèle ensuite

1. **FAIT, seul** : la règle du tir en marche et une jauge de régiment commune (celle des nains, généralisée). Sinon
   chaque agent réécrirait les mêmes lignes.
2. **Puis six chantiers**, chacun dans sa copie du dépôt : moderne ; Empire **et** Royaume (l'alignement passe de l'un à
   l'autre) ; elfes ; steppes ; orcs ; morts-vivants.
3. **Fusion un par un**, tests complets à chaque fois. Les numéros des nouvelles unités sont réservés d'avance (un numéro =
   une position dans la liste) : moderne 63 à 66, Empire 67 et 68, Royaume 69, elfes 70, steppes 71, orcs 72. Ils sont
   attribués pour de bon à la fusion.
4. Les sprites nouveaux sont montrés avant d'être intégrés, le char en premier.
