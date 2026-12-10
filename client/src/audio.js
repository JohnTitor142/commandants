// Sons du jeu, entièrement synthétisés avec la Web Audio API (aucun fichier à charger ; technique de Barricade).
// Le navigateur interdit le son avant une action de l'utilisateur : l'AudioContext est créé au premier clic ou à
// la première touche (unlock).
//
// Avec des milliers d'unités, un son par coup saturerait : on AGRÈGE ce qui se passe À L'ÉCRAN.
// - mêlée : un brouhaha continu (bruit filtré) dont le volume suit le nombre de combattants visibles, plus des
//   chocs métalliques dont la cadence suit aussi ce nombre (plafonnée) ;
// - flèches, sorts, morts : quelques sons par seconde au plus, d'autant plus forts qu'il y en a ;
// - événements : cor et tambours au début d'une vague, cor de déroute, fanfare de victoire, glas de défaite.

const STORE_KEY = 'commandants:sound';
const MAX_VOICES = 24;     // effets simultanés au maximum
const VOICE_LIFE = 1800;   // ms : durée max d'un effet, après quoi on le débranche

class Sound {
  constructor() {
    this.ctx = null;
    this.on = true;
    try { this.on = globalThis.localStorage?.getItem(STORE_KEY) !== 'off'; } catch { /* stockage bloqué */ }
    this.voices = 0;
    this.next = { arrow: 0, spell: 0, death: 0, clash: 0 };
    this.onChange = () => {};
  }

  unlock() {
    if (!this.ctx) {
      const AC = globalThis.AudioContext ?? globalThis.webkitAudioContext;
      if (!AC) return;
      this.ctx = new AC();
      this.master = this.ctx.createGain();
      this.master.gain.value = this.on ? 0.7 : 0;
      this.master.connect(this.ctx.destination);
      this.noise = this.makeNoise();
      this.startDin();
    }
    if (this.ctx.state !== 'running') this.ctx.resume();
  }

  toggle() {
    this.on = !this.on;
    try { localStorage.setItem(STORE_KEY, this.on ? 'on' : 'off'); } catch { /* stockage bloqué */ }
    if (this.ctx) this.master.gain.setTargetAtTime(this.on ? 0.7 : 0, this.ctx.currentTime, 0.05);
    this.onChange(this.on);
  }

  get ready() {
    return this.on && this.ctx && this.ctx.state === 'running';
  }

  makeNoise() {
    const buf = this.ctx.createBuffer(1, this.ctx.sampleRate * 2, this.ctx.sampleRate);
    const data = buf.getChannelData(0);
    for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1;
    return buf;
  }

  // ------------------------------------------------------------ briques
  /** Sortie d'un effet (volume, panoramique -1..1), ou null si trop de sons jouent déjà. */
  out(vol, pan = 0) {
    if (!this.ready || this.voices >= MAX_VOICES) return null;
    const g = this.ctx.createGain();
    g.gain.value = vol;
    this.voices += 1;
    setTimeout(() => { g.disconnect(); this.voices -= 1; }, VOICE_LIFE);
    if (this.ctx.createStereoPanner) {
      const p = this.ctx.createStereoPanner();
      p.pan.value = Math.max(-1, Math.min(1, pan));
      g.connect(p).connect(this.master);
    } else g.connect(this.master);
    return g;
  }

  noiseBurst(dest, t, len, type, freq, vol, rate = 1) {
    const src = this.ctx.createBufferSource();
    const f = this.ctx.createBiquadFilter();
    const g = this.ctx.createGain();
    src.buffer = this.noise;
    src.playbackRate.value = rate;
    f.type = type;
    f.frequency.value = freq;
    g.gain.setValueAtTime(vol, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + len);
    src.connect(f).connect(g).connect(dest);
    src.start(t, Math.random() * 1.5);
    src.stop(t + len + 0.02);
    return f;
  }

  tone(dest, t, f0, f1, len, vol, type = 'sine', attack = 0.005) {
    const o = this.ctx.createOscillator();
    const g = this.ctx.createGain();
    o.type = type;
    o.frequency.setValueAtTime(f0, t);
    o.frequency.exponentialRampToValueAtTime(f1, t + len);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(vol, t + attack);
    g.gain.exponentialRampToValueAtTime(0.001, t + len);
    o.connect(g).connect(dest);
    o.start(t);
    o.stop(t + len + 0.02);
    return o;
  }

  // ------------------------------------------------------------ brouhaha de la mêlée (continu)
  startDin() {
    const ctx = this.ctx;
    const src = ctx.createBufferSource();
    src.buffer = this.noise;
    src.loop = true;
    const bp = ctx.createBiquadFilter();
    bp.type = 'bandpass';
    bp.frequency.value = 700;
    bp.Q.value = 0.7;
    this.dinGain = ctx.createGain();
    this.dinGain.gain.value = 0;
    src.connect(bp).connect(this.dinGain).connect(this.master);
    src.start();
  }

  /**
   * Appelé à chaque image : `fighters` = combattants de mêlée visibles en train de frapper, `pan` = où ils sont
   * (moyenne, -1..1), `near` = 0..1 selon le zoom (de loin, la bataille s'entend moins).
   */
  battle(fighters, pan, near) {
    if (!this.ctx) return;
    const t = this.ctx.currentTime;
    const level = Math.min(1, Math.sqrt(fighters) / 14) * near;
    this.dinGain.gain.setTargetAtTime(level * 0.35, t, 0.4);
    // Chocs d'armes : de 0 à 14 par seconde selon la taille de la mêlée
    const rate = Math.min(14, fighters / 6);
    if (rate < 0.3 || t < this.next.clash) return;
    this.next.clash = t + (0.5 + Math.random()) / rate;
    const dest = this.out(0.25 + 0.35 * near, pan + (Math.random() - 0.5) * 0.8);
    if (!dest) return;
    const f = 1700 + Math.random() * 1600;
    this.tone(dest, t, f, f * 0.97, 0.12, 0.25, 'triangle');
    this.tone(dest, t, f * 1.47, f * 1.4, 0.08, 0.12, 'square');
    this.noiseBurst(dest, t, 0.05, 'highpass', 3000, 0.3);
  }

  /** `n` flèches tirées à l'écran depuis la dernière image. */
  arrows(n, pan, near) {
    if (!n || !this.ready) return;
    const t = this.ctx.currentTime;
    if (t < this.next.arrow) return;
    this.next.arrow = t + 0.09;
    const dest = this.out(Math.min(1, 0.25 + n / 12) * (0.4 + 0.6 * near), pan);
    if (!dest) return;
    // sifflement : bruit étroit qui descend
    const f = this.noiseBurst(dest, t, 0.28, 'bandpass', 3200, 0.5, 1.2);
    f.Q.value = 6;
    f.frequency.exponentialRampToValueAtTime(900, t + 0.26);
    if (n > 4) this.noiseBurst(dest, t + 0.02, 0.2, 'highpass', 2000, 0.25);   // volée : plus large
  }

  /** `n` sorts lancés à l'écran. */
  spells(n, pan, near) {
    if (!n || !this.ready) return;
    const t = this.ctx.currentTime;
    if (t < this.next.spell) return;
    this.next.spell = t + 0.16;
    const dest = this.out(Math.min(1, 0.35 + n / 6) * (0.4 + 0.6 * near), pan);
    if (!dest) return;
    this.tone(dest, t, 1400, 300, 0.35, 0.3, 'sine', 0.02);
    this.tone(dest, t + 0.02, 2100, 450, 0.3, 0.12, 'triangle', 0.02);
    this.noiseBurst(dest, t + 0.3, 0.25, 'lowpass', 1200, 0.35);   // éclat à l'arrivée
  }

  /** `n` morts à l'écran (cris et chutes, pas plus de 4 par seconde). */
  deaths(n, pan, near) {
    if (!n || !this.ready) return;
    const t = this.ctx.currentTime;
    if (t < this.next.death) return;
    this.next.death = t + 0.25;
    const dest = this.out(Math.min(0.8, 0.2 + n / 15) * (0.4 + 0.6 * near), pan);
    if (!dest) return;
    const lp = this.ctx.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.value = 800;
    lp.connect(dest);
    const f = 120 + Math.random() * 90;
    this.tone(lp, t, f, f * 0.45, 0.45, 0.35, 'sawtooth', 0.03);
    this.noiseBurst(dest, t + 0.05, 0.2, 'lowpass', 400, 0.4);    // corps qui tombe
  }

  // ------------------------------------------------------------ événements
  /** Cor de guerre (deux notes graves en quinte) + tambours : début d'une vague. */
  waveStart() {
    const dest = this.out(0.9);
    if (!dest) return;
    const t = this.ctx.currentTime;
    const lp = this.ctx.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.value = 900;
    lp.connect(dest);
    for (const [f, d] of [[110, 0], [164.8, 0.05]]) {
      const o = this.ctx.createOscillator();
      const g = this.ctx.createGain();
      o.type = 'sawtooth';
      o.frequency.setValueAtTime(f * 0.94, t + d);
      o.frequency.linearRampToValueAtTime(f, t + d + 0.25);
      g.gain.setValueAtTime(0.0001, t + d);
      g.gain.exponentialRampToValueAtTime(0.35, t + d + 0.3);
      g.gain.setValueAtTime(0.35, t + 1.1);
      g.gain.exponentialRampToValueAtTime(0.001, t + 1.6);
      o.connect(g).connect(lp);
      o.start(t + d);
      o.stop(t + 1.65);
    }
    for (let i = 0; i < 4; i++) this.tone(dest, t + 0.2 + i * 0.32, 90, 40, 0.25, i === 3 ? 0.9 : 0.6);
  }

  /** Cor de déroute : note qui s'effondre (plus forte si c'est un de MES régiments). */
  rout(mine) {
    const dest = this.out(mine ? 0.7 : 0.3);
    if (!dest) return;
    const t = this.ctx.currentTime;
    const lp = this.ctx.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.value = 700;
    lp.connect(dest);
    this.tone(lp, t, 196, 185, 0.35, 0.4, 'sawtooth', 0.04);
    this.tone(lp, t + 0.35, 185, 110, 0.7, 0.4, 'sawtooth', 0.02);
  }

  /** Vague repoussée : deux notes montantes. */
  waveCleared() {
    const dest = this.out(0.5);
    if (!dest) return;
    const t = this.ctx.currentTime;
    this.tone(dest, t, 392, 392, 0.25, 0.3, 'triangle', 0.02);
    this.tone(dest, t + 0.22, 523, 523, 0.5, 0.3, 'triangle', 0.02);
  }

  /** Fin de partie : fanfare (victoire) ou glas (défaite). */
  end(won) {
    const dest = this.out(0.8);
    if (!dest) return;
    const t = this.ctx.currentTime;
    const notes = won ? [392, 523, 659, 784] : [220, 207.7, 196, 146.8];
    notes.forEach((f, i) => this.tone(dest, t + i * (won ? 0.18 : 0.45), f, f, won ? 0.5 : 1.0, 0.3,
      won ? 'triangle' : 'sawtooth', 0.02));
    if (!won) for (let i = 0; i < 3; i++) this.tone(dest, t + i * 0.9, 70, 35, 0.6, 0.8);
  }
}

export const sound = new Sound();
