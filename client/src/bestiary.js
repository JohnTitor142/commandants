// Bestiaire (22/12/2026) : fiches des monstres, consultables à tout moment (touche I, bouton du haut, menu). Module PUR
// (testé : test/bestiary.test.mjs). Les fiches viennent du serveur (`hello.bestiary`, stats réglées de la partie) ; un
// monstre pas encore rencontré n'est qu'une silhouette. Rencontré = vu vivant sur le champ de bataille (`game.present`)
// pendant qu'on tient un commandant. Compte : noté par le serveur ; invité : gardé dans ce navigateur.

import { fmt } from './wavehud.js';

const KEY = 'commandants.bestiary';

export function guestSeen(store = globalThis.localStorage) {
  try {
    const v = JSON.parse(store.getItem(KEY) || '[]');
    return new Set(Array.isArray(v) ? v.filter((s) => typeof s === 'string') : []);
  } catch { return new Set(); }
}
export function saveGuestSeen(seen, store = globalThis.localStorage) {
  store.setItem(KEY, JSON.stringify([...seen].sort()));
}

/** Fiches rencontrées à l'instant et encore inconnues de `seen`. */
export const discoveries = (sheets, seen, present) =>
  (sheets || []).filter((s) => present?.includes(s.kind) && !seen.has(s.id));

// Un conseil par monstre : ce que les chiffres ne disent pas
const TIPS = {
  rat: 'Seul, il ne vaut rien ; en nuée (vagues 5, 10, 15, 20), il déborde les lignes trop courtes.',
  goblin: 'Le gros de la horde. Une ligne de mêlée bien tenue suffit.',
  orc: 'Il use vos premiers rangs : concentrez les tirs sur lui.',
  bat: 'Il passe au-dessus de la ligne et s’en prend d’abord à vos tireurs. Gardez des archers à l’arrière.',
  shaman: 'À tuer en premier : tant qu’il vit, la horde autour de lui se remet de ses blessures.',
  troll: 'Ne le recevez pas avec un régiment au moral déjà bas : il le mettrait en déroute.',
  spitter: 'Fragile, mais il tire par-dessus la mêlée : chargez-le, ou tirez de plus loin que lui.',
  mother: 'Gardez des troupes fraîches pour les gelées qui sortent d’elle à sa mort.',
  jelly: 'Elle naît de la Mère-Gelée. Dispersée, elle s’élimine vite.',
  warlord: 'Son approche brise le moral : relayez les régiments qui le tiennent et criez au ralliement.',
  pavise: 'De face, son bouclier arrête les deux tiers des tirs et abrite ceux qui le suivent. Mêlée, flancs ou magie de zone : elle passe à côté du bouclier.',
  boar: 'Il gratte le sol, puis fonce tout droit à travers les rangs. Des lanciers de face l’embrochent ; une troupe lourde, un carré ou un mur l’arrêtent.',
  swamp: 'Laissé tranquille deux secondes, il se régénère : achevez-le d’une traite. Le feu l’en empêche.',
  gobsapper: 'Il ignore vos soldats et court droit au mur. Abattez-le de loin, au milieu des siens : son baril saute quand même. Un ou deux régiments de tireurs sur le mur suffisent.',
  prowler: 'Il bondit par-dessus vos rangs (160 px, toutes les 8 s) pour égorger vos tireurs. Gardez un régiment de mêlée à côté d’eux, ou postez-les sur une muraille : il ne la franchit pas.',
  orcballista: 'Elle tire de 500 px sur les murs, les tours et les régiments immobiles : écartez-vous du cercle, et envoyez la cavalerie ou un héros la détruire. Au contact, elle ne vaut rien.',
  spectre: 'Il ne vient que la nuit et traverse vos rangs en les démoralisant. Flèches et lames le touchent à peine : mages, tirs explosifs, héros et sorts. Une muraille l’arrête, une palissade non.',
  darkknight: 'Ils avancent par blocs de 12, protégés de face. Fixez-les avec une ligne solide et chargez-les de flanc ou de dos ; réduit à 5, un bloc n’a plus de protection.',
  warg: 'Il arrive bien avant le reste de la horde : la ligne doit être en place.',
  spider: 'Elle tombe vite mais mord fort : abattez-la avant le contact.',
  nest: 'Envoyez-y deux ou trois régiments, tireurs compris, pendant que le reste tient la ligne : clic droit dessus.',
  queen: 'Elle sort d’un nid laissé debout : le raser à temps évite de la rencontrer.',
  colossus: 'Tenez-le de face avec un régiment solide, envoyez-en un autre dans son dos. Son poing planté dans le sol, c’est le moment.',
  lich: 'Un détachement ou des héros vont briser ses reliquaires pendant que la ligne le tient au corps à corps : collé à lui, on ne craint pas sa faux. Marqué, éloignez-vous de vos voisins.',
  phylactery: 'Clic droit dessus avec des régiments pour le briser. Il tombe en poussière si son roi meurt.',
  risen: 'Relevé par le Roi-liche à partir de n’importe quel corps, soldats compris. Lui ne laisse pas de cadavre.',
  dragon: 'La traînée de feu suit vos rangs : avancez ou reculez, puis laissez le sol brûler. Une armée sans tireurs ne peut rien contre lui pendant la moitié du combat.',
  sandworm: 'Suivez la bosse de terre et écartez vos tireurs quand le cercle s’affiche, puis frappez : il reste dehors 14 s. Sur un plateau, ils sont à l’abri.',
};

const SHAPES = { circle: 'cercle', ring: 'anneau : restez au centre ou au large', line: 'ligne', cone: 'cône devant lui' };
/** Attaque annoncée d'un boss, en clair : « Ruée (ligne, il fonce ; 4 s pour s’écarter) ». */
const attackText = (a) => `${a.name} (${a.when ? `${a.when} : ` : ''}${SHAPES[a.shape] ?? a.shape}${a.dash ? ', il fonce dessus' : ''}${
  a.chase ? ' qui suit un régiment' : ''}${a.burrow ? ' sous votre plus gros régiment de tireurs' : ''}${a.count > 1 ? ` sur ${a.count} régiments différents` : ''} ; ${num(a.warn)} s pour s’écarter${
  a.stuck ? `, puis il reste coincé ${num(a.stuck)} s` : ''})`;

const num = (v) => String(v).replace('.', ',');

/** Particularités d'un monstre, tirées de sa fiche : [{ icon, text }]. names = noms des types au pluriel. */
export function traits(s, names = []) {
  const out = [];
  if (s.boss) out.push({ icon: '♛', text: 'Boss : jamais soigné, insensible au recul' });
  if (s.body) {
    out.push({ icon: '◈', weak: true, text: `Dos fragile : dégâts × ${num(s.body.back)} par derrière, × ${num(s.body.front)} de face (il se tourne lentement)` });
    if (s.body.siege > 1) out.push({ icon: '⌂', text: `Démolisseur : × ${num(s.body.siege)} dégâts contre les bâtiments` });
  }
  if ((s.attacks || []).some((a) => a.when)) {
    out.push({ icon: '▲', text: 'Vole 20 s : hors d’atteinte de la mêlée, il lâche des traînées de feu' });
    out.push({ icon: '◈', weak: true, text: 'Puis se pose 25 s : il reçoit × 1,3 dégâts' });
    out.push({ icon: '✸', text: 'Sous 50 % de PV, il entre en fureur : vols plus courts (14 s), deux traînées qui se croisent' });
  }
  if (s.shield) {
    out.push({ icon: '◈', weak: true, text: `Protégé par ses reliquaires : dégâts reçus ${s.shield.map((v, n) => `× ${num(v)} (${n})`).reverse().join(', ')} selon le nombre debout` });
    out.push({ icon: '☠', text: 'Relève les morts autour de lui toutes les 12 s, vos soldats compris' });
  }
  if ((s.attacks || []).some((a) => a.burrow)) {
    out.push({ icon: '▼', text: 'Avance sous terre, intouchable ; dehors, il ne bouge plus' });
    out.push({ icon: '◈', weak: true, text: 'La roche l’arrête : il ne sort ni sur un plateau, ni sous un bâtiment' });
  }
  if (s.fly) out.push({ icon: '➶', text: 'Vole au-dessus des lignes et des obstacles ; la mêlée ne le touche que s’il l’attaque' });
  if (s.reach >= 100) out.push({ icon: '➹', text: `Attaque à distance (${s.reach} px)` });
  if (s.splash) out.push({ icon: '✸', text: `Coups de zone : blesse aussi les soldats à moins de ${s.splash} px de sa cible` });
  if (s.morale) out.push({ icon: '⚑', text: `Terrifiant : −${num(s.morale)} de moral par seconde au régiment qu’il frappe` });
  if (s.heal) out.push({ icon: '✚', text: `Soigne les monstres proches de ${num(Math.round(s.heal * 1000) / 10)} % de leurs PV par seconde` });
  if (s.splits) out.push({ icon: '❖', text: `À sa mort, se divise en ${s.splits[1]} ${(names[s.splits[0]] ?? 'monstres').toLowerCase()}` });
  for (const a of s.attacks || []) out.push({ icon: '⚠', text: `Annoncée au sol : ${attackText(a)}` });
  if (s.weak?.length) {
    out.push({ icon: '⚔', weak: true, text: `Craint : ${[...s.weak].sort((a, b) => b[1] - a[1])
      .map(([k, m]) => `${names[k] ?? '?'} (dégâts × ${num(m)})`).join(', ')}` });
  }
  return out;
}

/** Lignes de chiffres d'une fiche ; `part` = longueur de la barre (0..1) face au plus fort du bestiaire, en racine
 *  cubique : un rat reste visible à côté d'un boss cent fois plus solide. */
export function statRows(s, sheets) {
  const rows = [['hp', 'Points de vie'], ['dps', 'Dégâts par seconde'], ['speed', 'Vitesse (px/s)'], ['reach', 'Portée (px)'],
    ['hq', 'Dégâts au QG'], ['gold', 'Or rapporté'], ['xp', 'XP du héros']];
  return rows.map(([key, label]) => {
    const max = Math.max(...sheets.map((o) => o[key]), 1e-9);
    return { label, value: s[key] >= 1000 ? fmt(s[key]) : num(s[key]), part: Math.cbrt(s[key] / max) };
  });
}

/** Le panneau : grille des monstres à gauche, fiche du monstre choisi à droite. */
export function bestiaryHtml(sheets, seen, picked, { icon, names, plural, key = '' }) {
  const known = sheets.filter((s) => seen.has(s.id)).length;
  const s = sheets.find((o) => o.id === picked) ?? sheets.find((o) => seen.has(o.id)) ?? sheets[0];
  const tiles = sheets.map((o) => {
    const ok = seen.has(o.id);
    return `<button class="mobtile${ok ? '' : ' unknown'}${o === s ? ' on' : ''}${o.boss && ok ? ' boss' : ''}" data-mob="${o.id}">
      <img src="${icon(o.kind)}" alt=""><span>${ok ? names[o.kind] : '???'}</span></button>`;
  }).join('');
  let sheet = '';
  if (s && !seen.has(s.id)) {
    sheet = `<img class="big unknown" src="${icon(s.kind)}" alt=""><h3>???</h3>
      <p class="small">Vous n’avez pas encore rencontré ce monstre. Sa fiche s’ouvrira quand il apparaîtra sur le champ de bataille.</p>`;
  } else if (s) {
    sheet = `<div class="top"><img class="big" src="${icon(s.kind)}" alt=""><div><h3>${names[s.kind]}</h3><p>${TIPS[s.id] ?? ''}</p></div></div>
      <div class="rows">${statRows(s, sheets).map((r) => `<span>${r.label}</span><div class="bar"><i style="width:${
    (100 * r.part).toFixed(0)}%"></i></div><b>${r.value}</b>`).join('')}</div>
      <ul>${traits(s, plural).map((t) => `<li class="${t.weak ? 'weak' : ''}"><i>${t.icon}</i>${t.text}</li>`).join('')}</ul>`;
  }
  return `<div class="head"><b>Bestiaire</b><span class="small">${known} / ${sheets.length} rencontrés</span>
    <button class="close" title="Fermer (Échap${key ? ` ou ${key}` : ''})">✕</button></div>
    <div class="cols"><div class="tiles">${tiles}</div><div class="sheet">${sheet}</div></div>`;
}
export const TIP_IDS = Object.keys(TIPS);
