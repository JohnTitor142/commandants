// Sons du jeu, entièrement synthétisés avec la Web Audio API (aucun fichier à charger ; technique de Barricade).
// Le navigateur interdit le son avant une action de l'utilisateur : l'AudioContext est créé au premier clic ou à
// la première touche (unlock).
//
// Avec des milliers d'unités, un son par coup saturerait : on AGRÈGE ce qui se passe À L'ÉCRAN.
// - mêlée : au plus 3 sons par seconde, variés (bouclier, métal grave, effort) ; la cadence monte lentement avec
//   le nombre de combattants visibles puis plafonne. (Retirés le 10/12 : le « brouhaha » de bruit filtré, qui
//   grésillait, et les 14 chocs aigus par seconde, trop perçants) ;
// - flèches (4/s au plus), sorts, morts : quelques sons par seconde, un peu plus forts quand il y en a beaucoup ;
// - événements : cor et tambours au début d'une vague, cor de déroute, fanfare de victoire, glas de défaite ;
// - signatures d'ATTAQUE (16/12/2026) : chaque type de troupe a son petit son quand il frappe ou tire (attackvoices.js
//   choisit, `attackRecipe` joue ; tout passe par un passe-bas, rien de strident) ; la mêlée de fond (`battle`) ne
//   compte plus que les monstres ; explosions sourdes à l'impact des grenades, obus et carreaux de baliste.

import { pickAttack } from './attackvoices.js';
import { hz } from './heroes/taikomusic.js';

const STORE_KEY = 'commandants:sound';
const ATTACK_VOLUME = 0.2;  // signatures d'attaque : un peu sous la mêlée de fond (0,22), à régler en jouant
const VOL_KEY = 'commandants:volumes';
// Réglages par défaut (0..1) : la musique reste discrète sous les effets
const DEFAULT_VOLUMES = { master: 0.8, music: 0.3, sfx: 0.7 };
const MUSIC_URL = '/music/tactical-march.mp3';
// Curseur -> gain : au carré, car l'oreille perçoit le volume de façon logarithmique (50 % du curseur = 25 % du gain)
const gainOf = (v) => v * v;
// Sons enregistrés (CC0, voir public/sfx/CREDITS.md) : famille -> nombre de variantes (/sfx/<famille><n>.mp3)
const SFX = { bow: 4, whiz: 4, swing: 3, clash: 8, spell: 2, human: 8, slime: 6, beast: 6, ogre: 5 };
// Voix de mort de chaque type d'unité (0-3 soldats, 4 rat, 5 gobelin, 6 orc, 7 dragonnet, 8-11 soldats) : famille, hauteur
const DEATH_VOICE = [['human', 1], ['human', 1], ['human', 1], ['human', 1], ['beast', 1.9], ['beast', 1.25],
  ['ogre', 0.92], ['beast', 1.7], ['human', 1], ['human', 0.85], ['human', 0.85], ['human', 0.85],
  ['human', 0.8], ['beast', 1.1], ['ogre', 0.75], ['beast', 1.3], ['slime', 0.6], ['slime', 1.2],
  ['ogre', 0.65],
  ['human', 1.15], ['human', 1.1], ['human', 1.15], ['human', 1.2], ['human', 1], ['human', 0.95], ['human', 0.95],
  ['human', 0.9], ['human', 1], ['ogre', 0.8],
  ['ogre', 0.9], ['beast', 1.1], ['ogre', 1.0], ['ogre', 0.65], ['ogre', 1.1],
  ['beast', 1.6], ['beast', 1.5], ['beast', 0.9], ['ogre', 0.8], ['human', 0.7],     // 34-38 : morts-vivants
  ['human', 1], ['human', 1.05], ['human', 0.9], ['beast', 0.8], ['human', 0.9],     // 39-43 : empire
  ['human', 1.1], ['beast', 1.0], ['human', 1.2], ['beast', 0.9], ['human', 1.15],    // 44-48 : steppes
  ['beast', 1.05], ['slime', 1.6],                                                     // 49-50 : loup, araignée
  ...Array(8).fill(['human', 1]), ['beast', 1.6],
  ['human', 0.82], ['human', 0.88], ['ogre', 0.8],
  ...Array(9).fill(['human', 1]), ['ogre', 1.05], ['slime', 0.5], ['slime', 0.55],
  ['ogre', 0.5], ['beast', 0.5], ['human', 0.6], ['human', 0.6], ['beast', 1.5], ['ogre', 0.45],     // 75-80 : boss et reliquaire
  ['ogre', 0.95], ['beast', 0.75], ['ogre', 0.7],
  ['human', 1.5], ['beast', 0.95], ['ogre', 0.9], ['beast', 1.9], ['human', 0.7]];                                                  // 81-83 : content/mobs.py                                  // 51-58 : ouvriers ; 59 : archers squelettes
// DEATH_VOICE, dans l'ordre des types : 8-11 cavalier, nains ; 12 héros ; 13-18 bestiaire ; 19-28 elfes, armée moderne : cavalier, nains ; 12 : héros ; 13-18 : chaman, troll, cracheur, Mère-Gelée, gelée, seigneur
const jitter = (k) => 1 + (Math.random() * 2 - 1) * k;

// Sons d'ÉVÉNEMENT (gamefx.js CUES) : une recette par nom, jouée par Sound.cue. Chaque recette reçoit le moteur `s`, la
// sortie `d` (volume et panoramique déjà réglés) et l'instant `t` ; elle dure moins de VOICE_LIFE. Tout est synthétisé,
// sans aigu strident (passe-bas sur ce qui gratte) : un même type d'événement a toujours le même son (cohérence).
const notes = (s, d, t, freqs, step, len, vol, type = 'triangle', attack = 0.02) =>
  freqs.forEach((f, i) => s.tone(d, t + i * step, f, f, len, vol, type, attack));
/**
 * Crépitement de feu pendant `len` s : braises qui claquent à des instants irréguliers (un rythme régulier sonne comme un
 * hochet), de hauteur et de force variées, de plus en plus rares, sur un souffle de flammes très doux.
 */
export function crackle(s, d, t, len, vol) {
  s.noiseBurst(s.lowpass(d, 700), t, len, 'lowpass', 420, vol * 0.5);
  for (let at = 0; at < len - 0.05; at += 0.012 + Math.random() * (0.04 + 0.09 * at / len)) {
    const snap = Math.random() < 0.2;                       // une braise sur cinq claque plus fort et plus grave
    const fade = 1 - 0.6 * at / len;
    s.noiseBurst(d, t + at, snap ? 0.035 : 0.012 + Math.random() * 0.014, 'bandpass',
      snap ? 900 + Math.random() * 600 : 1500 + Math.random() * 1900, vol * fade * (snap ? 2.2 : 0.7 + Math.random()));
  }
}
export const CUE_RECIPES = {
  shield(s, d, t) {              // bouclier frappé + reflet
    s.tone(d, t, 620, 600, 0.45, 0.22, 'triangle', 0.002);
    s.tone(d, t, 930, 900, 0.3, 0.1, 'sine', 0.002);
    s.noiseBurst(d, t, 0.08, 'bandpass', 2500, 0.5);
    s.tone(d, t + 0.05, 1200, 1500, 0.5, 0.05, 'sine', 0.12);
  },
  power(s, d, t) {               // cri de guerre grave + coup de tambour
    s.tone(s.lowpass(d, 900), t, 140, 185, 0.4, 0.3, 'sawtooth', 0.04);
    s.tone(d, t, 95, 45, 0.3, 0.7, 'sine', 0.003);
  },
  gallop(s, d, t) {              // sabots : trois battues de deux coups
    for (let i = 0; i < 3; i++) for (const k of [0, 0.07]) s.noiseBurst(d, t + i * 0.2 + k, 0.06, 'lowpass', 420, 0.9);
  },
  horn(s, d, t) {                // cor court, deux notes
    const lp = s.lowpass(d, 1000);
    s.tone(lp, t, 196, 198, 0.45, 0.3, 'sawtooth', 0.05);
    s.tone(lp, t + 0.4, 262, 262, 0.6, 0.3, 'sawtooth', 0.04);
  },
  arcane(s, d, t) {              // charge qui monte puis grésille
    s.tone(d, t, 300, 1600, 0.4, 0.2, 'sine', 0.01);
    s.tone(d, t + 0.05, 2400, 800, 0.35, 0.06, 'triangle', 0.01);
    s.noiseBurst(d, t + 0.15, 0.3, 'highpass', 3000, 0.12);
  },
  whoosh(s, d, t) {              // lame qui tourne
    const f = s.noiseBurst(d, t, 0.38, 'bandpass', 500, 0.8);
    f.frequency.exponentialRampToValueAtTime(2600, t + 0.3);
  },
  blink(s, d, t) {               // disparition (descend) puis réapparition (monte)
    s.tone(d, t, 1800, 300, 0.18, 0.16, 'sine', 0.003);
    s.noiseBurst(d, t, 0.12, 'highpass', 4000, 0.2);
    s.tone(d, t + 0.16, 300, 1500, 0.22, 0.16, 'sine', 0.01);
  },
  holy(s, d, t) {                // accord lumineux + grondement
    notes(s, d, t, [523, 659, 784], 0, 0.9, 0.1);
    s.tone(d, t, 80, 35, 0.6, 0.7, 'sine', 0.004);
  },
  thunder(s, d, t) {             // éclat sec puis roulement
    s.noiseBurst(d, t, 0.07, 'highpass', 2200, 0.9);
    s.noiseBurst(s.lowpass(d, 1400), t + 0.03, 1.0, 'lowpass', 900, 1);
    s.tone(d, t, 60, 28, 0.9, 0.6, 'sine', 0.004);
  },
  coins(s, d, t) {               // pièces qui tintent
    for (let i = 0; i < 5; i++) { const f = 2000 + Math.random() * 1200; s.tone(d, t + i * 0.055, f, f, 0.09, 0.08, 'triangle', 0.001); }
  },
  chime(s, d, t) { notes(s, d, t, [880, 1175, 1319], 0.08, 0.6, 0.07, 'sine'); },
  crit(s, d, t) {                // choc d'acier
    s.noiseBurst(d, t, 0.12, 'bandpass', 3000, 0.6);
    s.tone(d, t, 1400, 900, 0.15, 0.12, 'triangle', 0.001);
    s.tone(d, t, 100, 50, 0.2, 0.5, 'sine', 0.003);
  },
  slam(s, d, t) {                // onde de choc au sol
    s.tone(d, t, 70, 28, 0.6, 0.9, 'sine', 0.003);
    s.noiseBurst(s.lowpass(d, 700), t, 0.5, 'lowpass', 600, 0.8);
  },
  regen(s, d, t) { notes(s, d, t, [523, 659, 784, 1047], 0.07, 0.4, 0.05, 'sine', 0.03); },
  levelup(s, d, t) {             // arpège montant qui se pose
    notes(s, d, t, [392, 523, 659, 784], 0.08, 0.25, 0.1);
    s.tone(d, t + 0.32, 1047, 1047, 0.8, 0.1, 'triangle', 0.02);
  },
  soul(s, d, t) {                // voix qui s'éteint, glas grave
    s.tone(d, t, 660, 330, 1.3, 0.1, 'sine', 0.2);
    s.tone(d, t, 990, 495, 1.3, 0.04, 'sine', 0.2);
    s.tone(d, t, 110, 108, 1.2, 0.25, 'triangle', 0.005);
  },
  respawn(s, d, t) {             // lumière qui monte
    s.tone(d, t, 330, 1320, 0.8, 0.1, 'sine', 0.3);
    s.tone(d, t + 0.1, 495, 1980, 0.7, 0.04, 'sine', 0.3);
    s.noiseBurst(d, t + 0.2, 0.6, 'highpass', 5000, 0.08);
  },
  bossdeath(s, d, t) {           // grosse explosion + rugissement qui tombe
    s.noiseBurst(s.lowpass(d, 500), t, 1.3, 'lowpass', 420, 1);
    s.tone(d, t, 55, 24, 1.3, 1, 'sine', 0.003);
    s.tone(s.lowpass(d, 650), t, 130, 45, 1.1, 0.4, 'sawtooth', 0.02);
  },
  bigdeath(s, d, t) {
    s.tone(d, t, 85, 35, 0.5, 0.8, 'sine', 0.003);
    s.noiseBurst(s.lowpass(d, 600), t, 0.4, 'lowpass', 500, 0.7);
  },
  build(s, d, t) {               // trois coups de marteau puis des pièces
    for (let i = 0; i < 3; i++) s.noiseBurst(d, t + i * 0.16, 0.05, 'bandpass', 1800, 0.6);
    CUE_RECIPES.coins(s, d, t + 0.5);
  },
  collapse(s, d, t) {            // effondrement : craquement puis éboulis
    s.noiseBurst(d, t, 0.25, 'bandpass', 1200, 0.6);
    s.noiseBurst(s.lowpass(d, 800), t + 0.1, 1.1, 'lowpass', 700, 0.9);
    s.tone(d, t + 0.1, 70, 28, 0.9, 0.8, 'sine', 0.004);
  },
  firework(s, d, t) {            // sifflet, détonation, crépitement
    s.tone(d, t, 800, 2000, 0.5, 0.04, 'sine', 0.05);
    s.noiseBurst(d, t + 0.55, 0.18, 'lowpass', 2500, 0.8);
    for (let i = 0; i < 8; i++) s.noiseBurst(d, t + 0.7 + i * 0.06 + Math.random() * 0.03, 0.03, 'highpass', 3000, 0.3);
  },
  defeat(s, d, t) {
    CUE_RECIPES.bossdeath(s, d, t);
    s.noiseBurst(s.lowpass(d, 400), t + 0.4, 1.2, 'lowpass', 300, 0.7);
  },
  card(s, d, t) {                // carte retournée
    s.noiseBurst(d, t, 0.06, 'highpass', 3500, 0.35);
    s.tone(d, t + 0.03, 1200, 1500, 0.1, 0.05, 'sine', 0.005);
  },
  raise(s, d, t) {               // souffle sinistre
    s.tone(d, t, 110, 88, 0.9, 0.15, 'sine', 0.2);
    s.tone(d, t, 330, 300, 0.9, 0.04, 'triangle', 0.2);
  },
  // Drake (content/heroes/drake.py)
  roar(s, d, t) {                // rugissement : deux voix graves qui raclent puis retombent, souffle
    const lp = s.lowpass(d, 750);
    s.tone(lp, t, 95, 62, 1.1, 0.4, 'sawtooth', 0.09);
    s.tone(lp, t, 143, 88, 1.0, 0.25, 'sawtooth', 0.12);
    s.noiseBurst(s.lowpass(d, 900), t + 0.05, 0.9, 'bandpass', 420, 0.7);
  },
  fireball(s, d, t) {            // boule de feu : la flamme s'allume d'un coup, souffle, puis le feu crépite
    const f = s.noiseBurst(d, t, 0.8, 'lowpass', 1500, 1);
    f.frequency.exponentialRampToValueAtTime(350, t + 0.5);
    s.tone(d, t, 150, 50, 0.4, 0.5, 'sine', 0.006);
    crackle(s, d, t + 0.2, 1.45, 0.9);
  },
  wings(s, d, t) {               // trois battements d'ailes
    for (let i = 0; i < 3; i++) s.noiseBurst(d, t + i * 0.24, 0.17, 'lowpass', 380, 0.9);
  },
  meteor(s, d, t) {              // explosion : claquement, déflagration qui s'assombrit, grave qui tombe ; puis le feu crépite
    const p = jitter(0.15);                                 // 50 météorites : jamais deux fois exactement la même
    s.noiseBurst(d, t, 0.06, 'bandpass', 1500 * p, 1.3);
    const f = s.noiseBurst(d, t, 0.95, 'lowpass', 2200 * p, 1.1);
    f.frequency.exponentialRampToValueAtTime(260, t + 0.6);
    s.tone(d, t, 150 * p, 34, 0.8, 1, 'sine', 0.002);
    s.tone(d, t, 260 * p, 70, 0.2, 0.3, 'triangle', 0.002);  // médium : l'impact s'entend aussi sur de petits haut-parleurs
    crackle(s, d, t + 0.3, 1.2, 0.8);
  },
  // Boutefeu (content/heroes/boutefeu.py)
  fuse(s, d, t) {                // bois posé, puis mèche qui grésille
    s.tone(d, t, 180, 110, 0.08, 0.4, 'sine', 0.003);
    for (let i = 0; i < 9; i++) s.noiseBurst(d, t + 0.08 + i * 0.06, 0.04, 'bandpass', 2600, 0.25);
  },
  keg(s, d, t) {                 // explosion sèche : claquement, grave, éclats de bois
    s.noiseBurst(s.lowpass(d, 1600), t, 0.28, 'lowpass', 1200, 0.9);
    s.tone(d, t, 120, 38, 0.35, 0.7, 'sine', 0.002);
    for (let i = 0; i < 4; i++) s.noiseBurst(d, t + 0.18 + i * 0.07, 0.03, 'bandpass', 1500, 0.25);
  },
  tumble(s, d, t) {              // tonneau qui roule
    for (let i = 0; i < 7; i++) s.tone(d, t + i * 0.12, 105 - i * 4, 70, 0.09, 0.4, 'triangle', 0.005);
    s.noiseBurst(d, t, 0.85, 'lowpass', 320, 0.6);
  },
  freeze(s, d, t) {              // verre brisé et cristaux
    s.noiseBurst(d, t, 0.1, 'highpass', 3000, 0.4);
    [1900, 2500, 1500, 2100].forEach((f, i) => s.tone(d, t + i * 0.05, f, f * 0.9, 0.25, 0.08, 'sine', 0.003));
  },
  boom(s, d, t) {                // Grand Tonnerre : très grave et long, puis grondement
    s.tone(d, t, 90, 22, 1.4, 1, 'sine', 0.002);
    s.noiseBurst(s.lowpass(d, 1200), t, 0.5, 'lowpass', 900, 1);
    s.noiseBurst(s.lowpass(d, 350), t + 0.2, 1.5, 'lowpass', 260, 0.9);
  },
};
// Gain de chaque son d'événement, mesuré (OfflineAudioContext, 17/12) pour que tous sortent à un niveau comparable :
// ~0,04-0,07 RMS pour les sons courants, ~0,1 pour les gros événements (boss, défaite) ; les sons d'attaque font ~0,085.
const CUE_GAIN = { coins: 4, regen: 3.5, gallop: 5, build: 4, chime: 3, levelup: 3.5, respawn: 3, firework: 3, arcane: 2,
  blink: 2, whoosh: 3, horn: 2, shield: 2, raise: 2, card: 1.5, soul: 1.8 };
const CUE_GAP = 0.12;      // s : un même son d'événement au plus toutes les 0,12 s (une salve de lancers = un son)
const MAX_VOICES = 10;     // effets simultanés au maximum
const CUE_VOICES = 6;      // places en plus pour les sons d'événement : la mêlée ne fait pas taire une pluie de météorites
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
    this.next = { arrow: 0, spell: 0, death: 0, clash: 0, boom: 0 };
    this.nextCue = {};
    this.songs = new Set();                          // musiques du Taiko en cours
    this.attackState = { next: 0, last: {} };       // voir pickAttack (attackvoices.js)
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
      this.loadSamples();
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

  /** Charge les sons enregistrés en tâche de fond ; en attendant (ou en cas d'échec), les sons synthétisés servent. */
  loadSamples() {
    this.bank = {};
    for (const [name, n] of Object.entries(SFX)) {
      for (let i = 1; i <= n; i++) {
        fetch(`/sfx/${name}${i}.mp3`).then((r) => r.arrayBuffer()).then((b) => this.ctx.decodeAudioData(b))
          .then((buf) => { (this.bank[name] ??= []).push(buf); })
          .catch(() => { /* son absent : on garde la synthèse */ });
      }
    }
  }

  /** Joue une variante au hasard de la famille `name` ; false si elle n'est pas (encore) chargée. */
  sample(dest, t, name, rate = 1, vol = 1) {
    const set = this.bank?.[name];
    if (!set?.length) return false;
    const src = this.ctx.createBufferSource();
    src.buffer = set[Math.floor(Math.random() * set.length)];
    src.playbackRate.value = rate;
    const g = this.ctx.createGain();
    g.gain.value = vol;
    src.connect(g).connect(dest);
    src.start(t);
    return true;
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
  /** Sortie d'un effet (volume, panoramique -1..1), ou null si trop de sons jouent déjà (`extra` = places en plus). */
  out(vol, pan = 0, extra = 0) {
    if (!this.ready || this.voices >= MAX_VOICES + extra) return null;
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
    const dest = this.out(0.18 * loud * (0.35 + 0.65 * near), pan + (Math.random() - 0.5) * 0.6);
    if (!dest) return;
    // Sons enregistrés : surtout des lames qui fendent l'air, parfois un vrai choc d'armes (pas trop : « tin tin »)
    if (Math.random() < 0.7 ? this.sample(dest, t, 'swing', jitter(0.12), 0.7)
      : this.sample(dest, t, 'clash', jitter(0.1), 0.35)) return;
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
    this.next.arrow = t + 0.45 + Math.random() * 0.25;
    const dest = this.out(Math.min(0.6, 0.15 + n / 20) * (0.35 + 0.65 * near), pan);
    if (!dest) return;
    // Sons enregistrés : corde d'arc qui claque, parfois (et en volée) une flèche qui siffle en passant
    const bow = this.sample(dest, t, 'bow', jitter(0.1), 0.8);
    const whiz = Math.random() < (n > 8 ? 0.4 : 0.15) && this.sample(dest, t + 0.05, 'whiz', jitter(0.1), 0.5);
    if (bow || whiz) return;
    // sifflement : bruit étroit qui descend
    const f = this.noiseBurst(dest, t, 0.28, 'bandpass', 3200, 0.5, 1.2);
    f.Q.value = 6;
    f.frequency.exponentialRampToValueAtTime(900, t + 0.26);
    if (n > 4) this.noiseBurst(dest, t + 0.02, 0.2, 'highpass', 2000, 0.25);   // volée : plus large
  }

  // ------------------------------------------------------------ signatures d'attaque (attackvoices.js)
  /**
   * Appelé à chaque image : `counts[k]` = soldats de type k visibles qui frappent ou tirent ; `mine` = types du joueur ;
   * `pan`, `near` comme pour `battle`. Au plus ~4 sons par seconde, un même type pas plus d'une fois par 0,9 s.
   */
  attacks(counts, mine, pan, near) {
    if (!this.ready) return;
    const pick = pickAttack(counts, mine, this.attackState, this.ctx.currentTime);
    if (!pick) return;
    const loud = Math.min(1, 0.6 + pick.n / 60);
    const dest = this.out(ATTACK_VOLUME * pick.vol * loud * (0.35 + 0.65 * near), pan + (Math.random() - 0.5) * 0.5);
    if (dest) this.attackRecipe(dest, this.ctx.currentTime, pick.recipe, pick.pitch * jitter(0.05));
  }

  /** Filtre passe-bas branché sur `dest` : tout ce qui passe par lui perd ses aigus (rien de strident). */
  lowpass(dest, freq) {
    const f = this.ctx.createBiquadFilter();
    f.type = 'lowpass';
    f.frequency.value = freq;
    f.connect(dest);
    return f;
  }

  /** Joue la recette `name` (voir RECIPES) à l'heure `t`, hauteur `p` (1 = normale). Sorties de crête comparables
   * (mesurées dans le navigateur avec un OfflineAudioContext, voir `measureAttacks`). */
  attackRecipe(dest, t, name, p = 1) {
    const soft = this.lowpass(dest, 2600);
    switch (name) {
      case 'blade':                // lame qui fend l'air + petit tintement étouffé
        if (!this.sample(soft, t, 'swing', 1.05 * p, 0.75)) this.noiseBurst(soft, t, 0.14, 'bandpass', 900 * p, 0.7);
        this.tone(this.lowpass(dest, 1800), t + 0.06, 900 * p, 860 * p, 0.09, 0.09, 'triangle');
        break;
      case 'thrust': {             // estoc : souffle bref qui monte + choc de hampe en bois
        const f = this.noiseBurst(soft, t, 0.1, 'bandpass', 600 * p, 0.8);
        f.frequency.exponentialRampToValueAtTime(1500 * p, t + 0.09);
        this.tone(soft, t + 0.08, 230 * p, 150 * p, 0.06, 0.35, 'triangle', 0.002);
        break;
      }
      case 'axe':                  // lame lourde puis coup sourd
        this.sample(soft, t, 'swing', 0.72 * p, 0.6);
        this.noiseBurst(this.lowpass(dest, 600), t + 0.1, 0.12, 'lowpass', 320, 0.9);
        this.tone(dest, t + 0.1, 95 * p, 48 * p, 0.16, 0.55, 'sine', 0.003);
        break;
      case 'shield':               // coup de bouclier : planche frappée, grave
        this.noiseBurst(soft, t, 0.08, 'lowpass', 480 * p, 0.9);
        this.tone(dest, t, 130 * p, 65 * p, 0.12, 0.55, 'sine', 0.002);
        this.tone(soft, t + 0.01, 310 * p, 250 * p, 0.05, 0.18, 'triangle', 0.002);
        break;
      case 'club':                 // massue d'ogre : très grave + grognement parfois
        this.tone(dest, t, 72 * p, 34 * p, 0.28, 0.75, 'sine', 0.004);
        this.noiseBurst(this.lowpass(dest, 400), t, 0.16, 'lowpass', 260, 0.8);
        if (Math.random() < 0.35) this.sample(this.lowpass(dest, 900), t + 0.04, 'ogre', 1.1 * p, 0.35);
        break;
      case 'hooves':               // trois sabots étouffés + lame
        for (let i = 0; i < 3; i++) {
          const ti = t + i * 0.075 * (2 - p);
          this.noiseBurst(this.lowpass(dest, 700), ti, 0.05, 'lowpass', 380 * p, 0.7);
          this.tone(dest, ti, 170 * p, 95 * p, 0.05, 0.3, 'sine', 0.002);
        }
        this.sample(soft, t + 0.2, 'swing', 1.1 * p, 0.45);
        break;
      case 'wolf':                 // grondement de loup + pattes
        this.sample(this.lowpass(dest, 1200), t, 'beast', 0.72 * p, 0.45);
        for (let i = 0; i < 2; i++) this.noiseBurst(this.lowpass(dest, 600), t + 0.12 + i * 0.07, 0.04, 'lowpass', 400, 0.6);
        break;
      case 'ghoul':                // feulement rauque
        if (!this.sample(this.lowpass(dest, 900), t, 'beast', 0.62 * p, 0.45)) {
          this.noiseBurst(this.lowpass(dest, 900), t, 0.25, 'bandpass', 500, 0.7);
        }
        this.noiseBurst(soft, t, 0.18, 'bandpass', 1100 * p, 0.25, 0.7);
        break;
      case 'bones': {              // cliquetis d'os : petits chocs secs de bois creux
        const lp = this.lowpass(dest, 1900);
        for (let i = 0; i < 4; i++) {
          const f = (620 + Math.random() * 260) * p;
          this.tone(lp, t + i * 0.045 + Math.random() * 0.015, f, f * 0.9, 0.03, 0.28, 'triangle', 0.001);
        }
        break;
      }
      case 'bow':                  // corde d'arc
        if (!this.sample(soft, t, 'bow', p, 0.75)) {
          this.tone(soft, t, 260 * p, 180 * p, 0.12, 0.4, 'triangle', 0.002);
          this.noiseBurst(soft, t, 0.06, 'bandpass', 1200, 0.3);
        }
        break;
      case 'javelin': {            // effort + javelot qui siffle grave
        const f = this.noiseBurst(soft, t, 0.3, 'bandpass', 1400 * p, 0.55, 0.9);
        f.Q.value = 3;
        f.frequency.exponentialRampToValueAtTime(500 * p, t + 0.28);
        this.tone(this.lowpass(dest, 800), t, 150 * p, 110 * p, 0.12, 0.25, 'sawtooth', 0.02);
        break;
      }
      case 'ballista':             // gros ressort : corde grave + choc du bras
        this.tone(this.lowpass(dest, 700), t, 120 * p, 62 * p, 0.3, 0.45, 'sawtooth', 0.003);
        this.noiseBurst(soft, t, 0.07, 'lowpass', 900, 0.8);
        this.tone(dest, t + 0.05, 90, 45, 0.15, 0.5, 'sine', 0.002);
        break;
      case 'arcane': {             // éclat de magie : deux notes douces qui glissent + souffle
        const lp = this.lowpass(dest, 2200);
        this.tone(lp, t, 740 * p, 520 * p, 0.3, 0.22, 'sine', 0.02);
        this.tone(lp, t + 0.03, 1110 * p, 780 * p, 0.25, 0.1, 'sine', 0.02);
        this.noiseBurst(lp, t, 0.25, 'bandpass', 900 * p, 0.25);
        break;
      }
      case 'fire': {               // boule de feu : souffle qui monte + grondement
        const f = this.noiseBurst(soft, t, 0.32, 'lowpass', 350 * p, 0.9);
        f.frequency.exponentialRampToValueAtTime(1500 * p, t + 0.25);
        this.tone(dest, t, 90 * p, 60 * p, 0.3, 0.3, 'sine', 0.03);
        break;
      }
      case 'necro': {              // magie noire : deux notes graves désaccordées
        const lp = this.lowpass(dest, 520);
        this.tone(lp, t, 110 * p, 82 * p, 0.4, 0.35, 'sawtooth', 0.05);
        this.tone(lp, t, 113.5 * p, 84 * p, 0.4, 0.35, 'sawtooth', 0.05);
        break;
      }
      case 'wind': {               // rafale : souffle qui monte puis retombe
        const f = this.noiseBurst(soft, t, 0.42, 'bandpass', 500 * p, 0.9, 0.8);
        f.Q.value = 2;
        f.frequency.exponentialRampToValueAtTime(1500 * p, t + 0.18);
        f.frequency.exponentialRampToValueAtTime(650 * p, t + 0.4);
        break;
      }
      case 'musket':               // détonation étouffée (pas de claquement aigu)
        this.noiseBurst(this.lowpass(dest, 1300), t, 0.16, 'lowpass', 1100 * p, 0.9);
        this.tone(dest, t, 95 * p, 45 * p, 0.2, 0.6, 'sine', 0.002);
        break;
      case 'pistol':
        this.noiseBurst(this.lowpass(dest, 1700), t, 0.07, 'lowpass', 1500 * p, 0.8);
        this.tone(dest, t, 150 * p, 72 * p, 0.08, 0.45, 'sine', 0.002);
        break;
      case 'smg':                  // rafale courte : trois détonations légères
      case 'hmg': {                // mitrailleuse lourde : quatre, plus graves, plus espacées
        const heavy = name === 'hmg';
        const lp = this.lowpass(dest, heavy ? 1000 : 1500);
        for (let i = 0; i < (heavy ? 4 : 3); i++) {
          const ti = t + i * (heavy ? 0.09 : 0.065);
          this.noiseBurst(lp, ti, 0.05, 'lowpass', (heavy ? 800 : 1300) * p, 0.7);
          this.tone(dest, ti, (heavy ? 110 : 150) * p, (heavy ? 55 : 80) * p, 0.06, heavy ? 0.45 : 0.3, 'sine', 0.002);
        }
        break;
      }
      case 'grenade':              // départ du lance-grenades : « toung » creux (l'explosion vient à l'impact)
        this.tone(soft, t, 210 * p, 120 * p, 0.09, 0.45, 'triangle', 0.002);
        this.noiseBurst(this.lowpass(dest, 700), t, 0.06, 'lowpass', 600, 0.6);
        break;
      case 'cannon':               // canon du char : boum grave et long
        this.tone(dest, t, 70 * p, 30 * p, 0.45, 0.85, 'sine', 0.003);
        this.noiseBurst(this.lowpass(dest, 600), t, 0.35, 'lowpass', 480, 0.9);
        break;
      case 'spit':                 // crachat de bave
        if (!this.sample(this.lowpass(dest, 1400), t, 'slime', 1.4 * p, 0.4)) {
          this.noiseBurst(soft, t, 0.12, 'bandpass', 700, 0.6);
        }
        break;
      default:
        break;
    }
  }

  /** Explosion à l'impact (grenade, obus, gros carreau) : grave et sourde, au plus ~2 par seconde. */
  explosion(big, pan, near) {
    if (!this.ready) return;
    const t = this.ctx.currentTime;
    if (t < this.next.boom) return;
    this.next.boom = t + 0.4 + Math.random() * 0.2;
    const dest = this.out((big ? 0.32 : 0.24) * (0.35 + 0.65 * near), pan);
    if (!dest) return;
    this.noiseBurst(this.lowpass(dest, big ? 700 : 900), t, big ? 0.5 : 0.35, 'lowpass', big ? 500 : 700, 1);
    this.tone(dest, t, big ? 60 : 80, 28, big ? 0.5 : 0.35, 0.8, 'sine', 0.004);
  }

  /** Coup de tambour du Taiko (étape H6) : `kind` 0 = don (grave), 1 = ka (bord, sec) ; `grade` 'perfect' | 'good' |
   * 'miss' | null (touche sans effet : silence). Joué tout de suite, pas de panoramique ni de distance. */
  drum(kind, grade, midi = null) {
    if (!grade || !this.ready) return;
    const t = this.ctx.currentTime;
    const dest = this.out(grade === 'miss' ? 0.18 : 0.5, 0);
    if (!dest) return;
    if (grade === 'miss') { this.noiseBurst(dest, t, 0.08, 'lowpass', 500, 0.5); return; }
    if (kind === 0) {
      this.tone(dest, t, 170, 55, 0.22, 0.9, 'sine', 0.002);
      this.noiseBurst(dest, t, 0.05, 'lowpass', 900, 0.4);
    } else {
      this.tone(dest, t, 900, 520, 0.07, 0.35, 'triangle', 0.001);
      this.noiseBurst(dest, t, 0.09, 'highpass', 2500, 0.6);
    }
    if (grade === 'perfect') this.tone(dest, t, 1500, 1500, 0.14, 0.12, 'sine', 0.002);   // petit « ting » du parfait
    if (midi !== null) {                                       // la note de MÉLODIE de la partition : on joue le morceau
      const f = hz(midi);
      this.tone(dest, t, f, f, 0.45, grade === 'perfect' ? 0.42 : 0.3, 'triangle', 0.004);
      this.tone(dest, t, f * 2, f * 2, 0.25, 0.1, 'sine', 0.004);
    }
  }

  /** Musique du Taiko : `events` = taikomusic.backing, la première note tombe dans `delay` s. Tout est programmé d'un coup sur
   * l'horloge audio (donc sans dérive). Une phrase enchaînée s'ajoute à celle qui finit ; `taikoStop` coupe tout. */
  taikoSong(events, delay) {
    if (!this.ready) return;
    const bus = this.ctx.createGain();
    bus.gain.value = 0.5;
    bus.connect(this.sfxBus);
    this.songs.add(bus);
    const t0 = this.ctx.currentTime + delay;
    for (const e of events) {
      const t = t0 + e.t;
      if (t < this.ctx.currentTime) continue;
      const g = e.gain ?? 1;
      if (e.kind === 'tick') this.tone(bus, t, e.accent ? 1700 : 1100, e.accent ? 1700 : 1100, 0.06, 0.35, 'square', 0.001);
      else if (e.kind === 'kick') { this.tone(bus, t, 130, 45, 0.22, e.accent ? 0.85 : 0.6, 'sine', 0.002); }
      else if (e.kind === 'snare') { this.noiseBurst(bus, t, 0.12, 'highpass', 1800, 0.45 * g); this.tone(bus, t, 220, 160, 0.08, 0.2 * g, 'triangle', 0.001); }
      else if (e.kind === 'crash') { this.noiseBurst(bus, t, 1.2, 'highpass', 4000, 0.5); this.tone(bus, t, 90, 30, 0.7, 0.9, 'sine', 0.003); }
      else if (e.kind === 'hat') this.noiseBurst(bus, t, 0.04, 'highpass', 7000, e.accent ? 0.22 : 0.13);
      else if (e.kind === 'bass') this.tone(this.lowpass(bus, 600), t, hz(e.midi), hz(e.midi), e.len, 0.55, 'triangle', 0.01);
      else if (e.kind === 'pad') {
        const lp = this.lowpass(bus, 1400);
        for (const m of e.midis) this.tone(lp, t, hz(m), hz(m), e.len, 0.07, 'sawtooth', 0.08);
      }
    }
    const last = events.length ? events[events.length - 1].t : 0;
    setTimeout(() => { if (this.songs.delete(bus)) bus.disconnect(); }, (delay + last + 3) * 1000);
  }

  taikoStop() {
    for (const bus of this.songs) {
      bus.gain.setTargetAtTime(0, this.ctx.currentTime, 0.05);
      setTimeout(() => bus.disconnect(), 400);
    }
    this.songs.clear();
  }

  /**
   * Son d'ÉVÉNEMENT `name` (gamefx.js CUES, recette CUE_RECIPES) ; `pan` -1..1, `near` 0..1 (zoom : de loin, plus bas),
   * `loud` = volume relatif (1 = normal ; plus fort pour ce qui touche le joueur). Un même son au plus toutes les CUE_GAP s.
   */
  cue(name, pan = 0, near = 1, loud = 1) {
    const recipe = CUE_RECIPES[name];
    if (!recipe || !this.ready) return;
    const t = this.ctx.currentTime;
    if (t < (this.nextCue[name] ?? 0)) return;
    this.nextCue[name] = t + CUE_GAP;
    const dest = this.out(Math.min(2.5, 0.55 * loud * (CUE_GAIN[name] ?? 1)) * (0.35 + 0.65 * near), pan, CUE_VOICES);
    if (dest) recipe(this, dest, t);
  }

  /** `n` sorts lancés à l'écran. */
  spells(n, pan, near) {
    if (!n || !this.ready) return;
    const t = this.ctx.currentTime;
    if (t < this.next.spell) return;
    this.next.spell = t + 0.35 + Math.random() * 0.2;
    const dest = this.out(Math.min(0.6, 0.2 + n / 10) * (0.35 + 0.65 * near), pan);
    if (!dest) return;
    if (this.sample(dest, t, 'spell', jitter(0.08), 0.8)) return;
    this.tone(dest, t, 1400, 300, 0.35, 0.3, 'sine', 0.02);
    this.tone(dest, t + 0.02, 2100, 450, 0.3, 0.12, 'triangle', 0.02);
    this.noiseBurst(dest, t + 0.3, 0.25, 'lowpass', 1200, 0.35);   // éclat à l'arrivée
  }

  /**
   * Morts à l'écran : `counts[k]` = nombre d'unités de type k mortes depuis la dernière image. Une voix au plus
   * toutes les 0,4 à 0,7 s, celle d'un type tiré au hasard parmi les morts (cri humain, gelée, gobelin, orc…).
   */
  deaths(counts, pan, near) {
    const n = counts.reduce((a, b) => a + b, 0);
    if (!n || !this.ready) return;
    const t = this.ctx.currentTime;
    if (t < this.next.death) return;
    this.next.death = t + 0.4 + Math.random() * 0.3;
    const dest = this.out(Math.min(0.5, 0.15 + n / 20) * (0.35 + 0.65 * near), pan);
    if (!dest) return;
    let pick = Math.random() * n;
    let kind = 0;
    while (pick >= counts[kind]) pick -= counts[kind++];
    const [voice, pitch] = DEATH_VOICE[kind] ?? DEATH_VOICE[0];
    if (this.sample(dest, t, voice, pitch * jitter(0.08), 0.9)) return;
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

  /** Alerte « on m'attaque » : deux bips ; grave (bâtiment ou mine détruits, QG touché) = trois bips plus bas. */
  alert(loud) {
    const dest = this.out(0.55);
    if (!dest) return;
    const t = this.ctx.currentTime;
    const lp = this.ctx.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.value = 1800;
    lp.connect(dest);
    const f = loud ? 330 : 520;
    for (let i = 0; i < (loud ? 3 : 2); i++) this.tone(lp, t + i * 0.16, f, f * 0.96, 0.11, 0.3, 'square', 0.004);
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
