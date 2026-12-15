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

## Pas vérifié — à faire en premier
1. **Jouer une partie** avec chaque faction (volet du navigateur VISIBLE). Dans le navigateur intégré, les clics sur
   « recruter » n'ont pas été pris en compte (or resté à 300) alors que les tests serveur recrutent bien : cause inconnue
   (pane bridé ? bug client ?). Vérifier d'abord que recruter marche à la souris avec une faction existante (elfes).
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
