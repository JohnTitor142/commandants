# Passage de relais — session de code du 19-21/12/2026

Branche : `claude/kind-brahmagupta-j6qy2g` (dernier commit de code `16680ff`). Aucune PR créée (pas demandé).
Référence : CLAUDE.md, docs/PLAN.md § 6 (plan du 19/12 : **entièrement codé**).

## Fait (tout poussé)
- **A** Caserne détruite = file remboursée (notice) ; clic droit sur une carte de recrutement = `cancel_recruit` (une recrue, remboursée).
- **B** Les recrues sortent toujours : `_free_muster` (emplacement prévu puis anneau de la place d'armes) ; plus aucune place = remboursée + notice.
- **C** HUD façon StarCraft II : panneau « Bâtir » permanent (onglets), Reformer permanent, panneau d'un bâtiment cliqué
  (`bldpanel.js`), raccourcis B (tour), Maj+B (palissade), Y (atelier), Maj+Y (caserne), barre compacte sous 1150 px.
- **D** Double-clic sur un régiment = tous ceux du même type **à l'écran** (`sameKindInView`).
- **E** Pan caméra molette en Pointer Lock (repli `setPointerCapture`).
- **Alertes** (client seul, `alerts.js`) : différences d'états -> cercle rouge mini-carte, bip, ligne « ⚠ … », Retour arrière = caméra sur la dernière alerte.
- **Test e2e permanent** `e2e/` (Playwright, 6 étapes) + job CI `e2e`.
- Mesure de charge 4 000 monstres (CLAUDE.md § CHARGE).

## Chiffres
pytest 561 OK, ruff propre, `npm test` 163 OK, build OK, e2e 6/6. Bench 60 s graine 1 : 6,75 -> 6,11 ms/pas (pas de régression).

## PAS vérifié (aucun humain, utilisateur sans PC)
- Son des alertes ; cercle de la mini-carte vu de près ; alertes bâtiment / mine / QG (tests unitaires seulement).
- Pan sur deux écrans réels (Pointer Lock actif vu dans Chromium, ressenti non validé).
- FPS avec GPU à ~4 700 unités (F3) ; sans GPU : 12-14 ms JS par image (p95 18-19).
- Job CI `e2e` jamais exécuté sur GitHub (YAML validé seulement).
- **Casernes détruites en vague 2 : NON reproduites** (0 perdue sur graine 1). Obstruction de file confirmée puis corrigée (101 s / 302 s -> 0 s). Remboursement prouvé par tests unitaires seulement.

## Points à trancher avec l'utilisateur (1 et 2 tranchés le 21/12 : e2e GARDÉ dans `deploy` ; double-clic = à l'écran)
1. `deploy` dépend désormais de `[server, client, e2e]` dans `.github/workflows/ci.yml` : un e2e instable bloquerait Coolify. Garder ou retirer ?
2. Double-clic : « à l'écran » (fait) ou « toute la carte » ?
3. Pour relancer le diagnostic vague 2 : carte et côté (secteur nord ? Grand carrefour ?) où il jouait.

## Pistes suivantes
- ~~Ordres classiques~~ FAIT le 21/12 (voir CLAUDE.md § ORDRES CLASSIQUES) ; reste : fantômes des ordres en file, test e2e.
- Diagnostic vague 2 sur plusieurs graines (`python -m tools.diag`) une fois carte et côté connus.
- Validation humaine dès que l'utilisateur a son PC (liste ci-dessus).

## Pièges rencontrés
- Raccourcis : touches liées au code physique ; `keybinds.test.mjs` rebinde `sound` sur KeyN (ne pas l'utiliser).
- e2e : lancer uvicorn / vite en groupes de processus détachés et tuer le groupe ; attendre `window.__commandants` ; clic droit sur bouton grisé = `force:true`.
- Dans une recherche de motif d'édition, vérifier l'insertion (une branche `else if` manquait, détectée par test navigateur).
