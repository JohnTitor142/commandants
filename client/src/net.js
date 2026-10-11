// Connexion WebSocket + état du jeu tel que reçu du serveur (qui fait autorité).
//
// Notion de jeu : « interpolation ». Le serveur envoie ~15 snapshots par seconde. Si on affichait chaque position
// dès réception, les unités avanceraient par à-coups. On affiche donc le monde avec INTERP_DELAY ms de retard et on
// glisse en douceur entre deux positions connues. Chaque unité a une « piste » (Track) : un court historique.
//
// Protocole (serveur -> client), voir aussi server/app/game.py (snapshot) :
//   welcome : { v, id, team, map, units, buildings, cfg, cmd, g, ph, full }
//   s       : { k, ph, g, wn?, et?, u?, uh?, nu?, du?, b?, bh?, db?, sh?, ev?, cmd?, full?, me }
//     u  = unités qui ont bougé, en écarts : [écart d'id, dx, dy, ...] (id croissants, depuis la dernière position)
//     nu = nouvelles unités [id, type, propriétaire, x, y, pv] ; du = identifiants disparus
//     b  = bâtiments nouveaux / modifiés [id, type, propriétaire, équipe, x, y, pv, avancement %] ; bh = [id, pv, ...]
//     sh = traits [type, x1, y1, x2, y2, ...] (type : 0 flèche, 1 carreau, 2 pierre, 3 soin)
//     full = { u: [...], b: [...] } remplace tout
//   (welcome.units / welcome.buildings : tables des types, avec coûts, stats, bonus et descriptions)
//   err     : { m } (construction refusée)

export const INTERP_DELAY = 120;  // ms (2 snapshots de marge)
export const PROTOCOL = 2;        // doit valoir PROTOCOL_VERSION du serveur (game.py)
const SNAP_MS = 1000 / 15;
const TELEPORT = 250;             // au-delà, pas de lissage

export class Track {
  constructor() {
    this.h = [];
  }

  /** Ajoute une position reçue à l'instant t (ms). Une unité restée immobile n'envoie rien : avant de repartir,
   *  on répète sa dernière position juste avant t, sinon elle « glisserait » depuis l'ancien instant. */
  push(t, x, y) {
    const h = this.h;
    const l = h[h.length - 1];
    if (l && l.x === x && l.y === y) return;
    if (l && t - l.t > SNAP_MS * 1.5) h.push({ t: t - SNAP_MS, x: l.x, y: l.y });
    h.push({ t, x, y });
    while (h.length > 8) h.shift();
  }

  get last() {
    return this.h[this.h.length - 1] ?? null;
  }

  /** Position à l'instant rt (ms), interpolée. */
  sample(rt) {
    const h = this.h;
    const n = h.length;
    if (!n) return null;
    if (rt >= h[n - 1].t) return h[n - 1];
    if (rt <= h[0].t) return h[0];
    for (let i = n - 1; i > 0; i--) {
      const a = h[i - 1];
      if (a.t <= rt) {
        const b = h[i];
        if (Math.hypot(b.x - a.x, b.y - a.y) > TELEPORT) return b;
        const k = (rt - a.t) / (b.t - a.t);
        return { x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k };
      }
    }
    return h[n - 1];
  }
}

/** État du monde côté client. Pur (aucun accès réseau ni DOM) : testé sous Node. */
export class GameState {
  constructor() {
    this.reset();
  }

  reset() {
    this.id = null;               // mon identifiant de commandant
    this.team = 0;
    this.map = { w: 4800, h: 2800, base: 'grass', areas: [], blockers: [], obstacles: [] };
    this.unitKinds = {};
    this.buildingKinds = {};
    this.cfg = { cap: 40, income: 6, radius: 520, gap: 64, clear: 8, margin: 40, queue: 5, team_size: 3 };
    this.units = new Map();       // id -> { id, kind, owner, team, hp, tr: Track, angle }
    this.buildings = new Map();   // id -> { id, kind, owner, team, x, y, hp, built }
    this.commanders = new Map();  // id -> { id, name, team, slot, ai }
    this.me = { gold: 0, n: 0, cap: 40, q: new Map() };
    this.meta = { ph: 'wait', g: 0, wn: null, et: 0, at: 0 };
    this.game = 0;
  }

  welcome(m, t) {
    this.reset();
    this.id = m.id;
    this.team = m.team;
    this.map = m.map;
    this.unitKinds = m.units;
    this.buildingKinds = m.buildings;
    this.cfg = m.cfg;
    this.setRoster(m.cmd);
    this.meta = { ph: m.ph, g: m.g, wn: null, et: 0, at: t };
    this.game = m.g;
    this.applyFull(m.full, t);
  }

  setRoster(rows) {
    this.commanders = new Map(rows.map(([id, name, team, slot, ai]) => [id, { id, name, team, slot, ai: !!ai }]));
  }

  teamOf(owner) {
    return this.commanders.get(owner)?.team ?? null;
  }

  addUnit([id, kind, owner, x, y, hp], t) {
    let u = this.units.get(id);
    if (!u) {
      u = { id, kind, owner, team: this.teamOf(owner) ?? 0, hp, tr: new Track(), angle: 0 };
      this.units.set(id, u);
    }
    Object.assign(u, { kind, owner, hp, team: this.teamOf(owner) ?? u.team });
    u.tr.push(t, x, y);
    return u;
  }

  setBuilding([id, kind, owner, team, x, y, hp, built]) {
    const b = this.buildings.get(id) ?? { id };
    Object.assign(b, { kind, owner, team, x, y, hp, built });
    this.buildings.set(id, b);
    return b;
  }

  applyFull(full, t) {
    const seenU = new Set();
    for (const row of full.u) { this.addUnit(row, t); seenU.add(row[0]); }
    for (const id of this.units.keys()) if (!seenU.has(id)) this.units.delete(id);
    const seenB = new Set();
    for (const row of full.b) { this.setBuilding(row); seenB.add(row[0]); }
    for (const id of this.buildings.keys()) if (!seenB.has(id)) this.buildings.delete(id);
  }

  /** Applique un snapshot ; renvoie { shots, events, died, hits, newGame } pour les effets visuels / sons. */
  apply(m, t) {
    const out = { shots: m.sh ?? [], events: m.ev ?? [], died: [], hits: [], newGame: false, destroyed: [] };
    this.meta = { ph: m.ph, g: m.g, wn: m.wn ?? null, et: m.et ?? 0, at: t };
    if (m.g !== this.game) { this.game = m.g; out.newGame = true; }
    if (m.cmd) {
      this.setRoster(m.cmd);
      for (const u of this.units.values()) u.team = this.teamOf(u.owner) ?? u.team;
    }
    if (m.full) this.applyFull(m.full, t);
    for (const row of m.nu ?? []) this.addUnit(row, t);
    const d = m.u ?? [];
    let id = 0;
    for (let i = 0; i < d.length; i += 3) {
      id += d[i];
      const u = this.units.get(id);
      const l = u?.tr.last;
      if (!l) continue;
      const dx = d[i + 1];
      const dy = d[i + 2];
      u.tr.push(t, l.x + dx, l.y + dy);
      u.angle = Math.atan2(dy, dx);
    }
    const uh = m.uh ?? [];
    for (let i = 0; i < uh.length; i += 2) {
      const u = this.units.get(uh[i]);
      if (!u) continue;
      if (uh[i + 1] < u.hp) out.hits.push(u);
      u.hp = uh[i + 1];
    }
    for (const id2 of m.du ?? []) {
      const u = this.units.get(id2);
      if (u) { out.died.push(u); this.units.delete(id2); }
    }
    for (const row of m.b ?? []) this.setBuilding(row);
    const bh = m.bh ?? [];
    for (let i = 0; i < bh.length; i += 2) {
      const b = this.buildings.get(bh[i]);
      if (b) b.hp = bh[i + 1];
    }
    for (const id2 of m.db ?? []) {
      const b = this.buildings.get(id2);
      if (b) { out.destroyed.push(b); this.buildings.delete(id2); }
    }
    if (m.me) {
      this.me = {
        gold: m.me.gold, n: m.me.n, cap: m.me.cap,
        q: new Map(m.me.q.map(([bid, pct, queue, rx, ry]) => [bid, { pct, queue, rally: rx == null ? null : { x: rx, y: ry } }])),
      };
    }
    return out;
  }

  /** Secondes restantes de l'écran de fin, lissées entre deux snapshots. */
  endLeft(now) {
    return Math.max(0, this.meta.et - (now - this.meta.at) / 1000);
  }

  myUnits() {
    return [...this.units.values()].filter((u) => u.owner === this.id);
  }
}

export class Net {
  constructor() {
    this.state = new GameState();
    this.onSnapshot = () => {};
    this.onError = () => {};
    this.onClose = () => {};
    this.ready = false;
    this.session = 0;
    this.ws = null;
  }

  connect(name) {
    return new Promise((resolve, reject) => {
      this.ready = false;
      const proto = location.protocol === 'https:' ? 'wss' : 'ws';
      const ws = new WebSocket(`${proto}://${location.host}/ws`);
      this.ws = ws;
      ws.onopen = () => ws.send(JSON.stringify({ t: 'join', name }));
      ws.onerror = () => reject(new Error('Serveur injoignable.'));
      ws.onclose = (e) => {
        const wasReady = this.ready;
        this.ready = false;
        if (wasReady) this.onClose(e.code);
        else reject(new Error(e.code === 1013 ? 'Partie complète (6 commandants humains).' : 'Connexion refusée.'));
      };
      ws.onmessage = (e) => {
        const m = JSON.parse(e.data);
        const t = performance.now();
        if (m.t === 'welcome') {
          if (m.v !== PROTOCOL) {          // page ouverte avant une mise à jour du serveur
            ws.onclose = null;
            ws.close();
            reject(new Error('VERSION'));
            return;
          }
          this.state.welcome(m, t);
          this.session += 1;
          this.ready = true;
          resolve();
        } else if (m.t === 's') {
          this.onSnapshot(this.state.apply(m, t));
        } else if (m.t === 'err') {
          this.onError(m.m);
        }
      };
    });
  }

  send(obj) {
    if (this.ready && this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify(obj));
  }

  move(ids, x, y, attackMove = false) {
    if (ids.length) this.send({ t: 'move', ids: ids.slice(0, 200), x: Math.round(x), y: Math.round(y), am: attackMove });
  }

  attack(ids, target) {
    if (ids.length) this.send({ t: 'attack', ids: ids.slice(0, 200), target });
  }

  stop(ids) {
    if (ids.length) this.send({ t: 'stop', ids: ids.slice(0, 200) });
  }

  build(kind, x, y) {
    this.send({ t: 'build', kind, x: Math.round(x), y: Math.round(y) });
  }

  train(building, kind) {
    this.send({ t: 'train', building, kind });
  }

  rally(building, x, y) {
    this.send({ t: 'rally', building, x: Math.round(x), y: Math.round(y) });
  }
}

export const net = new Net();
