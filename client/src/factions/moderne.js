// Armée moderne, côté affichage (règles : server/app/content/factions/moderne.py). Module PUR (testé :
// test/moderne.test.mjs) : noms et composition des escouades, état du ravitaillement, vol des obus, caisses des dépôts,
// formes au sol des compétences. main.js ne fait que dessiner.

const { cos, sin, PI, hypot, max, min } = Math;

/** Étapes du ravitaillement (game.supply = { régiment: [étape, auto] }). */
export const TRIP = { IDLE: 0, GOING: 1, FILLING: 2, BACK: 3 };
const TRIP_TEXT = ['', 'va au dépôt', 'se ravitaille', 'revient à son poste'];
const TRIP_SHORT = ['', 'dépôt', 'charge', 'retour'];

/** Nom d'un régiment de ce type : celui de l'escouade s'il en porte une, sinon le pluriel du type. */
export const regName = (info, kind, plural) => info?.squads?.[kind]?.name ?? plural[kind];

/** « 2 sergents, 4 fusiliers… » pour une escouade de plusieurs types ; '' sinon. */
export function squadText(info, kind, names, plural) {
  const men = info?.squads?.[kind]?.men;
  if (!men || men.length < 2) return '';
  return men.map(([k, n]) => `${n} ${(n > 1 ? plural : names)[k].toLowerCase()}`).join(', ');
}

/** Un soldat de type `kind` peut-il appartenir à un régiment de type `reg` ? (255 = mixte : n'importe lequel) */
export function memberOf(info, reg, kind) {
  if (reg === 255 || reg === kind) return true;
  return !!info?.squads?.[reg]?.men.some(([k]) => k === kind);
}

/** Ravitaillement d'une escouade : { step, auto, text, short }, ou null (pas une escouade en ligne). */
export function supplyView(game, id) {
  const s = game?.supply?.[id];
  return s ? { step: s[0], auto: !!s[1], text: TRIP_TEXT[s[0]], short: TRIP_SHORT[s[0]] } : null;
}

/** Boutons « Se ravitailler » et « Auto » pour ces régiments : { ids, auto (toutes), busy (toutes en route) } ou null. */
export function supplyButtons(game, ids) {
  const all = ids.map((id) => [id, supplyView(game, id)]).filter(([, s]) => s);
  if (!all.length) return null;
  return { ids: all.map(([id]) => id), auto: all.every(([, s]) => s.auto),
    busy: all.every(([, s]) => s.step === TRIP.GOING || s.step === TRIP.FILLING) };
}

/** Caisses de munitions du commandant (me.crates), pour le compteur du haut et son bouton de livraison ; null si ce
 * n'est pas l'armée moderne. */
export function crateView(info, mine) {
  const c = mine?.crates;
  if (!c || !info?.supply) return null;
  const [n, cost, secs] = info.supply.delivery;
  const load = Object.entries(info.supply.loads).map(([k, v]) => `${info.squads[k].name} ${v}`).join(', ');
  return {
    count: Math.floor(c.n), low: c.n < 4, off: c.eta > 0 || mine.gold < cost,
    label: c.eta > 0 ? `dans ${c.eta} s` : `+${n} · ${cost} or`,
    tip: `Caisses de munitions : ${Math.floor(c.n)} (réserve de ${c.cap}). Vos escouades s'en servent toutes seules, à l'arrêt près du château ou d'une de vos casernes : la première arrivée est servie la première.\nUn plein complet coûte, en caisses : ${load}.\nRéserve pleine à chaque pause, puis + 1 toutes les ${info.supply.every} s pendant une vague.`,
    buy: c.eta > 0 ? `Livraison en route : ${n} caisses dans ${c.eta} s`
      : `Livraison d'urgence : ${n} caisses pour ${cost} or, dans ${secs} s${mine.gold < cost ? ' (pas assez d’or)' : ''}`,
  };
}

/** Dépôts de munitions : [[x, y, rayon du bâtiment]…] (le QG puis les casernes modernes terminées) ; [] si personne n'a
 * d'escouade. */
export function depots(info, game, buildings) {
  if (!info?.supply || !game?.supply) return [];
  const halls = buildings.filter((b) => b.done && info.supply.halls.includes(b.hall));
  return [[...info.base], ...halls.map((b) => [b.x, b.y, 50])];
}

const CRATE = { k: '#17160f', a: '#6b6f3f', b: '#53572f', l: '#878b55', y: '#e8c94a', m: '#c9a02e' };
const CRATE_ART = [
  '..kkkkkkkkkk..', '.kllllllllllk.', 'kllllllllllllk', 'kkkkkkkkkkkkkk', 'kaabaaaaaabaak', 'kaabykykykbaak',
  'kaabymymymbaak', 'kaabymymymbaak', 'kaabaaaaaabaak', 'kkkkkkkkkkkkkk',
];
/** Caisse de munitions en pixel art, posée au pied d'un dépôt : [[x, y, l, h, couleur]…] (centre bas en x, y). */
export function crateRects(x, y, px = 2) {
  const out = [];
  const w = CRATE_ART[0].length;
  CRATE_ART.forEach((row, j) => {
    for (let i = 0; i < w;) {                             // les pixels voisins de même couleur ne font qu'un rectangle
      let n = 1;
      while (i + n < w && row[i + n] === row[i]) n++;
      if (row[i] !== '.') out.push([x + (i - w / 2) * px, y + (j - CRATE_ART.length) * px, n * px, px, CRATE[row[i]]]);
      i += n;
    }
  });
  return out;
}

/** Obus (et grenades) en vol, d'après le message fx « modern_shell » : une entrée par projectile. */
export function shellsOf(msg, t) {
  return msg.pts.map(([sx, sy, tx, ty]) => ({ sx, sy: sy - 8, tx, ty, t0: t, dur: msg.dur, r: msg.r,
    frag: msg.what === 'frag' }));
}

/** Position d'un obus à la part `u` (0-1) de son vol : { x, y (en cloche), gy (son ombre au sol) }. */
export function shellAt(s, u) {
  const x = s.sx + (s.tx - s.sx) * u;
  const gy = s.sy + (s.ty - s.sy) * u;
  const arc = min(s.frag ? 70 : 230, hypot(s.tx - s.sx, s.ty - s.sy) * 0.45);
  return { x, y: gy - sin(PI * u) * arc, gy };
}

/** Traînée de fumée de l'obus : [[x, y, rayon, opacité]…], de la plus récente à la plus vieille. */
export function shellTrail(s, u) {
  const out = [];
  for (let i = 1; i <= (s.frag ? 4 : 9); i++) {
    const v = u - i * (s.frag ? 0.05 : 0.028);
    if (v < 0) break;
    const p = shellAt(s, v);
    out.push([p.x, p.y, 2.2 + i * 0.45, max(0, 0.5 - i * 0.05)]);
  }
  return out;
}

const ring = (x, y, r, n = 28) => Array.from({ length: n }, (_, i) => [x + cos((2 * PI * i) / n) * r, y + sin((2 * PI * i) / n) * r]);

/** Formes au sol propres à une compétence (message fx « ability ») : { polys, color, ms } ou null. Le cône du tir de
 * barrage est déjà donné par gamefx.abilityShape : ici, seulement sa durée. */
export function abilityArea(m) {
  if (m.ability === 'suppress') return { polys: [], color: 0xfde68a, ms: m.secs * 1000 };
  if (m.ability === 'shelling') return { polys: [ring(m.zone[0], m.zone[1], m.r)], color: 0xf97316, ms: m.secs * 1000 };
  if (m.ability === 'headshot') return { polys: m.marks.flatMap(([x, y]) => [ring(x, y - 6, 16, 16), ring(x, y - 6, 7, 12)]), color: 0xef4444, ms: 900 };
  if (m.ability === 'breakthrough') {
    const [c, s, w] = [cos(m.ang), sin(m.ang), 60];
    return { polys: [[[m.x - s * w, m.y + c * w], [m.x - s * w + c * m.len, m.y + c * w + s * m.len],
      [m.x + s * w + c * m.len, m.y - c * w + s * m.len], [m.x + s * w, m.y - c * w]]], color: 0xfbbf24, ms: m.secs * 1000 };
  }
  return null;
}

/** Distance minimale d'une compétence visée (pilonnage : 250 px), 0 sinon. */
export const aimLeast = (info, id) => (id === 'shelling' ? info?.supply?.least ?? 0 : 0);
