// Sons du jeu, entièrement synthétisés avec la Web Audio API (aucun fichier à charger).
// Le navigateur interdit le son avant une action de l'utilisateur : l'AudioContext est créé au premier clic
// (« Prendre le commandement ») via unlock(). On entend ce qui se passe près du centre de la caméra.

export const HEAR_DIST = 1400; // au-delà (pixels du monde), un bruit n'est plus audible
const MAX_VOICES = 14;         // effets simultanés au maximum (une grosse bataille ne sature pas)
const VOICE_LIFE = 900;        // ms avant de débrancher un effet
const STORE_KEY = 'commandants:mute';

/** Volume (0..1) et panoramique (-1 gauche .. 1 droite) d'un bruit vu depuis l'auditeur. Pur : testé sous Node. */
export function spatial(dx, dy, maxDist = HEAR_DIST) {
  const d = Math.hypot(dx, dy);
  if (d >= maxDist) return null;
  const k = 1 - d / maxDist;
  return { gain: k * k, pan: Math.max(-1, Math.min(1, dx / 800)) };
}

/** Limiteur de cadence : true si l'effet `key` peut rejouer (au plus une fois par `ms`). */
export function makeThrottle() {
  const last = new Map();
  return (key, ms, now) => {
    if (now - (last.get(key) ?? -Infinity) < ms) return false;
    last.set(key, now);
    return true;
  };
}

class Sound {
  constructor() {
    this.ctx = null;
    this.muted = false;
    try { this.muted = globalThis.localStorage?.getItem(STORE_KEY) === '1'; } catch { /* stockage bloqué */ }
    this.listener = { x: 0, y: 0 };
    this.voices = 0;
    this.throttle = makeThrottle();
  }

  unlock() {
    if (!this.ctx) {
      const AC = globalThis.AudioContext ?? globalThis.webkitAudioContext;
      if (!AC) return;
      this.ctx = new AC();
      this.master = this.ctx.createGain();
      this.master.gain.value = this.muted ? 0 : 0.7;
      this.master.connect(this.ctx.destination);
      const buf = this.ctx.createBuffer(1, this.ctx.sampleRate, this.ctx.sampleRate);
      const data = buf.getChannelData(0);
      for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1;
      this.noise = buf;
    }
    this.ctx.resume();
  }

  toggleMute() {
    this.muted = !this.muted;
    try { localStorage.setItem(STORE_KEY, this.muted ? '1' : '0'); } catch { /* stockage bloqué */ }
    if (this.master) this.master.gain.value = this.muted ? 0 : 0.7;
    return this.muted;
  }

  setListener(x, y) {
    this.listener.x = x;
    this.listener.y = y;
  }

  /** Sortie d'un effet placé dans le monde (null : trop loin, trop d'effets, ou son coupé). */
  out(x, y, vol) {
    if (!this.ctx || this.muted || this.ctx.state !== 'running' || this.voices >= MAX_VOICES) return null;
    const s = x == null ? { gain: 1, pan: 0 } : spatial(x - this.listener.x, y - this.listener.y);
    if (!s) return null;
    const g = this.ctx.createGain();
    this.voices += 1;
    setTimeout(() => { g.disconnect(); this.voices -= 1; }, VOICE_LIFE);
    g.gain.value = vol * s.gain;
    if (this.ctx.createStereoPanner) {
      const p = this.ctx.createStereoPanner();
      p.pan.value = s.pan;
      g.connect(p).connect(this.master);
    } else {
      g.connect(this.master);
    }
    return g;
  }

  noiseBurst(dest, t, len, type, freq, vol) {
    const src = this.ctx.createBufferSource();
    const f = this.ctx.createBiquadFilter();
    const g = this.ctx.createGain();
    src.buffer = this.noise;
    f.type = type;
    f.frequency.value = freq;
    g.gain.setValueAtTime(vol, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + len);
    src.connect(f).connect(g).connect(dest);
    src.start(t, Math.random() * 0.5);
    src.stop(t + len + 0.02);
  }

  tone(dest, t, f0, f1, len, vol, type = 'sine') {
    const o = this.ctx.createOscillator();
    const g = this.ctx.createGain();
    o.type = type;
    o.frequency.setValueAtTime(f0, t);
    o.frequency.exponentialRampToValueAtTime(f1, t + len);
    g.gain.setValueAtTime(vol, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + len);
    o.connect(g).connect(dest);
    o.start(t);
    o.stop(t + len + 0.02);
  }

  /** Flèche (archer, tour) : corde qui claque + sifflement. */
  shot(x, y) {
    if (!this.throttle('shot', 70, performance.now())) return;
    const dest = this.out(x, y, 0.5);
    if (!dest) return;
    const t = this.ctx.currentTime;
    this.tone(dest, t, 420 + Math.random() * 80, 160, 0.08, 0.5, 'triangle');
    this.noiseBurst(dest, t + 0.01, 0.12, 'bandpass', 2600, 0.35);
  }

  /** Coup au corps à corps (on le déduit d'une baisse de PV). */
  hit(x, y) {
    if (!this.throttle('hit', 90, performance.now())) return;
    const dest = this.out(x, y, 0.55);
    if (!dest) return;
    const t = this.ctx.currentTime;
    this.noiseBurst(dest, t, 0.06, 'highpass', 1800, 0.6);
    this.tone(dest, t, 180, 70, 0.09, 0.5);
  }

  /** Bâtiment détruit : grondement long. */
  crash(x, y) {
    const dest = this.out(x, y, 1);
    if (!dest) return;
    const t = this.ctx.currentTime;
    this.noiseBurst(dest, t, 0.8, 'lowpass', 500, 1);
    this.tone(dest, t, 90, 30, 0.7, 0.9);
  }

  /** Construction posée / unité prête : petit signal d'interface (non spatialisé). */
  blip(high = false) {
    const dest = this.out(null, null, 0.25);
    if (!dest) return;
    const t = this.ctx.currentTime;
    this.tone(dest, t, high ? 880 : 520, high ? 1100 : 620, 0.09, 0.6, 'square');
  }

  /** Fin de partie : arpège montant (victoire) ou descendant (défaite). */
  fanfare(win) {
    const dest = this.out(null, null, 0.5);
    if (!dest) return;
    const t = this.ctx.currentTime;
    const notes = win ? [523, 659, 784, 1047] : [440, 392, 330, 262];
    notes.forEach((f, i) => this.tone(dest, t + i * 0.16, f, f * 1.01, 0.3, 0.6, 'triangle'));
  }
}

export const sound = new Sound();
