// Salons (server/app/rooms.py) : quelle partie on rejoint. Le code est dans l'adresse (`/?room=ABCDE`) ; sans code,
// c'est le salon public. Module pur, testé sous Node.

const CODE = /^[ABCDEFGHJKLMNPQRSTUVWXYZ23456789]{5}$/;

/** Code tapé ou collé (code seul ou lien complet) -> code propre, ou '' s'il n'est pas valable. */
export function normalizeCode(text) {
  const s = String(text ?? '').trim();
  const fromLink = s.match(/[?&]room=([A-Za-z0-9]+)/);
  const code = (fromLink ? fromLink[1] : s).toUpperCase();
  return CODE.test(code) ? code : '';
}

/** Salon demandé par l'adresse de la page (`location.search`) : '' = salon public. Un code mal formé est gardé tel
 * quel : le serveur répondra « salon inconnu » au lieu de nous mettre sans rien dire dans la partie publique. */
export function roomFromSearch(search) {
  return (new URLSearchParams(search).get('room') ?? '').trim().toUpperCase();
}

/** Clé de stockage propre à un salon (jeton de siège, groupes de contrôle) ; le public garde la clé d'origine. */
export const roomKey = (base, code) => (code ? `${base}.${code}` : base);

/** Adresse de la page d'un salon (à partager). */
export const roomUrl = (origin, code) => `${origin}/${code ? `?room=${code}` : ''}`;
