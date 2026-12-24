// Le Taiko (content/heroes/taiko.py) : phrases de 4 notes, solo libre et roulement. Logique PURE (testée : test/taiko.test.mjs) +
// dessin du tambour sur un canvas 2D. Le client JUGE chaque frappe avec son horloge et l'envoie aussitôt ; le serveur
// n'accepte que ce qui est possible.

export const PERFECT = 0.05;       // s : écart maximal pour un « parfait »
export const GOOD = 0.13;          // s : écart maximal pour un « bon »
export const EASY = 0.2;           // s : le même avec le rythme facile (mais jamais de « parfait »)
export const APPROACH = 1.7;       // s : temps de défilement d'une note jusqu'à la cible
export const ROLL_MS = 120;        // le roulement est envoyé par paquets
export const ROLL_EARLY = 0.13;    // s : on peut commencer à marteler un peu avant l'heure
const FADE = 0.45;                 // s : une phrase finie reste un instant à l'écran

/** Les phrases annoncées par le serveur (message `drum`) et le solo en cours. */
export class TaikoGame {
  constructor() { this.easy = false; this.reset(); }

  reset() {
    this.phrases = [];             // { sid, mode, bpm, beats, t0 (ms, 1re note), end, notes: [{ t, kind, state 0 attente | 1 bon | 2 parfait | 3 raté }] }
    this.solo = null;              // { sid, t0, step, beats, hits: Set, roll0, end, n, sent, sentAt }
    this.flash = null;             // { text, at, kind } dernier jugement
  }

  get active() { return this.phrases.length > 0 || this.solo !== null; }

  /** Le serveur refuserait un sort de plus : solo en cours, ou une phrase en cours et une déjà annoncée. */
  busy(now) { return (this.solo !== null && now < this.solo.end) || this.phrases.filter((p) => now < p.end).length >= 2; }

  /** Message `drum` reçu à l'heure `at` (ms). Renvoie la musique à lancer { mode, bpm, beats, delay (s), ticks, roll }, ou null. */
  drum(msg, at) {
    if (!msg.mode) { this.reset(); return null; }
    const t0 = at + msg.lead * 1000, beat = 60 / msg.bpm;
    if (msg.mode === 'solo') {
      const roll0 = t0 + msg.beats * beat * 1000;
      this.solo = { sid: msg.sid, t0, step: beat, beats: msg.beats, hits: new Set(), roll0, end: roll0 + msg.roll * 1000, n: 0, max: msg.cap, sent: 0, sentAt: 0 };
    } else {
      this.phrases.push({ sid: msg.sid, mode: msg.mode, bpm: msg.bpm, beats: msg.beats, t0, end: t0 + msg.beats * beat * 1000,
        notes: msg.notes.map(([t, kind]) => ({ t, kind, state: 0 })) });
    }
    return { mode: msg.mode, bpm: msg.bpm, beats: msg.beats, roll: msg.roll, delay: msg.lead, ticks: msg.ticks };
  }

  _judge(gap) {
    if (this.easy) return gap <= EASY ? 'good' : null;
    return gap <= PERFECT ? 'perfect' : gap <= GOOD ? 'good' : null;
  }

  _say(grade, now, text) {
    this.flash = { text: text ?? { perfect: 'Parfait !', good: 'Bon', miss: 'Raté' }[grade], at: now, kind: grade };
  }

  /** Touche `kind` (0 = J, 1 = K) à l'heure `now` (ms) : { grade: 'perfect' | 'good' | 'miss' | 'roll', msg (à envoyer) | null,
   * mode, i }, ou null (frappe ignorée). */
  press(kind, now) {
    const wide = (this.easy ? EASY : GOOD) * 1000;
    for (const p of this.phrases) {
      const i = p.notes.findIndex((n) => n.state === 0 && Math.abs(p.t0 + n.t * 1000 - now) <= wide);
      if (i < 0) continue;
      const n = p.notes[i];
      const grade = n.kind === kind ? this._judge(Math.abs(p.t0 + n.t * 1000 - now) / 1000) : 'miss';
      n.state = grade === 'perfect' ? 2 : grade === 'good' ? 1 : 3;
      this._say(grade, now);
      const msg = grade === 'miss' ? null : { t: 'hero_input', data: { sid: p.sid, i, q: n.state } };
      return { grade, msg, mode: p.mode, i };
    }
    const s = this.solo;
    if (!s || now < s.t0 - wide) return null;
    if (now >= s.roll0 - ROLL_EARLY * 1000) {
      if (now > s.end) return null;
      s.n += 1;
      return { grade: 'roll', msg: null, mode: 'solo', i: s.n };
    }
    const b = Math.max(0, Math.min(s.beats - 1, Math.round((now - s.t0) / 1000 / s.step)));
    const grade = this._judge(Math.abs(s.t0 + b * s.step * 1000 - now) / 1000);
    if (grade && s.hits.has(b)) return null;                          // ce battement est déjà joué
    if (!grade) { this._say('miss', now, 'À contretemps'); return { grade: 'miss', msg: { t: 'hero_input', data: { sid: s.sid, m: 1 } }, mode: 'solo', i: b }; }
    s.hits.add(b);
    this._say(grade, now, kind ? 'Soutien !' : 'Attaque !');
    return { grade, msg: { t: 'hero_input', data: { sid: s.sid, b, k: kind } }, mode: 'solo', i: b };
  }

  /** À chaque image : notes dépassées ratées, phrases finies retirées. Renvoie un message à envoyer (roulement), ou null. */
  frame(now) {
    const wide = (this.easy ? EASY : GOOD) * 1000;
    for (const p of this.phrases) {
      for (const n of p.notes) if (n.state === 0 && now - (p.t0 + n.t * 1000) > wide) { n.state = 3; this._say('miss', now); }
    }
    this.phrases = this.phrases.filter((p) => now < p.end + FADE * 1000);
    const s = this.solo;
    if (!s) return null;
    if (s.n > s.sent && (now - s.sentAt >= ROLL_MS || now >= s.end)) {
      s.sent = s.n;
      s.sentAt = now;
      return { t: 'hero_input', data: { sid: s.sid, r: s.n } };
    }
    if (now > s.end + FADE * 1000) this.solo = null;
    return null;
  }

  /** Où en est le solo : { stage: 'wait' | 'solo' | 'roll', left (s), beat (0-1 : battement qui approche), n }, ou null. */
  stage(now) {
    const s = this.solo;
    if (!s || now > s.end) return null;
    if (now >= s.roll0) return { stage: 'roll', left: (s.end - now) / 1000, beat: 0, n: s.n, max: s.max };
    const k = (now - s.t0) / 1000 / s.step;
    return { stage: k < -0.5 ? 'wait' : 'solo', left: ((k < -0.5 ? s.t0 : s.roll0) - now) / 1000, beat: k - Math.floor(k), n: 0, max: s.max };
  }
}

/** Réglage du décalage audio : `taps` et `beats` en ms (heures des frappes, heures PROGRAMMÉES des battements). Renvoie le retard
 * entendu en ms (0 à 400), ou null si les frappes sont trop peu nombreuses ou trop irrégulières. */
export function lagFrom(taps, beats) {
  const gaps = [];
  for (const t of taps) {
    const near = beats.map((b) => t - b).filter((d) => d > -120 && d < 420).sort((a, b) => Math.abs(a - 120) - Math.abs(b - 120))[0];
    if (near !== undefined) gaps.push(near);
  }
  if (gaps.length < 5) return null;
  const mid = (list) => [...list].sort((a, b) => a - b)[Math.floor(list.length / 2)];
  const m = mid(gaps);
  if (mid(gaps.map((g) => Math.abs(g - m))) > 45) return null;
  return Math.max(0, Math.min(400, Math.round(m)));
}

export const MODE_LABEL = { damage: 'Roulement de guerre', gold: 'Appel au butin', morale: 'Chant de cadence', solo: 'SOLO LIBRE' };
export const MODE_COLOR = { damage: '#f87171', gold: '#facc15', morale: '#4ade80', solo: '#e879f9' };
const NOTE_COLOR = ['#ef4444', '#38bdf8'];

/** Bandeau au-dessus de la barre de sorts : crans de Transe, ou crescendo pendant le solo. `keys` = [touche J, touche K]. */
export function tranceHtml(mech, stage, keys) {
  if (mech?.kind !== 'taiko') return '';
  const [j, k] = keys;
  if (stage) {
    if (stage.stage === 'roll') return `<div class="trance roll"><span class="t"><b>ROULEMENT !</b> martelez ${j} et ${k} : <b>${Math.min(stage.n, stage.max)} / ${stage.max}</b> frappes</span></div>`;
    const c = mech.solo?.cres ?? 0, max = mech.solo?.max ?? 12;
    return `<div class="trance solo"><span class="t"><b>Crescendo ${Math.round(c)} / ${max}</b> · sur le battement : <b>${j}</b> blesse, <b>${k}</b> soutient</span>
      <i class="bar"><i style="width:${(100 * Math.min(1, c / max)).toFixed(0)}%"></i></i></div>`;
  }
  const pips = Array.from({ length: mech.trance_max }, (_, i) => `<i class="${i < mech.trance ? 'on' : ''}"></i>`).join('');
  const say = !mech.trance ? 'réussissez une phrase pour monter' : mech.left > 0 && mech.left < 5 ? `retombe dans ${Math.ceil(mech.left)} s : jouez !` : 'à tous ses effets';
  return `<div class="trance${mech.left > 0 && mech.left < 5 ? ' low' : ''}" title="Chaque phrase réussie (3 notes sur 4) donne un cran : +20 % à tous ses effets. Une phrase ratée ou 10 s de silence en retirent un."><span class="t"><b>Transe</b>
    <span class="pips">${pips}</span> +${20 * mech.trance} % ${mech.trance && say.startsWith('à') ? '' : '· '}${say}</span></div>`;
}

/** Dessine le tambour, TRANSLUCIDE, au milieu de l'écran : la cible à gauche du canvas (x = CX, au centre de l'écran), les notes
 * arrivent de la DROITE. Pendant le solo, aucune note : seulement ce qu'il faut faire. `labels` = [touche don, touche ka]. */
export const CX = 92;
export function drawTaiko(ctx, w, h, g, now, labels = ['J', 'K']) {
  ctx.clearRect(0, 0, w, h);
  const cy = 34, cx = CX, r = 19, speed = (w - cx - 20) / APPROACH;                 // px par seconde
  ctx.textBaseline = 'top';
  const text = (s, x, y, font, color, align = 'left') => {
    ctx.shadowColor = 'rgba(0,0,0,0.9)'; ctx.shadowBlur = 4;
    ctx.font = font; ctx.fillStyle = color; ctx.textAlign = align;
    ctx.fillText(s, x, y);
    ctx.shadowBlur = 0; ctx.textAlign = 'left';
  };
  const st = g.stage(now);
  if (g.phrases.length) {
    const p = g.phrases.find((q) => now < q.end) ?? g.phrases[0];
    const lane = ctx.createLinearGradient(cx - 34, 0, w, 0);                        // voie de défilement qui s'estompe à droite
    lane.addColorStop(0, 'rgba(255,255,255,0.14)');
    lane.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.fillStyle = lane;
    ctx.fillRect(cx - 34, cy - 25, w - cx + 34, 50);
    for (const [rr, c, lw] of [[r + 4, 'rgba(255,255,255,0.75)', 3], [r + 9, MODE_COLOR[p.mode], 2]]) {
      ctx.strokeStyle = c; ctx.lineWidth = lw;
      ctx.beginPath(); ctx.arc(cx, cy, rr, 0, Math.PI * 2); ctx.stroke();
    }
    for (const q of g.phrases) {
      for (let i = q.notes.length - 1; i >= 0; i--) {                               // les plus proches de la cible par-dessus
        const n = q.notes[i];
        const dt = (q.t0 + n.t * 1000 - now) / 1000;
        if (dt > APPROACH + 0.1 || dt < -0.4 || n.state === 1 || n.state === 2) continue;
        const x = cx + dt * speed;
        ctx.globalAlpha = (n.state === 3 ? Math.max(0, 0.4 + dt) : 0.92) * Math.min(1, Math.max(0, (w - 10 - x) / 80));
        ctx.fillStyle = NOTE_COLOR[n.kind];
        ctx.beginPath(); ctx.arc(x, cy, n.kind ? r - 4 : r, 0, Math.PI * 2); ctx.fill();
        ctx.lineWidth = 2.5; ctx.strokeStyle = '#fff'; ctx.stroke();
        text(labels[n.kind], x, cy - 7, 'bold 14px system-ui, sans-serif', '#fff', 'center');
        ctx.globalAlpha = 1;
      }
    }
    text(MODE_LABEL[p.mode], cx - r - 4, cy + 30, 'bold 13px system-ui, sans-serif', MODE_COLOR[p.mode]);
  } else if (st) {
    const go = { wait: `SOLO dans ${Math.ceil(st.left)}…`, solo: 'IMPROVISEZ !', roll: `MARTELEZ ${labels[0]} ${labels[1]} !` }[st.stage];
    text(go, cx, 2, 'bold 20px system-ui, sans-serif', MODE_COLOR.solo, 'center');
    if (st.stage === 'roll') text(st.n >= st.max ? 'MAX !' : String(st.n), cx, 26, `bold ${34 + Math.min(20, st.n)}px system-ui, sans-serif`, '#fde047', 'center');
  }
  if (g.flash && now - g.flash.at < 450 && st?.stage !== 'roll') {
    const k = (now - g.flash.at) / 450;
    ctx.globalAlpha = 1 - k;
    text(g.flash.text, cx, g.phrases.length ? cy + 48 : 30 + 6 * k, 'bold 16px system-ui, sans-serif',
      { perfect: '#fde047', good: '#86efac', miss: '#f87171' }[g.flash.kind], 'center');
    ctx.globalAlpha = 1;
  }
}
