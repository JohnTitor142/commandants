// Caméra (étape C2) : défilement au bord de l'écran, limites, mini-carte. Module pur (aucun DOM), testé sous Node.
//
// La caméra est { x, y, z } : un point du monde (wx, wy) s'affiche à l'écran en (x + wx * z, y + wy * z).

export const EDGE = 8;                 // px : zone sensible au bord de l'écran (fenêtre)
export const EDGE_SPEED = 900;         // px d'écran / s à la vitesse 100 %
export const KEEP = 160;               // px d'écran : la carte ne peut pas sortir de l'écran au-delà de cette marge

/** Direction du défilement au bord pour une souris en (px, py) dans une fenêtre w x h : [-1|0|1, -1|0|1]
 * (-1 = vers la gauche / le haut de la carte). Hors de la fenêtre (souris sortie) : pas de défilement. */
export function edgeDir(px, py, w, h, edge = EDGE) {
  if (px < 0 || py < 0 || px >= w || py >= h) return [0, 0];
  const dx = px < edge ? -1 : px >= w - edge ? 1 : 0;
  const dy = py < edge ? -1 : py >= h - edge ? 1 : 0;
  return [dx, dy];
}

/** Garde la carte (mapW x mapH, monde) atteignable dans la zone visible [top, screenH - bottom] : on peut la pousser
 * jusqu'à KEEP px du bord, pas au-delà ; une carte plus petite que l'écran (zoom lointain) peut flotter mais reste
 * entièrement visible. Modifie et renvoie `cam`. */
export function clampCamera(cam, screenW, screenH, top, bottom, mapW, mapH, keep = KEEP) {
  const fit = (pos, view0, view1, size) => {
    const span = size * cam.z;
    const room = view1 - view0;
    if (span <= room) return Math.min(Math.max(pos, view0), view1 - span);      // carte entière à l'écran
    return Math.min(Math.max(pos, view1 - span - keep), view0 + keep);
  };
  cam.x = fit(cam.x, 0, screenW, mapW);
  cam.y = fit(cam.y, top, screenH - bottom, mapH);
  return cam;
}

/** Centre la caméra sur le point du monde (wx, wy), au milieu de la zone visible. */
export function centerOn(cam, wx, wy, screenW, screenH, top, bottom) {
  cam.x = screenW / 2 - wx * cam.z;
  cam.y = (top + screenH - bottom) / 2 - wy * cam.z;
  return cam;
}

/** Mini-carte (largeur mw, hauteur mh) -> monde. */
export const miniToWorld = (mx, my, mw, mh, mapW, mapH) =>
  [Math.min(Math.max(mx / mw, 0), 1) * mapW, Math.min(Math.max(my / mh, 0), 1) * mapH];

/** Rectangle du monde visible [x0, y0, x1, y1] (zone entre les barres). */
export const viewRect = (cam, screenW, screenH, top = 0, bottom = 0) =>
  [-cam.x / cam.z, (top - cam.y) / cam.z, (screenW - cam.x) / cam.z, (screenH - bottom - cam.y) / cam.z];

/** Déplacement de la caméra pendant le glisser molette : verrouillé (Pointer Lock), le curseur ne bouge plus et seul
 *  `movementX/Y` compte ; sinon, différence avec la dernière position `last` {x, y}. */
export function panDelta(ev, last, locked) {
  if (locked) return { dx: ev.movementX || 0, dy: ev.movementY || 0 };
  return { dx: ev.clientX - last.x, dy: ev.clientY - last.y };
}
