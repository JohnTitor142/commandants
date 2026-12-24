// Reliques (règles : server/app/content/relics.py, `game.relics` = { own: [[id…] par commandant], ground: [{ id, x, y }] }) :
// objets lâchés par les boss et portés par les héros. Module PUR (testé : test/relics.test.mjs) : textes et HTML ;
// main.js dessine les reliques au sol et pose la fiche à l'écran.
import { iconUrl, tintOf } from './icons.js';

export const iconOf = (id) => `relic_${id}`;
export const GROUND_R = 34;          // px (monde) : rayon cliquable
const badge = (id) => `style="background-image:${iconUrl(iconOf(id))};background-color:${tintOf(iconOf(id))}"`;

/** La relique au sol sous ce point, ou null. pad = marge en px du monde. */
export function relicAt(ground, x, y, pad = 0) {
  let best = null;
  for (const g of ground ?? []) {
    const d = Math.hypot(x - g.x, y - g.y);
    if (d <= GROUND_R + pad && (!best || d < best.d)) best = { g, d };
  }
  return best?.g ?? null;
}

/** Y a-t-il une relique quelque part dans la partie ? (sinon, rien à montrer) */
export const anyRelic = (rel) => !!rel && (rel.ground.length > 0 || rel.own.some((o) => o.length));

/** Emplacements à côté des sorts : un bouton par relique portée, une case vide sinon. */
export function slotsHtml(rel, me, cat, slots, open) {
  if (!anyRelic(rel)) return '';
  const ids = rel.own[me] ?? [];
  return Array.from({ length: slots }, (_, i) => {
    const id = ids[i];
    return id ? `<button class="rel${open === id ? ' on' : ''}" data-relic="${id}" ${badge(id)} title="Relique : ${cat[id].name}. ${cat[id].desc} Clic : la poser ou la donner"></button>`
      : '<span class="rel" title="Emplacement de relique libre : passez avec votre héros sur une relique au sol"></span>';
  }).join('');
}

/** Pourquoi je ne peux pas ramasser, ou null. */
export function pickProblem(rel, me, slots, alive) {
  if (!alive) return 'Votre héros est mort';
  return (rel.own[me]?.length ?? 0) >= slots ? `Votre héros porte déjà ${slots} reliques : posez-en une d’abord` : null;
}

/** Fiche d'une relique. v = { id, mine, rel, me, cat, slots, alive, near (au château), who(o) => { name, color } }. */
export function sheetHtml(v) {
  const c = v.cat[v.id];
  let act;
  if (v.mine) {
    const far = !v.alive ? 'Votre héros est mort' : !v.near ? 'Ramenez votre héros au château pour la donner' : '';
    const give = v.rel.own.map((ids, o) => [o, ids.length]).filter(([o]) => o !== v.me).map(([o, n]) => {
      const why = far || (n >= v.slots ? 'n’a plus d’emplacement libre' : '');
      return `<button data-give="${o}" ${why ? 'disabled' : ''} title="${why || 'Il la reçoit tout de suite, où que soit son héros'}"><s style="background:${v.who(o).color}"></s>${v.who(o).name} <small>${n}/${v.slots}</small></button>`;
    }).join('');
    act = `<h4>Donner à${far ? ` <small>${far}</small>` : ''}</h4><div class="give">${give}</div>
      <button data-put ${v.alive ? '' : 'disabled'}>Poser au sol</button><small>Un autre héros pourra la ramasser.</small>`;
  } else {
    const why = pickProblem(v.rel, v.me, v.slots, v.alive);
    act = `<button data-fetch ${why ? 'disabled' : ''}>Envoyer mon héros la chercher</button><small>${why ?? 'Il la ramasse en passant dessus.'}</small>`;
  }
  return `<header><i ${badge(v.id)}></i><div><em>${v.mine ? 'Relique de votre héros' : 'Relique au sol'}</em><b>${c.name}</b></div><button data-close title="Fermer (Échap)">✕</button></header>
    <p>${c.desc}</p><footer>${act}</footer>`;
}

/** Liste des porteurs, dans le panneau « Cartes ». */
export function bearersHtml(rel, me, cat, who) {
  if (!rel?.own.some((o) => o.length)) return '';
  const rows = rel.own.map((ids, o) => [o, ids]).sort(([a], [b]) => (b === me) - (a === me) || a - b)
    .flatMap(([o, ids]) => ids.map((id) => `<li><i ${badge(id)}></i><div><b>${cat[id].name}</b> <span style="color:${who(o).color}">${who(o).name}</span><small>${cat[id].desc}</small></div></li>`));
  return `<h3>Reliques des héros</h3><ul>${rows.join('')}</ul>`;
}

/** Ligne du fil pour un message `relic` (HTML ; who(o).name est déjà échappé). */
export function relicNews(msg, me, cat, who) {
  const name = `<b style="color:#fcd34d">${cat[msg.id].name}</b>`;
  const by = msg.owner === me ? 'Vous' : msg.owner >= 0 ? who(msg.owner).name : '';
  const mine = msg.owner === me;
  if (msg.stage === 'drop') return `Une relique est tombée : ${name}. Allez la chercher avec votre héros`;
  if (msg.stage === 'pick') return `${by} ${mine ? 'avez' : 'a'} ramassé ${name} : ${cat[msg.id].desc}`;
  if (msg.stage === 'put') return `${by} ${mine ? 'avez' : 'a'} posé ${name} au sol`;
  if (msg.to === me) return `${by} vous a donné ${name} : ${cat[msg.id].desc}`;
  return `${by} ${mine ? 'avez' : 'a'} donné ${name} à ${who(msg.to).name}`;
}

/** Vignette au bord de l'écran quand la relique est hors de la vue. */
export const relicChip = (g, cat) => `<i class="rel" ${badge(g.id)}></i><span class="txt"><b>Relique</b><i>${cat[g.id].name}</i></span>`;
