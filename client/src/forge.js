// Forge du mode « Continuer » (règles : server/app/content/forge.py) : panneau des améliorations sans fin. Module PUR
// (testé : test/forge.test.mjs). hello.forge = [{id, name, desc}] ; me.forge = [[rang, prix d'un rang, prix de cinq, effets,
// effets au rang suivant]], ou null tant que la partie n'est pas continuée.
import { iconUrl, tintOf } from './icons.js';

export const FORGE_ICON = { arms: 'relic_blade', armor: 'shield_wall', discipline: 'discourse', works: 'tower', supply: 'chest' };
/** Ce que chaque effet change, dans l'ordre où le serveur les envoie. */
const WHAT = {
  arms: ['dégâts'], armor: ['dégâts reçus'], discipline: ['moral perdu', 'soins reçus'],
  works: ['dégâts des tours', 'dégâts reçus par les murs et bâtiments'], supply: ['or des ouvriers', 'temps de sortie des régiments'],
};

/** x 1,276 -> « +28 % » ; x 0,86 -> « -14 % ». */
export const percent = (x) => { const p = Math.round((x - 1) * 100); return `${p < 0 ? '-' : '+'}${Math.abs(p)}\u00a0%`; };
export const gold = (n) => String(Math.round(n)).replace(/\B(?=(\d{3})+$)/g, '\u202f');

/** Mes Armes et mes Armures suivent-elles les monstres (`endless` = {hp, dps}) ? '' pour les autres améliorations. */
export function pace(id, effects, endless) {
  if (!endless || (id !== 'arms' && id !== 'armor')) return '';
  const ok = id === 'arms' ? effects[0] >= endless.hp - 0.005 : effects[0] * endless.dps <= 1.005;
  const them = id === 'arms' ? `PV des monstres ${percent(endless.hp)}` : `dégâts des monstres ${percent(endless.dps)}`;
  return `<em class="${ok ? 'ok' : 'late'}">${ok ? '✔ vous suivez' : '⚠ en retard'} : ${them}</em>`;
}

/** Nombre d'améliorations que je peux payer tout de suite (badge du bouton). */
export const affordable = (st, purse) => (st ?? []).filter(([, one]) => purse >= one).length;

/** Contenu du panneau. `line` : la force des monstres, en clair (endless.js strength). */
export function forgeHtml(cat, st, purse, endless, line) {
  const rows = cat.map(({ id, name, desc }, i) => {
    const [rank, one, five, now, next] = st[i];
    const icon = FORGE_ICON[id];
    const effect = WHAT[id].map((w, k) => `<span>${w} <b>${percent(now[k])}</b> → ${percent(next[k])}</span>`).join('');
    const buy = (n, cost) => `<button data-forge="${id}" data-n="${n}" ${purse < cost ? 'disabled' : ''}
      title="${purse < cost ? 'Pas assez d’or' : `${n} rang${n > 1 ? 's' : ''} de plus`}">+${n}<b>${gold(cost)}</b></button>`;
    return `<li title="${desc}"><i style="background-image:${iconUrl(icon)};background-color:${tintOf(icon)}"></i>
      <div><h4>${name} <u>rang ${rank}</u></h4>${effect}${pace(id, now, endless)}</div><p>${buy(1, one)}${buy(5, five)}</p></li>`;
  });
  return `<h3>Forge</h3><small>Sans dernier rang, effet immédiat, pour vous seul. ${line}.</small><ul>${rows.join('')}</ul>`;
}
