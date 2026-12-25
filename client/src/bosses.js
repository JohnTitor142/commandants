// Barres de vie des boss (message `game.bosses` = [[type, % de PV, 1 s'il est sous terre], ...]) : texte HTML sous le compteur de vague, et
// annonce du boss qui arrive, pendant la pause (tirée de `game.incoming`).
import { DRAGON, phaseNote } from './ashdragon.js';
import { barNote, LICH } from './lich.js';

/** `final` = types de boss à tuer pour gagner (dernière vague : `game.final`). */
export function bossBars(bosses, names, final = [], lich = [], dragon = [], endless = false) {
  if (!bosses?.length) return '';
  return bosses.map(([kind, pct, under]) => `<div class="boss">${names[kind] ?? 'Boss'} · ${pct} %${under ? ' · sous terre, intouchable' : ''}${kind === LICH ? barNote(lich) : ''}${kind === DRAGON ? phaseNote(dragon) : ''}${final.includes(kind) ? ` <b>· à tuer pour ${endless ? 'finir la vague' : 'gagner'}</b>` : ''}
    <div class="bar"><i style="width:${Math.max(0, Math.min(100, pct))}%;background:#ef4444"></i></div></div>`).join('');
}

/** Un conseil par boss, en une phrase. */
export const HINTS = {
  16: 'Gardez des troupes fraîches : en mourant, elle se divise en 8 gelées.',
  18: 'Il fonce sur la ligne rouge : écartez le régiment qu’elle traverse.',
  80: 'Tireurs et tours quand il vole ; quand il se pose, la mêlée sur ses flancs, ni devant ni derrière.',
  77: 'Envoyez un détachement briser ses trois reliquaires : chacun debout le rend plus solide.',
  76: 'Il sort sous vos tireurs : écartez-les du cercle, ou postez-les sur un plateau.',
  75: 'Contournez-le : de face il encaisse, son dos est fragile.',
};

/** Boss de la prochaine vague, dans l'ordre d'arrivée : [[type, nombre], …]. */
export function comingBosses(incoming) {
  const n = new Map();
  for (const s of incoming ?? []) for (const [k, c] of s.n) if (HINTS[k]) n.set(k, (n.get(k) ?? 0) + c);
  return [...n];
}

/** Annonce pendant la pause : portrait (silhouette tant qu'on ne l'a jamais rencontré), nom, conseil. */
export function bossNotice(g, { icon, names, known }) {
  if (g.phase !== 'pause') return '';
  const last = !g.endless && g.wave + 1 === g.waves;
  return comingBosses(g.incoming).map(([k, n]) => `<div class="bossnext"><img class="${known(k) ? '' : 'unknown'}" src="${icon(k)}" alt="">
    <div><b>${last ? 'Boss final' : 'Boss'} : ${names[k]}${n > 1 ? ` × ${n}` : ''}</b><span>${HINTS[k]}</span></div></div>`).join('');
}
