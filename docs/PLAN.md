# Plan de travail — refait le 17/12/2026

Le plan du 16/12 avait été écrit dans un dossier temporaire d'un autre PC et il est perdu. Celui-ci le remplace et vit
dans le dépôt. Il couvre l'interface (faite aujourd'hui), le diagnostic de la défaite à la vague 4, les identités de
faction et des tests d'équilibrage qui ne saturent pas le PC de dev.

## 0. Ce qui avait été dit le 16/12 (reconstitué d'après le hand-over)

- Journée de conception, sans code. Docs relues (ROADMAP, UNITES, HANDOVER_FACTIONS, HEROES_DESIGN).
- **Identités de faction** : l'utilisateur est d'accord avec celles de docs/UNITES.md § 4 bis (rage des orcs, relève
  des morts, tortue de l'Empire, tir en mouvement des steppes). Rien n'est codé.
- **Équilibrage** : l'utilisateur veut le faire, mais sans moyen de test qui sature ce PC. Il faut proposer des tests
  légers (voir § 4).
- **Plafond de 10 régiments** : l'utilisateur trouvait étrange que « l'or s'accumule à cause du plafond ».
  Réponse vérifiée dans le code : `World._used_regs` (sim.py) compte TOUS les régiments qui existent, en ligne, en
  déroute ou en rassemblement. Seul le héros est exclu. Un régiment en déroute garde donc sa place jusqu'à ce que ses
  fuyards soient rentrés. Mais la défaite de l'IA à la vague 4 n'a jamais été diagnostiquée : « plafond plein » est une
  hypothèse, pas un constat (§ 2).

## 1. Fait le 17/12 : régiments lisibles « à la Total War »

- Panneau de sélection : une CARTE par régiment avec portrait, effectif restant, flèches de tendance du moral, jauge
  d'effectif (bleue) et jauge de moral (verte -> rouge) dans la même case. Un régiment en déroute clignote en rouge,
  un régiment qui se rassemble est en pointillés. Le héros a ses PV, sa mana, son XP et son niveau.
  Clic = ne garder que ce régiment, Maj+clic = le retirer, double clic = caméra dessus.
- Sur le terrain, sous le drapeau : effectif écrit, deux jauges (effectif, moral), et 1 à 3 flèches ▲ / ▼ selon la
  vitesse du moral. 1 flèche = régénération (1/s), 2 = pertes (≥ 3/s, une mort toutes les 2 s), 3 = débâcle (≥ 8/s).
- Code : `client/src/regbadge.js` (pur, testé : `test/regbadge.test.mjs`) ; `drawBadge` et `renderSelection` dans main.js.
- Suites possibles : survol d'une carte = surbrillance du régiment sur la carte ; cartes sur une seule rangée qui
  défile à l'horizontale (Total War) ; taille des étiquettes réglable au menu.

## 2. Diagnostiquer la défaite de l'IA à la vague 4 (avant de rééquilibrer)

Il faut regarder ce qui casse au lieu de deviner. Un outil `tools/diag.py` (sur la base de `tools/bench.py`) écrirait
toutes les 5 s de jeu une ligne CSV par commandant avec :
- le nombre de régiments en ligne, en déroute et en rassemblement, et `_used_regs` comparé au plafond ;
- l'or, la file de recrutement, le dépôt de survivants ;
- les déroutes et leur cause (`game.events` : pertes, flanc / dos, panique) ;
- les monstres arrivés au QG, par type.

Une partie IA seule s'arrête vers la vague 4, donc ~6 à 7 min de jeu simulées, en une seule passe sur une graine.
Hypothèses à confirmer ou écarter :
1. **Plafond rempli de régiments en déroute** : l'IA veut racheter mais 10 places sont prises par des fuyards.
   -> Si c'est confirmé, on décide ensemble : ne pas compter les régiments en déroute, ou les faire rentrer plus vite.
2. **L'IA ne dépense pas** (l'or monte alors qu'il reste des places) : bug de décision dans `_update_ai`.
3. **Chaîne de panique** : une déroute en entraîne d'autres (`PANIC_HIT`).
4. **Les vagues sont simplement trop fortes** (PV x3,5, dégâts x2,75) : voulu, puisque l'IA seule ne doit pas gagner,
   mais la défaite devrait alors venir progressivement, pas d'un coup.

## 3. Identités de faction (accord du 16/12) — ordre conseillé

Chaque mécanique = une règle vectorisée dans sim.py + un test + un duel (§ 4) pour la mesurer.
1. **Orcs, rage** : moral +X par monstre tué par le régiment ; perte de moral par mort réduite tant que le moral est
   haut, puis effondrement d'un coup. C'est simple et ça réutilise les compteurs de morts déjà là.
2. **Steppes, tir en mouvement** : rien dans sim.py n'empêche déjà un tireur de tirer en marchant. L'identité serait
   donc le TIR PARTHE : les tireurs montés reculent d'eux-mêmes pour garder leur distance quand la horde approche.
   S'y ajoute un bonus de flanc.
3. **Empire, tortue** : nouvelle formation (formations.py : 5e forme ? le protocole a 2 bits = 4 formes, il faudrait
   donc un bit de plus) qui ignore les tirs de face ; bonus de moral des régiments alignés côte à côte.
   Prêtres soigneurs après le soin de troupe.
4. **Morts-vivants, relève** : les nécromanciens relèvent des soldats tombés près d'eux. Le plus lourd : il faut une
   trace des cadavres côté serveur.

## 4. Tests d'équilibrage légers (sans saturer le PC)

- **Niveau 1, duels** (`tools/duel.py`, quelques secondes chacun) : un régiment contre N monstres d'un type, terrain
  plat, sans IA ni carte de flux de toute la carte. On mesure le temps pour tuer, les pertes, la déroute ou non, et l'or
  dépensé par monstre tué. Matrice type de troupe x type de monstre, une faction à la fois, résultat en CSV. Ça suffit
  à comparer les factions entre elles et à voir l'effet d'une identité.
- **Niveau 2, partie IA réduite** : horde plus petite (`--monsters`, `difficulty`), une graine, durée bornée
  (`--seconds`), processus en priorité basse (`start /low`), un seul à la fois.
- **Niveau 3, ailleurs que sur ce PC** : un workflow GitHub Actions déclenché à la main (`workflow_dispatch`) qui lance
  les duels et la partie IA et publie les CSV en pièce jointe. Ça tourne chez GitHub, pas sur ce PC ni sur le VPS.
- **Niveau 4, parties humaines** avec les réglages rapides du salon (Détendu / Normal / Difficile).
