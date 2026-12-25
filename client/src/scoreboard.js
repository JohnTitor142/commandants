// Tableau des scores (24/12/2026 ; relevés : server/app/content/scores.py, message `scores` une fois par seconde).
// Module PUR (testé : test/scoreboard.test.mjs) : calculs et HTML ; main.js l'affiche (Tab maintenu, ou bouton « Scores »).

export const RATE_WINDOW = 10;       // s : fenêtre du « dégâts par seconde »
const TROOPS_SHOWN = 8;

const NB = '\u202f';                  // espace fine insécable
/** 950 -> 950 ; 12 345 -> 12,3 k ; 2 500 000 -> 2,5 M ; 0 -> tiret. */
export function short(n) {
  const v = Math.round(n);
  if (!v) return '–';
  if (v < 10000) return String(v).replace(/\B(?=(\d{3})+$)/g, NB);
  const [d, u] = v < 999950 ? [1000, 'k'] : [1e6, 'M'];
  return `${(v / d).toFixed(v / d < 100 ? 1 : 0).replace('.', ',').replace(/,0$/, '')}${NB}${u}`;
}
export const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

/** Garde de quoi mesurer les dégâts par seconde ; une partie neuve (le temps recule) repart de zéro. */
export function remember(history, msg) {
  const kept = history.length && msg.time < history.at(-1).time ? [] : history.filter((h) => msg.time - h.time <= RATE_WINDOW);
  return [...kept, { time: msg.time, dmg: msg.rows.map((r) => r.dmg) }];
}
/** Dégâts par seconde de ce commandant sur les dernières secondes. */
export function rate(history, owner) {
  const [a, b] = [history[0], history.at(-1)];
  return a && b.time > a.time ? Math.max(0, (b.dmg[owner] - a.dmg[owner]) / (b.time - a.time)) : 0;
}

// Colonnes des commandants : [clé, titre, explication]. `best` = le plus grand est mis en or.
export const COLS = [
  ['kills', 'Tués', 'Monstres tués ; un monstre frappé par plusieurs est partagé selon les dégâts de chacun', true],
  ['dmg', 'Dégâts', 'Points de vie retirés aux monstres', true],
  ['rate', 'Dégâts/s', `Sur les ${RATE_WINDOW} dernières secondes`, true],
  ['taken', 'Encaissés', 'Dégâts reçus par ses soldats et son héros', true],
  ['heal', 'Soins', 'Points de vie rendus par ses sorts et ses troupes', true],
  ['lost', 'Pertes', 'Soldats morts', false],
  ['routs', 'Déroutes', 'Régiments débandés', false],
  ['saves', 'Sauvetages', 'Régiments chancelants sauvés', true],
  ['gold', 'Or gagné', 'Monstres, récolte et revenus', true],
  ['army', 'Armée', 'Soldats en vie en ce moment', true],
];
/** Qui a le plus dans cette colonne (null si personne n'a rien, ou en cas d'égalité). */
export function leader(rows, key) {
  const top = Math.max(...rows.map((r) => r[key]));
  const who = rows.filter((r) => r[key] === top);
  return top > 0 && who.length === 1 ? who[0].owner : null;
}

// Colonnes des troupes : position dans une ligne `units` du serveur
export const SORTS = { kills: [1, 'Tués'], dmg: [2, 'Dégâts'], taken: [3, 'Encaissés'], heal: [4, 'Soins'], lost: [5, 'Morts'] };
/** Classement des troupes : [{owner, kind, v: [tués, dégâts, encaissés, soins, morts]}], tout le monde ou un commandant. */
export function ranking(rows, sort = 'kills', owner = null) {
  const i = SORTS[sort][0];
  return rows.filter((r) => owner === null || r.owner === owner)
    .flatMap((r) => r.units.map((u) => ({ owner: r.owner, kind: u[0], v: u.slice(1) })))
    .filter((t) => t.v[i - 1] > 0)
    .sort((a, b) => b.v[i - 1] - a.v[i - 1] || b.v[1] - a.v[1]);
}

/** Distinctions de fin de partie : [{title, owner, text}], une par exploit, jamais pour une valeur nulle. */
export function honours(rows, name) {
  const out = [];
  const best = ranking(rows, 'kills')[0];
  if (best) out.push({ title: 'Troupe la plus meurtrière', owner: best.owner, text: `${name(best.kind)} : ${short(best.v[0])} tués` });
  for (const [key, title, unit] of [['dmg', 'Plus gros dégâts', 'points de vie retirés'], ['taken', 'Rempart', 'dégâts encaissés'],
    ['heal', 'Soigneur', 'points de vie rendus'], ['saves', 'Sauveur', 'régiments sauvés'], ['gold', 'Trésorier', 'or gagnés'], ['given', 'Mécène', 'or donnés']]) {
    const o = leader(rows, key);
    if (o !== null) out.push({ title, owner: o, text: `${short(rows.find((r) => r.owner === o)[key])} ${unit}` });
  }
  return out;
}

/** Le panneau entier. ui = { who(o) -> {name, color}, faction(o), hero(o) -> image, name(kind), icon(kind, owner), me,
 * history, sort, only (commandant choisi ou null), end (HTML de fin de partie ou ''), hint } */
export function boardHtml(msg, ui) {
  const rows = msg.rows.map((r) => ({ ...r, rate: rate(ui.history, r.owner) }));
  const top = Object.fromEntries(COLS.map(([k, , , best]) => [k, best ? leader(rows, k) : null]));
  const total = Math.max(1, rows.reduce((s, r) => s + r.dmg, 0));
  const line = (r) => {
    const w = ui.who(r.owner);
    const share = Math.round((100 * r.dmg) / total);
    return `<tr data-owner="${r.owner}" class="${r.owner === ui.me ? 'me' : ''} ${ui.only === r.owner ? 'on' : ''}" style="--c:${w.color}">
      <th><button title="Ne montrer que ses troupes"><img src="${ui.hero(r.owner)}" alt=""><span><b>${w.name}</b><small>${ui.faction(r.owner)} · héros niv. ${r.level}</small></span></button></th>
      ${COLS.map(([k]) => `<td class="${top[k] === r.owner ? 'best' : ''}">${k === 'army' ? r.army : short(r[k])}${k === 'dmg'
    ? `<i class="bar" title="${share} % des dégâts de l'équipe"><u style="width:${share}%"></u></i>` : ''}${k === 'gold' && r.given ? `<small>dont ${short(r.given)} donnés</small>` : ''}</td>`).join('')}</tr>`;
  };
  const list = ranking(rows, ui.sort, ui.only);
  const at = SORTS[ui.sort][0] - 1;
  const max = list[0]?.v[at] || 1;
  const troop = (t, i) => `<tr style="--c:${ui.who(t.owner).color}"><td class="n">${i + 1}</td>
    <th><img src="${ui.icon(t.kind, t.owner)}" alt=""><span>${ui.name(t.kind, t.owner)}</span><small>${ui.who(t.owner).name}</small></th>
    <td class="wide"><i class="bar"><u style="width:${((100 * t.v[at]) / max).toFixed(1)}%"></u></i></td>
    ${t.v.map((v, j) => `<td class="${j === at ? 'best' : ''}">${short(v)}</td>`).join('')}</tr>`;
  const gifts = ui.end ? honours(rows, (k) => ui.name(k)) : [];
  return `<header>${ui.end || '<h2>Scores</h2>'}<span>${msg.wave ? `Vague ${msg.wave}` : 'Avant la vague 1'} · ${clock(msg.time)}</span><em>${ui.hint}</em><button data-close>Fermer</button></header>${ui.note ? `<p class="note">${ui.note}</p>` : ''}
    ${gifts.length ? `<ul class="honours">${gifts.map((h) => `<li style="--c:${ui.who(h.owner).color}"><small>${h.title}</small><b>${ui.who(h.owner).name}</b><span>${h.text}</span></li>`).join('')}</ul>` : ''}
    <table class="players"><thead><tr><th>Commandant</th>${COLS.map(([, t, tip]) => `<th title="${tip}">${t}</th>`).join('')}</tr></thead>
      <tbody>${rows.map(line).join('')}</tbody></table>
    <h3>${ui.only === null ? 'Troupes de toute l’équipe' : `Troupes de ${ui.who(ui.only).name}`}${ui.only === null ? '' : ' <button data-all>Voir toute l’équipe</button>'}</h3>
    ${list.length ? `<table class="ranks"><thead><tr><th></th><th>Troupe</th><th></th>${Object.entries(SORTS).map(([k, [, t]]) =>
    `<th><button data-sort="${k}" aria-pressed="${k === ui.sort}" title="Classer par : ${t.toLowerCase()}">${t}</button></th>`).join('')}</tr></thead>
      <tbody>${list.slice(0, TROOPS_SHOWN).map(troop).join('')}</tbody></table>` : '<p>Personne n’a encore rien à montrer dans cette colonne.</p>'}`;
}
