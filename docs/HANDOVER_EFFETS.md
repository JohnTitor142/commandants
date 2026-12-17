# Passage de relais — effets spéciaux, sons, lisibilité (17/12/2026)

Session du 17/12 (après-midi). Tout est poussé et déployé : derniers commits `2493b9c`, `95c4f57`, `c009549` (vérifié
sur `/health`). Le détail technique est dans CLAUDE.md, aux sections PIXELFX, RELÈVE DES MORTS, EFFETS D'ÉVÉNEMENTS,
RETOUCHES, LISIBILITÉ, CRI DE RALLIEMENT, APERÇU DES ORDRES et dans « Protocole » (SAUT). Le plan général reste
docs/PLAN.md.

## Ce qui a été fait

1. **pixelfx** (github.com/patch-gg/pixelfx, MIT) : effets écrits en code, CUITS en feuilles PNG par
   `tools/build_pixelfx.mjs <clone>` (liste `PICKS`). 29 effets `pfx/*` dans `client/public/vfx/` (~46 Mo de mémoire
   vidéo). Licence recopiée dans `public/vfx/CREDITS.md`.
2. **Relève des morts** (nécromanciens, faction Légions des morts) : mécanique serveur (`_raise_dead`, tests
   `tests/test_raise.py`) + effet `pfx/raise` + son.
3. **Gambler** : dé = soin `pfx/heal` (4-6) ou explosion (1-3) ; tarot : la pioche ne marque plus rien au sol, les cartes
   de zone (Épée, Coupe, Soleil) se POSENT au point visé (crochet `HeroMechanic.aim` -> `Hero.target_of`), plus de carte
   en double pour le lanceur ; Pièce / Étoile = petit éclat sur le héros.
4. **Héros de base** : « Bond » renommé **Téléportation** (dissolution `pfx/blink_out` au départ, `pfx/blink_in` à
   l'arrivée, plus de trait). Correctif réseau : une unité qui saute loin est renvoyée en entier avec `FLAG_JUMP`
   (bit 7 des flags) au lieu de glisser 2 s.
5. **Cri de ralliement** : moral tout de suite, PV rendus PEU À PEU sur 8 s (`Rally.duration`, `reg_regen`,
   `_update_regen`) ; 4e valeur de `game.buffs` = s de régénération restantes ; colonne verte + croix vertes.
6. **Aperçu des ordres** : plus de trait blanc ; pendant le clic droit et la marche, chaque soldat est dessiné à sa
   place d'arrivée dans sa formation (`slotPoints`, `planLine`, jumeaux du serveur vérifiés par
   `tests/test_client_twins.py`).
7. **Lisibilité** : plus de rectangle d'emprise ni d'anneau de couleur sous le héros ; régiment choisi = anneau blanc
   sous chaque soldat ; drapeaux / sigles / étiquettes INTERPOLÉS (`regPose`) ; étiquettes grandes et opaques
   (effectif, PV, moral, flèches de tendance), barre de vie du héros 64 x 9 px.
8. **Effets et sons d'événements** (`client/src/gamefx.js`, pur, testé) : compétences de troupe par famille (défense,
   attaque, arcanes, vitesse, moral ; message fx `ability` diffusé par le serveur), héros (niveau « NIVEAU ! », mort,
   retour), boss, troll / char, mines, victoire / défaite, sorts. 25 sons synthétisés (`audio.js CUE_RECIPES`,
   `Sound.cue`), volumes égalisés par `CUE_GAIN` (mesure hors ligne avec OfflineAudioContext).

Tests à la fin : serveur 509 passés + ruff, client 137 passés, build OK ; banc 7,8 ms par pas (vagues, 60 s).

## Pas encore vérifié (à faire en jouant, son allumé)

- **Aucun son n'a été écouté par un humain** : volumes et timbres des 25 sons d'événement (et des sons d'attaque du 16/12).
- Vus seulement en test unitaire, pas en partie : mort d'un boss, mort d'un troll / char, mine construite / détruite,
  défaite (explosion du QG). Victoire : feux d'artifice créés (vérifié par code), pas bien vus à l'écran.
- L'éclat des compétences d'attaque dure 0,75 s : assez visible ?
- Étiquettes : lisibles de près et à mi-distance ; très dézoomé elles se chevauchent encore un peu (réduites à 65 %).
- Taille des effets à l'écran selon le zoom (plancher `screenFloor` 14 px), mémoire vidéo sur un PC modeste (46 Mo).
- Boîte de duel du Gambler entre deux humains, tambour Taiko en vraie partie (déjà notés avant).

## Idées notées, non faites

- Petit impact quand le QG est touché (compteur `leaks`), avec un son sourd, limité en cadence.
- Effets de charge (au contact), de déroute, du soin du chaman, du coup du troll (il faudrait un message serveur).
- Puiser d'autres effets pixelfx : météo (pluie, brouillard), feu de camp au QG, `status/*` pour les états.
- Taille des étiquettes réglable au menu ; survol d'une carte de régiment = surbrillance sur le terrain.

## Astuces pour reprendre

- Recuire les effets : cloner pixelfx dans un dossier à part (le clone de cette session était dans un dossier
  temporaire, sans doute effacé), puis `node tools/build_pixelfx.mjs <clone>` depuis la racine. Pour choisir un effet,
  faire une planche de contrôle avec `contactSheet` de `<clone>/tools/lib/fxlib.mjs` (renderFrames, actor: false).
  pixelfx dessine VU DE CÔTÉ : garder ce qui monte ou a un anneau en ellipse au sol.
- Tester un événement sans attendre qu'il arrive, dans le navigateur (dev) : `window.__commandants` donne `net`,
  `game`, `state`, `cam`, `sound`, `vfxList` ; injecter un faux message avec
  `c.net.socket.onmessage({data: JSON.stringify(msgModifié)})` (ex. un `game` avec `heroes[i].level + 1` ou
  `phase: 'won'`) ; jouer un son : `c.sound.unlock(); c.sound.cue('shield')`.
- Mesurer un son : rendre la recette dans un `OfflineAudioContext` (moteur créé par
  `Object.create(Object.getPrototypeOf(sound))`, `s.ctx = ctx; s.noise = s.makeNoise()`), puis RMS / crête.
- Après un changement de `client/src/*.js`, Vite recharge la page : le joueur reste assis (jeton de siège) mais la
  caméra et la sélection repartent de zéro.
- La suite serveur complète prend ~6 min (13 min si le serveur de dev et le navigateur tournent en même temps).
