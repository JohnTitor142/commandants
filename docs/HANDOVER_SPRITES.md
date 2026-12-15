# Passage de relais — sprites des Elfes et de l'armée moderne (15/12/2026)

Contexte général dans `CLAUDE.md` (à jour, section « ELFES ET ARMÉE MODERNE »). Ce document ne couvre que la reprise
des **visuels** ; le reste (stats, factions, IA, paramètres de partie) est fait et testé côté serveur.

## État du dépôt
- **Rien n'est commité ni poussé** depuis le commit `1877463` (paramètres de partie, déjà sur `main`). Les changements
  non commités : stats des unités existantes (fiche), 10 nouveaux types d'unités 19-28, factions `elfes` et `moderne`,
  ciblage des tireurs à longue portée, repeints d'atlas, char dessiné, `docs/UNITES.md`, `docs/HANDOVER_SPRITES.md`.
- Tests au dernier passage : serveur 255 OK (`cd server; .venv\Scripts\python.exe -m pytest -q`, ~6 min machine chargée),
  client 104 OK (`cd client; npm test`), build OK, `ruff` propre. Premier geste conseillé : décider avec l'utilisateur de
  commiter + pousser (déploiement Coolify automatique) avec les sprites provisoires, ou de retoucher d'abord.

## Contrainte de direction artistique (décision de l'utilisateur)
**Pixel art uniquement**, cohérent avec les packs MiniWorld / Puny (Shade, CC0, cases de 16 px). Pas de vectoriel plat
(refusé : Kenney Top-Down Tanks, FreeArt Topdown). Licence **CC0** ; montrer les candidats à l'utilisateur AVANT tout
téléchargement (règle du projet).

## Ce qui existe côté client
| Fichier | Rôle |
|---|---|
| `client/src/atlas.js` | `KINDS` (planches), `ALIAS` (type serveur -> planche), `KIND_TINT`, `KIND_SCALE`, `PAINTS` + `repaint()` (repeint les pixels HORS bande d'équipe), `recolor(a, b, hex, tune)` (couleur du commandant, `tune` = pastel elfes / sourde moderne) |
| `tools/build_tank.py` | génère `client/public/sprites/Tank.png` + `TankAlt.png` (char dessiné par code, 4 directions, 2 images de marche, éclair de tir) |
| `client/test/repaint.test.mjs` | tests de `repaint` / `recolor` |
| `client/public/sprites/CREDITS.md` | crédits (le char est une création du projet) |

Correspondance (types envoyés par le serveur -> planches `KINDS`) :
- 19 Sentinelles -> `KINDS[20]` (planche d'archer repeinte `elf`) ; 21 Veilleurs -> même planche (+ aucune teinte) ;
  20 Gardes-lames -> `KINDS[21]` (épéiste repeint, teinte 0xd8ffe8) ; 22 Arcanistes -> `KINDS[22]` (mage repeint) ;
  23 Chevaucheurs de cerf -> `KINDS[23]` (cavalier repeint, **toujours un cheval**).
- 24 Pistoliers, 25 Mitrailleurs légers, 26 Mitrailleurs lourds, 27 Grenadiers -> `KINDS[24]` (mousquetaire MiniWorld
  repeint `khaki`, variantes par `KIND_TINT`) ; 28 Chars -> `KINDS[25]` (Tank).
- Types client 100 / 101 = sprites des héros Taiko / Gambler (ils s'appelaient 19 / 20 : conflit levé).
- `GUNS` / `MAGES` / `RANGED` (atlas.js) dictent les effets de tir (coups de feu, traits magiques) : y ajouter tout
  nouveau tireur.

## Résultat visuel actuel (jugé à l'écran sur un aperçu de l'atlas, pas en partie)
- Elfes : variantes PÂLES des troupes du Royaume (couleur du commandant éclaircie, vert pâle / argent). On les
  distingue, mais ils ne ressemblent pas à des elfes (pas d'oreilles pointues, capuches identiques).
- Moderne : le fantassin garde le casque cornu du mousquetaire MiniWorld, seule la teinte kaki change ; **les 4 types
  d'infanterie moderne ont le même sprite** (seules la teinte et l'échelle varient). Le char est correct et lisible.
- Non vérifié en partie : taille réelle (`KIND_SCALE` 19-28), éclair de tir du char (anim d'attaque colonnes 0-1
  lignes 4-7), tirs de mitrailleuse (`shot_period` 0,2-0,3 s : beaucoup de projectiles, plafond `MAX_SHOTS` 600).

## Fait le 15/12 (suite)
- Infanterie moderne : 4 sprites dessinés par `tools/build_moderns.py` (pistolier, mitrailleur léger / lourd, grenadier ; `ModernPistol|Smg|Hmg|Gren` + `Alt`), KINDS[24, 26, 27, 28], ALIAS 24-27, plus de teinte `khaki` utilisée. Vérifié en partie (lisibles, brassard à la couleur du commandant) ; tirs / éclairs non vérifiés.
- Elfes : 4 fantassins + cavalier sur CERF dessinés par `tools/build_elves.py` (oreilles pointues, cheveux clairs, cape à la couleur du commandant) ; KINDS[20-23] remplacés, KINDS[29] = Veilleurs (ALIAS 21). Vérifié en partie pour les fantassins (archers) ; le cerf n'a été vu que sur la planche, pas encore en partie (échelle `KIND_SCALE[23]` à juger).

## À faire (suite proposée)
1. **Identité des elfes** : retoucher pixel par pixel (oreilles pointues, capes, arc plus long) ou trouver une base CC0
   pixel art adaptée. Candidats vus, aucun téléchargé : [Elf Bases (Cabbit)](https://opengameart.org/content/elf-bases-cabbit-rework)
   (CC0, corps à habiller, 24x32 / 48x64, sans attaque), [Archer Elf](https://opengameart.org/node/119309) (CC0, directions
   non vérifiées). Packs complets payants ou sans CC0 confirmé (Elthen, Pixollie) : écartés.
2. ~~**Armée moderne**~~ FAIT (voir ci-dessus) ; un sprite par type (pistolier, SMG, mitrailleur lourd à genoux / en batterie, grenadier). Aucun pack
   CC0 pixel art vue de dessus trouvé ; vus : [Vertical Shmup Set 2](https://opengameart.org/content/vertical-shmup-set-2-m484-games)
   (pixel 30x30 mais vue de shoot'em up), [Kenney Tiny Battle](https://kenney-assets.itch.io/tiny-battle) (CC0, pions 16x16
   fixes, sans directions), [Tank sprite de Sullivan](https://opengameart.org/content/tank-sprite) (CC0, tout petit).
   Pistes : dessiner dans `tools/` comme le char (générateur Python/PIL, mêmes agencements que `mw()` : cases de 16 px,
   lignes 0-3 marche bas / haut / droite / gauche, lignes 4-7 attaque).
3. **Cavaliers de cerf** : remplacer le cheval (repeint) par un cerf.
4. **Vérifier en partie** (volet du navigateur VISIBLE, sinon images bridées) : lancer serveur + client, choisir la
   faction au salon, jouer 1-2 vagues, juger tailles / lisibilité / tirs.

## Comment travailler les sprites
- Aperçu rapide d'atlas sans partie : dans le navigateur intégré, `const m = await import('/src/atlas.js?t=' + Date.now());
  const {canvas, frames} = await m.buildAtlas();` puis dessiner `frames[m.frameIndex(type, commandant, d8, anim, phase)]`
  (d8 = 2 pour « bas », anim 1 = marche) sur un canvas agrandi (technique utilisée pour les aperçus de cette session).
- Ajouter une planche : une entrée à la FIN de `KINDS` (`mw()` pour 16 px, `puny()` pour Puny), puis un `ALIAS[type serveur]`.
  Penser à la bande d'équipe : un fichier `src` + `alt` qui ne diffèrent QUE par la couleur d'équipe (sinon `tint`).
- Atlas : 4 grandes planches (24 colonnes) par ligne, 3 072 px de large, ~3 456 de haut ; rester sous 4 096 de haut
  (limite de texture de certains GPU) : au-delà, partager des planches entre types (comme les 4 fantassins modernes).
- Aucun calcul de jeu côté client : seul l'habillage change ; le serveur envoie le numéro de type.

## Autres suites ouvertes (hors sprites)
Voir la fin de `docs/UNITES.md` (questions sur le système de construction) et le fichier « Fiche des unités » (tableur
partagé : les actifs des nouvelles troupes sont à décrire par l'utilisateur ; ceux déjà codés sont des premiers jets).
Mesures de banc : ~4-5 ms/pas sur PC calme (11-12 ms mesurés ce soir, machine chargée, identique avec et sans ces
changements). Le ciblage des tireurs lit plus de cases (portée > 128 px) : à revérifier sur PC calme.
