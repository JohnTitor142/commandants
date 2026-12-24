// Augmentations (24/12/2026 ; règles : server/app/content/augments.py) : choix d'une carte personnelle et vote pour une
// carte commune pendant certaines pauses, et liste des cartes acquises. Module PUR (testé : test/augments.test.mjs) : il
// fabrique du HTML ; main.js le pose à l'écran.
import { iconUrl, tintOf } from './icons.js';

/** Icône de chaque carte (icons.js : dessins des compétences qui lui ressemblent). */
export const CARD_ICON = {
  steel: 'blade_dance', eagle: 'precision', shock: 'gallop', last: 'war_cry', veteran: 'bulwark', banner: 'discourse',
  picks: 'pickaxe', hunt: 'bloodletting', levy: 'drumroll', mason: 'workshop', twin: 'tower', chest: 'chest',
  mind: 'overload', presence: 'rally', savior: 'prayer', breath: 'helior_shine', giant: 'smash', return: 'leap',
  holy: 'palisade', brothers: 'shield_wall', vigil: 'dracula_night', rush: 'nuggets', hot: 'howl', bounty: 'headshot',
  line: 'pikes', pact: 'dracula_bats',
};
export const FAMILY = { army: 'Armée', eco: 'Économie', hero: 'Héros', team: 'Commune' };

const card = (id, cat, inner = '', attrs = '') => {
  const c = cat[id];
  const icon = CARD_ICON[id];
  return `<button class="aug f-${c.family}" ${attrs}><i style="background-image:${iconUrl(icon)};background-color:${tintOf(icon)}"></i>
    <em>${FAMILY[c.family]}</em><b>${c.name}</b><span>${c.desc}</span>${c.price ? `<u>En échange : ${c.price}.</u>` : ''}${inner}</button>`;
};

/** Le choix est-il ouvert pour moi ? (une carte à prendre, ou un vote en cours) */
export const draftOpen = (augs, offer) => !!augs?.vote || !!offer?.length;

/** Reste-t-il quelque chose à faire de MON côté : 'pick' (ma carte), 'vote', ou null (j'ai fini). */
export function todo(augs, offer, me) {
  if (offer?.length) return 'pick';
  return augs?.vote && !(me in augs.vote.votes) ? 'vote' : null;
}

/** Panneau de choix. who(o) = { name, color }. Le compte à rebours est écrit à part (sinon les boutons seraient recréés). */
export function draftHtml(augs, offer, me, cat, who) {
  const step = todo(augs, offer, me);
  const mineId = (augs.own[me] ?? []).at(-1);
  const own = offer?.length
    ? `<h3><b>1</b> Choisissez votre carte</h3><div class="cards">${offer.map((id) => card(id, cat, '', `data-pick="${id}"`)).join('')}</div>`
    : mineId ? `<p class="got">✔ Votre carte : <b>${cat[mineId].name}</b></p>` : '';
  let team = '';
  if (augs.vote) {
    const { cards, votes, wait } = augs.vote;
    const mates = Object.keys(votes).length + wait.length > 1;
    team = `<h3><b>2</b> ${mates ? 'Votez pour la carte de toute l’équipe' : 'Choisissez la carte de toute l’équipe'}</h3><div class="cards">${cards.map((id) => {
      const by = Object.keys(votes).filter((o) => votes[o] === id).map((o) =>
        `<s style="background:${who(o).color}" title="${who(o).name}"></s>`).join('');
      return card(id, cat, `<div class="votes">${by}</div>`, `data-vote="${id}" ${votes[me] === id ? 'aria-pressed="true"' : ''}`);
    }).join('')}</div>`;
    if (!step && wait.length) team += `<p class="wait">En attente de ${wait.map((o) => `<b style="color:${who(o).color}">${who(o).name}</b>`).join(', ')}</p>`;
  }
  return own + team;
}

/** Résultat du vote (message `augment`, owner -1). */
export function resultHtml(msg, cat) {
  const n = Object.values(msg.votes ?? {}).filter((id) => id === msg.id).length;
  const total = Object.keys(msg.votes ?? {}).length;
  const how = total > 1 ? `${n} voix sur ${total}` : total ? '' : 'tirée au sort : personne n’a voté';
  return `<h3>Carte de toute l’équipe${how ? ` · ${how}` : ''}</h3><div class="cards">${card(msg.id, cat, '', 'disabled')}</div>`;
}

export const countOwned = (augs, me) => (augs?.team.length ?? 0) + (augs?.own[me]?.length ?? 0);

/** Cartes acquises : communes, les miennes, puis celles des autres. */
export function ownedHtml(augs, me, cat, who) {
  const row = (id) => {
    const c = cat[id];
    return `<li><i style="background-image:${iconUrl(CARD_ICON[id])};background-color:${tintOf(CARD_ICON[id])}"></i><div><b>${c.name}</b><small>${c.desc}${c.price ? ` En échange : ${c.price}.` : ''}</small></div></li>`;
  };
  const block = (title, ids) => (ids?.length ? `<h3>${title}</h3><ul>${ids.map(row).join('')}</ul>` : '');
  const others = augs.own.map((ids, o) => [o, ids]).filter(([o]) => o !== me)
    .map(([o, ids]) => block(`<span style="color:${who(o).color}">${who(o).name}</span>`, ids)).join('');
  return block('Toute l’équipe', augs.team) + block('Les vôtres', augs.own[me]) + others
    || '<p>Aucune carte pour l’instant : on en choisit après les vagues 3, 6, 9…</p>';
}

/** Applique à `info` (message hello) les prix, temps et plafond changés par les cartes, à partir des valeurs d'origine
 *  gardées dans `info.base0`. Renvoie true si quelque chose a changé. */
export function applyMods(info, mods) {
  const key = JSON.stringify(mods ?? {});
  if (!mods || info.modsKey === key) return false;
  const first = info.modsKey === undefined;
  info.modsKey = key;
  info.base0 ??= { costs: info.costs, reg_time: info.reg_time, build: info.buildings.map((b) => b.cost) };
  const z = info.base0;
  info.costs = z.costs.map((c) => Math.round(c * mods.reg));
  info.reg_time = Math.round(z.reg_time * mods.time);
  info.buildings.forEach((b, i) => { b.cost = z.build[i] * (b.wall || b.dps ? mods.def : 1); });
  return !first || mods.reg !== 1 || mods.def !== 1 || mods.time !== 1;
}
