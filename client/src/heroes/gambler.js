// Le Gambler : panneau de marché (menu dépliable en haut de l'écran). Ici le SERVEUR décide de tout (cours, achats,
// ventes, dés : server/app/content/heroes/gambler.py) ; ce fichier affiche les cours reçus dans `me.hero.mech` et
// envoie `{ t: 'hero_input', data: { op: 1 achat / 2 vente, k: n° de monnaie, q: or (achat) ou % détenu (vente) } }`.
// Les fonctions PURES (testées sous Node : test/gambler.test.mjs) sont séparées du DOM.

export const BUY = [50, 200, 100000];          // montants d'achat proposés (le dernier = « tout » : le serveur plafonne)
export const SELL = [50, 100];                 // parts vendues proposées (%)
export const REGIMES = { calme: '·', hausse: '▲', baisse: '▼', folie: '⚡' };

/** Tracé d'une courbe (attribut `d` d'un <path>) dans un cadre w x h ; les valeurs sont recadrées sur [min, max]. */
export function sparkPath(values, w, h) {
  if (values.length < 2) return '';
  const lo = Math.min(...values);
  const hi = Math.max(...values);
  const span = hi - lo || 1;
  return values.map((v, i) => `${i ? 'L' : 'M'}${((i / (values.length - 1)) * w).toFixed(1)},${(h - 2 - ((v - lo) / span) * (h - 4)).toFixed(1)}`).join('');
}

/** Variation (en %) entre le premier et le dernier cours de l'historique. */
export function change(values) {
  if (values.length < 2 || !values[0]) return 0;
  return (values[values.length - 1] / values[0] - 1) * 100;
}

/** Valeur actuelle de ce qu'on détient, et gain (or) par rapport à ce qu'on y a mis. */
export function holding(asset) {
  const value = asset.units * asset.price;
  return { value, gain: asset.units > 0 ? value - asset.invested : 0 };
}

export function fmt(n) {
  const a = Math.abs(n);
  return a >= 1000 ? `${(n / 1000).toFixed(1)}k` : a >= 100 ? n.toFixed(0) : n.toFixed(2);
}

/** Panneau DOM. `send(data)` envoie un hero_input ; `update(mech, gold)` est appelé à chaque message `me`. */
export class MarketPanel {
  constructor(el, send) {
    this.el = el;
    this.send = send;
    this.rows = [];
    this.open = true;
    this.built = 0;
  }

  build(n) {
    this.built = n;
    this.el.innerHTML = `<button class="mk-head" aria-expanded="true">📈 Marchés <small class="mk-card"></small></button>
      <div class="mk-body">${Array.from({ length: n }, (_, k) => `<div class="mk-row" data-k="${k}">
        <b class="mk-name"></b><span class="mk-price"></span><span class="mk-chg"></span>
        <svg class="mk-spark" viewBox="0 0 90 26" preserveAspectRatio="none"><path d="" /></svg>
        <span class="mk-own"></span>
        <span class="mk-btns">${BUY.map((q) => `<button data-op="1" data-q="${q}">${q > 1000 ? 'Tout' : `+${q}`}</button>`).join('')}
          ${SELL.map((q) => `<button data-op="2" data-q="${q}" class="sell">−${q}%</button>`).join('')}</span></div>`).join('')}
      <small class="mk-note">Frais : 2 % par ordre. Les cours sont fous : calme, hausse, baisse… et chutes brutales.</small></div>`;
    this.el.querySelector('.mk-head').addEventListener('click', (e) => {
      this.open = !this.open;
      this.el.querySelector('.mk-body').hidden = !this.open;
      e.currentTarget.setAttribute('aria-expanded', String(this.open));
    });
    this.rows = [...this.el.querySelectorAll('.mk-row')];
    this.el.querySelectorAll('.mk-btns button').forEach((b) => b.addEventListener('click', () => {
      this.send({ op: Number(b.dataset.op), k: Number(b.closest('.mk-row').dataset.k), q: Number(b.dataset.q) });
    }));
  }

  update(mech, gold) {
    const assets = mech?.kind === 'gambler' ? mech.assets : [];
    this.el.hidden = !assets.length;
    if (!assets.length) return;
    if (this.built !== assets.length) this.build(assets.length);
    this.el.querySelector('.mk-card').textContent = mech.card ? `· carte : ${mech.card}` : '';
    assets.forEach((a, i) => {
      const row = this.rows[i];
      const chg = change(a.history);
      const { value, gain } = holding(a);
      row.querySelector('.mk-name').textContent = `${REGIMES[a.regime] ?? ''} ${a.name}`;
      row.querySelector('.mk-price').textContent = fmt(a.price);
      const c = row.querySelector('.mk-chg');
      c.textContent = `${chg >= 0 ? '+' : ''}${chg.toFixed(1)} %`;
      c.className = `mk-chg ${chg >= 0 ? 'up' : 'down'}`;
      row.querySelector('.mk-spark path').setAttribute('d', sparkPath(a.history, 90, 26));
      row.querySelector('.mk-spark').setAttribute('class', `mk-spark ${chg >= 0 ? 'up' : 'down'}`);
      row.querySelector('.mk-own').textContent = a.units > 0
        ? `${fmt(value)} or (${gain >= 0 ? '+' : ''}${fmt(gain)})` : '—';
      row.querySelectorAll('button[data-op="1"]').forEach((b) => { b.disabled = gold < 1; });
      row.querySelectorAll('button[data-op="2"]').forEach((b) => { b.disabled = a.units <= 0; });
    });
  }
}
