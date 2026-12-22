// Barres de vie des boss (message `game.bosses` = [[type, % de PV], ...]) : texte HTML sous le compteur de vague.
export function bossBars(bosses, names) {
  if (!bosses?.length) return '';
  return bosses.map(([kind, pct]) => `<div class="boss">${names[kind] ?? 'Boss'} · ${pct} %
    <div class="bar"><i style="width:${Math.max(0, Math.min(100, pct))}%;background:#ef4444"></i></div></div>`).join('');
}
