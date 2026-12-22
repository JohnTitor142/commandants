// Indicateurs des attaques de zone des boss (serveur : content/bossattacks.py, message `aoe`).
// Pur : donne, pour une attaque annoncée, le contour à tracer et la part déjà « remplie » (0 -> 1) à l'instant `now`.
// Le serveur fige la forme à l'annonce ; le client n'invente rien, il la dessine et la remplit pendant `dur` secondes.

/** Nouvelle attaque annoncée (message `aoe`), datée par l'horloge locale `now` (ms). */
export function makeAoe(msg, now) {
  return { id: msg.id, name: msg.name, shape: msg.shape, x: msg.x, y: msg.y, tx: msg.x, ty: msg.y, p: msg.p, dur: msg.dur,
    mark: !!msg.mark, t0: now };
}

/** Part remplie de 0 à 1 (rien après la chute : l'appelant retire l'attaque via `expired`). */
export function progress(a, now) {
  return Math.min(1, Math.max(0, (now - a.t0) / 1000 / a.dur));
}

/** Tombée depuis plus de 0,35 s (le temps de montrer l'impact) : à retirer. */
export function expired(a, now) {
  return (now - a.t0) / 1000 > a.dur + 0.35;
}

/** Sommets (aplatis [x, y, …]) d'un rectangle de `length` x `width` posé en (x, y) selon l'angle `ang`. */
export function rect(x, y, ang, length, width) {
  const c = Math.cos(ang), s = Math.sin(ang), h = width / 2;
  return [[0, -h], [length, -h], [length, h], [0, h]].flatMap(([u, v]) => [x + u * c - v * s, y + u * s + v * c]);
}

/** Sommets d'un secteur de disque (cône) : pointe en (x, y), portée `reach`, demi-angle `half`. */
export function sector(x, y, ang, reach, half, steps = 14) {
  const pts = [x, y];
  for (let i = 0; i <= steps; i++) {
    const a = ang - half + (2 * half * i) / steps;
    pts.push(x + Math.cos(a) * reach, y + Math.sin(a) * reach);
  }
  return pts;
}

/**
 * Primitives à dessiner : { k: 'circle'|'poly', ... , fill: boolean (zone remplie) | outline }.
 * - cercle : contour + disque qui GRANDIT jusqu'au rayon (rempli à `prog`) ;
 * - anneau : contours intérieur et extérieur + bande qui clignote de plus en plus (le centre reste libre) ;
 * - ligne / cône : contour + remplissage qui avance depuis le boss.
 */
export function primitives(a, now) {
  const prog = progress(a, now);
  const [p0, p1, p2] = a.p;
  if (a.shape === 'circle') {
    return [{ k: 'circle', x: a.x, y: a.y, r: p0, outline: true }, { k: 'circle', x: a.x, y: a.y, r: p0 * prog, fill: true }];
  }
  if (a.shape === 'ring') {
    return [{ k: 'circle', x: a.x, y: a.y, r: p0, outline: true }, { k: 'circle', x: a.x, y: a.y, r: p1, outline: true },
      { k: 'band', x: a.x, y: a.y, r0: p0, r1: p0 + (p1 - p0) * prog, fill: true }];
  }
  if (a.shape === 'line') {
    return [{ k: 'poly', pts: rect(a.x, a.y, p0, p1, p2), outline: true },
      { k: 'poly', pts: rect(a.x, a.y, p0, p1 * prog, p2), fill: true }];
  }
  if (a.shape === 'cone') {
    return [{ k: 'poly', pts: sector(a.x, a.y, p0, p1, p2), outline: true },
      { k: 'poly', pts: sector(a.x, a.y, p0, p1 * prog, p2), fill: true }];
  }
  return [];
}

/** Positions des MARQUES reçues du serveur (message `game.marks` = [[id, x, y], …], toutes les 0,5 s) : cibles à rejoindre. */
export function setMarks(aoes, marks) {
  for (const [id, x, y] of marks || []) {
    const a = aoes.find((q) => q.id === id);
    if (a) { a.tx = x; a.ty = y; }
  }
}

/** Fait glisser chaque marque vers sa dernière position connue (lissage entre deux messages, `dt` en secondes). */
export function glide(aoes, dt) {
  const k = Math.min(1, dt * 6);
  for (const a of aoes) {
    if (!a.mark) continue;
    a.x += (a.tx - a.x) * k;
    a.y += (a.ty - a.y) * k;
  }
}
