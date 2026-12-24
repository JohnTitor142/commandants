// Fiches des factions et des héros au menu de préparation (23/12/2026). Module PUR (testé : test/codex.test.mjs) : les
// TEXTES (style de jeu, points forts, points faibles, rôle de chaque troupe) sont ici ; les CHIFFRES, compétences et
// sorts viennent du serveur (`hello` : troops, abilities, halls, heroes…), pour que la fiche dise toujours la vérité.

/** Une fiche par faction : `rule` = la mécanique qui la distingue, `steps` = comment on la joue, `ease` = 1 facile à 3. */
export const FACTION_SHEETS = {
  royaume: {
    motto: 'L’armée dont chaque régiment protège son voisin', rule: 'Ligne combinée', ease: 1,
    pitch: 'Deux régiments d’armes différentes, côte à côte ou l’un derrière l’autre, se lient par un trait doré : chacun reçoit le bonus de l’arme de l’autre et la moitié de ses compétences.',
    steps: ['Alternez les armes dans votre ligne', 'Gardez les régiments serrés : deux liens au plus chacun', 'Remplacez un maillon avant qu’il cède'],
    pros: ['Polyvalent : une réponse à tout', 'Lignes très solides une fois liées', 'Simple à prendre en main'],
    cons: ['Un régiment isolé est ordinaire', 'Un lien rompu coûte 10 de moral au voisin'],
  },
  nains: {
    motto: 'La forteresse qui ne recule pas', rule: 'Enracinement', ease: 1,
    pitch: 'Un régiment immobile monte en trois crans : d’abord plus solide, puis plus fort et de plus longue portée, enfin presque insensible à la peur. Les grands coups dépensent ces crans.',
    steps: ['Prenez position AVANT la vague', 'Laissez monter les trois crans', 'Dépensez-les quand la horde est au contact'],
    pros: ['La meilleure défense sur place', 'Canons et arquebuses de très longue portée', 'Barricades à poser où l’on veut'],
    cons: ['Tout ordre de marche remet les crans à zéro', 'Très lents : mal à l’aise si la horde change de côté'],
  },
  elfes: {
    motto: 'Peu nombreux, mais aucune flèche perdue', rule: 'Marque', ease: 3,
    pitch: 'Les Veilleurs posent des marques sur les monstres. Elles ne font rien seules : les autres elfes tirent d’abord sur les marqués, et chaque troupe en profite à sa façon.',
    steps: ['Désignez un groupe avec les Veilleurs', 'Concentrez tirs et charges dessus', 'Faites éclater les marques avec les Arcanistes'],
    pros: ['Énormes dégâts sur les cibles marquées', 'Troupes rapides et de longue portée', 'Vos alliés profitent aussi des marques'],
    cons: ['Dégâts réduits contre ce qui n’est pas marqué', 'Petits régiments chers et fragiles'],
  },
  moderne: {
    motto: 'La puissance de feu, tant qu’il reste des balles', rule: 'Munitions', ease: 3,
    pitch: 'Des escouades de 3 à 10 soldats, chacune avec ses spécialistes. Chaque tir vide le chargeur ; à sec, l’escouade se tait et doit se ravitailler au QG ou à une de ses casernes, sur une réserve de caisses commune et limitée.',
    steps: ['Tenez la horde à distance', 'Surveillez la jauge de munitions', 'Relevez une escouade avant qu’elle soit vide'],
    pros: ['La plus forte puissance de feu à distance', 'Jusqu’à 14 escouades au lieu de 10 régiments', 'Mortiers, tireurs d’élite et chars'],
    cons: ['Très peu d’hommes : le corps à corps est fatal', 'Une escouade à sec ne se défend plus'],
  },
  orcs: {
    motto: 'Plus la bataille dure, plus ils sont forts', rule: 'Fureur', ease: 2,
    pitch: 'La fureur monte tant que le régiment se bat, et retombe dès qu’il s’arrête. À froid, vos orcs sont mous ; déchaînés, ils sont plus forts, plus rapides et presque sans peur.',
    steps: ['Engagez le combat tôt', 'Gardez tout le monde au contact', 'Lâchez vos compétences quand la fureur est pleine'],
    pros: ['Dégâts x 1,7 quand ils sont déchaînés', 'Charges dévastatrices', 'Les tambours entretiennent la fureur'],
    cons: ['Faibles au début de chaque vague', 'Une pause refroidit toute l’armée', 'Tireurs médiocres'],
  },
  undead: {
    motto: 'Chaque mort est une réserve', rule: 'Cadavres', ease: 3,
    pitch: 'Tout ce qui meurt au sol, monstres compris, laisse un corps pendant 30 secondes. Chaque corps ne sert qu’une fois : relevé en squelette, explosé, dévoré, changé en mur ou en armure.',
    steps: ['Laissez les corps s’accumuler devant la ligne', 'Choisissez à quoi ils servent', 'Protégez vos nécromanciens'],
    pros: ['Régiments nombreux et peu chers', 'Presque jamais de panique', 'Des squelettes qui se relèvent sans payer'],
    cons: ['Rien à dépenser au début d’une vague', 'Sans nécromanciens, plus de relève'],
  },
  empire: {
    motto: 'La discipline, par la parole ou par la peur', rule: 'Tension et révolte', ease: 3,
    pitch: 'Les Crieurs dopent vos régiments, les Commissaires les empêchent de fuir. Chaque usage fait monter la tension ; trop poussé, un régiment se révolte et passe à l’ennemi.',
    steps: ['Lancez un discours au moment du choc', 'Lisez le risque affiché avant de cliquer', 'Laissez retomber la tension entre deux efforts'],
    pros: ['Une infanterie très solide, en tortue', 'Balistes qui transpercent les rangs', 'Un régiment peut tenir coûte que coûte'],
    cons: ['Trop forcer déclenche une révolte', 'Il faut protéger Crieurs et Commissaires'],
  },
  steppes: {
    motto: 'Insaisissables tant qu’ils galopent', rule: 'Élan', ease: 2,
    pitch: 'Toute l’armée est montée. En mouvement, elle encaisse mieux et frappe plus fort ; à l’arrêt, elle est fragile. L’ordre « Harceler » fait tourner les tireurs autour d’une zone, tout seuls.',
    steps: ['Ne restez jamais arrêté', 'Harcelez la horde avec vos tireurs', 'Attirez-la vers les lignes de vos alliés'],
    pros: ['L’armée la plus rapide', 'Tire sans ralentir', 'Attaques de flanc redoutables'],
    cons: ['Fond dès qu’elle s’arrête', 'Protège mal le QG toute seule'],
  },
};

/** Rôle et particularité de chaque troupe (numéro de type du serveur). Compétence et chiffres viennent de `hello`. */
export const TROOP_NOTES = {
  0: ['Mêlée', 'La troupe de base du corps à corps. Son voisin lié perd moins de moral.'],
  1: ['Mêlée', 'Ses longues lances tiennent les gros à distance. Son voisin lié reçoit moins de dégâts.'],
  2: ['Tir', 'Le tir de soutien, à garder derrière la ligne. Son voisin lié fait plus de dégâts.'],
  3: ['Magie', 'Frappe tout un groupe, mais fragile. Son voisin lié recharge plus vite ses compétences.'],
  8: ['Cavalerie', 'Frappe fort en arrivant, puis se retire. Son voisin lié ne craint plus les attaques de flanc.'],
  69: ['Soutien', 'Rend peu à peu des PV aux régiments liés avec lui.'],
  9: ['Tank', 'Le mur : très lent, très solide. À mettre au centre.'],
  10: ['Mêlée', 'La hache à deux mains : gros dégâts, peu de défense.'],
  60: ['Mêlée', 'Chaque coup touche tout un groupe : faits pour les nuées.'],
  11: ['Tir', 'Portée immense et tir lent, terrible contre les orcs.'],
  61: ['Tir', 'Tir court ; leur vraie arme est la barricade.'],
  62: ['Artillerie', 'Quatre pièces qui pilonnent de très loin, une fois en batterie.'],
  20: ['Mêlée', 'Duellistes rapides ; ils se soignent en tuant des monstres marqués.'],
  23: ['Cavalerie', 'Leur charge est deux fois plus forte contre un monstre marqué.'],
  70: ['Soutien', 'Un monstre marqué qui meurt près d’eux soigne les elfes proches.'],
  21: ['Tir', 'Ce sont eux qui posent les marques, à chaque flèche.'],
  19: ['Tir', 'Longue portée ; une fois et demie plus de dégâts sur les marqués. Excellents contre les volants.'],
  22: ['Magie', 'Leurs sorts débordent sur les monstres marqués autour de la cible.'],
  64: ['Infanterie', 'L’escouade à tout faire : fusils, appui et grenadiers réunis.'],
  25: ['Tir rapproché', 'Tire en courant, à courte distance : pour boucher une brèche.'],
  26: ['Tir nourri', 'Un feu nourri, mais seulement à l’arrêt.'],
  65: ['Tir de précision', 'Visent d’eux-mêmes les plus gros monstres.'],
  66: ['Artillerie', 'Obus de zone à très longue portée ; à poster loin derrière.'],
  28: ['Blindé', 'Trois chars : solides, presque insensibles à la peur.'],
  29: ['Mêlée', 'Le gros de l’armée ; leur cri échauffe les régiments voisins.'],
  30: ['Cavalerie', 'Vont chercher le combat loin devant et reviennent déjà échauffés.'],
  32: ['Tank', 'Huit colosses qui encaissent pour les autres.'],
  31: ['Tir', 'Portée courte : ils restent près de la mêlée, où la fureur monte.'],
  72: ['Soutien', 'Près d’eux, la fureur baisse trois fois moins vite.'],
  33: ['Magie', 'Sorts de zone ; ils échangent des PV contre de la fureur.'],
  34: ['Mêlée', 'Le régiment le moins cher du jeu, que les nécromanciens relèvent.'],
  35: ['Mêlée', 'Tiennent les orcs à distance et dressent des murs d’os.'],
  37: ['Tank', 'Ne connaissent pas la peur : ils ne perdent jamais de moral.'],
  59: ['Tir', 'La défense contre les volants, pour peu d’or.'],
  38: ['Magie', 'Le cœur de l’armée : relèvent trois squelettes toutes les trois secondes.'],
  36: ['Assaut', 'Rapides ; elles se soignent en dévorant les corps.'],
  39: ['Tank', 'La ligne principale. En tortue, presque à l’abri des tirs.'],
  67: ['Soutien', 'Empêchent un régiment de fuir, et écrasent les révoltes.'],
  43: ['Élite', 'Loyaux : ils ne se révoltent jamais et matent les révoltés.'],
  40: ['Tir', 'Le tir de soutien de la ligne.'],
  68: ['Soutien', 'Leur discours dope tous les régiments autour d’eux.'],
  41: ['Artillerie', 'Longue portée ; leur trait traverse tous les rangs.'],
  46: ['Cavalerie', 'Attirent la horde où vous voulez, puis frappent de flanc.'],
  45: ['Tir monté', 'Le meilleur harceleur, redoutable de flanc ou de dos.'],
  47: ['Cavalerie lourde', 'La charge la plus forte, si l’élan est plein.'],
  44: ['Tir monté', 'Peu chers ; ils ralentissent la horde.'],
  48: ['Magie', 'Sorts de zone au galop ; ils repoussent ce qui approche.'],
  71: ['Contrôle', 'Attrapent le plus gros monstre et le clouent sur place.'],
};

/** Style de jeu de chaque héros. */
export const HERO_SHEETS = {
  socle: { ease: 1, style: 'Mettez-vous juste derrière un régiment et liez-vous à lui : plus vous encaissez, plus vos sorts sont forts.',
    pros: ['Fait tenir une ligne bien plus longtemps', 'Très solide, sauve de loin un régiment qui chancelle'], cons: ['Tue peu de monstres', 'Peu utile loin de ses régiments'] },
  taiko: { ease: 2, style: 'Chaque sort est un petit air de 4 notes (J et K) : une note juste agit aussitôt. Enchaînez-les pour monter en Transe, puis improvisez votre solo.',
    pros: ['Ondes de choc, or ou moral : il a un air pour chaque besoin', 'De plus en plus fort tant qu’il joue juste'], cons: ['Faible au début d’un combat, fragile', 'Tout retombe s’il se tait ou se trompe'] },
  gambler: { ease: 3, style: 'Doublez vos dés, montez une paire ou un brelan avant d’abattre, et sachez vous arrêter à temps.',
    pros: ['Explosions énormes quand on ose doubler', 'Un marché qui paie ceux qui écoutent les rumeurs'], cons: ['Irrégulier : tout peut se perdre sur un lancer', 'Fragile, et rien pour s’échapper'] },
  drake: { ease: 2, style: 'Survolez la horde, coupez-la en deux avec le feu, puis lâchez les météorites là où elle s’entasse.',
    pros: ['Vole au-dessus de tout', 'Énormes dégâts de zone'], cons: ['S’essouffle au-dessus des obstacles', 'Immobile pendant son grand souffle'] },
  boutefeu: { ease: 2, style: 'Préparez le terrain avant l’assaut : un baril au bon endroit d’abord, un champ de barils plus tard, et votre bombe posée 20 s à l’avance.',
    pros: ['Devient redoutable avec ses talents', 'Ses explosifs n’abîment pas vos soldats'], cons: ['Faible au début : petits barils, mana vite à sec', 'Il faut prévoir : tout explose avec un délai'] },
  basile: { ease: 1, style: 'Gelez un groupe, faites rebondir une graine dedans, puis grandissez pour tenir le choc.',
    pros: ['Immobilise des groupes entiers', 'Invulnérable pendant son halo'], cons: ['Son givre ne fait pas de dégâts'] },
  helior: { ease: 2, style: 'Le jour, allez au premier rang et tranchez ; la nuit, reculez et gardez l’ultime pour les urgences.',
    pros: ['Colossal à midi', 'Redonne du moral aux régiments autour'], cons: ['Frêle la nuit (deux vagues sur quatre)'] },
  dracula: { ease: 3, style: 'La nuit, plongez dans la horde : elle vous soigne. Le jour, restez derrière et mordez à l’occasion.',
    pros: ['Se soigne en combattant', 'Relève des vampires à son service'], cons: ['Affaibli le jour', 'Sa morsure coûte des PV à vos alliés'] },
};
export const EASE = ['', 'Facile à prendre en main', 'Demande un peu d’habitude', 'Exigeant'];

const FLY_REACH = 60;                      // portée qui touche un volant (serveur : content/halls.py SHOOTERS)
const num = (v) => String(Math.round(v * 100) / 100).replace('.', ',');
const big = (v) => Math.round(v).toString().replace(/\B(?=(\d{3})+$)/g, '\u202f');

/** Chiffres d'un régiment COMPLET (les factions n'ont pas les mêmes effectifs) ; une escouade additionne ses soldats. */
export function regimentStats(info, kind) {
  const men = info.squads?.[kind]?.men ?? [[kind, info.reg_sizes[kind]]];
  const sum = (key) => men.reduce((n, [k, c]) => n + (info.troops[k]?.[key] ?? 0) * c, 0);
  const t = info.troops[kind];
  return { hp: sum('hp'), dps: sum('dps'), reach: t.reach, speed: t.speed };
}

/** Particularités tirées de la fiche du serveur. names = noms des types au pluriel. */
export function troopTraits(t, names = []) {
  const out = [];
  out.push(t.reach >= FLY_REACH ? 'Touche les volants' : 'Ne touche pas les volants');
  if (t.zone) out.push('Dégâts de zone');
  for (const [k, m] of t.bonus) out.push(`x ${num(m)} contre : ${(names[k] ?? '?').toLowerCase()}`);
  if (t.charge > 3) out.push(`Charge x ${num(t.charge)}`);
  if (t.morale === 0) out.push('Moral inébranlable');
  else if (t.morale <= 0.5) out.push('Moral très solide');
  if (t.role === 'ranged' && t.march === 1) out.push('Tire en marchant');
  if (t.role === 'ranged' && t.march === 0) out.push('Muet en marche');
  if (t.min_reach) out.push(`Ne vise rien à moins de ${t.min_reach} px`);
  return out;
}

/** Troupes d'une faction, dans l'ordre des casernes : [{ hall, desc, troops: [type T1, T2, T3] }]. */
export const factionHalls = (info, faction) =>
  info.halls.filter((h) => h.faction === faction).map((h) => ({ id: h.id, name: h.name, troops: h.tiers }));

const list = (title, items, cls) => `<div class="${cls}"><h4>${title}</h4><ul>${items.map((s) => `<li>${s}</li>`).join('')}</ul></div>`;
const ease = (n) => `<span class="ease" title="${EASE[n]}">${'◆'.repeat(n)}${'◇'.repeat(3 - n)} ${EASE[n]}</span>`;

/** Fiche complète d'une faction (HTML). ui = { name, icon(kind), abilityIcon(id), tint(id), plural, regName(kind), squad(kind) }. */
export function factionSheetHtml(info, id, ui) {
  const f = FACTION_SHEETS[id];
  if (!f) return '';
  const kinds = Object.values(info.factions).flat();
  const all = kinds.map((k) => regimentStats(info, k));
  const max = Object.fromEntries(['hp', 'dps', 'reach', 'speed'].map((key) => [key, Math.max(...all.map((s) => s[key]))]));
  const stat = (label, key, s) => `<div class="st"><span>${label}</span><i><b style="width:${Math.max(3, 100 * s[key] / max[key]).toFixed(0)}%"></b></i><em>${big(s[key])}</em></div>`;
  const troop = (k, tier) => {
    const s = regimentStats(info, k);
    const [tag, note] = TROOP_NOTES[k] ?? ['', ''];
    const a = info.abilities[k]?.[0];
    const men = ui.squad(k) || `${info.reg_sizes[k]} soldats`;
    return `<article class="troop" data-kind="${k}">
      <header><img src="${ui.icon(k)}" alt=""><div><b>${ui.regName(k)}</b><span class="tag">${tag}</span>
        <small>${men} · ${info.costs[k]} or</small></div><span class="tier" title="Débloquée au niveau ${tier} de la caserne">Niveau ${tier}</span></header>
      <p>${note}</p>
      ${stat('PV', 'hp', s)}${stat('Dégâts/s', 'dps', s)}${stat('Portée', 'reach', s)}${stat('Vitesse', 'speed', s)}
      <div class="traits">${troopTraits(info.troops[k], ui.plural).map((t) => `<span>${t}</span>`).join('')}</div>
      ${a ? `<div class="abil"><i style="background-color:${ui.tint(a.id)};background-image:${ui.abilityIcon(a.id)}"></i><div><b>${a.name}</b> ${a.desc}</div></div>` : ''}
    </article>`;
  };
  return `<div class="intro"><h3>${ui.name}</h3><p class="motto">${f.motto}</p>${ease(f.ease)}
      <p><b class="rule">${f.rule}.</b> ${f.pitch}</p></div>
    <div class="three">${list('Comment la jouer', f.steps, 'steps')}${list('Points forts', f.pros, 'pros')}${list('Points faibles', f.cons, 'cons')}</div>
    <h4>Ses troupes <small>chiffres d’un régiment complet ; une caserne s’améliore pour débloquer les suivantes</small></h4>
    ${factionHalls(info, id).map((h) => `<h5>${h.name}</h5><div class="troops">${h.troops.map((k, i) => troop(k, i + 1)).join('')}</div>`).join('')}`;
}

const HERO_STATS = [['hp', 'PV'], ['attack', 'Attaque/s'], ['armor', 'Armure'], ['move_speed', 'Vitesse'], ['mana', 'Mana']];
/** Fiche complète d'un héros (HTML). ui = { icon, abilityIcon(id), tint(id), keys: ['A', 'Z', 'E', 'R'] }. */
export function heroSheetHtml(info, id, ui) {
  const h = info.heroes.find((x) => x.id === id);
  if (!h) return '';
  const s = HERO_SHEETS[id] ?? { ease: 1, style: '', pros: [], cons: [] };
  const max = (key) => Math.max(...info.heroes.map((x) => x.stats[key][0]));
  return `<div class="intro hero-intro"><img src="${ui.icon}" alt=""><div><h3>${h.name}</h3><p class="motto">${h.role}</p>${ease(s.ease)}
      <p>${h.desc}</p></div></div>
    <div class="three">${list('Comment le jouer', [s.style], 'steps')}${list('Points forts', s.pros, 'pros')}${list('Points faibles', s.cons, 'cons')}</div>
    <h4>Ses sorts</h4><div class="spells">${h.spells.map(([name, desc], i) => {
    const k = h.kit[i];
    return `<article class="spell"><i style="background-color:${ui.tint(k.id)};background-image:${ui.abilityIcon(k.id)}"></i><div>
      <b>${name}</b> <kbd>${ui.keys[i] ?? ''}</kbd>${k.level > 1 ? `<span class="tag">dès le niveau ${k.level}</span>` : ''}
      <p>${desc}</p><small>Recharge ${num(k.cooldown)} s · ${num(k.mana)} mana</small></div></article>`;
  }).join('')}</div>
    <h4>Au niveau 1 <small>entre parenthèses : gain par niveau</small></h4>
    <div class="herostats">${HERO_STATS.map(([key, label]) => { const [v, g] = h.stats[key];
    return `<div class="st"><span>${label}</span><i><b style="width:${(100 * v / max(key)).toFixed(0)}%"></b></i><em>${num(v)}${g ? ` (+${num(g)})` : ''}</em></div>`; }).join('')}</div>`;
}
