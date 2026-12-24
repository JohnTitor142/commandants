# Reworks de héros (24/12/2026)

État : les deux fiches sont **validées** (24/12) ; Gambler et Paladin **codés**. Tous les chiffres sont des premiers jets, à régler par la mesure puis en jouant.
Repère de force (héros seul contre une horde renouvelée, dégâts par seconde, niveaux 6 / 16) : Gambler 181 / 341,
Héros de base 1 819 / 3 168, Drake 2 205 / 4 919.

---

## 1. Gambler : savoir s'arrêter

**Boucle de jeu** : chaque gain peut être remis en jeu. Le bon joueur n'est pas le plus chanceux, c'est celui qui sait
quand encaisser. **Faiblesse** : irrégulier, fragile, aucun contrôle des monstres.

**Ce qui ne va pas aujourd'hui** : une seule carte sur cinq blesse un groupe ; le dé blesse ses propres troupes une fois sur
deux ; chaque sort attend 3 s d'animation ; aucun talent ne change la façon de jouer ; le marché affiche la tendance RÉELLE,
donc on gagne à coup sûr (300 or -> ~9 000 en 10 min simulées).

### Mécanique : les jetons (0 à 10)
- La malchance paie : un mauvais tirage donne 2 jetons. Tuer des monstres en donne aussi (1 pour 15).
- Les jetons servent à tricher : relancer un dé, changer une carte, améliorer l'ultime.

### Sorts
| Touche | Sort | Effet |
|---|---|---|
| 1 | **Dés pipés** (visé, 8 s) | Un dé roule jusqu'au point visé (1 s). 1 = raté, +2 jetons ; 2-5 = explosion de plus en plus forte ; 6 = explosion maximale et soin des soldats dans la zone. **Doubler** : rappuyer dans les 2 s relance le dé au même endroit pour le double ; sur 1 ou 2, plus rien et le sort recharge deux fois plus longtemps. Deux doublements au plus. |
| 2 | **Piocher** (3 s) | Ajoute une carte à sa main, visible à l'écran, 3 au plus. Main pleine : 1 jeton remplace la carte la plus ancienne. |
| 3 | **Abattre** (visé, 6 s) | Joue toute la main au point visé. Cartes différentes : chacune fait son effet. **Paire** : effet x 2,5. **Brelan** : x 5. |
| 4 | **Quitte ou double** (niv. 6, 90 s) | D12 contre le plus gros monstre proche : l'écart fait les dégâts, 12 naturel = mort, double 12 = le héros tombe aussi. Nouveau : jusqu'à 2 jetons, +1 au dé chacun (sans compter comme un 12 naturel) ; un duel perdu rend 3 jetons au lieu de rien. |

**Cartes** : Épée (dégâts de zone), Coupe (soin), Bouclier (dégâts reçus -25 %, 6 s ; remplace Pièce), Étoile (mana et 1 jeton),
Soleil (moral et +15 % de dégâts, 6 s). Le Gambler ne blesse plus jamais ses propres troupes : le risque est pour lui.

### Marché réparé
- La flèche montre ce que le cours **vient de faire** (10 dernières secondes), plus la tendance cachée.
- **Rumeurs** : toutes les ~40 s, « On dit que le Gobelium va monter ». Vraie 2 fois sur 3 : un indice, pas une certitude.
- Plafond d'or placé : 300, +25 par niveau. Les gains ne peuvent plus s'emballer.
- Objectif, à vérifier par simulation avant de livrer : joueur attentif = +20 à 30 % d'or sur la partie ; joueur qui achète au
  hasard = légère perte.
- Le **duel de dés** entre commandants quitte les sorts et devient un bouton du même panneau (mise 100 à 400, refus possible).

### Talents qui changent le jeu (le reste : des bonus chiffrés, comme aujourd'hui)
| Niveau | Dés | Cartes | Casino |
|---|---|---|---|
| 5 | **Dé relancé** : 1 jeton annule un doublement raté | **Quatrième carte** en main ; carré = x 8 | **Initié** : rumeurs vraies 3 fois sur 4 |
| 13 | **Dé explosif** : un 6 lance un second dé gratuit à côté | **Joker** : une carte piochée sur 8 complète n'importe quelle combinaison | **Mise de fond** : +2 jetons au début de chaque vague |
| 17 | **Tapis** : troisième doublement permis | **Main royale** : un brelan rend la moitié de son temps de recharge | **La banque gagne** : tuer le monstre défié par l'ultime le recharge à moitié |

**Cible** : ~1 400 dégâts/s au niveau 6, ~2 600 au 16, avec de vrais écarts d'un combat à l'autre.

---

## 2. Paladin : le gardien qui tient la ligne

Remplace le « Héros » de base (identifiant interne `socle` conservé : comptes et réglages intacts).

**Boucle de jeu** : il prend les coups à la place des autres, et ce qu'il encaisse devient sa force. Il se joue PARMI les régiments :
choisir qui protéger, au bon moment. **Faiblesse** : loin des troupes il ne sert presque à rien ; peu de dégâts, lent, pas de
fuite (la Téléportation et la Frappe céleste disparaissent).

### Mécanique : la Ferveur (0 à 100)
- Monte avec les dégâts qu'il encaisse, **deux fois plus vite pour ceux pris à la place d'un allié**. Redescend après 8 s de calme.
- À 50 ou plus, le prochain sort consomme 50 de Ferveur et part en version **bénie**, plus forte. Un bouton (touche réglable) permet
  de la garder : rien n'est dépensé sans que le joueur le veuille.
- Plus solide qu'aujourd'hui : armure 25 au départ au lieu de 10 (il est aujourd'hui celui qui meurt le plus vite, 9 s seul).

### Sorts
| Touche | Sort | Effet | Version bénie |
|---|---|---|---|
| 1 | **Coup de bouclier** (direction, 7 s) | Cône court : blesse, repousse, et force les monstres touchés à l'attaquer LUI pendant 4 s (sauf boss). | Cône deux fois plus large, étourdit 1,5 s. |
| 2 | **Serment** (sur un régiment allié, à lui ou à un autre joueur, 14 s) | Un lien visible, 8 s : 40 % des dégâts du régiment vont au Paladin, réduits par son armure. Le lien casse à plus de 260 px ou s'il tombe sous 15 % de PV. | À la fin, la moitié de ce qu'il a encaissé par le lien est rendue en soins au régiment. |
| 3 | **Mur de lumière** (tracé, 20 s) | Barrière de 180 px pendant 6 s : les monstres au sol ne passent pas, les soldats et les tirs alliés si. Les volants l'ignorent. | 260 px ; les soldats juste derrière reçoivent 20 % de dégâts en moins. |
| 4 | **Dernier rempart** (niv. 6, 100 s) | Il plante son étendard et ne bouge plus pendant 8 s. Régiments à moins de 260 px : moral bloqué, ni repli ni déroute, dégâts reçus -40 %, dont une part va au Paladin, qui ne peut pas mourir. À la fin, il rend tout : explosion de lumière selon les dégâts encaissés (plafonnée), qui repousse la horde ; il récupère 25 % de ses PV. | Pas de version bénie : l'ultime remplit la Ferveur. |

**L'enchaînement type** : une brèche s'ouvre -> Mur pour gagner 6 s -> Serment sur le régiment entamé -> le Paladin encaisse, sa Ferveur
monte -> Coup de bouclier béni pour dégager. Mal joué (Serment trop tôt, seul au milieu), il meurt.

**Sauver un régiment chancelant** : tout héros le fait déjà en s'approchant. Le Paladin le fait de plus loin (240 px au lieu de 160).

### Talents qui changent le jeu
| Niveau | Bouclier | Serment | Lumière |
|---|---|---|---|
| 5 | **Représailles** : 20 % des coups reçus au contact sont renvoyés | **Double serment** : deux régiments à la fois, 25 % chacun | **Mur ardent** : la barrière brûle ceux qui la poussent |
| 13 | **Rebond** : le bouclier part et touche 4 monstres de plus | **Bouclier vivant** : un régiment lié ne peut pas chanceler | **Procession** : le mur avance lentement, en poussant la horde |
| 17 | **Provocation** : le Coup de bouclier attire dans tout un cercle | **Martyr** : s'il meurt pendant un Serment, le régiment est soigné de 40 % | **Aube** : le Dernier rempart soigne aussi pendant toute sa durée |

**Cible** : ~900 dégâts/s au niveau 6, ~1 600 au 16 (moitié moins qu'aujourd'hui), mais une ligne qui tient nettement plus longtemps. Se
mesure sur la LIGNE : même horde, mêmes régiments, avec et sans lui.

**Mesuré après codage** (24/12) : deux régiments contre 70 monstres renouvelés, le premier cède en 32 s sans héros, ~42 s avec le
Paladin au niveau 6 et ~49 s au 12 (ancien héros : 34 et 40 s). Au niveau 1, peu d'écart (33-37 s). Seul contre une horde : ~1 100 / 1 850
dégâts/s, un peu au-dessus de la cible. Ajout à la fiche : l'explosion finale repousse la horde et lui rend 25 % de ses PV, car
il finissait à 1 PV au milieu des monstres et mourait aussitôt.

**Commandants IA** : ils jouent ce héros. Il leur faut des réflexes simples (Serment sur le régiment le plus touché, Mur ou ultime
quand la ligne cède) et une nouvelle mesure de la difficulté.

**Apparence** : sprite actuel gardé, avec un vrai bouclier et un étendard dessinés pour le jeu.

---

## Décisions
1. Gambler : le dé ne blesse plus ses propres troupes.
2. Paladin : les commandants IA le jouent aussi (réflexes simples, difficulté à mesurer de nouveau).

## Ordre conseillé
Gambler d'abord (son marché casse les parties), Paladin ensuite, puis le Taiko.
