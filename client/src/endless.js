// Fin de partie et mode « Continuer » (serveur : content/endless.py, `game.endless` = {hp, dps} ou null). Module PUR (testé :
// test/endless.test.mjs) : titres, boutons de fin, record par nombre de joueurs.

/** Titre de l'écran de fin : { cls, title, text }. */
export function ending(g) {
  if (g.phase === 'won') return { cls: 'won', title: 'VICTOIRE', text: `Les ${g.waves} vagues sont repoussées` };
  if (g.endless) {
    return { cls: 'won', title: `VAGUE ${g.wave}`, text: `Le château est tombé, mais la victoire reste acquise : ${beyond(g)} au-delà` };
  }
  return { cls: 'lost', title: 'DÉFAITE', text: `Le QG est tombé à la vague ${g.wave}` };
}
function beyond(g) {
  const n = g.wave - g.waves;
  return `${n} vague${n > 1 ? 's' : ''}`;
}

const button = (action, label, tip, main) => `<button data-session="${action}"${main ? ' class="primary"' : ''} title="${tip}">${label}</button>`;
/** Boutons de fin. Après une victoire, on peut continuer avec la même armée. */
export function endButtons(g) {
  const won = g.phase === 'won';
  return (won ? button('continue', 'Continuer', 'On garde armées, bâtiments, or, cartes et reliques', true) : '')
    + button('restart', 'Rejouer', 'Partie neuve : mêmes joueurs, factions, héros et carte')
    + button('stop', 'Retour au salon', 'Pour changer de faction, de héros ou de carte', !won);
}
export const CONTINUE_NOTE = 'Continuer : vous gardez tout, le château est réparé, et chaque vague est plus forte que la précédente. La victoire est déjà enregistrée.';

/** « 7 » ou « 7 / 20 » : il n'y a plus de dernière vague dans une partie continuée. */
export const waveOf = (g, n) => (g.endless ? `${n}` : `${n} / ${g.waves}`);

const pct = (x) => `+${Math.round((x - 1) * 100)} %`;
/** Force des monstres d'une vague continuée, en clair ('' sinon). */
export const strength = (g) => (g.endless ? `Monstres : ${pct(g.endless.hp)} de PV, ${pct(g.endless.dps)} de dégâts` : '');

const byPlayers = (n) => (Number(n) > 1 ? `à ${n} joueurs` : 'en solo');
/** Records { "1": 23, "3": 31 } en lignes [« en solo », 23], dans l'ordre du nombre de joueurs. */
export const recordRows = (records) => Object.entries(records ?? {}).sort(([a], [b]) => a - b).map(([n, w]) => [byPlayers(n), w]);
/** Meilleure vague tous nombres de joueurs confondus, et le détail pour l'infobulle ; null = aucun record. */
export function bestRecord(records) {
  const rows = recordRows(records);
  if (!rows.length) return null;
  return { wave: Math.max(...rows.map(([, w]) => w)), tip: rows.map(([who, w]) => `${who} : vague ${w}`).join(', ') };
}
/** Ligne du fil quand un record tombe. */
export const recordText = (r) => `Nouveau record ${byPlayers(r.players)} : vague ${r.wave}`;
