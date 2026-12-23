// EMPIRE (23/12/2026, docs/FICHES_FACTIONS.md § 2) : tension, risque de révolte affiché AVANT le clic, révoltes. Module
// pur (testé : test/empire.test.mjs) ; les nombres viennent du serveur (hello.empire, content/factions/empire.py).

/** Probabilité de révolte (0 à 1) quand un régiment atteint cette tension : interpolation, comme `risk` du serveur. */
export function riskAt(tension, emp) {
  const { risk_at: at, risk } = emp;
  if (tension <= at[0]) return risk[0];
  for (let i = 1; i < at.length; i++) {
    if (tension <= at[i]) return risk[i - 1] + ((risk[i] - risk[i - 1]) * (tension - at[i - 1])) / (at[i] - at[i - 1]);
  }
  return risk[risk.length - 1];
}

export const isTense = (kind, emp) => !!emp?.tense?.includes(kind);

/** Ce que risque un régiment à la tension `t` s'il subit un Discours ou une Répression : { to: tension atteinte, p }. */
export function press(t, amount, emp) {
  const to = Math.min(100, t + amount);
  return { to, p: riskAt(to, emp) };
}

/** Vert = sans risque, orange, puis rouge. */
export const riskColor = (p) => (p <= 0 ? '#4ade80' : p < 0.2 ? '#fb923c' : '#ef4444');
export const percent = (p) => `${Math.round(100 * p)} %`;

/** Carte d'un régiment : ses deux risques, ou null (loyal, ou autre faction). `gauge` = sa tension. */
export function cardRisk(r, gauge, emp) {
  if (!emp || !isTense(r.kind, emp)) return null;
  const speech = press(gauge ?? 0, emp.speech, emp);
  const repress = press(gauge ?? 0, emp.repress, emp);
  return { speech, repress, tip: `Risque de révolte : ${percent(speech.p)} au prochain Discours (tension ${Math.round(speech.to)}), `
    + `${percent(repress.p)} à la prochaine Répression (tension ${Math.round(repress.to)})` };
}

/** Régiments (en ligne, au même commandant, pas les héros) qui entendraient les crieurs choisis. */
export function audience(regs, criers, emp) {
  return regs.filter((r) => r.state === 0 && r.alive > 0 && !r.hero
    && criers.some((c) => c.id !== r.id && c.owner === r.owner && Math.hypot(r.cx - c.cx, r.cy - c.cy) < emp.speech_r));
}

/** Régiment que viserait la Répression de `from` au point (x, y) : le plus proche du point, à portée, ou null. */
export function repressTarget(regs, from, x, y, range, emp) {
  let best = null;
  let bestD = emp.repress_pick + 1e-6;
  for (const r of regs) {
    if (r.state !== 0 || r.alive < 2 || r.hero || r.id === from.id || r.owner !== from.owner) continue;
    if (Math.hypot(r.cx - from.cx, r.cy - from.cy) >= range) continue;
    const d = Math.hypot(r.cx - x, r.cy - y);
    if (d < bestD) { bestD = d; best = r; }
  }
  return best;
}

/** Étiquette posée au-dessus d'un régiment pendant qu'on prépare un Discours ou une Répression. */
export function riskLabel(r, gauge, amount, emp, revolting = false) {
  if (revolting) return { text: 'écraser la révolte', color: '#fcd34d' };
  if (!isTense(r.kind, emp)) return { text: 'loyal', color: '#4ade80' };
  const { to, p } = press(gauge ?? 0, amount, emp);
  return { text: `révolte ${percent(p)} (tension ${Math.round(to)})`, color: riskColor(p) };
}

/** Texte du fil pour un message « revolt » ; `mine` = c'est un de mes régiments. */
export function revoltText(stage, plural, mine) {
  const who = mine ? `Vos ${plural.toLowerCase()}` : `Des ${plural.toLowerCase()} alliés`;
  if (stage === 'warn') return `⚠ ${who} vont se révolter ! Une Répression dans les 3 s peut l’empêcher`;
  if (stage === 'crushed') return `${who} : révolte écrasée`;
  return `⚠ ${who} sont passés à l’ennemi`;
}
