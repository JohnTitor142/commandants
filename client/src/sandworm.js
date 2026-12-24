// Ver des sables (boss, serveur : content/sandworm.py). Module PUR (testé : test/sandworm.test.mjs) : sa planche est à part
// (public/sprites/Sandworm.png, tools/build_sandworm.py). Le serveur donne sa position, sa direction et, par l'animation 3,
// s'il est SOUS TERRE ; l'émergence et le jet d'acide viennent du message « aoe » de ses attaques.

export const WORM = 76;
export const CELL = 128;                  // px d'une case ; lignes = 8 directions du serveur
export const COLS = 16;
export const SCALE = 1.6;
export const FEET = 100 / CELL;           // ancre verticale : le sol
export const OUT_TIME = 14;               // s dehors (serveur : OUT_TIME)
const WOUNDED = 30;                       // % de PV sous lesquels il ne replonge plus (serveur : WOUNDED)
const REAR = 4, SPIT = 5, UP = 6, FALL = 9, DEAD = 10, MOUND = 11, HOLE = 15;
const MOVE = 0.5;                         // s d'une sortie ou d'un plongeon
export const HOLE_TIME = 10, CORPSE_TIME = 14;

export class Sandworms {
  constructor() { this.acts = new Map(); this.left = []; this.jets = []; this.sprays = []; }

  get(id) {
    let a = this.acts.get(id);
    if (!a) this.acts.set(id, a = { under: null, since: -1e9, rise: 0, spit: 0 });
    return a;
  }

  /** Attaque annoncée à l'instant t (s) : « circle » = il va sortir ici, « line » = il crache. */
  hear(msg, t) {
    const a = this.get(msg.u);
    if (msg.shape === 'circle') a.rise = t + msg.dur;
    else {
      a.spit = t + msg.dur;
      a.rear = t;
      this.jets.push({ x: msg.x, y: msg.y, p: msg.p, fall: t + msg.dur });
    }
  }

  /** État affiché à cette image : { col, under, wait (s avant qu'il sorte), stay (s avant qu'il replonge) }. */
  see(id, under, x, y, d8, t) {
    const a = this.get(id);
    if (a.under !== under) {
      if (a.under !== null) {                              // (vu pour la première fois : pas de geste)
        a.since = t;
        this.sprays.push({ x, y, t0: t, big: !under });
        if (under) this.left.push({ x: a.x, y: a.y, d8: a.d8, t0: t, hole: true });
      }
      a.under = under;
      a.out = t;
    }
    Object.assign(a, { x, y, d8 });
    const k = Math.min(2, Math.floor((3 * (t - a.since)) / MOVE));
    if (under) {
      const wait = Math.max(0, a.rise - t);
      return { under, wait, stay: 0, col: MOUND + Math.floor(t * (wait ? 9 : 3.3)) % 4, hidden: t - a.since < MOVE };
    }
    const col = t - a.since < MOVE ? UP + k : t >= (a.rear ?? 1e9) && t < a.spit ? REAR : t >= a.spit && t < a.spit + 0.8 ? SPIT : Math.floor(t * 3) % 4;
    return { under, wait: 0, stay: Math.max(0, a.out + OUT_TIME - t), col, hidden: false };
  }

  /** Mort : il s'affale, puis le corps s'efface. */
  die(id, x, y, d8, t) { this.acts.delete(id); this.left.push({ x, y, d8, t0: t, hole: false }); }

  clear() { this.acts.clear(); this.left.length = this.jets.length = this.sprays.length = 0; }

  /** Ce qui reste au sol : plongeon puis trou refermé, ou corps, [{ x, y, d8, col, a }]. */
  remains(t) {
    this.left = this.left.filter((r) => t - r.t0 < (r.hole ? HOLE_TIME : CORPSE_TIME));
    return this.left.map((r) => {
      const u = t - r.t0;
      const col = r.hole ? (u < MOVE ? UP + 2 - Math.min(2, Math.floor((3 * u) / MOVE)) : HOLE) : u < 0.25 ? FALL : DEAD;
      return { ...r, col, a: Math.min(1, ((r.hole ? HOLE_TIME : CORPSE_TIME) - u) / 3) };
    });
  }

  /** Mottes projetées quand il perce ou quand il plonge : [{ x, y, r, z, spin, a }] (dessin : bossaoe.rockShape). */
  clods(t) {
    this.sprays = this.sprays.filter((s) => t - s.t0 < 0.9);
    return this.sprays.flatMap((s) => Array.from({ length: s.big ? 22 : 10 }, (_, i) => {
      const u = (t - s.t0) / (0.55 + 0.3 * ((i * 0.618) % 1)), ang = i * 2.4, far = (s.big ? 120 : 55) * (0.45 + 0.55 * ((i * 0.377) % 1));
      return { x: s.x + Math.cos(ang) * far * u, y: s.y + Math.sin(ang) * far * u * 0.72, r: 5 + (i % 4) * 2.5, z: Math.max(0, (s.big ? 420 : 200) * u * (1 - u)),
        spin: i + u * 7, a: u < 1 ? 1 : 0 };
    })).filter((c) => c.a);
  }

  /** Jet d'acide : gouttes en vol depuis la gueule, puis flaques qui s'effacent : [{ x, y, r, z, a, flat }]. */
  drops(t) {
    this.jets = this.jets.filter((j) => t - j.fall < 1.4);
    const out = [];
    for (const j of this.jets) {
      const [ang, len, wide] = j.p;
      for (let i = 0; i < 26; i++) {
        const along = len * (0.12 + 0.86 * ((i * 0.755) % 1)), across = wide * 0.42 * (((i * 0.57) % 1) * 2 - 1);
        const fly = 0.2 + 0.25 * (along / len), u = 1 + (t - j.fall) / fly;       // 1 = la goutte touche le sol
        if (u < 0) continue;
        const k = Math.min(1, u), s = across * k;
        const x = j.x + Math.cos(ang) * along * k - Math.sin(ang) * s, y = j.y + Math.sin(ang) * along * k + Math.cos(ang) * s;
        out.push({ x, y, r: u < 1 ? 6 + (i % 3) * 2 : 14 + (i % 4) * 4, z: u < 1 ? 90 * (1 - k) + 60 * k * (1 - k) * 4 : 0, flat: u >= 1,
          a: Math.min(1, (1.4 - (t - j.fall)) / 0.9) });
      }
    }
    return out;
  }
}

/** Ce qu'on écrit sous lui : où et quand il sort, ou combien de temps on peut encore le frapper. */
export function wormText(s, pct) {
  if (s.under) return s.wait ? `Il sort ici dans ${Math.ceil(s.wait)} s : écartez-vous !` : 'Sous terre : intouchable';
  if (pct < WOUNDED) return 'Blessé : achevez-le, il ne replonge plus';
  return s.stay ? `Frappez-le ! Il replonge dans ${Math.ceil(s.stay)} s` : '';
}
