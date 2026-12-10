// Sons du jeu, entièrement synthétisés avec la Web Audio API (aucun fichier à charger ; technique de Barricade).
// Le navigateur interdit le son avant une action de l'utilisateur : l'AudioContext est créé au premier clic ou à
// la première touche (unlock).
//
// Avec des milliers d'unités, un son par coup saturerait : on AGRÈGE ce qui se passe À L'ÉCRAN.
// - mêlée : au plus 3 sons par seconde, variés (bouclier, métal grave, effort) ; la cadence monte lentement avec
//   le nombre de combattants visibles puis plafonne. (Retirés le 10/12 : le « brouhaha » de bruit filtré, qui
//   grésillait, et les 14 chocs aigus par seconde, trop perçants) ;
// - flèches (4/s au plus), sorts, morts : quelques sons par seconde, un peu plus forts quand il y en a beaucoup ;
// - événements : cor et tambours au début d'une vague, cor de déroute, fanfare de victoire, glas de défaite.

const STORE_KEY = 'commandants:sound';
const VOL_KEY = 'commandants:volumes';
// Réglages par défaut (0..1) : la musique reste discrète sous les effets
const DEFAULT_VOLUMES = { master: 0.8, music: 0.3, sfx: 0.7 };
const MUSIC_URL = '/music/tactical-march.mp3';
// Curseur -> gain : au carré, car l'oreille perçoit le volume de façon logarithmique (50 % du curseur = 25 % du gain)
const gainOf = (v) => v * v;
const MAX_VOICES = 10;     // effets simultanés au maximum
const MELEE_MAX_RATE = 3;  // sons de mêlée par seconde au plus
const VOICE_LIFE = 1800;   // ms : durée max d'un effet, après quoi on le débranche

class Sound {
  constructor() {
    this.ctx = null;
    this.on = true;
    this.volumes = { ...DEFAULT_VOLUMES };
    try {
      this.on = globalThis.localStorage?.getItem(STORE_KEY) !== 'off';
      Object.assign(this.volumes, JSON.parse(globalThis.localStorage?.getItem(VOL_KEY) || '{}'));
    } catch { /* stockage bloqué ou valeur abîmée : réglages par défaut */ }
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
      this.master.gain.value = this.on ? gainOf(this.volumes.master) : 0;
      this.master.connect(this.ctx.destination);
      this.sfxBus = this.ctx.createGain();           // tous les effets passent par ici
      this.sfxBus.gain.value = gainOf(this.volumes.sfx);
      this.sfxBus.connect(this.master);
      this.noise = this.makeNoise();
      this.startMusic();
    }
    if (this.ctx.state !== 'running') this.ctx.resume();
    if (this.music?.paused) this.music.play().catch(() => {});
  }

  /** Musique de fond : un fichier MP3 lu en boucle, branché sur le mixeur (réglage « musique »). */
  startMusic() {
    const el = new Audio(MUSIC_URL);
    el.loop = true;
    el.preload = 'auto';
    this.musicGain = this.ctx.createGain();
    this.musicGain.gain.value = gainOf(this.volumes.music);
    this.ctx.createMediaElementSource(el).connect(this.musicGain).connect(this.master);
    this.music = el;
    el.play().catch(() => {});                       // refusé tant que l'utilisateur n'a pas cliqué : on réessaiera
  }

  /** Règle un volume (`master`, `music` ou `sfx`, 0..1) et le mémorise. */
  setVolume(kind, v) {
    this.volumes[kind] = Math.max(0, Math.min(1, v));
    try { localStorage.setItem(VOL_KEY, JSON.stringify(this.volumes)); } catch { /* stockage bloqué */ }
    if (!this.ctx) return;
    const node = { master: this.master, music: this.musicGain, sfx: this.sfxBus }[kind];
    if (kind === 'master' && !this.on) return;
    node.gain.setTargetAtTime(gainOf(this.volumes[kind]), this.ctx.currentTime, 0.05);
  }

  toggle() {
    this.on = !this.on;
    try { localStorage.setItem(STORE_KEY, this.on ? 'on' : 'off'); } catch { /* stockage bloqué */ }
    if (this.ctx) this.master.gain.setTargetAtTime(this.on ? gainOf(this.volumes.master) : 0, this.ctx.currentTime, 0.05);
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
      g.connect(p).connect(this.sfxBus);
    } else g.connect(this.sfxBus);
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

  // ------------------------------------------------------------ mêlée
  /**
   * Appelé à chaque image : `fighters` = combattants de mêlée visibles en train de frapper, `pan` = où ils sont
   * (moyenne, -1..1), `near` = 0..1 selon le zoom (de loin, la bataille s'entend moins).
   *
   * Peu de sons, mais variés : au plus MELEE_MAX_RATE par seconde (la cadence monte lentement avec la taille de la
   * mêlée, puis plafonne : une grande bataille n'est pas un mur de bruit), tirés au hasard entre un coup sourd sur
   * un bouclier, un choc métallique grave et bref, et parfois un « han » d'effort.
   */
  battle(fighters, pan, near) {
    if (!this.ctx || fighters < 3) return;
    const t = this.ctx.currentTime;
    const rate = Math.min(MELEE_MAX_RATE, 0.6 * Math.log2(1 + fighters / 4));
    if (t < this.next.clash) return;
    this.next.clash = t + (0.6 + Math.random() * 0.8) / rate;
    const loud = Math.min(1, 0.45 + fighters / 120);           // une grosse mêlée : un peu plus fort, pas plus dense
    const dest = this.out(0.22 * loud * (0.35 + 0.65 * near), pan + (Math.random() - 0.5) * 0.6);
    if (!dest) return;
    const r = Math.random();
    if (r < 0.45) {                                             // coup sourd sur un bouclier de bois
      this.noiseBurst(dest, t, 0.09, 'lowpass', 380 + Math.random() * 260, 0.9);
      this.tone(dest, t, 140 + Math.random() * 60, 70, 0.1, 0.5);
    } else if (r < 0.85) {                                      // choc métallique grave, étouffé, court
      const lp = this.ctx.createBiquadFilter();
      lp.type = 'lowpass';
      lp.frequency.value = 2200;
      lp.connect(dest);
      const f = 650 + Math.random() * 700;
      this.tone(lp, t, f, f * 0.98, 0.07 + Math.random() * 0.05, 0.35, 'triangle');
      this.tone(lp, t, f * 2.76, f * 2.7, 0.04, 0.08, 'sine');
      this.noiseBurst(dest, t, 0.03, 'bandpass', 1800, 0.25);
    } else {                                                    // « han » d'effort
      const lp = this.ctx.createBiquadFilter();
      lp.type = 'lowpass';
      lp.frequency.value = 900;
      lp.connect(dest);
      const f = 105 + Math.random() * 70;
      this.tone(lp, t, f * 1.15, f * 0.85, 0.16, 0.4, 'sawtooth', 0.02);
    }
  }

  /** `n` flèches tirées à l'écran depuis la dernière image. */
  arrows(n, pan, near) {
    if (!n || !this.ready) return;
    const t = this.ctx.currentTime;
    if (t < this.next.arrow) return;
    this.next.arrow = t + 0.25 + Math.random() * 0.15;
    const dest = this.out(Math.min(0.6, 0.15 + n / 20) * (0.35 + 0.65 * near), pan);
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
    this.next.spell = t + 0.35 + Math.random() * 0.2;
    const dest = this.out(Math.min(0.6, 0.2 + n / 10) * (0.35 + 0.65 * near), pan);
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
    this.next.death = t + 0.4 + Math.random() * 0.3;
    const dest = this.out(Math.min(0.5, 0.15 + n / 20) * (0.35 + 0.65 * near), pan);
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
