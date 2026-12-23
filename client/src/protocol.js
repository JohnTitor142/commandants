// Décodage des snapshots binaires du serveur (miroir de server/app/sim.py, World.snapshot).
//
// En-tête (16 o, petit-boutiste) : type u8 (1 = état complet, 2 = différences), nreg u8, count u16, tick u32,
// sim_ms f32, leaks u32. Puis nreg régiments de 19 o (seuls ceux qui existent) : id (place 0-63), état (bits 0-1)
// + en marche (bit 2), moral, vivants,
// survivants au QG, commandant, type, orientation et orientation visée (1/256 de tour), largeur et largeur visée,
// centre du 1er rang (x, y en px, u16) et objectif (x, y).
// type 1 : count unités de 8 o (id u16, x u16, y u16 en 1/8 px, type u8, flags u8).
// type 2 : masque des vivants (cap/8 o, bit de poids fort = plus petit id), count NOUVELLES unités de 8 o, puis pour
//          chaque autre vivant (id croissant) : dx i8, dy i8, flags u8.
// flags : bits 0-2 direction (8 secteurs de 45°), bits 3-4 animation, bits 5-6 commandant ; bit 7 (FLAG_JUMP, unités
// entières d'un delta seulement) = l'unité n'est pas nouvelle, elle a SAUTÉ plus loin qu'un delta ne le permet.
// type d'une unité : bit 7 (VAMPIRE) = monstre relevé par Dracula, allié ; `kind` le garde (MONSTER_KINDS ne le contient
// donc pas), `& KIND_MASK` donne le monstre qu'il était.
// Puis, dans les deux types : nombre de tirs visibles (u16) et les tirs de 6 o (id du tireur u16, point visé x, y
// en px u16) ; purement visuels, seuls les deltas en contiennent.

export const HEADER_SIZE = 16;
export const FLAG_JUMP = 0x80;
export const VAMPIRE = 0x80;
export const KIND_MASK = 0x7f;
export const REG_SIZE = 19;
export const REG_STATE = { LINE: 0, ROUT: 1, REFORM: 2 };
// Héros (étape H2) : régiment d'un seul homme de type 12. Mort, son régiment reste envoyé à l'état REFORM avec
// 0 vivant (compte à rebours dans le message JSON « game », liste heroes). Le format binaire ne change pas.
export const HERO_KIND = 12;
const TURN = (2 * Math.PI) / 256;
export const REC_SIZE = 8;
export const SHOT_SIZE = 6;
export const ANIM = { IDLE: 0, WALK: 1, ATTACK: 2, ROUT: 3 };

/** Plafonds des listes « à vider par l'affichage » : si l'affichage ne tourne plus (onglet en arrière-plan : le navigateur
 * suspend requestAnimationFrame mais les snapshots continuent d'arriver), elles grossiraient sans limite et, au retour,
 * l'affichage devrait créer des dizaines de milliers de sprites d'un coup. Au-delà, on garde les plus récentes. */
export const MAX_GONE = 3000;
export const MAX_SHOTS = 2000;

export class WorldState {
  constructor(cap = 4096) {
    this.cap = cap;
    this.alive = new Uint8Array(cap);
    this.x = new Int32Array(cap);          // position actuelle (1/8 px)
    this.y = new Int32Array(cap);
    this.px = new Int32Array(cap);         // position au snapshot précédent (pour interpoler)
    this.py = new Int32Array(cap);
    this.kind = new Uint8Array(cap);
    this.flags = new Uint8Array(cap);
    this.isNew = new Uint8Array(cap);
    this.synced = false;                   // a-t-on reçu un état complet ?
    this.tick = 0;
    this.simMs = 0;
    this.leaks = 0;
    this.regs = [];                        // régiments existants (liste)
    this.regById = [];                     // les mêmes, rangés par id (place côté serveur)
    this.count = 0;
    // Unités disparues depuis la dernière lecture (morts, fuyards rentrés au QG…) : { x, y, kind, flags }, à vider
    // par l'affichage. Seuls les deltas en produisent (un état complet est une resynchronisation).
    this.gone = [];
    // Tirs visibles reçus depuis la dernière lecture : { id (tireur), x, y (point visé, px) }, à vider aussi.
    this.shots = [];
  }

  /** Applique un snapshot. Renvoie false si c'est un delta reçu avant le premier état complet (ignoré). */
  apply(buffer) {
    const v = new DataView(buffer);
    const type = v.getUint8(0);
    const nreg = v.getUint8(1);
    const count = v.getUint16(2, true);
    if (type === 2 && !this.synced) return false;
    this.tick = v.getUint32(4, true);
    this.simMs = v.getFloat32(8, true);
    this.leaks = v.getUint32(12, true);
    let off = HEADER_SIZE;
    const before = this.regById;              // régiments du snapshot précédent : base de leur interpolation (regPose)
    this.regs = [];
    this.regById = [];
    for (let r = 0; r < nreg; r++, off += REG_SIZE) {
      const id = v.getUint8(off);
      const st = v.getUint8(off + 1);
      const reg = {
        id, state: st & 3, moving: (st & 4) !== 0, form: (st >> 3) & 7, morale: v.getUint8(off + 2), alive: v.getUint8(off + 3),
        pool: v.getUint8(off + 4), owner: v.getUint8(off + 5), kind: v.getUint8(off + 6),
        face: v.getUint8(off + 7) * TURN, tface: v.getUint8(off + 8) * TURN,
        files: v.getUint8(off + 9), tfiles: v.getUint8(off + 10),
        cx: v.getUint16(off + 11, true), cy: v.getUint16(off + 13, true),
        tx: v.getUint16(off + 15, true), ty: v.getUint16(off + 17, true),
      };
      reg.hero = reg.kind === HERO_KIND;            // sélection : le héros passe en tête (selection.js)
      const old = before[id];                       // même place, même commandant, même type : même régiment
      const same = old && old.owner === reg.owner && old.kind === reg.kind;
      reg.pcx = same ? old.cx : reg.cx;
      reg.pcy = same ? old.cy : reg.cy;
      reg.pface = same ? old.face : reg.face;
      this.regs.push(reg);
      this.regById[id] = reg;
    }
    // La position courante devient la position précédente (base de l'interpolation).
    this.px.set(this.x);
    this.py.set(this.y);
    const cap = this.cap;

    if (type === 1) {
      this.alive.fill(0);
      this._records(v, off, count);
      this.synced = true;
      off += count * REC_SIZE;
    } else {
      const mask = new Uint8Array(buffer, off, cap >> 3);
      off += cap >> 3;
      this.isNew.fill(0);
      const recEnd = off + count * REC_SIZE;
      // 1 = nouvelle unité ; 2 = unité qui a SAUTÉ (bond du héros, flags & FLAG_JUMP) : placée d'un coup, pas morte
      for (let o = off; o < recEnd; o += REC_SIZE) this.isNew[v.getUint16(o, true)] = v.getUint8(o + 7) & FLAG_JUMP ? 2 : 1;
      let b = recEnd;
      for (let id = 0; id < cap; id++) {
        const on = (mask[id >> 3] >> (7 - (id & 7))) & 1;
        if (this.alive[id] && (!on || this.isNew[id] === 1)) {
          this.gone.push({ id, x: this.x[id], y: this.y[id], kind: this.kind[id], flags: this.flags[id] });
        }
        if (on && this.alive[id] && !this.isNew[id]) {
          this.x[id] += v.getInt8(b);
          this.y[id] += v.getInt8(b + 1);
          this.flags[id] = v.getUint8(b + 2);
          b += 3;
        }
        this.alive[id] = on;
      }
      this._records(v, off, count);
      off = b;
    }
    const nShots = v.getUint16(off, true);
    for (let i = 0, o = off + 2; i < nShots; i++, o += SHOT_SIZE) {
      this.shots.push({ id: v.getUint16(o, true), x: v.getUint16(o + 2, true), y: v.getUint16(o + 4, true) });
    }
    if (this.gone.length > MAX_GONE) this.gone.splice(0, this.gone.length - MAX_GONE);
    if (this.shots.length > MAX_SHOTS) this.shots.splice(0, this.shots.length - MAX_SHOTS);
    let n = 0;
    for (let id = 0; id < cap; id++) n += this.alive[id];
    this.count = n;
    return true;
  }

  _records(v, off, count) {
    for (let i = 0; i < count; i++, off += REC_SIZE) {
      const id = v.getUint16(off, true);
      this.alive[id] = 1;
      this.x[id] = this.px[id] = v.getUint16(off + 2, true);   // nouvelle unité : pas d'interpolation depuis
      this.y[id] = this.py[id] = v.getUint16(off + 4, true);   // l'ancienne position de cet identifiant
      this.kind[id] = v.getUint8(off + 6);
      this.flags[id] = v.getUint8(off + 7) & ~FLAG_JUMP;
    }
  }
}

/**
 * Position AFFICHÉE d'un régiment (centre du 1er rang et orientation), interpolée entre le snapshot précédent et
 * l'actuel comme les unités (`alpha` de Playback.update) : drapeau, sigle et étiquette glissent au lieu de sauter.
 */
export function regPose(r, alpha) {
  let d = r.face - (r.pface ?? r.face);
  d -= Math.round(d / (2 * Math.PI)) * 2 * Math.PI;           // plus court chemin
  return { cx: (r.pcx ?? r.cx) + (r.cx - (r.pcx ?? r.cx)) * alpha, cy: (r.pcy ?? r.cy) + (r.cy - (r.pcy ?? r.cy)) * alpha,
    face: r.face - d * (1 - alpha) };
}

/**
 * Lecture différée : on affiche le monde avec un léger retard (delay) pour toujours avoir deux snapshots entre
 * lesquels interpoler, même si le réseau a des à-coups. Le temps serveur est tick / tickRate.
 */
export class Playback {
  constructor(state, tickRate = 20, delay = 0.2) {
    this.state = state;
    this.tickRate = tickRate;
    this.delay = delay;
    this.queue = [];
    this.offset = null;          // heure locale - heure serveur (estimation)
    this.tPrev = 0;
    this.tCur = 0;
  }

  push(buffer, nowSec) {
    const tick = new DataView(buffer).getUint32(4, true);
    const t = tick / this.tickRate;
    const off = nowSec - t;
    // On suit le plus petit décalage observé (paquet le moins retardé), en le laissant remonter lentement.
    this.offset = this.offset === null || off < this.offset ? off : this.offset + (off - this.offset) * 0.01;
    this.queue.push({ t, buffer });
    if (this.queue.length > 30) this._advance(Infinity);   // onglet en arrière-plan : on rattrape d'un coup
  }

  // Dès que l'heure d'affichage atteint le snapshot « actuel », on charge le suivant : l'affichage glisse ainsi
  // toujours ENTRE deux snapshots connus (précédent -> actuel).
  _advance(renderT) {
    while (this.queue.length && renderT >= this.tCur) {
      const s = this.queue.shift();
      if (this.state.apply(s.buffer)) {
        this.tPrev = this.state.synced && this.tCur ? this.tCur : s.t;
        this.tCur = s.t;
      }
    }
  }

  /** Avance la lecture jusqu'à maintenant - delay ; renvoie le coefficient d'interpolation (0 = précédent, 1 = actuel). */
  update(nowSec) {
    if (this.offset === null) return 1;
    const renderT = nowSec - this.offset - this.delay;
    this._advance(renderT);
    const span = this.tCur - this.tPrev;
    if (span <= 0) return 1;
    return Math.min(1, Math.max(0, (renderT - this.tPrev) / span));
  }
}
