# Passage de relais — quatre nouvelles factions (15/12/2026)

Contexte général : `CLAUDE.md` (section « QUATRE FACTIONS DE PLUS ») et `docs/UNITES.md` § 4 bis (stats, actifs).
Suite de `docs/HANDOVER_SPRITES.md` (elfes et armée moderne, déjà poussés).

## Fait (commit unique, poussé sur `main`)
- Factions `orcs` (types 29-33), `undead` (34-38), `empire` (39-43), `steppes` (44-48) : `UnitDef` (units.py), actifs
  (abilities.py), `sim.FACTIONS`, `models.Faction`, noms / échelles / alias / tireurs (atlas.js), voix (audio.js), icônes
  (icons.js), cartes de faction (main.js).
- Sprites générés par code : `tools/build_orcs.py` (fichiers `Horde*`, PAS `Orc*` : `OrcShaman.png` est le chaman gobelin),
  `tools/build_factions.py` (morts-vivants, empire, steppes). Atlas 3 072 x 3 776 (petites planches triées par hauteur,
  limite 4 096).
- Tests : serveur 255 + `tests/test_factions.py` (24, lents : ~3,5 min), client 106 (`test/kinds.test.mjs` impose
  49 noms / pluriels / échelles : un type serveur de plus = une entrée dans chaque tableau).

## Corrigé le 15/12/2026 (après le commit des factions)
- **Recruter ne marchait pas** pour les types 12 et plus (elfes, moderne et les 4 nouvelles factions) : `RecruitMsg.kind`
  était borné à 11 dans `models.py`, le message était jeté sans bruit (les tests appelaient `World.recruit` directement).
  Borne 255 (le monde vérifie la faction) + `test_recruit_message_accepts_every_roster_type`. Vérifié à la souris
  (Brutes, Légionnaires : l'or baisse, le régiment sort).
- **Armée de départ de l'ancienne faction** : choisir une faction au salon ne changeait que les casernes. `set_faction`
  (et `claim_commander` avec une faction) relance maintenant la partie pas encore commencée, comme `set_map` ;
  test `test_a_faction_picked_in_the_lobby_brings_its_own_starting_army`. Vérifié dans le navigateur.
- **Sigles** : tous les types >= 12 avaient le losange (= régiment mixte) ; table `SIGIL` dans atlas.js (forme de base par type).
- **Cadavres** : `BLOOD` n'avait que 13 couleurs : dès qu'un type >= 13 mourait (bestiaire compris, depuis le 12/12), toute
  la fournée de cadavres de l'image sautait (« image ignorée » dans la console). Table de 49 dans atlas.js, testée.

## Pas vérifié — à faire en premier
1. **Jouer une partie** avec chaque faction (volet du navigateur VISIBLE) : seuls orcs et empire ont été lancés (recrutement,
   sigles, une vague) ; pas joués vraiment.
2. Aspect et tailles à l'écran (`KIND_SCALE` 29-48), cavaliers vus de face / de dos (loup, chevaux), tirs des balistes.
3. Équilibre : tous les chiffres sont des premiers jets (docs/UNITES.md).

## Identités à coder (rien n'existe : pour l'instant ce sont des stats différentes)
- **Orcs** : le moral monte à chaque mort infligée (rage) ; tient jusqu'au bout puis s'effondre. Le plus simple : à faire en premier.
- **Morts-vivants** : cadavres relevés par les nécromanciens (recyclage des pertes).
- **Empire** : « tortue » (immunité aux tirs de face), bonus de moral aligné, prêtres soigneurs (demande le soin de troupe).
- **Steppes** : tir en mouvement réel, bonus de flanc.
Ordre souhaité par l'utilisateur pour les factions : orcs, morts-vivants, empire, steppes.

## Pièges
- Plafond de 10 régiments par commandant : un test qui recrute 5 types d'un coup échoue au 5e (6 de départ + file).
- Dans les tests, le commandant 0 est une IA : elle dépense l'or (ne pas asserter un solde exact).
- Sprites : ne jamais nommer un fichier comme un existant (`OrcShaman`) : vérifier `git status` après avoir lancé un `build_*.py`.
- Le serveur de dev lancé par `preview_start` n'a pas `--reload` : le relancer après un changement Python.
