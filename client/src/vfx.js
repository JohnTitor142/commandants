// Effets visuels (étape A) : des effets courts décrits en DONNÉES, sans image ni Pixi. Un effet vit `dur` secondes ;
// `primitives(fx, now)` rend à cet instant une liste de formes simples (cercles, traits) que main.js dessine dans un
// Graphics. Les étincelles viennent d'une graine (mulberry32) : deux appels au même instant donnent la même image,
// ce qui rend le module testable. Largeurs de trait en pixels ÉCRAN (main.js les divise par le zoom).
//   { k: 'circle', x, y, r, fill?: alpha, stroke?: alpha, w?, white?, dark?, ground? }   { k: 'line', x1, y1, x2, y2, a, w }
//   (ground = dessiné AU SOL, sous les unités ; dark = couleur de brûlure au lieu de la couleur de l'effet)
//   { k: 'sprite', id, fx, fy, x, y, scale, alpha }   (animation d'une feuille d'images, voir `anim` et le catalogue)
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

// Catalogue des animations (public/vfx/index.json, fait par tools/build_vfx.py) : {id: {w, h, px, py, loop, frames:
// [[x, y, ms]…]}}. Rempli au chargement par setCatalog ; sans lui les effets `anim` sont simplement invisibles.
let catalog = {};
export function setCatalog(c) { catalog = c || {}; }
export const animDuration = (id) => (catalog[id] ? catalog[id].frames.reduce((s, f) => s + f[2], 0) / 1000 : 0);

// Image de l'animation `id` au temps `age` (s) ; boucle si l'animation boucle, sinon reste sur la dernière image.
export function animFrame(id, age) {
  const a = catalog[id];
  if (!a) return null;
  const total = animDuration(id);
  let ms = age * 1000;
  if (a.loop && total > 0) ms %= total * 1000;
  for (const f of a.frames) {
    if (ms < f[2]) return f;
    ms -= f[2];
  }
  return a.frames[a.frames.length - 1];
}

// Quelle animation pour quel sort (message `fx` : `spell`) ; défaut = explosion de feu. `pfx/*` = effets pixelfx cuits
// par tools/build_pixelfx.mjs, `cdx/*` = effets pixel-vfx-codex cuits par tools/build_vfxcodex.mjs (17/12/2026) ; leur
// feuille est recadrée : `size` = largeur de ce qui est dessiné.
export const SPELL_ANIMS = {
  gambler_dice: 'cdx/fireball', gambler_ultimate: 'cdx/thunder',
  basile_burst: 'cdx/fireball', helior_burst: 'cdx/fireball', helior_noon_on: 'cdx/fireball',
};
// Zone du sort pendant la visée : cercle rouge animé (en boucle) posé AU SOL. Dessiné en 3/4 (ellipse 2 fois plus
// large que haute) : on l'étire en hauteur pour retrouver un cercle vu de dessus.
export const AIM_ANIM = 'cdx/aim';
const AIM_SQUASH = 2;
/** Primitive sprite de la zone visée (rayon en px de carte), ou null sans feuille. `age` en s depuis le début de la visée. */
export function aimSprite(x, y, radius, age) {
  const a = catalog[AIM_ANIM], f = animFrame(AIM_ANIM, age);
  if (!a || !f) return null;
  const scale = (2 * radius) / a.w;
  return { k: 'sprite', id: AIM_ANIM, fx: f[0], fy: f[1], x, y, scale, sy: AIM_SQUASH, alpha: 0.8 };
}
export const spellAnim = (spell) => SPELL_ANIMS[spell] ?? 'px/explosion-fire-48-a';

// Sorts dont la MÉCANIQUE envoie ses propres effets (dé, cartes, ultime du Gambler : message `fx` gambler_die / hand /
// roll, au bon endroit et au bon moment) : l'effet générique du lancer (au héros, tout de suite) est tu.
export const QUIET_SPELLS = new Set(['gambler_dice', 'gambler_draw', 'gambler_play', 'gambler_ultimate', 'gambler_hand',
  'paladin_bash', 'paladin_oath', 'paladin_wall', 'paladin_stand',   // Paladin : dessiné par heroes/paladinfx.js
  'paladin_shove', 'paladin_link', 'paladin_unlink', 'paladin_light', 'paladin_banner', 'paladin_dawn',
  'taiko_shot', 'taiko_gold', 'taiko_morale', 'taiko_ultimate',     // Taiko : dessiné par heroes/taikofx.js
  'taiko_play', 'taiko_wave', 'taiko_loot', 'taiko_song', 'taiko_beat', 'taiko_blast',
  'drake_fire', 'drake_roar', 'drake_soar', 'drake_ultimate',       // Drake : dessiné par heroes/drakefx.js
  'drake_trail', 'drake_cry', 'drake_flight', 'drake_land', 'drake_breath', 'drake_meteor',
  'basile_ember', 'basile_frost', 'basile_giant', 'basile_prism',   // Basile : dessiné par heroes/basilefx.js
  'basile_seed', 'basile_frost_cone', 'basile_grow', 'basile_halo', 'basile_halo_end',
  'helior_orb', 'helior_slam', 'helior_shine', 'helior_noon', 'dracula_bats', 'dracula_mist', 'dracula_bite', 'dracula_night', 'dracula_rise',   // heroes/tidefx.js
  'boutefeu_keg', 'boutefeu_roll', 'boutefeu_frost', 'boutefeu_ultimate',   // Boutefeu : heroes/boutefeufx.js
  'boutefeu_drop', 'boutefeu_blast', 'boutefeu_rush', 'boutefeu_flask', 'boutefeu_ice', 'boutefeu_plant', 'boutefeu_abort', 'boutefeu_charge', 'boutefeu_boom']);
// Cartes du Gambler : l'Étoile n'agit que sur lui, elle ne fait qu'un petit éclat au point visé
const CARD_ANIMS = { 'Épée': 'cdx/thunder', Coupe: 'cdx/sigil', Bouclier: 'cdx/aegis', 'Étoile': 'pfx/coins', Soleil: 'cdx/burn' };
/** Animation d'une carte abattue dans un rayon `r`. */
export const cardAnim = (card, r) => (CARD_ANIMS[card] ? { anim: CARD_ANIMS[card], size: card === 'Étoile' ? 80 : 2 * r } : null);

/**
 * Animation au sol d'un message `fx` : { anim, size } (size = largeur en px de carte), ou null = rien au sol (sort tu,
 * ou effet sans zone : r = 0).
 */
export function fxAnim(msg) {
  if (QUIET_SPELLS.has(msg.spell) || msg.r === 0) return null;
  const size = 2 * (msg.r || 40);
  if (msg.spell === 'gambler_roll') {
    if (msg.faces === 12) return msg.good ? { anim: 'cdx/thunder', size } : null;                         // quitte ou double
    return { anim: 'px/explosion-gold-48', size: Math.min(size, 60) };                                    // duel
  }
  if (msg.spell === 'gambler_die') {                                                                      // le dé explose
    return msg.stage === 'boom' ? { anim: msg.face === 6 ? 'px/explosion-gold-48' : 'cdx/fireball', size: size * (1 + 0.15 * msg.n) } : null;
  }
  return { anim: spellAnim(msg.spell), size };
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
  // Animation d'une feuille d'images posée sur la carte. opts : anim (id), size (largeur visée en px de carte),
  // dur (s ; défaut = durée de l'animation), alpha. `dur` grand = aura qui dure tant qu'on ne la coupe pas (fx.dur = 0).
  anim: { dur: 1, build: (t, fx) => {
    const a = catalog[fx.anim], f = animFrame(fx.anim, t * fx.dur);
    if (!a || !f) return [];
    return [{ k: 'sprite', id: fx.anim, fx: f[0], fy: f[1], x: fx.x, y: fx.y, scale: (fx.size || a.w) / a.w,
      alpha: fx.alpha ?? 1 }];
  } },
  // AU SOL (`ground: true` : dessiné sous les unités) — zone touchée par un tir ou un sort de zone : disque coloré
  // qui s'étend vite jusqu'au rayon r et s'éteint (on voit la surface réellement couverte)
  zone: { dur: 0.5, build: (t, fx) => [
    { k: 'circle', x: fx.x, y: fx.y, r: fx.r * (0.55 + 0.45 * ease(Math.min(1, t * 2.5))), fill: 0.3 * (1 - t),
      stroke: 0.85 * (1 - t), w: 2, ground: true },
  ] },
  // Brûlure / cratère laissé par une explosion : tache sombre qui s'efface lentement
  scorch: { dur: 3, build: (t, fx) => [
    { k: 'circle', x: fx.x, y: fx.y, r: fx.r, fill: 0.45 * (1 - t) * (1 - t), ground: true, dark: true },
    { k: 'circle', x: fx.x, y: fx.y, r: fx.r * 0.55, fill: 0.3 * (1 - t) * (1 - t), ground: true, dark: true },
  ] },
  // Trait entre deux points (bond, projectile instantané)
  beam: { dur: 0.35, build: (t, fx) => [
    { k: 'line', x1: fx.from[0], y1: fx.from[1], x2: fx.x, y2: fx.y, a: 1 - t, w: 4 * (1 - t) + 1 },
  ] },
};

const durOf = (fx) => fx.dur ?? EFFECTS[fx.name].dur;

// Crée un effet. `opts` : r (rayon), color (0xRRGGBB ou '#rrggbb'), from ([x, y]), delay (s).
export function spawn(list, name, x, y, now, opts = {}) {
  if (!EFFECTS[name]) return null;
  const seed = ((Math.round(x) * 73856093) ^ (Math.round(y) * 19349663) ^ Math.floor(now * 1000)) >>> 0;
  const fx = { name, x, y, t0: now, r: 40, color: 0xffffff, delay: 0, seed, ...opts };
  if (name === 'anim') {
    if (!catalog[fx.anim]) return null;
    fx.dur = opts.dur ?? animDuration(fx.anim);
  }
  list.push(fx);
  return fx;
}

// Formes de l'effet à l'instant `now` (secondes) ; [] avant son départ retardé et après sa fin.
export function primitives(fx, now) {
  const e = EFFECTS[fx.name];
  const dur = durOf(fx);
  const age = now - fx.t0 - fx.delay;
  if (!e || age < 0 || age > dur) return [];
  return e.build(dur > 0 ? age / dur : 0, fx);
}

// Retire les effets finis (en place).
export function prune(list, now) {
  for (let i = list.length - 1; i >= 0; i--) {
    if (!EFFECTS[list[i].name] || now - list[i].t0 - list[i].delay > durOf(list[i])) list.splice(i, 1);
  }
}
