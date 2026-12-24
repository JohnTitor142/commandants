// Le Taiko : ce que TOUS voient de lui (ondes, zone de butin, chant, solo, tambour). Module PUR (testé : test/taiko.test.mjs) : il retient
// les messages `fx` du serveur et rend à chaque image des formes simples, dessinées par basilelayer.js.
import { cone } from './basilefx.js';

export const TAIKO_FX = new Set(['taiko_play', 'taiko_wave', 'taiko_loot', 'taiko_song', 'taiko_beat', 'taiko_blast']);
export const RED = 0xf87171, GOLD = 0xfacc15, GREEN = 0x4ade80, PINK = 0xe879f9, WHITE = 0xffffff;
const WAVE = 0.34, BEAT = 0.4, BLAST = 0.8, SONG = 0.6, NOTE = 1.3, FADE = 0.4;
const TAU = Math.PI * 2;
const clamp01 = (v) => Math.max(0, Math.min(1, v));

// Tambour posé devant lui, et note de musique (dessinés pour le jeu)
const DRUM = { rows: ['...kkkkkkkk...', '.kkwwwwwwwwkk.', 'kwwwwwwwwwwwwk', 'kwwwwwrrwwwwwk', 'krkwwwwwwwwkrk', 'krrkkkkkkkkrrk', 'kryrryrryrryrk', 'krrrrrrrrrrrrk',
  'kdrrrrrrrrrrdk', '.kddrrrrrrddk.', '..kkkkkkkkkk..', '..nk......kn..', '.nk........kn.'],
pal: { k: 0x1a1410, w: 0xf6ead0, r: 0xb3271e, y: 0xffd34d, d: 0x7a1712, n: 0x8a5a2b } };
const GLYPH = ['..kkk.', '..kcck', '..kckk', '..kck.', '.kkck.', 'kcccck', 'kccck.', '.kkk..'];

/** Aperçu pendant la visée : la bande que l'onde va balayer, ou les deux cercles du Chant. */
export function taikoAim(sp, hx, hy, x, y) {
  if (sp.id === 'taiko_morale') return [[hx, hy], [x, y]].map(([a, b]) => ({ k: 'ring', x: a, y: b, r: sp.radius, color: GREEN, a: 0.9, w: 2.5, fill: 0.12 }));   // chœur : lui ET le point
  if (sp.id !== 'taiko_shot') return null;
  const d = Math.hypot(x - hx, y - hy) || 1, ux = (x - hx) / d, uy = (y - hy) / d, l = sp.radius, w = 30;
  return [{ k: 'poly', pts: [hx - uy * w, hy + ux * w, hx + ux * l - uy * w, hy + uy * l + ux * w, hx + ux * l + uy * w, hy + uy * l - ux * w, hx + uy * w, hy - ux * w],
    color: RED, a: 0.95, w: 2.5, fill: 0.2 }];
}

export class TaikoFx {
  constructor() { this.regAt = () => null; this.tranceOf = () => 0; this.clear(); }

  clear() {
    this.list = [];
    this.notes = [];                         // notes de musique qui s'envolent
    this.loot = [null, null, null, null];    // zone de butin de chaque commandant
    this.songs = new Map();                  // régiment -> fin (s)
    this.play = [null, null, null, null];    // jusqu'à quand il joue
    this.me = null;                          // mon commandant, et MON solo { stage, beat, n } (posés par main.js)
    this.beat = null;
  }

  add(msg, now) {
    if (msg.spell === 'taiko_play') { this.play[msg.owner] = { until: now + msg.dur, solo: msg.solo }; return; }
    const color = { taiko_wave: RED, taiko_loot: GOLD, taiko_song: GREEN }[msg.spell] ?? PINK;
    if (!msg.echo) {                         // une note qui s'envole, plus à Transe haute
      for (let i = 0; i <= this.tranceOf(msg.owner) / 2; i++) this.notes.push({ owner: msg.owner, t0: now + 0.12 * i, color, side: this.notes.length % 2 ? 1 : -1 });
    }
    if (msg.spell === 'taiko_loot') { this.loot[msg.owner] = { ...msg, t0: now, until: now + msg.dur }; return; }
    if (msg.spell === 'taiko_song') for (const r of msg.regs) this.songs.set(r, now + msg.dur);
    this.list.push({ ...msg, t0: now, life: { taiko_wave: WAVE, taiko_song: SONG, taiko_beat: BEAT, taiko_blast: BLAST }[msg.spell] });
  }

  drop(owner) { this.play[owner] = null; }

  playing(owner, now) { return !!this.play[owner] && now < this.play[owner].until; }

  prune(now) {
    this.list = this.list.filter((f) => now < f.t0 + f.life);
    this.notes = this.notes.filter((n) => now < n.t0 + NOTE);
    this.loot = this.loot.map((z) => (z && now < z.until + FADE ? z : null));
    for (const [r, until] of this.songs) if (now >= until) this.songs.delete(r);
  }

  ground(now, heroAt) {
    const out = [];
    for (const z of this.loot) {
      if (!z) continue;
      const a = clamp01((z.until - now) / FADE);
      out.push({ k: 'ring', x: z.x, y: z.y, r: z.r, color: GOLD, a: 0.9 * a, w: 3, fill: 0.1 + 0.04 * Math.sin(now * 5) },
        { k: 'ring', x: z.x, y: z.y, r: z.r * (1 - ((now * 0.5) % 1)), color: GOLD, a: 0.4 * a, w: 2 });
    }
    for (const [id, until] of this.songs) {
      const r = this.regAt(id);
      if (r) out.push({ k: 'poly', pts: r.pts, color: GREEN, a: 0.75 * clamp01((until - now) / FADE), w: 2.5, fill: 0.1 + 0.06 * Math.sin(now * 10) });
    }
    for (const f of this.list) {
      const k = (now - f.t0) / f.life;
      if (f.spell === 'taiko_song') out.push({ k: 'ring', x: f.x, y: f.y, r: f.r * Math.sqrt(k), color: GREEN, a: 0.8 * (1 - k), w: 4 });
      else if (f.spell === 'taiko_beat') out.push({ k: 'ring', x: f.x, y: f.y, r: f.r * Math.sqrt(k), color: PINK, a: 1 - k, w: 4 + 8 * f.cres, fill: 0.3 });
      else if (f.spell === 'taiko_blast') out.push({ k: 'ring', x: f.x, y: f.y, r: f.r * Math.sqrt(k), color: PINK, a: 1 - k, w: 8, fill: 0.35 + 0.3 * f.power });
    }
    const p = heroAt[this.me];
    if (p && this.beat) {                    // MON solo : un cercle se referme sur l'anneau blanc à chaque battement
      const b = this.beat;
      if (b.stage === 'roll') out.push({ k: 'ring', x: p[0], y: p[1], r: 70 + 5 * b.n + 6 * Math.sin(now * 40), color: PINK, a: 0.95, w: 5, fill: 0.2 });
      else {
        out.push({ k: 'ring', x: p[0], y: p[1], r: 74, color: WHITE, a: 0.95, w: 3 });
        const near = Math.min(b.beat, 1 - b.beat);
        out.push({ k: 'ring', x: p[0], y: p[1], r: 74 + 90 * (1 - b.beat), color: PINK, a: 0.3 + 0.7 * b.beat, w: 4 });
        if (near < 0.2) out.push({ k: 'ring', x: p[0], y: p[1], r: 74, color: WHITE, a: 1, w: 7, fill: 0.25 });
      }
    }
    return out;
  }

  air(now, heroAt) {
    const out = [];
    for (const f of this.list) {
      const k = (now - f.t0) / f.life;
      if (f.spell === 'taiko_wave') {        // fronts d'onde qui filent droit devant (ou reviennent : écho)
        const dx = f.x - f.from[0], dy = f.y - f.from[1], ang = Math.atan2(dy, dx);
        for (const [lag, w] of [[0, 7], [0.14, 4], [0.28, 2]]) {
          const q = k - lag;
          if (q <= 0) continue;
          const x = f.from[0] + dx * q, y = f.from[1] + dy * q;
          const arc = cone(x - Math.cos(ang) * f.r, y - Math.sin(ang) * f.r, ang, f.r, 0.9).slice(2);
          out.push({ k: 'poly', pts: arc, open: true, color: lag ? RED : WHITE, a: (f.echo ? 0.6 : 1) * (1 - k * 0.7), w });
        }
      } else if (f.spell === 'taiko_blast') {
        const n = 8 + Math.round(12 * f.power), r = f.r * Math.sqrt(k);
        for (let i = 0; i < n; i++) {
          const a = (TAU * i) / n;
          out.push({ k: 'poly', pts: [f.x + Math.cos(a - 0.06) * r * 0.3, f.y + Math.sin(a - 0.06) * r * 0.3, f.x + Math.cos(a) * r, f.y + Math.sin(a) * r,
            f.x + Math.cos(a + 0.06) * r * 0.3, f.y + Math.sin(a + 0.06) * r * 0.3], color: i % 2 ? PINK : 0xfde047, a: 1 - k, fill: 1 });
        }
      }
    }
    this.play.forEach((p, o) => {
      if (p && now < p.until && heroAt[o]) out.push({ k: 'px', x: heroAt[o][0], y: heroAt[o][1] + 24, s: p.solo ? 4 : 3, a: 1, rows: DRUM.rows, pal: DRUM.pal });
    });
    for (const n of this.notes) {
      const p = heroAt[n.owner], k = (now - n.t0) / NOTE;
      if (p && k >= 0) out.push({ k: 'px', x: p[0] + n.side * (26 + 18 * k) + 5 * Math.sin(k * 9), y: p[1] - 20 - 60 * k, s: 3, a: 1 - k, rows: GLYPH, pal: { k: 0x1a1410, c: n.color } });
    }
    return out;
  }
}
