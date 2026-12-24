// Musique du Taiko, calée sur le tempo envoyé par le serveur. Logique PURE (testée : test/taiko.test.mjs) : on décrit la musique en
// événements datés ; audio.js (`Sound.taikoSong`) les synthétise. Chaque sort a sa mélodie ; la TRANSE ajoute des
// instruments (on l'entend monter) ; le solo libre a l'orchestre complet, puis un roulement qui enfle jusqu'au coup final.

// mode -> basse et accord (notes MIDI), mélodie (une note par note de la phrase : on joue l'air en frappant juste)
export const SONGS = {
  damage: { bass: [45], chords: [[57, 60, 64]], melody: [69, 72, 76, 81, 79, 76] },
  gold: { bass: [36], chords: [[60, 64, 67]], melody: [72, 76, 79, 84, 79, 76] },
  morale: { bass: [38], chords: [[62, 66, 69]], melody: [74, 78, 81, 86, 81, 78] },
  solo: { bass: [40, 36, 38, 40], chords: [[64, 67, 71], [60, 64, 67], [62, 66, 69], [64, 67, 71]], melody: [64, 67, 69, 71, 74, 76, 79, 81] },
};

export const hz = (midi) => 440 * 2 ** ((midi - 69) / 12);

/** Note jouée par une frappe : la i-ème de l'air ; dans le solo, J reste grave, K répond à l'octave, et l'air monte. */
export function melodyNote(mode, i, kind = 0) {
  const m = (SONGS[mode] ?? SONGS.damage).melody;
  return mode === 'solo' ? m[Math.min(i, 11) % m.length] - 12 + 12 * kind : m[i % m.length];
}

/** Accompagnement : liste d'événements { t (s, 0 = 1re note ; négatif = décompte), kind, midi?, midis?, len?, accent?, gain? } triés par
 * date. `ticks` = temps de décompte (0 : phrase enchaînée) ; `trance` 0-4 = instruments ; `roll` = s de roulement final. */
export function backing(mode, bpm, beats, { ticks = 2, trance = 0, roll = 0 } = {}) {
  const song = SONGS[mode] ?? SONGS.damage;
  const beat = 60 / bpm;
  const full = mode === 'solo' ? 4 : trance;
  const ev = [];
  for (let b = -ticks; b < 0; b++) ev.push({ t: b * beat, kind: 'tick', accent: b === -ticks });
  for (let b = 0; b < beats; b++) {
    const bar = Math.floor(b / 4) % song.bass.length;
    ev.push({ t: b * beat, kind: 'kick', accent: b % 4 === 0 });
    if (full >= 1) for (let h = 0; h < 2; h++) ev.push({ t: (b + h / 2) * beat, kind: 'hat', accent: h === 0 });
    if (full >= 2 && b % 2 === 0) ev.push({ t: b * beat, kind: 'bass', midi: song.bass[bar] + (b % 4 === 2 ? 7 : 0), len: beat * 0.9 });
    if (full >= 3 && b % 4 === 0) ev.push({ t: b * beat, kind: 'pad', midis: song.chords[bar], len: Math.min(4, beats - b) * beat });
    if (full >= 4 && b % 2 === 1) ev.push({ t: b * beat, kind: 'snare' });
  }
  if (roll) {
    const end = beats * beat + roll, step = beat / 4;
    for (let t = beats * beat, i = 0; t < end - 1e-6; t += step, i++) ev.push({ t, kind: 'snare', gain: 0.25 + 0.75 * ((t - beats * beat) / roll) });
    ev.push({ t: beats * beat, kind: 'pad', midis: song.chords[0].map((m) => m + 5), len: roll });
    ev.push({ t: end, kind: 'crash' });
  }
  return ev.sort((a, b) => a.t - b.t);
}
