// Musique du Taiko : chaque partie de tambour (5 s, 8 notes au plus) se joue SUR une vraie petite musique, calée sur le
// tempo envoyé par le serveur. Logique PURE (testée : test/taikomusic.test.mjs) : on décrit la musique en événements
// datés ; audio.js (`Sound.taikoSong`) les synthétise. Le serveur ne sait rien de la musique : il ne choisit que les
// instants des notes, tous sur les demi-temps du tempo.

// mode -> tonalité : basse et accord de chaque mesure (notes MIDI), gamme de la mélodie (une note par note de la
// partition : on joue la mélodie en frappant juste), accentuation de la batterie.
export const SONGS = {
  damage: { bass: [45, 41, 43], chords: [[57, 60, 64], [53, 57, 60], [55, 59, 62]], melody: [69, 72, 76, 72, 69, 67, 64, 69], drive: 'march' },
  gold: { bass: [36, 43, 41], chords: [[60, 64, 67], [59, 62, 67], [57, 60, 65]], melody: [72, 76, 79, 76, 72, 74, 79, 84], drive: 'bounce' },
  morale: { bass: [38, 45, 43], chords: [[62, 66, 69], [61, 64, 69], [59, 62, 67]], melody: [74, 78, 81, 78, 74, 76, 81, 86], drive: 'hymn' },
  ultimate: { bass: [40, 36, 38], chords: [[64, 67, 71], [60, 64, 67], [62, 66, 69]], melody: [76, 79, 83, 79, 76, 81, 83, 88], drive: 'gallop' },
};

export const hz = (midi) => 440 * 2 ** ((midi - 69) / 12);

/** Note de mélodie de la i-ème note de la partition. */
export function melodyNote(mode, i) {
  const m = (SONGS[mode] ?? SONGS.damage).melody;
  return m[i % m.length];
}

/** Musique d'accompagnement : liste d'événements { t (s, 0 = 1re note ; négatif = décompte), kind, midi?, len?, accent? }
 * triés par date. 4 tics de décompte, puis `beats` temps de batterie, basse et accords. */
export function backing(mode, bpm, beats) {
  const song = SONGS[mode] ?? SONGS.damage;
  const beat = 60 / bpm;
  const ev = [];
  for (let b = -4; b < 0; b++) ev.push({ t: b * beat, kind: 'tick', accent: b === -4 });
  for (let b = 0; b < beats; b++) {
    const bar = Math.floor(b / 4) % song.bass.length;
    const inBar = b % 4;
    ev.push({ t: b * beat, kind: 'kick', accent: inBar === 0 });
    if (inBar % 2 === 1) ev.push({ t: b * beat, kind: 'snare' });
    for (let h = 0; h < 2; h++) ev.push({ t: (b + h / 2) * beat, kind: 'hat', accent: h === 0 });
    if (song.drive === 'gallop' || song.drive === 'bounce') ev.push({ t: (b + 0.75) * beat, kind: 'hat' });
    if (inBar === 0) {
      ev.push({ t: b * beat, kind: 'pad', midis: song.chords[bar], len: Math.min(4, beats - b) * beat });
    }
    if (inBar === 0 || inBar === 2 || song.drive === 'gallop') {
      ev.push({ t: b * beat, kind: 'bass', midi: song.bass[bar] + (inBar === 2 ? 7 : 0), len: beat * 0.9 });
    }
  }
  return ev.sort((a, b) => a.t - b.t);
}
