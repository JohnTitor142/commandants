// Régiment CHANCELANT (S3.1, docs/PLAN.md § 10) : à moral 0, il recule quelques secondes avant de se débander ; un héros
// proche, un regain de moral ou un régiment qui passe devant lui le sauve. Module PUR (testé : test/waver.test.mjs).

export const WAVER_TIP = 'Pour le sauver : amenez un héros (le vôtre ou celui d’un allié) dans le cercle, rendez-lui du moral, ou placez un régiment devant lui';

/** Texte du fil pour un message `waver`, ou null s'il ne me regarde pas. `names` = noms des quatre commandants. */
export function waverText(msg, me, plural, names) {
  const mine = msg.owner === me;
  if (msg.stage === 'start') return mine ? `⚠ Vos ${plural} chancellent : ${msg.secs} s pour les sauver` : null;
  const byMe = msg.by === me;
  if (!mine && !byMe) return null;
  const whose = mine ? `Vos ${plural}` : `Les ${plural} de ${names[msg.owner]}`;
  const how = msg.how === 'hero' ? (byMe ? 'grâce à votre héros' : `grâce au héros de ${names[msg.by]}`)
    : msg.how === 'cover' ? (byMe ? 'derrière votre régiment' : `derrière un régiment de ${names[msg.by]}`)
      : 'le moral est revenu';
  return `✚ ${whose} tiennent bon : ${how}`;
}

/** Affichage d'un régiment chancelant : secondes restantes arrondies, part écoulée (0 à 1) et clignotement ; null = rien. */
export function waverView(secs, total, now) {
  if (!(secs > 0)) return null;
  return { secs: Math.ceil(secs), left: Math.min(1, secs / total), on: Math.floor(now / 200) % 2 === 0 };
}
