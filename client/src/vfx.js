// Effets visuels (étape A) : des effets courts décrits en DONNÉES, sans image ni Pixi. Un effet vit `dur` secondes ;
// `primitives(fx, now)` rend à cet instant une liste de formes simples (cercles, traits) que main.js dessine dans un
// Graphics. Les étincelles viennent d'une graine (mulberry32) : deux appels au même instant donnent la même image,
// ce qui rend le module testable. Largeurs de trait en pixels ÉCRAN (main.js les divise par le zoom).
//   { k: 'circle', x, y, r, fill?: alpha, stroke?: alpha, w?, white? }   { k: 'line', x1, y1, x2, y2, a, w }
// Ajouter un effet = une entrée dans EFFECTS (fonction (t 0..1, fx) -> primitives).

const TAU = Math.PI * 2;

export function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const ease = (t) => 1 - (1 - t) * (1 - t);                      // décélération

// n étincelles parties du centre dans des directions tirées de la graine, qui s'éteignent
function sparks(fx, t, n, speed, size) {
  const rand = rng(fx.seed);
  const out = [];
  for (let i = 0; i < n; i++) {
    const ang = rand() * TAU;
    const d = ease(t) * speed * (0.5 + rand() * 0.5);
    out.push({ k: 'circle', x: fx.x + Math.cos(ang) * d, y: fx.y + Math.sin(ang) * d, r: size * (1 - t * 0.6),
      fill: 1 - t });
  }
  return out;
}

export const EFFECTS = {
  // Anneau qui s'élargit (impact, onde de choc)
  ring: { dur: 0.6, build: (t, fx) => [
    { k: 'circle', x: fx.x, y: fx.y, r: fx.r * (0.3 + 0.7 * ease(t)), stroke: 1 - t, w: 3 },
  ] },
  // Éclat : éclair blanc bref + anneau + étincelles (explosion, frappe)
  burst: { dur: 0.7, build: (t, fx) => [
    { k: 'circle', x: fx.x, y: fx.y, r: fx.r * 0.5 * (1 - t), fill: Math.max(0, 0.8 - t * 2), white: true },
    { k: 'circle', x: fx.x, y: fx.y, r: fx.r * ease(t), stroke: 1 - t, w: 3 },
    ...sparks(fx, t, 14, fx.r * 1.1, 3),
  ] },
  // Début de compétence : anneau à l'emprise du régiment + étincelles qui montent (r = demi-largeur du régiment)
  buff: { dur: 1.2, build: (t, fx) => {
    const rand = rng(fx.seed);
    const out = [{ k: 'circle', x: fx.x, y: fx.y, r: fx.r * (0.6 + 0.6 * ease(t)), stroke: 1 - t, w: 3,
      fill: 0.15 * (1 - t) }];
    for (let i = 0; i < 16; i++) {
      const ang = rand() * TAU;
      const rad = fx.r * Math.sqrt(rand());
      const rise = ease(t) * 40 * (0.5 + rand() * 0.5);
      out.push({ k: 'circle', x: fx.x + Math.cos(ang) * rad, y: fx.y + Math.sin(ang) * rad - rise, r: 3 * (1 - t * 0.5),
        fill: 1 - t });
    }
    return out;
  } },
  // Trait entre deux points (bond, projectile instantané)
  beam: { dur: 0.35, build: (t, fx) => [
    { k: 'line', x1: fx.from[0], y1: fx.from[1], x2: fx.x, y2: fx.y, a: 1 - t, w: 4 * (1 - t) + 1 },
  ] },
};

// Crée un effet. `opts` : r (rayon), color (0xRRGGBB ou '#rrggbb'), from ([x, y]), delay (s).
export function spawn(list, name, x, y, now, opts = {}) {
  if (!EFFECTS[name]) return null;
  const seed = ((Math.round(x) * 73856093) ^ (Math.round(y) * 19349663) ^ Math.floor(now * 1000)) >>> 0;
  const fx = { name, x, y, t0: now, r: 40, color: 0xffffff, delay: 0, seed, ...opts };
  list.push(fx);
  return fx;
}

// Formes de l'effet à l'instant `now` (secondes) ; [] avant son départ retardé et après sa fin.
export function primitives(fx, now) {
  const e = EFFECTS[fx.name];
  const age = now - fx.t0 - fx.delay;
  if (!e || age < 0 || age > e.dur) return [];
  return e.build(age / e.dur, fx);
}

// Retire les effets finis (en place).
export function prune(list, now) {
  for (let i = list.length - 1; i >= 0; i--) {
    const e = EFFECTS[list[i].name];
    if (!e || now - list[i].t0 - list[i].delay > e.dur) list.splice(i, 1);
  }
}
