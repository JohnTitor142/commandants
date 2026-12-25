// Icônes des compétences de troupe et des sorts de héros : de petites images pixel art 12 x 12 dessinées ici en texte
// (une lettre = une couleur de PALETTE, « . » = transparent), agrandies sans lissage. Module PUR (testé :
// test/icons.test.mjs) : `iconUrl(id)` renvoie une image SVG en « data: » prête pour un `background-image`.

export const SIZE = 12;

export const PALETTE = {
  k: '#14110c', w: '#f5efe0', s: '#b9c0c9', y: '#facc15', o: '#fb923c', r: '#ef4444', b: '#3b82f6', c: '#67e8f9',
  g: '#4ade80', p: '#a78bfa', n: '#8a5a2b',
};

const SHIELD = [
  '.kkkkkkkkkk.', 'kssssssssssk', 'ksbbbbbbbbsk', 'ksbbbyybbbsk', 'ksbbyyyybbsk', 'ksbbbyybbbsk',
  'ksbbbbbbbbsk', '.ksbbbbbbsk.', '.ksbbbbbbsk.', '..ksbbbbsk..', '...ksbbsk...', '....kssk....',
];
const DRUM = [
  '............', '..kkkkkkkk..', '.kwwwwwwwwk.', '.kwwwwwwwwk.', '..kkkkkkkk..', '.krrrrrrrrk.',
  '.krrrrrrrrk.', '.krrrrrrrrk.', '.krrrrrrrrk.', '..kkkkkkkk..', '.nn......nn.', '............',
];
const SWAP = (rows, from, to) => rows.map((row) => row.replaceAll(from, to));

const ICONS_VOLLEY = [
  '............', '............', 'rrnnnnnnnws.', '............', '............', '..rrnnnnnnws',
  '............', '............', 'rrnnnnnnnws.', '............', '............', '............',
];
const ICONS_OVERLOAD = [
  '............', '.....pp.....', '.....pp.....', '..p.pwwp.p..', '...pwwwwp...', '.pppwwwwppp.',
  '.pppwwwwppp.', '...pwwwwp...', '..p.pwwp.p..', '.....pp.....', '.....pp.....', '............',
];
const ICONS_GALLOP = [
  '.yy......yy.', '.yy......yy.', '.ys......sy.', '.ys......sy.', '.yy......yy.', '.yy......yy.',
  '.yyy....yyy.', '..yyy..yyy..', '..yyyyyyyy..', '...yyyyyy...', '............', '............',
];
const ICONS_FURY = [
  '.....r......', '.....rr.....', '....rrr.r...', '...rrrrrr...', '..rrroorrr..', '..rroooorr..',
  '.rrooyyoorr.', '.rrooyyoorr.', '.rrooyyoorr.', '..rroyyorr..', '..rroooorr..', '...rrrrrr...',
];
const ICONS_FIRE = [
  '....rrrr....', '..rr....rr..', '.r...rr...r.', '.r...rr...r.', 'r..........r', 'r.rrrwwrrr.r',
  'r.rrrwwrrr.r', 'r..........r', '.r...rr...r.', '.r...rr...r.', '..rr....rr..', '....rrrr....',
];

export const ICONS = {
  // --- bâtiments (content/buildings.py), boutons de construction d'un ouvrier
  tower: [
    '..s.ss.ss.s.', '..ssssssss..', '..kssssssk..', '...ssssss...', '...sskkss...', '...sskkss...',
    '...ssssss...', '...ssssss...', '...ssssss...', '...sskkss...', '..ssskksss..', '..ssskksss..',
  ],
  palisade: [
    '............', '..n...n...n.', '.nnn.nnn.nnn', '.nkn.nkn.nkn', '.nnn.nnn.nnn', 'nnnnnnnnnnnn',
    '.nnn.nnn.nnn', '.nnn.nnn.nnn', 'nnnnnnnnnnnn', '.nnn.nnn.nnn', '.nnn.nnn.nnn', '.kkk.kkk.kkk',
  ],
  workshop: [
    '............', '..ssssss....', '.sssssssss..', '.sssssssss..', '..ssssss....', '.....nn.....',
    '.....nn.....', '.....nn.....', '..kkknnkkk..', '.kkkkkkkkkk.', '...kkkkkk...', '..kkkkkkkk..',
  ],
  // --- augmentations (content/augments.py)
  pickaxe: [
    '............', '..sssss.....', '.swwwwwss...', '......swws..', '.....nn.sws.', '....nn...ws.',
    '...nn....ws.', '..nn.....ws.', '.nn......s..', 'nn..........', 'n...........', '............',
  ],
  chest: [
    '............', '............', '.nnnnnnnnnn.', 'nyyyyyyyyyyn', 'nnnnnnnnnnnn', 'nnnnnyynnnnn',
    'yyyyykkyyyyy', 'nnnnnyynnnnn', 'nnnnnnnnnnnn', 'nyyyyyyyyyyn', '.nnnnnnnnnn.', '............',
  ],
  nuggets: [
    '............', '.....yy.....', '....yywy....', '....yyyo....', '.....oo.....', '..yy....yy..',
    '.yywy..yywy.', '.yyyo..yyyo.', '..oo....oo..', 'nnnnnnnnnnnn', '.nnnnnnnnnn.', '............',
  ],
  // --- compétences de troupe (content/abilities.py)
  bulwark: SHIELD,
  shield_wall: SWAP(SHIELD, 'b', 'c'),
  pikes: [
    '............', '..w...w...w.', '.wsw.wsw.wsw', '..n...n...n.', '..n...n...n.', '..n...n...n.',
    '..y...y...y.', '..n...n...n.', '..n...n...n.', '..n...n...n.', '..n...n...n.', '..n...n...n.',
  ],
  volley: [
    '............', '............', 'rrnnnnnnnws.', '............', '............', '..rrnnnnnnws',
    '............', '............', 'rrnnnnnnnws.', '............', '............', '............',
  ],
  overload: [
    '............', '.....pp.....', '.....pp.....', '..p.pwwp.p..', '...pwwwwp...', '.pppwwwwppp.',
    '.pppwwwwppp.', '...pwwwwp...', '..p.pwwp.p..', '.....pp.....', '.....pp.....', '............',
  ],
  gallop: [
    '.yy......yy.', '.yy......yy.', '.ys......sy.', '.ys......sy.', '.yy......yy.', '.yy......yy.',
    '.yyy....yyy.', '..yyy..yyy..', '..yyyyyyyy..', '...yyyyyy...', '............', '............',
  ],
  // --- elfes et armée moderne (15/12) : premiers jets, réemploient les images ci-dessus avec d'autres couleurs
  precision: SWAP(ICONS_VOLLEY, 'r', 'g'),
  blade_dance: SWAP(ICONS_FURY, 'r', 'c'),
  designate: [
    '...gggggg...', '..g......g..', '.g...gg...g.', 'g...gggg...g', 'g...gwwg...g', 'g...gwwg...g',
    'g...gggg...g', 'g....gg....g', '.g...gg...g.', '..g......g..', '...gggggg...', '............',
  ],
  detonation: [
    'y....gg....y', '.y...gg...y.', '..y.gggg.y..', '....gwwg....', '..gggwwggg..', 'gggwwwwwwggg',
    'gggwwwwwwggg', '..gggwwggg..', '....gwwg....', '..y.gggg.y..', '.y...gg...y.', 'y....gg....y',
  ],
  sap: [
    '.........gg.', '.......gggg.', '.....ggggwg.', '....gggwwgg.', '...ggggwggg.', '...gggwgggg.',
    '...ggwgggg..', '...gwgggg...', '...wggg.....', '..n.....w...', '.n.....www..', 'n.......w...',
  ],
  ghost_charge: SWAP(ICONS_GALLOP, 'y', 'g'),
  run_and_gun: SWAP(ICONS_GALLOP, 'y', 's'),
  burst: SWAP(ICONS_FIRE, 'r', 'y'),
  emplace: SWAP(SHIELD, 'b', 's'),
  barrage: SWAP(ICONS_FIRE, 'r', 'o'),
  armor: SWAP(SHIELD, 'b', 'g'),
  // --- horde orque (15/12)
  war_cry: [
    '..........r.', 'kkk......r..', 'ksskk...r..r', 'kssssknn..r.', 'kssssnnnn.r.', 'kssssnnnn.rr',
    'kssssnnnn.r.', 'kssssknn..r.', 'ksskk...r..r', 'kkk......r..', '..........r.', '............',
  ],
  drumroll: DRUM,
  bloodletting: [
    '.....rr.....', '.....rr.....', '....rrrr....', '....rrrr....', '...rrrrrr...', '..rrwrrrrr..',
    '..rwrrrrrr..', '.rrwrrrrrrr.', '.rrrrrrrrrr.', '..rrrrrrrr..', '...rrrrrr...', '............',
  ],
  howl: SWAP(ICONS_GALLOP, 'y', 'o'),
  javelin_volley: SWAP(ICONS_VOLLEY, 'r', 'o'),
  smash: [
    '.......nnnn.', '......nnnnnn', '......nnnnnn', '......nnnnnn', '.....nnnnnn.', '....nn......',
    '...nn.......', '..nn........', '............', '.o..o..o..o.', 'o.oo.oo.oo.o', 'oooooooooooo',
  ],
  // --- morts-vivants, empire, steppes (15/12)
  sacrifice: [
    '...kkkkkk...', '..kwwwwwwk..', '.kwwwwwwwwk.', '.kwkkwwkkwk.', '.kwkgwwgkwk.', '.kwwwkkwwwk.',
    '..kwwwwwwk..', '..kwkwwkwk..', '...k.kk.k...', '.ww......ww.', 'wwwwwwwwwwww', '.ww......ww.',
  ],
  bone_wall: [
    '.w..w..w..w.', 'www.w.www.ww', '.w..w..w..w.', '.wkwwkkwwkw.', '.kwwwwwwwwk.', '.kwkkwwkkwk.',
    '.kwkkwwkkwk.', 'wwwwwkkwwwww', 'ssksssssskss', '.wkwkwwkwkw.', '.w.k.kk.k.w.', 'www.w..w.www',
  ],
  bone_armor: [
    '.wwwwkkwwww.', 'wwsswkkwssww', 'wwwwwwwwwwww', '.kkkkwwkkkk.', '.wwwwwwwwww.', '.wkkkwwkkkw.',
    '.wwwwwwwwww.', '..wkkwwkkw..', '..wwwwwwww..', '...wkwwkw...', '....wwww....', '.....ww.....',
  ],
  corpse_blast: [
    'g....gg....g', '.g..gyyg..g.', '..ggyyyygg..', '..gyyyyyyg..', '.gykkkkkkyg.', 'ggkwwwwwwkgg',
    'gykwkwwkwkyg', '.gkwwkkwwkg.', '..gkwwwwkg..', '.g.kwkkwk.g.', 'g...gggg...g', '..g......g..',
  ],
  feast: [
    'rr........rr', 'rrrrrrrrrrrr', '.rwwrwwrwwr.', '.rw.rw.rw.r.', '.r........r.', '.....ww.....',
    '...wwwwww...', '.r...ww...r.', '.r.wr.wr.wr.', '.rwwrwwrwwr.', 'rrrrrrrrrrrr', '.rr......rr.',
  ],
  bone_hail: SWAP(ICONS_VOLLEY, 'r', 'w'),
  // nains
  thunderclap: [
    '......yyyy..', '.....yyyy...', '....yyyy....', '...yyyyyyy..', '......yyy...', '.....yyy....',
    '....yyy.....', '...yy.......', '...y........', '.o..o..o..o.', 'o.oo.oo.oo.o', 'oooooooooooo',
  ],
  salvo: [
    '............', 'nnnnssssssyo', 'nn..........', '............', 'nnnnssssssyo', 'nn..........',
    '............', 'nnnnssssssyo', 'nn..........', '............', 'nnnnssssssyo', 'nn..........',
  ],
  shockwave: [
    '....ssss....', '....ssss....', '....ssss....', '.....nn.....', '.....nn.....', '.....nn.....',
    '..cc.nn.cc..', '.c...ww...c.', 'c..cwwwwc..c', 'c.c.wwww.c.c', '.c.cccccc.c.', '..cc....cc..',
  ],
  barricade: [
    '............', 'n.........n.', '.n...n...n.n', '..n.nnn.n...', 'ssssssssssss', '...nn.nnn...',
    '..n.nnn.n...', 'ssssssssssss', '.n..nnn..n..', 'n..n...n..n.', '..kkkkkkkk..', '............',
  ],
  grapeshot: [
    '..........o.', '.......o....', '.........s.o', '......s.....', 'kkkky...o.s.', 'kssskyo.....',
    'kssskyy.s.o.', 'kkkky.o....s', '.nn....s.o..', 'nkkn.....s..', 'nkkn...o....', '.nn.......s.',
  ],
  // escouades modernes
  frag: [
    '.....kk.....', '....kssk.yy.', '....kssk.y..', '...kkkkkky..', '..kggggggk..', '.kggwggggnk.',
    '.kgwgkggknk.', '.kggggggnnk.', '.kggkggkgnk.', '.kgggggnnnk.', '..kgnnnnnk..', '...kkkkkk...',
  ],
  sweep: [
    '............', '..........yy', 'kkk..kkkk.yo', 'ksskkssssyoo', 'kssssssssyyo', '.kkskkkk..yo',
    '..ksk.k...yy', '..ksk.......', '..kkk..yy...', '......y..y..', '...yy..yy..y', '..y..y......',
  ],
  suppress: [
    'y....y....y.', '.y...y...y..', '..y..y..y...', '...y.y.y....', '...ooooo....', '....oyo.....',
    '....kkk.....', '....ksk.....', '....ksk.....', '...kkskk....', '..k.nnn.k...', '.k..nnn..k..',
  ],
  headshot: [
    '....rrrr....', '..rr.rr.rr..', '.r...rr...r.', '.r........r.', 'r....kk....r', 'rrr.kwwk.rrr',
    'rrr.kwwk.rrr', 'r....kk....r', '.r........r.', '.r...rr...r.', '..rr.rr.rr..', '....rrrr....',
  ],
  shelling: [
    '.kk......kk.', '.kskk....ksk', '.kssk...kssk', '..kk.....kk.', '.....kk.....', '.....ksk....',
    '....kssk....', '.....kk.....', '.o....y...o.', 'oyo.oyyo.oyo', 'oyyoyyyyoyyo', 'rooyoooyoorr',
  ],
  breakthrough: [
    '............', '..kkkkk.....', '.kgggggkkkkk', '.kggwggsssss', '.kgggggkkkkk', 'kkkkkkkkkk..',
    'kggggggggggk', 'kggggggggggk', 'kskskskskskk', 'ksksksksksk.', '.kkkkkkkkk..', 'yy.yy.yy.yy.',
  ],
  pila: SWAP(ICONS_VOLLEY, 'r', 's'),   // volée de pilums des légionnaires (la tortue est devenue une formation)
  auxiliary_volley: SWAP(ICONS_VOLLEY, 'r', 'y'),
  piercing: [
    '............', '............', '..s.........', '...s........', 'r..ss.......', 'nnnnnnnnnnsw',
    'nnnnnnnnnnsw', 'r..ss.......', '...s........', '..s.........', '............', '............',
  ],
  discourse: [
    '............', '.......yy...', '.....yyyy.o.', '...yyyyyy..o', 'nyyyyyyyy.o.', 'nyyyyyyyy..o',
    'nyyyyyyyy.o.', '...yyyyyy..o', '..nnyyyyy.o.', '..nn...yy...', '..nn........', '............',
  ],
  repression: [
    '............', '..kkkkkkkkk.', '..ksssssssk.', '.kkkkkkkkkk.', '.knnk.......', '.knnkr......',
    'knnk..r.....', 'knnk.....r..', '.kk...r.....', '....r...rr..', '......rrrrr.', '.....rrrrr..',
  ],
  iron_charge: SWAP(ICONS_GALLOP, 'y', 's'),
  guard_stance: SWAP(SHIELD, 'b', 'y'),
  barbed: SWAP(ICONS_VOLLEY, 'r', 'c'),
  shoot_and_scoot: SWAP(ICONS_GALLOP, 'y', 'c'),
  feint: SWAP(ICONS_GALLOP, 'y', 'r'),
  lasso: [
    '...yyyyy....', '..yy...yy...', '.yy.....yy..', '.y.......y..', '.y.......y..', '.yy.....yy..',
    '..yy...yy...', '...yyyyyy...', '........yy..', '.........yy.', '..........yy', '...........y',
  ],
  khan_charge: SWAP(ICONS_FURY, 'r', 'c'),
  gale: SWAP(ICONS_OVERLOAD, 'p', 'c'),
  // --- sorts de héros (content/spells.py et content/heroes/)
  prayer: [
    '.....yy.....', '.....yy.....', '...yyyyyy...', '...yyyyyy...', '.....yy.....', '.....yy.....',
    '.w...yy...w.', 'www.gyyg.www', '.wwgggggggw.', '..wwggggww..', '...wwggww...', '.....ww.....',
  ],
  paladin_bash: [
    '..........y.', '.sssss..y..y', 'sbbybbs..y..', 'sbbybbs...y.', 'syyyyys.y..y', 'sbbybbs..y..',
    'sbbybbs...y.', 'sbbybbs.y..y', '.sbbbs...y..', '..sbs.....y.', '...s.....y..', '............',
  ],
  paladin_oath: [
    '............', '.sss....www.', 'sbbbs..wyyyw', 'sbybs..wyyyw', 'sbbbsccwyyyw', '.sbscwwcwyw.',
    '.sbscwwcwyw.', 'sbbbsccwyyyw', 'sbybs..wyyyw', 'sbbbs..wyyyw', '.sss....www.', '............',
  ],
  paladin_wall: [
    '............', 'y..y..y..y..', 'yy.yy.yy.yy.', 'wy.wy.wy.wy.', 'wy.wy.wy.wy.', 'wywwywwywwyw',
    'yyyyyyyyyyyy', 'wwwwwwwwwwww', 'yyyyyyyyyyyy', 'oooooooooooo', '............', '............',
  ],
  paladin_stand: [
    '.n..........', 'nywwwwwwwww.', '.nwbbbybbbw.', '.nwbbbybbbw.', '.nwbyyyyybw.', '.nwbbbybbbw.',
    '.nwbbbybbbw.', '.nwwwwwwwww.', '.nww.www.ww.', '.n...w......', 'ynyyyyyyyyy.', 'yyyyyyyyyyyy',
  ],
  rally: [
    '....gggg....', '....gwwg....', '....gwwg....', 'ggggwwwwgggg', 'gwwwwwwwwwwg', 'gwwwwwwwwwwg',
    'ggggwwwwgggg', '....gwwg....', '....gwwg....', '....gggg....', '............', '............',
  ],
  leap: [
    '.....cc.....', '....cccc....', '...cccccc...', '..cccwwccc..', '.cccwwwwccc.', '.....cc.....',
    '.....cc.....', '.....cc.....', '....cccc....', '..cccccccc..', '.cc......cc.', '............',
  ],
  taiko_shot: SWAP(DRUM, 'r', 'r'),
  taiko_gold: SWAP(DRUM, 'r', 'y'),
  taiko_morale: SWAP(DRUM, 'r', 'g'),
  taiko_ultimate: SWAP(DRUM, 'r', 'p'),
  gambler_dice: [
    '..kkkkkkkk..', '.kwwwwwwwwk.', '.kwkkwwkkwk.', '.kwkkwwkkwk.', '.kwwwwwwwwk.', '.kwwwkkwwwk.',
    '.kwwwkkwwwk.', '.kwwwwwwwwk.', '.kwkkwwkkwk.', '.kwkkwwkkwk.', '.kwwwwwwwwk.', '..kkkkkkkk..',
  ],
  gambler_draw: [
    '...kkkkkk...', '..kwwwwwwk..', '..kwppppwk..', '..kwpyypwk..', '..kwpyypwk..', '..kwppppwk..',
    '..kwpyypwk..', '..kwpyypwk..', '..kwppppwk..', '..kwwwwwwk..', '...kkkkkk...', '............',
  ],
  gambler_play: [
    '............', '.kkkk..kkkk.', 'kwwwwkkwwwwk', 'kwrrwwwwyywk', 'kwrrwkkwyywk', 'kwwwkwwkwwwk',
    '.kwkwppwkwk.', '.kwkwppwkwk.', '..kkwwwwkk..', '...kwwwwk...', '....kkkk....', '............',
  ],
  gambler_ultimate: [
    '...kkkkkk...', '..kwwwwwwk..', '.kwwwwwwwwk.', '.kwrrwwrrwk.', '.kwrrwwrrwk.', '.kwwwrrwwwk.',
    '..kwwwwwwk..', '..kwkwwkwk..', '...kkkkkk...', '............', '............', '............',
  ],
  basile_ember: [
    '............', '.oo.........', 'ooyo........', 'oywo...oo...', '.oo.n.oyyo..', '...n..oywo..',
    '..n....oo.n.', '.n........n.', 'n..........n', '..........oo', '.........oyo', '..........oo',
  ],
  basile_frost: [
    '..........c.', '.......c.ccc', '....c.ccc.c.', '...cwc.c..c.', '..ccwcc..ccc', 'wwcwwwcwc.c.',
    'wwcwwwcwc.c.', '..ccwcc..ccc', '...cwc.c..c.', '....c.ccc.c.', '.......c.ccc', '..........c.',
  ],
  basile_giant: [
    '.....gg.....', '....gggg....', '...gggggg...', '..gggwwggg..', '.....gg.....', '.....gg.....',
    '..g..gg..g..', '..gg.gg.gg..', '...gggggg...', '.....gg.....', '....nnnn....', '...nnnnnn...',
  ],
  basile_prism: [
    '....rrrr....', '..rroooorr..', '.rooyyyyoor.', '.ryyggggyyr.', 'royg.ww.gyor', 'rygb.ww.bgyr',
    'rygb.ww.bgyr', 'royg.ww.gyor', '.ryyggggyyr.', '.rooyyyyoor.', '..rroooorr..', '....rrrr....',
  ],
  helior_orb: [
    '.....y......', '.y...y...y..', '..y.....y...', '....ooo.....', '...oyyyo....', 'yy.oywyo.yy.',
    '...oyyyo....', '....ooo.....', '..y.....y...', '.y...y...y..', '.....y......', '............',
  ],
  helior_slam: [
    '..s..nn..s..', '.ws..nn..sw.', 'wwsssnnsssww', 'wwsssyysssww', 'wwsssyysssww', '.ws..nn..sw.',
    '..s..nn..s..', '.....nn.....', 'o....nn....o', '.oo..nn..oo.', '..yyooooyy..', '....yyyy....',
  ],
  helior_shine: [
    '............', '.....yy.....', '..y..yy..y..', '...y....y...', '....yyyy....', '.yy.ywwy.yy.',
    '.yy.ywwy.yy.', '....yyyy....', '...y....y...', '..y..yy..y..', '.....yy.....', '............',
  ],
  helior_noon: [
    'y....yy....y', '.y...yy...y.', '..y.oooo.y..', '...oyyyyo...', '..oyywwyyo..', 'yyoywwwwyoyy',
    'yyoywwwwyoyy', '..oyywwyyo..', '...oyyyyo...', '..y.oooo.y..', '.y...yy...y.', 'y....yy....y',
  ],
  dracula_bats: [
    '............', '.p........p.', '.pp.p..p.pp.', '.pppppppppp.', '..pprpprpp..', '...pppppp...',
    '....p..p....', 'p.p.........', 'ppp....p.p..', '.p.....ppp..', '........p...', '............',
  ],
  dracula_mist: [
    '............', '.p...pp...p.', 'pp..pppp..pp', 'ppp.prrp.ppp', 'pppppppppppp', 'pppppppppppp',
    'p.pp.pp.pp.p', 'p..p.pp.p..p', '.....pp.....', '............', '..s..ss..s..', 's..ss..ss..s',
  ],
  dracula_bite: [
    '............', '.rrrrrrrrrr.', 'rrrrrrrrrrrr', 'rwwkkkkkkwwr', '.wwkkkkkkww.', '.ww......ww.',
    '.ww......ww.', '..w......w..', '..r......r..', '.........r..', '..r.........', '............',
  ],
  dracula_night: [
    '....rrrr....', '..rrrrrrrr..', '.rrrr...rrr.', '.rrr.....rr.', 'rrr.......r.', 'rrr.........',
    'rrr.........', 'rrr.......r.', '.rrr.....rr.', '.rrrr...rrr.', '..rrrrrrrr..', '....rrrr....',
  ],
  drake_fire: [
    '............', '.......rr...', '..r...rooo..', '...r.rooyoo.', '.r..roowwyor', '..rrooywwyor',
    'rr..rooyyoor', '...r.roooor.', '..r...rrrr..', '.r..........', '............', '............',
  ],
  drake_roar: [
    'w..........w', 'wk........kw', 'wkk.kkkk.kkw', '.kkkkkkkkkk.', '.kkrkkkkrkk.', '..kkkkkkkk..',
    '..kwowwowk..', '...ooyyoo...', '..kwowwowk..', '..kkkkkkkk..', '...kkkkkk...', '............',
  ],
  drake_soar: [
    '............', 'bb........bb', 'bbb..kk..bbb', 'bbbb.kk.bbbb', '.bbbbkkbbbb.', '.bbbbkkbbbb.',
    '..bb.kk.bb..', '.....kk.....', '.....kk.....', '..y..oo..y..', '...y....y...', '............',
  ],
  drake_ultimate: [
    '.........oo.', '..o.....oy..', '.oy....roo..', 'roo...rrr...', 'rr..........', '......oo....',
    '.....oyo....', '....roo..o..', '....rr..oy..', '.......roo..', 'rrooyyoorrrr', '.rrrroorrrr.',
  ],
  relic_ember: [
    '............', '.....r......', '....rr..r...', '...rror.r...', '...rooorr...', '..rooyoor...',
    '..royyyor...', '..royywyor..', '..royywyor..', '...royyor...', '....rrrr....', '............',
  ],
  relic_frost: [
    '.....ww.....', '....wccw....', '....wccw....', '...wcccbw...', '...wccbbw...', '..wcccbbbw..',
    '..wcccbbbw..', '...wccbbw...', '...wccbbw...', '....wcbw....', '.....ww.....', '............',
  ],
  relic_crown: [
    '............', '............', '.y...yy...y.', '.yy..yy..yy.', '.yyy.yy.yyy.', '.yyyyyyyyyy.',
    '.yyyyyyyyyy.', '.yryybbyyry.', '.yyyyyyyyyy.', '.oooooooooo.', '............', '............',
  ],
  relic_seed: [
    '............', '.....gg..g..', '...g.gggg...', '...ggggg....', '.....gg.....', '.....nn.....',
    '....nnnn....', '...nnynnn...', '...nynnnn...', '...nnnnnn...', '....nnnn....', '............',
  ],
  relic_horn: [
    '............', '..........ww', '.........wyn', 'ww......wnn.', 'wyw....wnnn.', '.wnwwwwnnn..',
    '.wnnnnnnn...', '..wnnnnn....', '...yyyy.....', '............', '............', '............',
  ],
  relic_chalice: [
    '............', '..yyyyyyyy..', '..yrrrrrry..', '..yrrrrrry..', '..yyrrrryy..', '...yyrryy...',
    '....yyyy....', '.....yy.....', '.....yy.....', '....yyyy....', '...yyyyyy...', '............',
  ],
  relic_purse: [
    '............', '....n..n....', '....nyyn....', '.....oo.....', '....nnnn....', '...nnnnnn...',
    '..nnnyynnn..', '..nnyyyynn..', '..nnyyyynn..', '..nnnyynnn..', '...nnnnnn...', '............',
  ],
  relic_blade: [
    '.........www', '........wssw', '.......wssw.', '......wssw..', '.....wssw...', '....wssw....',
    '.rrwssw.....', '..rrsw......', '...rr.......', '..n.rr......', '.n...r......', '............',
  ],
  relic_echo: [
    '....pppp....', '...pcwwcp...', '...pwppwp...', '...pcwwcp...', '....pppp....', '.....yy.....',
    '.....yy.....', '.....nn.....', '.....nn.....', '.....nn.....', '.....nn.....', '.....yy.....',
  ],
  relic_hourglass: [
    '.nnnnnnnnnn.', '..swwwwwws..', '..syyyyyws..', '...syyyys...', '....syys....', '.....sys....',
    '....swys....', '...swwyws...', '..swyyyyws..', '..syyyyyys..', '.nnnnnnnnnn.', '............',
  ],
  relic_boots: [
    '............', '...nnnn.....', '...nooon.w..', '...nooonww..', '...nooonwww.', '...noooonw..',
    '...nooooon..', '..wnoooooon.', '.wwnooooooon', '...nnnnnnnnn', '...kk...kkk.', '............',
  ],
  relic_giant: [
    '............', '....gggg....', '...gccccg...', '..gccwwccg..', '..gcwwcccg..', '.gccwccccgg.',
    '.gcccccccgg.', '..gcccccgg..', '..ggcccggg..', '...gggggg...', '....gggg....', '............',
  ],
  boutefeu_keg: [
    '.....yo.....', '......w.....', '..o.kkkk.o..', '...knnnnk...', '...kssssk...', 'oo.knnnnk.oo',
    'yy.knnnnk.yy', 'oo.knnnnk.oo', '...kssssk...', '...knnnnk...', '..o.kkkk.o..', '.....oo.....',
  ],
  boutefeu_roll: [
    '............', '......kkkk..', 'w....knnonk.', '....knsnoonk', 'ww..ksnnooyk', '....knsnoook',
    'w...knnsbbbk', '....knnnsbbk', 'ww...knnnsk.', '......kkkk..', 'w.w.w.......', '............',
  ],
  boutefeu_frost: [
    '.....nn.....', '.....nn.....', '....kwwk....', '....kwwk....', '...kwwwwk...', '..kccwwcck..',
    '.kcccwcccck.', '.kcwwwwwcck.', '.kcccwcccck.', '..kcccccck..', '...kkkkkk...', '............',
  ],
  boutefeu_ultimate: [
    '...oooooo...', '..oyyyyyyo..', '.oyywwwwyyo.', '.oyyyyyyyyo.', '..rroyyorr..', '....oyyo....',
    '....oyyo....', '....oyyo....', '...royyor...', '..rooyyoor..', 'rrooyyyyoorr', '.rrrrrrrrrr.',
  ],
};

/** Couleur de fond (dégradé) de chaque icône : l'effet d'un coup d'œil (rouge = attaque, bleu = défense, jaune = vitesse,
 * vert = moral / soin, violet = magie). */
export const TINTS = {
  war_cry: '#7f1d1d', howl: '#854d0e', javelin_volley: '#7c2d12', smash: '#7c2d12', drumroll: '#4b3a22', bloodletting: '#450a0a',
  bone_hail: '#334155', sacrifice: '#3f3f46', bone_wall: '#4b3a22', bone_armor: '#1e3a8a', corpse_blast: '#14532d', feast: '#4c0519',
  thunderclap: '#7c2d12', salvo: '#7f1d1d', shockwave: '#155e75', barricade: '#4b3a22', grapeshot: '#7f1d1d',
  frag: '#4b3a22', sweep: '#7c2d12', suppress: '#334155', headshot: '#1f2937', shelling: '#7c2d12', breakthrough: '#854d0e',
  pickaxe: '#334155', chest: '#14532d', nuggets: '#312e81',
  tower: '#3b4252', wall: '#3b4252', gate: '#4b3a22', palisade: '#4b3a22', workshop: '#6b4423',
  bulwark: '#1e3a8a', shield_wall: '#155e75', pikes: '#7c2d12', volley: '#7c2d12', overload: '#4c1d95',
  gallop: '#854d0e',
  precision: '#14532d', blade_dance: '#155e75', designate: '#14532d', detonation: '#365314', sap: '#14532d', ghost_charge: '#14532d',
  run_and_gun: '#334155', burst: '#854d0e', emplace: '#334155', barrage: '#7c2d12', armor: '#14532d',
  prayer: '#14532d', pila: '#7c2d12', piercing: '#5b3a1e', discourse: '#7f1d1d', repression: '#334155',
  rally: '#14532d', leap: '#155e75', paladin_bash: '#1e3a5f', paladin_oath: '#334155', paladin_wall: '#5b4a12', paladin_stand: '#713f12',
  taiko_shot: '#7f1d1d', taiko_gold: '#854d0e', taiko_morale: '#14532d', taiko_ultimate: '#581c87',
  gambler_dice: '#78350f', gambler_draw: '#4c1d95', gambler_play: '#9f1239', gambler_ultimate: '#7f1d1d',
  basile_ember: '#7c2d12', basile_frost: '#155e75', basile_giant: '#365314', basile_prism: '#581c87',
  drake_fire: '#7c2d12', drake_roar: '#334155', drake_soar: '#155e75', drake_ultimate: '#7f1d1d',
  helior_orb: '#7c2d12', helior_slam: '#5b3a1e', helior_shine: '#854d0e', helior_noon: '#9a3412',
  dracula_bats: '#2e1065', dracula_mist: '#334155', dracula_bite: '#4c0519', dracula_night: '#1c0a1f',
  relic_ember: '#451a03', relic_frost: '#1e3a5f', relic_crown: '#4c1d95', relic_seed: '#14532d', relic_horn: '#334155', relic_chalice: '#2e1065',
  relic_purse: '#14532d', relic_blade: '#334155', relic_echo: '#312e81', relic_hourglass: '#1e3a5f', relic_boots: '#14532d', relic_giant: '#1f2937',
  boutefeu_keg: '#7c2d12', boutefeu_roll: '#854d0e', boutefeu_frost: '#1e3a8a', boutefeu_ultimate: '#581c87',
};
export const DEFAULT_TINT = '#3a3428';

const cache = new Map();

/** Image SVG (data:) de l'icône `id` ; une icône inconnue donne l'étoile arcanique. */
export function iconUrl(id) {
  if (cache.has(id)) return cache.get(id);
  const rows = ICONS[id] ?? ICONS.overload;
  let rects = '';
  rows.forEach((row, y) => {
    for (let x = 0; x < row.length; x++) {
      const c = PALETTE[row[x]];
      if (c) rects += `<rect x="${x}" y="${y}" width="1" height="1" fill="${c}"/>`;
    }
  });
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${SIZE} ${SIZE}" shape-rendering="crispEdges">${rects}</svg>`;
  // guillemets simples : l'URL est collée dans un attribut style="…" (encodeURIComponent laisse passer l'apostrophe)
  const url = `url('data:image/svg+xml,${encodeURIComponent(svg).replaceAll("'", '%27')}')`;
  cache.set(id, url);
  return url;
}

export const tintOf = (id) => TINTS[id] ?? DEFAULT_TINT;
