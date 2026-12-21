// Le Taiko (étape H6) : mini-jeu de rythme du héros Taiko (5 s, 8 notes, sur une vraie musique : taikomusic.js). Logique PURE (testée sous Node : test/taiko.test.mjs) +
// dessin sur un canvas 2D. Le client JUGE chaque note avec son horloge locale et envoie un résumé au serveur, qui
// plafonne (server/app/content/heroes/taiko.py : même partition, mêmes constantes).

export const GRACE = 1.5;          // s après la dernière note : le serveur accepte encore un résumé
export const PERFECT = 0.05;       // s : écart maximal pour un « parfait »
export const GOOD = 0.13;          // s : écart maximal pour un « bon » ; au-delà d'un côté = trop tôt (ignoré), de l'autre = raté
export const APPROACH = 1.7;       // s : temps de défilement d'une note, de son apparition à la cible (~2 temps)
export const FLUSH_MS = 450;       // un résumé au plus toutes les 450 ms (le serveur accepte 30 messages/s)

/** Une partie de tambour côté client. `mech` = `me.hero.mech` (message du serveur). */
export class TaikoGame {
  constructor() { this.reset(); }

  reset() {
    this.sid = 0;
    this.active = false;
    this.mode = null;
    this.bpm = 0;
    this.beats = 0;
    this.lastIdx = -1;        // numéro de la dernière note jouée (pour sa note de mélodie)
    this.notes = [];          // { t, kind, state: 0 attente | 1 bon | 2 parfait | 3 raté }
    this.t0 = 0;              // heure locale (ms) de la 1re note
    this.dur = 0;
    this.combo = 0;
    this.best = 0;
    this.pend = { n: 0, p: 0 };   // notes jouées pas encore envoyées
    this.pendAt = 0;          // heure de la 1re note jouée pas encore envoyée
    this.flash = null;        // { text, at, kind } dernier jugement
    this.total = { n: 0, p: 0, miss: 0 };
    this.ended = false;
  }

  /** Nouveau message `me` : démarre une partie si le numéro de partie a changé. `at` = heure locale de réception. */
  sync(mech, at) {
    if (!mech || mech.kind !== 'taiko') { if (this.active) this.reset(); return false; }
    if (mech.mode && mech.sid !== this.sid) {
      this.reset();
      this.sid = mech.sid;
      this.mode = mech.mode;
      this.notes = mech.chart.map(([t, kind]) => ({ t, kind, state: 0 }));   // la partition vient du serveur (8 notes, sur le tempo)
      this.bpm = mech.bpm;
      this.beats = mech.beats;
      this.t0 = at - mech.elapsed * 1000 + mech.lead * 1000;
      this.dur = mech.duration;
      this.active = true;
      return true;
    }
    if (!mech.mode && this.active && mech.sid === this.sid) this.active = false;   // le serveur a clos la partie
    return false;
  }

  noteMs(n) { return this.t0 + n.t * 1000; }

  /** Touche `kind` (0 = don, 1 = ka) pressée à l'heure `now` (ms). Renvoie 'perfect' | 'good' | 'miss' | null (ignorée). */
  press(kind, now) {
    if (!this.active) return null;
    const i = this.notes.findIndex((n) => n.state === 0 && this.noteMs(n) >= now - GOOD * 1000);
    if (i < 0) return null;
    const n = this.notes[i];
    this.lastIdx = i;
    const dt = Math.abs(this.noteMs(n) - now) / 1000;
    if (this.noteMs(n) - now > GOOD * 1000) return null;               // trop tôt : on n'a pas encore le droit
    if (n.kind !== kind) { this._miss(n, now); return 'miss'; }       // mauvaise touche : la note est perdue
    const perfect = dt <= PERFECT;
    n.state = perfect ? 2 : 1;
    this.combo += 1;
    this.best = Math.max(this.best, this.combo);
    if (!this.pend.n) this.pendAt = now;
    this.pend.n += 1;
    if (perfect) this.pend.p += 1;
    this.total.n += 1;
    if (perfect) this.total.p += 1;
    this.flash = { text: perfect ? 'Parfait !' : 'Bon', at: now, kind: perfect ? 'perfect' : 'good' };
    return perfect ? 'perfect' : 'good';
  }

  _miss(n, now) {
    n.state = 3;
    this.combo = 0;
    this.total.miss += 1;
    this.flash = { text: 'Raté', at: now, kind: 'miss' };
  }

  /** À appeler à chaque image : marque les notes dépassées comme ratées. Renvoie le message `hero_input` à envoyer
   * (ou null) : les notes jouées sont groupées pendant FLUSH_MS, et un dernier après la dernière note. */
  frame(now) {
    if (!this.active) return null;
    for (const n of this.notes) if (n.state === 0 && now - this.noteMs(n) > GOOD * 1000) this._miss(n, now);
    const last = this.notes.length ? this.noteMs(this.notes[this.notes.length - 1]) : this.t0;
    const over = now > last + (GOOD + 0.12) * 1000;
    if (this.pend.n && (now - this.pendAt >= FLUSH_MS || over)) {
      const msg = { t: 'hero_input', data: { sid: this.sid, n: this.pend.n, p: this.pend.p, c: this.combo } };
      this.pend = { n: 0, p: 0 };
      return msg;
    }
    if (over && !this.pend.n && now > last + (GRACE + 0.5) * 1000) this.active = false;
    return null;
  }

  /** Avancement 0..1 de la partition (pour la barre de temps). */
  progress(now) {
    if (!this.dur) return 0;
    return Math.max(0, Math.min(1, (now - this.t0) / 1000 / this.dur));
  }

  /** Note : part des notes jouées / nombre de notes (parfaites comptent double dans la barre de précision). */
  accuracy() {
    return this.notes.length ? this.total.n / this.notes.length : 0;
  }
}

export const MODE_LABEL = { damage: 'Roulement de guerre', gold: 'Tambour des marchands', morale: 'Chant de cadence',
  ultimate: 'GRAND TAIKO' };
export const MODE_COLOR = { damage: '#f87171', gold: '#facc15', morale: '#4ade80', ultimate: '#e879f9' };
const NOTE_COLOR = ['#ef4444', '#38bdf8'];

/** Dessine le tambour, TRANSLUCIDE, au milieu de l'écran du joueur : la cible est à gauche du canvas (x = CX, au centre de
 * l'écran) et les notes arrivent de la DROITE. On joue sans quitter le combat des yeux. `labels` = [touche don, touche ka]. */
export const CX = 92;
export function drawTaiko(ctx, w, h, g, now, labels = ['J', 'K']) {
  ctx.clearRect(0, 0, w, h);
  const accent = MODE_COLOR[g.mode] ?? '#fcd34d';
  const cy = 40, cx = CX, r = 24, speed = (w - cx - 20) / APPROACH;                 // px par seconde
  const lane = ctx.createLinearGradient(cx - 40, 0, w, 0);                          // voie de défilement qui s'estompe à droite
  lane.addColorStop(0, 'rgba(255,255,255,0.16)');
  lane.addColorStop(1, 'rgba(255,255,255,0)');
  ctx.fillStyle = lane;
  ctx.fillRect(cx - 40, cy - 32, w - cx + 40, 64);
  ctx.strokeStyle = 'rgba(255,255,255,0.75)';
  ctx.lineWidth = 3;
  ctx.beginPath(); ctx.arc(cx, cy, r + 5, 0, Math.PI * 2); ctx.stroke();
  ctx.strokeStyle = accent;
  ctx.globalAlpha = 0.6;
  ctx.lineWidth = 2;
  ctx.beginPath(); ctx.arc(cx, cy, r + 10, 0, Math.PI * 2); ctx.stroke();
  ctx.globalAlpha = 1;
  if (g.bpm) {                                                                       // temps de la musique : repères qui défilent
    const beat = 60 / g.bpm;
    ctx.fillStyle = 'rgba(255,255,255,0.22)';
    for (let k = -4; k <= g.beats; k++) {
      const x = cx + ((g.t0 + k * beat * 1000 - now) / 1000) * speed;
      if (x > cx - 2 && x < w - 12) ctx.fillRect(x - 1, cy - 30, k % 4 === 0 ? 3 : 2, 60);
    }
  }
  for (let i = g.notes.length - 1; i >= 0; i--) {                                    // les plus proches de la cible par-dessus
    const n = g.notes[i];
    const dt = (g.noteMs(n) - now) / 1000;
    if (dt > APPROACH + 0.1 || dt < -0.5) continue;
    if (n.state === 1 || n.state === 2) continue;                                    // jouée : disparaît
    const x = cx + dt * speed;
    const edge = Math.min(1, Math.max(0, (w - 10 - x) / 80));                        // apparition en fondu sur le bord droit
    ctx.globalAlpha = (n.state === 3 ? Math.max(0, 0.45 + dt) : 0.92) * edge;
    ctx.fillStyle = NOTE_COLOR[n.kind];
    ctx.beginPath(); ctx.arc(x, cy, n.kind ? r - 5 : r, 0, Math.PI * 2); ctx.fill();
    ctx.lineWidth = 3;
    ctx.strokeStyle = n.kind ? '#e0f2fe' : '#fff';
    ctx.stroke();
    ctx.globalAlpha = 1;
  }
  ctx.textBaseline = 'top';
  ctx.shadowColor = 'rgba(0,0,0,0.9)';
  ctx.shadowBlur = 4;
  ctx.font = 'bold 13px system-ui, sans-serif';
  ctx.fillStyle = accent;
  ctx.fillText(MODE_LABEL[g.mode] ?? 'Taiko', cx - r - 4, cy + 38);
  ctx.fillStyle = '#e7e0d0';
  ctx.textAlign = 'right';
  ctx.fillText(`Série ${g.combo} · meilleure ${g.best} · ${g.total.p} parfaits / ${g.notes.length}`, w - 10, cy + 38);
  ctx.font = '11px system-ui, sans-serif';
  ctx.fillStyle = '#c9c0ae';
  ctx.fillText(`${labels[0]} = disque rouge (don) · ${labels[1]} = disque bleu (ka)`, w - 10, cy + 55);
  ctx.textAlign = 'left';
  const wait = (g.t0 - now) / 1000;
  if (wait > 0) {
    ctx.font = 'bold 20px system-ui, sans-serif';
    ctx.fillStyle = '#fff';
    ctx.fillText(`Prêt… ${wait.toFixed(1)}`, cx + 60, cy - 12);
  }
  if (g.flash && now - g.flash.at < 450) {                                           // jugement au-dessus de la cible
    const k = (now - g.flash.at) / 450;
    ctx.globalAlpha = 1 - k;
    ctx.font = 'bold 18px system-ui, sans-serif';
    ctx.fillStyle = g.flash.kind === 'perfect' ? '#fde047' : g.flash.kind === 'good' ? '#86efac' : '#f87171';
    ctx.textAlign = 'center';
    ctx.fillText(g.flash.text, cx, cy - r - 30 - 10 * k);
    ctx.textAlign = 'left';
    ctx.globalAlpha = 1;
  }
  ctx.shadowBlur = 0;
  ctx.fillStyle = 'rgba(255,255,255,0.15)';                                           // barre de temps
  ctx.fillRect(cx - r - 4, h - 8, w - cx + r - 6, 4);
  ctx.fillStyle = accent;
  ctx.fillRect(cx - r - 4, h - 8, (w - cx + r - 6) * g.progress(now), 4);
}
