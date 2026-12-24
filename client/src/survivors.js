// Survivants au château et expérience des régiments : ce que l'interface en dit. Module PUR (test/survivors.test.mjs) ; le
// serveur décide de tout (sim.py : refill_state, form_state ; content/veterans.py).

const MIXED = 255;
const plural = (n) => (n > 1 ? 's' : '');

/** Bouton « Compléter » pour les régiments choisis. `refill` = me.refill { régiment: [combien, empêchement, niveau après] },
 *  `levels` = game.levels { régiment: [niveau, %] }. null = rien à proposer ; sinon { ids (prêts), n, ok, label, note, far }.
 *  Un régiment prêt l'emporte ; sinon on dit ce qui bloque. */
export function refillView(ids, refill, levels) {
  const all = ids.filter((i) => refill?.[i]).map((i) => [i, ...refill[i]]);
  if (!all.length) return null;
  const sum = (l) => l.reduce((a, x) => a + x[1], 0);
  const ready = all.filter((x) => x[2] === 0);
  const far = all.some((x) => x[2] === 1);
  if (ready.length) {
    const n = sum(ready);
    const drop = ready.map(([i, , , after]) => [levels?.[i]?.[0] ?? 1, after]).filter(([a, b]) => b < a)
      .sort((a, b) => (b[0] - b[1]) - (a[0] - a[1]))[0];
    return { ids: ready.map((x) => x[0]), n, ok: true, far, label: `Compléter +${n}`,
      note: drop ? `gratuit · niveau ${drop[0]} → ${drop[1]}` : `${n} survivant${plural(n)}, gratuit`, warn: Boolean(drop) };
  }
  const coming = all.filter((x) => x[2] === 3);
  if (coming.length) return { ids: [], n: sum(coming), ok: false, far: false, label: `+${sum(coming)} en route`, note: 'restez près du château', warn: false };
  return { ids: [], n: sum(all), ok: false, far, label: `Compléter +${sum(all)}`,
    note: far ? 'ramenez-le dans le cercle du château' : 'ennemis trop proches', warn: false };
}

/** Cartes « Former un régiment » du château : [{ kind, title, count, detail, tip, faces }]. `form` = me.form,
 *  `names(k, n)` = nom d'un type (pluriel si n > 1), `ability(k)` = nom de la compétence d'un type. */
export function formCards(form, names, ability) {
  return (form?.opts ?? []).map(([kind, cap, men, core]) => {
    const list = Object.entries(men).map(([k, n]) => [Number(k), n]).sort((a, b) => b[1] - a[1]);
    const n = list.reduce((a, x) => a + x[1], 0);
    const what = list.map(([k, m]) => `${m} ${names(k, m).toLowerCase()}`).join(' + ');
    const mixed = kind === MIXED;
    const keeps = mixed && core >= 0 ? ability(core) : null;
    return { kind, mixed, title: mixed ? 'Mixte' : names(kind, 2), count: `${n}/${cap}`, faces: mixed ? list.slice(0, 2).map((x) => x[0]) : [kind],
      detail: mixed || list.length > 1 ? `${what}${keeps ? ` · garde ${keeps}` : ''}` : n < cap ? 'incomplet' : 'au complet',
      tip: `Former un régiment ${mixed ? 'MIXTE' : `de ${names(kind, 2).toLowerCase()}`} avec ${what} (gratuit, niveau 1).`
        + (mixed ? ` Moral maximal 70, plus lent à pivoter. ${keeps ? `Garde la compétence « ${keeps} ».` : 'Pas de compétence : aucun type ne fait 60 % des soldats.'}` : '') };
  });
}

/** Pourquoi aucun régiment ne peut être formé maintenant ('' = c'est possible). */
export const formWhy = (form) => ['', 'Un régiment se forme déjà : attendez qu’il soit au complet.',
  'La place d’armes est occupée : déplacez le régiment qui s’y trouve.'][form?.why ?? 0];

/** Texte du niveau d'un régiment (infobulle de sa carte). `def` = hello.levels. */
export function levelTip(lv, def) {
  const [n, pct] = lv ?? [1, 0];
  const p = (v) => Math.round(100 * v * (n - 1));
  const bonus = n > 1 ? ` : +${p(def.atk)} % de dégâts, −${p(def.taken)} % de dégâts reçus, −${p(def.morale)} % de moral perdu` : '';
  return `Niveau ${n} / ${def.max}${bonus}${n < def.max ? ` · ${pct} % vers le niveau ${n + 1}` : ''}`;
}
