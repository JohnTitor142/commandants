// Pings entre alliés : un point de la carte et une intention, visibles par tout le salon (message `ping`).
// À ne pas confondre avec les alertes « on m'attaque » (alerts.js). Module pur, testé sous Node.

export const PING_KINDS = {
  here: { label: 'Ici !', feed: 'regardez ici', color: 0xfacc15, loud: false },
  help: { label: "À l'aide !", feed: "demande de l'aide", color: 0xef4444, loud: true },
  attack: { label: 'Attaquez !', feed: 'veut attaquer ici', color: 0xfb923c, loud: false },
  defend: { label: 'Défendez !', feed: 'veut défendre ici', color: 0x60a5fa, loud: false },
};
export const PING_TTL = 5000;       // ms d'affichage
export const PING_MAX = 8;          // au plus à l'écran : les plus anciens partent

/** Ajoute le message reçu à la liste (nouvelle liste, sans les périmés). */
export function addPing(list, msg, now) {
  if (!PING_KINDS[msg.kind]) return list;
  return [...prunePings(list, now), { x: msg.x, y: msg.y, owner: msg.owner, kind: msg.kind, t: now }].slice(-PING_MAX);
}

export const prunePings = (list, now) => list.filter((p) => now - p.t < PING_TTL);

/** Animation d'un ping : rayon de l'onde (0 à 1, trois fois) et opacité (s'efface sur la dernière seconde). */
export function pingWave(p, now) {
  const age = Math.max(0, now - p.t);
  return { wave: (age % 900) / 900, alpha: Math.min(1, Math.max(0, (PING_TTL - age) / 1000)) };
}
