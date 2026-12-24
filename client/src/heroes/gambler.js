// Le Gambler (server/app/content/heroes/gambler.py) : marché, main de cartes, jetons. Le SERVEUR décide de tout ; ce
// fichier affiche `me.hero.mech` et envoie `{ t: 'hero_input', data: { op, k, q } }` : op 1 achat (q or), 2 vente (q %
// détenu), 3 doubler le dé, 4 défier un commandant (k) aux dés (q = mise).
// Les fonctions PURES (testées sous Node : test/gambler.test.mjs) sont séparées du DOM.

export const BUY = [50, 200, 100000];          // montants d'achat proposés (le dernier = « tout » : le serveur plafonne)
export const SELL = [50, 100];                 // parts vendues proposées (%)
export const DOUBLE = 3;
export const DUEL = 4;
const TREND_POINTS = 5;                        // 5 points d'historique = 10 s
const FLAT = 1;                                // % : en dessous, le cours « ne bouge pas »

/** Tracé d'une courbe (attribut `d` d'un <path>) dans un cadre w x h ; les valeurs sont recadrées sur [min, max]. */
export function sparkPath(values, w, h) {
  if (values.length < 2) return '';
  const lo = Math.min(...values);
  const hi = Math.max(...values);
  const span = hi - lo || 1;
  return values.map((v, i) => `${i ? 'L' : 'M'}${((i / (values.length - 1)) * w).toFixed(1)},${(h - 2 - ((v - lo) / span) * (h - 4)).toFixed(1)}`).join('');
}

/** Variation (en %) des 10 dernières secondes : ce que le cours VIENT de faire, pas ce qu'il va faire. */
export function change(values) {
  const from = values[Math.max(0, values.length - 1 - TREND_POINTS)];
  if (values.length < 2 || !from) return 0;
  return (values[values.length - 1] / from - 1) * 100;
}
export const arrow = (pct) => (pct > FLAT ? '▲' : pct < -FLAT ? '▼' : '·');

/** Valeur actuelle de ce qu'on détient, et gain (or) par rapport à ce qu'on y a mis. */
export function holding(asset) {
  const value = asset.units * asset.price;
  return { value, gain: asset.units > 0 ? value - asset.invested : 0 };
}

export function fmt(n) {
  const a = Math.abs(n);
  return a >= 1000 ? `${(n / 1000).toFixed(1)}k` : a >= 100 ? n.toFixed(0) : n.toFixed(2);
}

/** La rumeur en une phrase : { text, cls } (cls : up / down pendant l'annonce, true / false au verdict). */
export function rumorText(mech) {
  const r = mech?.rumor;
  if (!r) return { text: 'Pas de rumeur pour l’instant.', cls: '' };
  const name = mech.assets[r.k]?.name ?? '';
  if (r.true === null) {
    return { text: `« ${name} va ${r.up ? 'monter' : 'baisser'} ${r.left > 0 ? `dans ~${Math.ceil(r.left)} s` : '!'} »`, cls: r.up ? 'up' : 'down' };
  }
  return { text: r.true ? `${name} : la rumeur disait vrai.` : `${name} : c’était un mensonge.`, cls: r.true ? 'yes' : 'no' };
}

// ---- cartes
export const SYMBOLS = { 'Épée': '⚔', Coupe: '♥', Bouclier: '⛨', 'Étoile': '★', Soleil: '☀', Joker: 'J' };
export const CARD_COLORS = { 'Épée': '#dc2626', Coupe: '#db2777', Bouclier: '#2563eb', 'Étoile': '#7c3aed', Soleil: '#ea580c', Joker: '#15803d' };
const ORDER = ['Épée', 'Coupe', 'Bouclier', 'Étoile', 'Soleil'];
const SETS = ['', '', 'Paire', 'Brelan', 'Carré'];

/** Main -> [[carte, nombre]], la plus grosse combinaison d'abord (jumeau de gambler.py : combos). */
export function combos(cards) {
  const count = new Map(ORDER.filter((c) => cards.includes(c)).map((c) => [c, cards.filter((x) => x === c).length]));
  const jokers = cards.filter((c) => c === 'Joker').length;
  if (jokers) {
    const best = [...count].reduce((a, b) => (b[1] > a[1] ? b : a), [ORDER[0], 0])[0];
    count.set(best, (count.get(best) ?? 0) + jokers);
  }
  return [...count].sort((a, b) => b[1] - a[1]);
}

/** Ce que ferait la main si on l'abattait : une ligne par sorte de carte, [{ card, n, set, text, next }]. `text` vient du
 * serveur (mech.cards : effet seule, en paire, en brelan) ; `next` = l'effet avec une carte identique de plus. */
export function handPlan(mech) {
  return combos(mech.hand).map(([card, n]) => ({ card, n, set: SETS[Math.min(n, 4)],
    text: mech.cards?.[card]?.[n - 1] ?? '', next: mech.cards?.[card]?.[n] ?? '' }));
}

/** HTML de la main et des jetons, au-dessus de la barre de sorts : chaque carte porte son effet ; à droite, ce qui part. */
export function handHtml(mech) {
  const plan = handPlan(mech);
  const twin = plan.find((l) => l.n > 1)?.card;            // la combinaison en main : ses cartes brillent
  const cards = Array.from({ length: mech.hand_max }, (_, i) => {
    const c = mech.hand[i];
    if (!c) return '<i class="gb-card empty"></i>';
    const lit = twin && (c === twin || c === 'Joker') ? ' set' : '';
    const text = c === 'Joker' ? 'complète une combinaison' : mech.cards?.[c]?.[0] ?? '';
    return `<i class="gb-card${lit}" style="--c:${CARD_COLORS[c]}"><small>${c}</small><b>${SYMBOLS[c]}</b><em>${text}</em></i>`;
  }).join('');
  const chips = Array.from({ length: mech.chips_max }, (_, i) => `<i class="chip${i < mech.chips ? ' on' : ''}"></i>`).join('');
  const lines = plan.map((l) => `<li${l.n > 1 ? ' class="set"' : ''}><b style="color:${CARD_COLORS[l.card]}">${SYMBOLS[l.card]}</b> ${
    l.n > 1 ? `<strong>${l.set}</strong> ` : ''}${l.text}</li>`).join('');
  const best = plan[0];
  const hint = !best ? 'Piochez : des cartes identiques multiplient leur effet.'
    : best.next && mech.hand.length < mech.hand_max ? `Avec ${best.n > 1 ? 'une' : 'une autre'} ${SYMBOLS[best.card]}${best.n > 1 ? ' de plus' : ''} : ${best.next}` : 'Main pleine : abattez !';
  return `<div class="gb-cards">${cards}</div><div class="gb-side"><ul title="Ce qui part si vous abattez maintenant. 2 cartes identiques = paire, 3 = brelan : l'effet grimpe bien plus vite que le nombre de cartes.">${
    lines || '<li>Main vide</li>'}</ul><span class="gb-hint">${hint}</span>
    <span class="gb-chips" title="Jetons : gagnés quand la chance tourne mal et en tuant des monstres. Ils changent une carte et aident au Quitte ou double.">${chips}<b>${mech.chips}</b></span></div>`;
}

/** Pourquoi un sort du Gambler ne peut pas partir (en plus du mana et de la recharge) : phrase, ou null. */
export function stuck(id, mech) {
  if (mech?.kind !== 'gambler') return null;
  if (id === 'gambler_play' && !mech.hand.length) return 'Main vide : piochez d’abord.';
  if (id === 'gambler_draw' && mech.hand.length >= mech.hand_max && mech.chips < 1) return 'Main pleine, et pas de jeton pour changer une carte.';
  return null;
}

/** Panneau DOM. `send(data)` envoie un hero_input ; `update(mech, gold, others)` à chaque message `me`
 * (`others` : [{ owner, name, color }] = commandants à défier). */
export class MarketPanel {
  constructor(el, send) {
    this.el = el;
    this.send = send;
    this.rows = [];
    this.open = true;
    this.built = '';
    this.stake = 100;
  }

  build(n, others, stakes) {
    this.el.innerHTML = `<button class="mk-head" aria-expanded="${this.open}">📈 Marchés <small class="mk-gossip"></small></button>
      <div class="mk-body"${this.open ? '' : ' hidden'}><p class="mk-rumor"></p>${Array.from({ length: n }, (_, k) => `<div class="mk-row" data-k="${k}">
        <b class="mk-name"></b><span class="mk-price"></span><span class="mk-chg" title="Variation des 10 dernières secondes"></span>
        <svg class="mk-spark" viewBox="0 0 90 26" preserveAspectRatio="none"><path d="" /></svg>
        <span class="mk-own"></span>
        <span class="mk-btns">${BUY.map((q) => `<button data-op="1" data-q="${q}">${q > 1000 ? 'Max' : `+${q}`}</button>`).join('')}
          ${SELL.map((q) => `<button data-op="2" data-q="${q}" class="sell">−${q}%</button>`).join('')}</span></div>`).join('')}
      <small class="mk-note"></small>
      <div class="mk-duel"><span>🎲 Duel de dés, mise</span><select title="Mise">${[...new Set([stakes[0], 200, stakes[1]])].map((q) => `<option${q === this.stake ? ' selected' : ''}>${q}</option>`).join('')}</select>
        ${others.map((o) => `<button data-duel="${o.owner}" style="--c:${o.color}"></button>`).join('')}<small class="mk-wait"></small></div></div>`;
    this.el.querySelector('.mk-head').addEventListener('click', (e) => {
      this.open = !this.open;
      this.el.querySelector('.mk-body').hidden = !this.open;
      e.currentTarget.setAttribute('aria-expanded', String(this.open));
    });
    this.rows = [...this.el.querySelectorAll('.mk-row')];
    this.el.querySelectorAll('.mk-btns button').forEach((b) => b.addEventListener('click', () => {
      this.send({ op: Number(b.dataset.op), k: Number(b.closest('.mk-row').dataset.k), q: Number(b.dataset.q) });
    }));
    const select = this.el.querySelector('select');
    select.addEventListener('change', () => { this.stake = Number(select.value); select.blur(); });
    this.el.querySelectorAll('[data-duel]').forEach((b) => b.addEventListener('click', () => {
      this.send({ op: DUEL, k: Number(b.dataset.duel), q: this.stake });
    }));
  }

  update(mech, gold, others = []) {
    const assets = mech?.kind === 'gambler' ? mech.assets : [];
    this.el.hidden = !assets.length;
    if (!assets.length) return;
    const sig = `${assets.length}|${others.map((o) => o.owner).join()}`;
    if (this.built !== sig) { this.built = sig; this.build(assets.length, others, mech.stakes); }
    const rumor = rumorText(mech);
    const line = this.el.querySelector('.mk-rumor');
    line.textContent = `👂 ${rumor.text}`;
    line.className = `mk-rumor ${rumor.cls}`;
    this.el.querySelector('.mk-gossip').textContent = this.open || !mech.rumor ? '' : `👂 ${rumor.text}`;
    const room = mech.cap - mech.placed;
    this.el.querySelector('.mk-note').textContent = `Or placé : ${mech.placed} / ${mech.cap} · frais ${Math.round(mech.fee * 100)} % · `
      + `une rumeur est vraie ${mech.truth > 0.7 ? '3 fois sur 4' : '2 fois sur 3'}`;
    assets.forEach((a, i) => {
      const row = this.rows[i];
      const chg = change(a.history);
      const dir = chg >= 0 ? 'up' : 'down';
      const { value, gain } = holding(a);
      row.classList.toggle('told', mech.rumor?.k === i);
      row.querySelector('.mk-name').textContent = a.name;
      row.querySelector('.mk-price').textContent = fmt(a.price);
      const c = row.querySelector('.mk-chg');
      c.textContent = `${arrow(chg)} ${chg >= 0 ? '+' : ''}${chg.toFixed(1)}%`;
      c.className = `mk-chg ${dir}`;
      row.querySelector('.mk-spark path').setAttribute('d', sparkPath(a.history, 90, 26));
      row.querySelector('.mk-spark').setAttribute('class', `mk-spark ${dir}`);
      row.querySelector('.mk-own').textContent = a.units > 0 ? `${Math.round(value)} or (${gain >= 0 ? '+' : ''}${Math.round(gain)})` : '—';
      row.querySelectorAll('button[data-op="1"]').forEach((b) => { b.disabled = gold < 1 || room < 1; });
      row.querySelectorAll('button[data-op="2"]').forEach((b) => { b.disabled = a.units <= 0; });
    });
    others.forEach((o) => {
      const b = this.el.querySelector(`[data-duel="${o.owner}"]`);
      b.textContent = o.name;
      b.disabled = mech.duel > 0 || gold < 1;
    });
    this.el.querySelector('.mk-wait').textContent = mech.duel > 0 ? `${Math.ceil(mech.duel)} s` : '';
  }
}
