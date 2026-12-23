// Recrutement (pur, testé) : une file PAR caserne (`me.barracks` = [[bâtiment, modèle, file de types, reste à sortir,
// bloquée, type qui sort (-1)], …] ; seulement les casernes terminées). Le niveau de chacune est dans `buildings`.
import { hallFor } from './buildings.js';

/** Dernier régiment de ce type en file, toutes casernes confondues (la file la plus longue d'abord) : { b, i } ou null. */
export function lastQueued(barracks, kind) {
  const shop = (barracks || []).filter((s) => s[2].includes(kind))
    .reduce((a, s) => (!a || s[2].length > a[2].length ? s : a), null);
  return shop && { b: shop[0], i: shop[2].lastIndexOf(kind) };
}

/** Recrutement d'un type : { halls (casernes qui le forment), queued (en file ou en sortie), full (toutes les files
 * pleines), low (caserne du bon modèle, mais d'un niveau trop bas), rising (l'amélioration qui le débloque est en cours),
 * need: { hall, tier } }. */
export function recruitState(barracks, buildings, halls, kind, queueMax) {
  const need = hallFor(halls, kind);
  const at = new Map((buildings || []).map((b) => [b.id, b]));
  const all = barracks || [];
  const model = all.filter((s) => s[1] === need?.hall);
  const shops = model.filter((s) => at.get(s[0])?.tier >= need.tier);
  return { need, halls: shops.length, low: model.length > 0 && !shops.length,
    rising: !shops.length && model.some((s) => at.get(s[0])?.up >= 0 && at.get(s[0]).tier + 1 >= need.tier),
    queued: all.reduce((n, s) => n + s[2].filter((k) => k === kind).length + (s[3] >= 0 && s[5] === kind ? 1 : 0), 0),
    full: shops.length > 0 && shops.every((s) => s[2].length >= queueMax) };
}
