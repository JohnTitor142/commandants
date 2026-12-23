// Recrutement (pur, testé) : une file PAR caserne (`me.barracks` = [[bâtiment, type, file, reste à sortir, bloquée], …]).
/** Dernière recrue de ce type en file, toutes casernes confondues (celle de la file la plus longue) : { b, i } ou null. */
export function lastQueued(barracks, kind) {
  const shop = (barracks || []).filter((s) => s[1] === kind && s[2].length)
    .reduce((a, s) => (!a || s[2].length > a[2].length ? s : a), null);
  return shop && { b: shop[0], i: shop[2].length - 1 };
}

/** Ce que font les casernes d'un type : { halls, queued (en file ou en sortie), full (toutes les files pleines) }. */
export function recruitState(barracks, kind, queueMax) {
  const shops = (barracks || []).filter((s) => s[1] === kind);
  return { halls: shops.length, queued: shops.reduce((n, s) => n + s[2].length + (s[3] >= 0 ? 1 : 0), 0),
    full: shops.length > 0 && shops.every((s) => s[2].length >= queueMax) };
}
