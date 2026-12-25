// Étape 1a : on prend un des 4 commandants et on commande ses régiments « à la Total War ».
//   clic gauche : choisir un régiment (Maj : ajouter / retirer) · glisser : sélection par rectangle · Ctrl+A : tous
//   clic droit glissé : tracer le premier rang de la ligne voulue (sa longueur = la largeur)
//   clic droit : avancer vers ce point · clic molette glissé, flèches, bord de l'écran, mini-carte : caméra · molette : zoom
import { boardHtml, remember } from './scoreboard.js';
import { applyMods, countOwned, draftHtml, draftOpen, ownedHtml, resultHtml, todo } from './augments.js';
import { PARAMS, PRESETS, formatParam, snap, activePreset, presetValues } from './params.js';
import { Application, Container, Graphics, Rectangle, RenderTexture, Sprite, Text, Texture } from 'pixi.js';
import { authToken, mountAccount, saveBestiary, saveKeybinds } from './account.js';
import { ControlGroups, groupLabel, groupMode } from './groups.js';
import { levelUps, statsTitle, xpProgress } from './herostats.js';
import { keepsMenu, MouseLock } from './mouselock.js';
import { combos, DOUBLE, handHtml, MarketPanel, stuck } from './heroes/gambler.js';
import { drawTaiko, lagFrom, TaikoGame, tranceHtml } from './heroes/taiko.js';
import { TAIKO_FX, taikoAim, TaikoFx } from './heroes/taikofx.js';
import { backing, melodyNote } from './heroes/taikomusic.js';
import { DiceTable, diePose, drawFx, drawGroundDie, drawHand, isOver, makeFx } from './heroes/gamblerfx.js';
import { BOUTEFEU_FX, BoutefeuFx, CELL as BIT_CELL, COLS as BIT_COLS, DELAY as BOUTEFEU_DELAY, Frozen, ICE as ICE_COL } from './heroes/boutefeufx.js';
import { ALTITUDE, CELL as DRAKE_CELL, COLS as DRAKE_COLS, blob, DELAY as DRAKE_DELAY, DRAKE_FX, DRAKE_SCALE, DrakeFx, flame, Marks, ROWS as DRAKE_ROWS, wings } from './heroes/drakefx.js';
import { aimFar, aimShapes, BASILE_FX, BasileFx, haloGauge } from './heroes/basilefx.js';
import { BasileLayer, drawShapes as drawBasile } from './heroes/basilelayer.js';
import { aimRange, biteShapes, LATE, powerGauge, TIDE_FX, tideAim, swarmPips, TideFx, TideMarks, VAMP_TINT, Vampires } from './heroes/tidefx.js';
import { biteTarget, preys } from './heroes/bite.js';
import { blessedSpell, fervorHtml, fervorView, KEEP_OP, oathShapes, PALADIN_FX, PaladinFx, paladinAim, unlinkText } from './heroes/paladinfx.js';
import { dayInfo, darkness, DayTime, drawClock, light, nightText } from './dayclock.js';
import { Creep, PX as CREEP_PX, SIZE as CREEP_SIZE } from './creep.js';
import { FLASHES, flashLight, fxLight, fxWave, GFX_KEY, readGfx, skyAt } from './lighting.js';
import { LightLayer } from './lightlayer.js';
import { AmbienceLayer } from './ambiencelayer.js';
import { ICONS, iconUrl, PALETTE, SIZE, tintOf } from './icons.js';
import { blocker, castMessage, cdLeft, clampToRange, SPELL_COLORS } from './spells.js';
import { activeKind, cycle, doubleClicker, doubleTapper, hpColor, MIXED, myHero, sameKind, sameKindInView, subgroups } from './selection.js';
import { ACTIONS, actionFor, comboOf, conflicts, groupFor, held, keyboardLayout, label as keyLabel, overridesOf, rebind,
  resolve } from './keybinds.js';
import { ANIM, KIND_MASK, Playback, REG_STATE, regPose, VAMPIRE, WorldState } from './protocol.js';
import {
  ANCHOR_Y, BLOOD, BOSS_KINDS, buildAtlas, DEATH, DRAKE, loadImage, loadTeamSheet, deathLength, FACTION_NAMES, falls, frameIndex, GUNS, HERO, heroSprite, KIND_NAMES, KIND_PLURAL,
  KIND_SCALE, KIND_TINT, MAGES, OWNER_COLORS, RANGED, SIGIL, SPITTER, WORKER_KINDS,
} from './atlas.js';
import { bossBars, bossNotice } from './bosses.js';
import * as lich from './lich.js';
import * as champ from './champions.js';
import { Blocks, ghostAlpha, mist, SPECTRE } from './dark.js';
import { BOAR, Mobs, SWAMP } from './mobs.js';
import { PROWLER, Raiders, SAPPER } from './raiders.js';
import * as ash from './ashdragon.js';
import { CELL as WORM_CELL, COLS as WORM_COLS, FEET as WORM_FEET, Sandworms, SCALE as WORM_SCALE, WORM, wormText } from './sandworm.js';
import { backArc, CELL as COL_CELL, Colossus, COLOSSUS, COLS as COL_COLS, FEET as COL_FEET, SCALE as COL_SCALE } from './colossus.js';
import { formCards, formWhy, levelTip, refillView } from './survivors.js';
import { defsFor, mixedCore, slotView } from './troops.js';
import { beat, FURY_FRAME, FURY_NOTE, FuryLook, furyOf, steam, targetAt } from './factions/orcs.js';
import { buffStyles, haloPrims, inFormation, SELECT_STYLE } from './halos.js';
import * as gamefx from './gamefx.js';
import { ARCANIST, drawMarkSigns, ElfFx } from './factions/elfes.js';
import { extent, formChoices, gapOf, middle, setSpreads, slotPoints } from './formations.js';
import { dust, harassers, harassRadii, harassShapes, Lassos, markShapes } from './factions/steppes.js';
import { cardData, MoraleTrend, gaugeView, moraleColor, TREND_STEPS } from './regbadge.js';
import { BONE_STYLE, bodyCount, bodyFx, Corpses } from './factions/undead.js';
import { loadVfxLayer } from './vfxlayer.js';
import * as vfx from './vfx.js';
import * as bossaoe from './bossaoe.js';
import { applyHits, DAMAGE_SPELLS, gamblerHurts, HIT_TINT, impactOf, isFoe, isRebel, MONSTER_KINDS, screenFloor, UnitGrid } from './impacts.js';
import * as empire from './factions/empire.js';
import { bondTip, CLERIC, linkEnds, previewLinks } from './factions/royaume.js';
import { bearersHtml, iconOf, relicAt, relicChip, relicNews, sheetHtml, slotsHtml } from './relics.js';
import { chipTitle, NEST, NEST_CELL, NEST_R, NEST_SCALE, nestAt, nestChip, nestLabel, nestNews, urgent } from './nests.js';
import { boxSelect, footprint, pickRegiment, pickSigil, planLine, sigilAt } from './controls.js';
import { sound } from './audio.js';
import { loadNature } from './nature.js';
import { buildDecor, buildingSprite, hallThumb, loadDecor } from './decor.js';
import { barracksOf, buildingEvents, buildMenu, countOf, hallsOf, nextBarracks, parseBuildings, placeProblem, wallCount, wallPreview } from './buildings.js';
import { affordable, forgeHtml } from './forge.js';
import { bestRecord, CONTINUE_NOTE, endButtons, ending, recordText, strength } from './endless.js';
import { researchRows, researchSig } from './research.js';
import { connect } from './net.js';
import { normalizeCode, roomFromSearch, roomKey, roomUrl } from './rooms.js';
import { EASE, FACTION_SHEETS, factionSheetHtml, HERO_SHEETS, heroSheetHtml } from './codex.js';
import { direction, hordeArrows, inWindow, roomStatus, screenFor, seatState, seatWindow } from './lobby.js';
import { addPing, PING_KINDS, pingWave, prunePings } from './teamping.js';
import { centerOn, clampCamera, EDGE_SPEED, edgeDir, miniToWorld, panDelta, viewRect } from './camera.js';
import { drawTerrain, Minimap } from './minimap.js';
import { counterHtml, placeBoxes, vignetteHtml } from './wavehud.js';
import { bestiaryHtml, discoveries, guestSeen, saveGuestSeen } from './bestiary.js';
import { onHigh } from './plateau.js';
import { gatePart, gatePieces, jointsOf, onWall, OPEN, wallRun, wallSummary } from './rampart.js';
import { branches, learnMessage, nodeState, spentByBranch } from './talents.js';
import { AlertTracker, PING_MS } from './alerts.js';
import { lastQueued, recruitState } from './recruit.js';
import * as mod from './factions/moderne.js';
import * as wk from './workers.js';
import { WAVER_TIP, waverText, waverView } from './waver.js';
import { UpgradeClicks, bldSummary, buildingAt } from './bldpanel.js';

/** Nom d'un régiment de ce type (escouade moderne : son nom ; sinon le pluriel du type). */
const regName = (k) => mod.regName(info, k, KIND_PLURAL);

const OWNER_NAMES = ['Bleu', 'Rouge', 'Vert', 'Jaune'];
const hud = document.getElementById('hud');
const recruitEl = document.getElementById('recruit');
// Clic droit sur une carte de recrutement = annuler la dernière recrue de ce type en file (remboursée)
recruitEl.addEventListener('contextmenu', (e) => {
  const b = e.target.closest('button[data-kind]');
  if (!b) return;
  e.preventDefault();
  if (b.classList.contains('worker')) { net.send({ t: 'train', n: -1 }); return; }
  const last = lastQueued(mine?.barracks, Number(b.dataset.kind));
  if (last) net.send({ t: 'cancel_recruit', ...last });
});
const actionsEl = document.getElementById('actions');
const menuEl = document.getElementById('menu');
const statsEl = document.getElementById('stats');
const talentsEl = document.getElementById('talents');   // arbre de talents (étape H5)
const bestiaryEl = document.getElementById('bestiary');
const bestiaryDot = document.querySelector('#bestiary-btn i');   // pastille : un monstre découvert, pas encore lu
let seenMobs = guestSeen();                             // identifiants des monstres rencontrés (compte ou invité)
let pickedMob = null;                                   // fiche affichée
const app = new Application();
await app.init({ resizeTo: window, background: '#1d2417', antialias: true, autoDensity: true,
  resolution: Math.min(window.devicePixelRatio || 1, 2) });
document.getElementById('game').appendChild(app.canvas);

// --- Textures : un seul atlas (packs CC0 recolorés), découpé en images ; pixel art = agrandi SANS lissage
const atlas = await buildAtlas();
const atlasPages = atlas.pages.map((c) => Texture.from(c).source);
for (const s of atlasPages) s.scaleMode = 'nearest';
const decorTex = await loadDecor();
const nature = await loadNature();         // sol, flore, arbres, animaux, nuages (décoratif : nature.js)
const nestImg = await loadImage('Nest');
const nestBase = Texture.from(nestImg);
nestBase.source.scaleMode = 'nearest';
const colossusImg = await loadImage('Colossus');            // boss : planche à part (colossus.js), [direction][colonne]
const colossusBase = Texture.from(colossusImg);
colossusBase.source.scaleMode = 'nearest';
const colossusTex = Array.from({ length: 8 }, (_, d) => Array.from({ length: COL_COLS }, (_, c) => new Texture({
  source: colossusBase.source, frame: new Rectangle(c * COL_CELL, d * COL_CELL, COL_CELL, COL_CELL) })));
const colossi = new Colossus();
const wormImg = await loadImage('Sandworm');               // boss : planche à part (sandworm.js), [direction][colonne]
const wormBase = Texture.from(wormImg);
wormBase.source.scaleMode = 'nearest';
const wormTex = Array.from({ length: 8 }, (_, d) => Array.from({ length: WORM_COLS }, (_, c) => new Texture({
  source: wormBase.source, frame: new Rectangle(c * WORM_CELL, d * WORM_CELL, WORM_CELL, WORM_CELL) })));
const worms = new Sandworms();
const lichImg = await loadImage('Lich');                    // boss : planche à part (lich.js), [direction][colonne]
const lichBase = Texture.from(lichImg);
lichBase.source.scaleMode = 'nearest';
const lichTex = Array.from({ length: 8 }, (_, d) => Array.from({ length: lich.COLS }, (_, c) => new Texture({
  source: lichBase.source, frame: new Rectangle(c * lich.CELL, d * lich.CELL, lich.CELL, lich.CELL) })));
const shrineImg = await loadImage('Phylactery');
const shrineBase = Texture.from(shrineImg);
shrineBase.source.scaleMode = 'nearest';
const shrineTex = [0, 1, 2, 3].map((i) => new Texture({ source: shrineBase.source, frame: new Rectangle(i * lich.SHRINE_CELL[0], 0, ...lich.SHRINE_CELL) }));
const ashImg = await loadImage('AshDragon');                // boss final : planche à part (ashdragon.js), [direction][colonne]
const ashBase = Texture.from(ashImg);
ashBase.source.scaleMode = 'nearest';
const ashTex = Array.from({ length: 8 }, (_, d) => Array.from({ length: ash.COLS }, (_, c) => new Texture({
  source: ashBase.source, frame: new Rectangle(c * ash.CELL, d * ash.CELL, ash.CELL, ash.CELL) })));
const dragons = new ash.AshDragons();
const dragonsAt = [];                                      // Dragons affichés à cette image : { id, x, y, alt }
const ashSprites = [];                                     // ombres, puis dépouilles
const liches = new lich.Liches();
const champs = new champ.Champions();
const mobs = new Mobs();                                    // sangliers, trolls des marais : leurs états
const blocks = new Blocks();                               // blocs de chevaliers noirs (dark.js)
let blocksT = 0;
const raiders = new Raiders();                             // sapeurs, rôdeurs, balistes (raiders.js)
const mobAt = [];                                          // … affichés à cette image : [id, type, x, y, hauteur]
const champAt = [];                                        // champions affichés à cette image : { c, x, y, h }
const lichAt = new Map();                                  // Rois-liches affichés à cette image : numéro -> { x, y }
const shrineSprites = [];                                  // reliquaires, puis débris et dépouilles
const wormsAt = [];                                         // Vers affichés à cette image : { x, y, ...Sandworms.see }
const wormSprites = [];                                    // trous refermés et corps
const ruinSprites = [];
const colossusAt = [];                                      // Colosses affichés à cette image : { x, y, d8, secs coincé }
const nestTex = [0, 1, 2].map((i) => new Texture({ source: nestBase.source, frame: new Rectangle(i * NEST_CELL[0], 0, ...NEST_CELL) }));
const relicLayer = new Container();       // reliques au sol (relics.js)
const creepLayer = new Container();       // corruption autour des nids (creep.js) : sur le sol, sous tout le reste
const nestLayer = new Container();        // nids de monstres (nests.js) : au sol, sous les unités
const vfxSprites = await loadVfxLayer();
const textures = atlas.frames.map((f) => new Texture({ source: atlasPages[f.page], frame: new Rectangle(f.x, f.y, f.w, f.h) }));

// Drake : planche à part (cases de 80 px), une par couleur de commandant ; drakeTex[commandant][ligne][colonne]
const drakeSheets = await loadTeamSheet('Drake');
const drakeTex = drakeSheets.map((c) => {
  const t = Texture.from(c);
  t.source.scaleMode = 'nearest';
  return Array.from({ length: DRAKE_ROWS }, (_, r) => Array.from({ length: DRAKE_COLS }, (_, k) => new Texture({ source: t.source,
    frame: new Rectangle(k * DRAKE_CELL, r * DRAKE_CELL, DRAKE_CELL, DRAKE_CELL) })));
});

// --- Scène : monde (caméra) > décor, repères des régiments, troupes au sol, volants, ordres en cours ; puis l'écran
const world = new Container();
const ground = new Graphics();            // emprises : terre des obstacles, dalles du QG, gisements
const plateauLayer = new Container();     // falaises et escaliers des plateaux, posés sur le sol peint
const decor = new Container();            // bâtiments, filons (triés de haut en bas)
const marks = new Graphics();
const unitsLayer = new Container();
const flyLayer = new Container();
// Boutefeu : roulade, barils, fiole, grande charge, bloc de glace (BoutefeuBits.png) ; bitTex[commandant][colonne]
const bitTex = (await loadTeamSheet('BoutefeuBits')).map((c) => {
  const t = Texture.from(c);
  t.source.scaleMode = 'nearest';
  return Array.from({ length: BIT_COLS }, (_, k) => new Texture({ source: t.source, frame: new Rectangle(k * BIT_CELL, 0, BIT_CELL, BIT_CELL) }));
});
const bitLayer = new Container();        // explosifs posés (par-dessus la mêlée : il faut les voir)
const iceLayer = new Container();        // blocs de glace sur les monstres gelés
const drakeGround = new Graphics();       // Drake : sol brûlé, zone des météorites (sous les unités)
const [champGround, champAir] = [new Graphics(), new Graphics()];   // champions : anneau et aire ; signe de leur pouvoir
const [ashGround, ashAir] = [new Graphics(), new Graphics()];     // Dragon de cendre : sol noirci ; flammes et souffle
const drakeAir = new Graphics();          // … flammes, boule, météorites (au-dessus des troupes, sous le dragon)
const drakeShadows = [0, 1, 2, 3].map(() => {
  const s = new Sprite();
  s.anchor.set(0.5);
  s.visible = false;
  return s;
});
const basileFx = new BasileFx();          // effets du héros Basile (heroes/basilefx.js) : deux calques, sol et air
const basileLayer = new BasileLayer(basileFx);
const tideFx = new TideFx();              // Excanor et Dracula (heroes/tidefx.js)
const tideMarks = new TideMarks();        // monstres ralentis, qui saignent ou vulnérables (Dracula)
const vampires = new Vampires();          // monstres relevés par Dracula, alliés
const tideLayer = new BasileLayer(tideFx);
const paladinFx = new PaladinFx();        // Paladin : liens, mur, étendard (heroes/paladinfx.js)
paladinFx.colors = OWNER_COLORS;
const paladinLayer = new BasileLayer(paladinFx);
const taikoFx = new TaikoFx();            // Taiko : ondes, zone de butin, chant, solo (heroes/taikofx.js)
taikoFx.tranceOf = (o) => heroInfo(o)?.trance ?? 0;
const taikoLayer = new BasileLayer(taikoFx);
const elfFx = new ElfFx();                // marques des elfes (factions/elfes.js)
const elfGround = new Graphics();
const elfAir = new Graphics();
// Lumière du jour : un voile qui MULTIPLIE le terrain et les bâtiments, et la même teinte sur les calques d'unités ; les
// effets, zones rouges, repères et barres gardent leurs couleurs
const nightVeil = new Graphics();
nightVeil.blendMode = 'multiply';
nightVeil.visible = false;
const lamps = new LightLayer(app, atlasPages[0], decorTex.halls[0].source.resource);   // ombres, lampes, nuages (lightlayer.js)
const air = new AmbienceLayer(app, lamps);  // brume, fumées, braises, halo des sorts (ambiencelayer.js)
air.haloFrom(vfxSprites.layer, [basileLayer.air, tideLayer.air, paladinLayer.air, taikoLayer.air, drakeAir]);
const dayTime = new DayTime();
const orders = new Graphics();
const halos = new Graphics();             // lueur de compétence de chaque soldat concerné (halos.js), en mode additif
halos.blendMode = 'add';
const corpses = new Sprite();             // cadavres et sang « cuits » (RenderTexture de la taille de la carte)
const dyingLayer = new Container();       // unités en train de mourir (animation jouée par le client)
const fx = new Graphics();                // flèches et sorts en vol (redessinés à chaque image)
const groundFx = new Graphics();          // effets AU SOL sous les unités : zone touchée, brûlures (vfx.js, `ground`)
const corpseRings = new Graphics();       // cadavres utilisables, cerclés de vert pâle (joueur mort-vivant : factions/undead.js)
const heroLabels = new Container();       // numéro de niveau à côté de la barre de vie de chaque héros
const regLabels = new Container();        // effectif restant de chaque régiment, sous son drapeau (regbadge.js)
world.addChild(nature.ground, plateauLayer, ground, creepLayer, corpses, nature.props, decor, nestLayer, nature.shade, nightVeil, lamps.veil, lamps.lit, air.mist, relicLayer, corpseRings, marks, groundFx, champGround, ashGround, drakeGround, basileLayer.ground, tideLayer.ground, paladinLayer.ground, taikoLayer.ground, elfGround, dyingLayer, unitsLayer, iceLayer, bitLayer, basileLayer.air, tideLayer.air, paladinLayer.air, taikoLayer.air, elfAir, champAir, ashAir, drakeAir, ...drakeShadows, flyLayer, air.air, nature.sky, lamps.glow, halos, fx, vfxSprites.layer, air.halo, orders, regLabels, heroLabels);
// Pings des alliés : par-dessus tout ; le texte garde la même taille à l'écran quel que soit le zoom
const pingGfx = new Graphics();
const pingLabels = new Container();
world.addChild(pingGfx, pingLabels);
// Héros (étape H3) : numéro de niveau = 4 textes Pixi créés une fois (un par commandant) ; on ne change leur contenu
// qu'à la montée de niveau (drawHeroBars).
const levelTexts = [0, 1, 2, 3].map(() => {
  const t = new Text({ text: '1', style: { fontFamily: 'sans-serif', fontSize: 22, fontWeight: 'bold', fill: '#fcd34d',
    stroke: { color: '#111111', width: 4 } }, resolution: 2 });
  t.anchor.set(1, 0.5);
  t.visible = false;
  heroLabels.addChild(t);
  return t;
});
// Effectif sous le drapeau : un texte Pixi par place de régiment (64 au plus), créé à la demande, réécrit seulement quand
// le nombre change ; taille constante à l'écran (échelle 1 / zoom).
const regTexts = [];
function regText(id) {
  let t = regTexts[id];
  if (!t) {
    t = new Text({ text: '', style: { fontFamily: 'sans-serif', fontSize: 17, fontWeight: 'bold', fill: '#ffffff',
      stroke: { color: '#111111', width: 4 } }, resolution: 2 });
    t.anchor.set(1, 0.5);
    regTexts[id] = t;
    regLabels.addChild(t);
  }
  return t;
}
// Textes posés sur la carte pour une image (risque de révolte…) : refaits à chaque drawMarks
const mapTexts = [];
let mapTextN = 0;
function mapText(text, x, y, color) {
  let t = mapTexts[mapTextN];
  if (!t) {
    t = mapTexts[mapTextN] = new Text({ text: '', style: { fontFamily: 'sans-serif', fontSize: 15, fontWeight: 'bold', fill: '#ffffff',
      stroke: { color: '#111111', width: 4 } }, resolution: 2 });
    t.anchor.set(0.5, 1);
    regLabels.addChild(t);
  }
  mapTextN += 1;
  if (t.text !== text) t.text = text;
  t.tint = color;
  t.visible = true;
  t.scale.set(1 / cam.z);
  t.position.set(x, y);
}
const screenLayer = new Graphics();        // rectangle de sélection (coordonnées écran)
app.stage.addChild(world, screenLayer);

let info = null;          // message « hello » : carte
let state = null;
let playback = null;
let sprites = [];
let me = null;            // mon commandant (0-3), null = spectateur
const ROOM = roomFromSearch(location.search);       // salon de cette page ('' = salon public)
const SEAT_KEY = roomKey('commandants.seat', ROOM);
let teamPings = [];                                 // pings des alliés affichés sur la carte (teamping.js)
let players = [];
let factions = [];        // faction de chaque commandant (message « players »)
// Faction voulue (menu principal) : on rejoint un commandant de cette faction, et on peut en changer en jeu
let myFaction = localStorage.getItem('commandants.faction') || 'royaume';
// Héros voulu (étape H6) : choisi au salon (ou avant la 1re vague), gardé d'une partie à l'autre
let myHeroPick = localStorage.getItem('commandants.hero') || 'socle';
let heroPicks = [];       // héros de chaque commandant (message « players »)
let records = {};         // meilleures vagues des comptes assis, par commandant (idem)
const market = new MarketPanel(document.getElementById('market'), (data) => net.send({ t: 'hero_input', data }));
const taiko = new TaikoGame();            // tambour du héros Taiko (heroes/taiko.js)
// Réglages du tambour : retard du son (ms, casque Bluetooth) et rythme facile
const TAIKO_KEY = 'commandants.taiko';
const taikoOpts = { lag: 0, easy: false };
try { Object.assign(taikoOpts, JSON.parse(localStorage.getItem(TAIKO_KEY) || '{}')); } catch { /* valeur abîmée : réglages par défaut */ }
taiko.easy = taikoOpts.easy;
let away = new Set();                     // commandants dont le joueur s'est déconnecté (siège réservé)
let selected = new Set();
let activeSub = null;     // type du sous-groupe actif de la sélection (étape C4)
// Groupes de contrôle (étape C3), gardés pour l'onglet (un rechargement les conserve) avec le commandant concerné
const GROUPS_KEY = roomKey('commandants.groups', ROOM);
let groups = new ControlGroups();
function saveGroups() { sessionStorage.setItem(GROUPS_KEY, JSON.stringify({ owner: me, groups })); }
function loadGroups(owner) {
  let saved = null;
  try { saved = JSON.parse(sessionStorage.getItem(GROUPS_KEY)); } catch { /* rien */ }
  groups = saved && saved.owner === owner ? ControlGroups.from(saved.groups) : new ControlGroups();
}
function centerOnRegs(ids) {
  const regs = ids.map((i) => state.regById[i]).filter(Boolean);
  if (!regs.length) return;
  const [top, bottom] = bars();
  centerOn(cam, regs.reduce((s, r) => s + r.cx, 0) / regs.length, regs.reduce((s, r) => s + r.cy, 0) / regs.length,
    app.screen.width, app.screen.height, top, bottom);
}
function useGroup(n, mode, now) {
  const mineSel = [...[...selected].filter((i) => state.regById[i]?.owner === me), ...[...crew].map((i) => wk.WID + i)];
  if (mode === 'set') { if (mineSel.length) groups.set(n, mineSel); }
  else if (mode === 'add') groups.add(n, mineSel);
  else if ((mode === 'merge' || mode === 'recall') && groups.get(n).length) {
    const regs = groups.get(n).filter((i) => i < wk.WID);
    const men = groups.get(n).filter((i) => i >= wk.WID).map((i) => i - wk.WID);
    const add = mode === 'merge';
    // l'armée d'abord : un groupe mêlé rappelle ses régiments, ses ouvriers seulement s'il n'a pas de régiment
    // ajouter (Maj) ne mêle pas les deux : la sélection en cours garde son camp
    if (regs.length && !(add && crew.size)) selectArmy(add ? [...selected, ...regs] : regs);
    else if (men.length && !(add && selected.size)) selectCrew(add ? [...crew, ...men] : men);
    if (!add && groups.tap(n, now)) {                          // double appui : la caméra va au groupe
      if (regs.length) centerOnRegs(regs);
      else centerOnWorkers(men);
    }
  }
  saveGroups();
  updateGroups();
  renderSelection();
  updateEco();
}
function updateGroups() {
  const el = document.getElementById('groups');
  el.replaceChildren(...groups.toJSON().flatMap((ids, n) => {
    if (!ids.length) return [];
    const b = document.createElement('button');
    b.className = 'grp';
    b.textContent = `${groupLabel(n)}`;
    b.title = `Groupe ${groupLabel(n)} : ${ids[0] >= wk.WID ? `${ids.length} ouvrier` : `${ids.length} régiment`}${ids.length > 1 ? 's' : ''} (double clic : y aller)`;
    b.classList.toggle('on', ids.every((i) => (i >= wk.WID ? crew.has(i - wk.WID) : selected.has(i))));
    b.addEventListener('click', () => useGroup(n, 'recall', performance.now()));
    return [b];
  }));
}
let mine = null;          // état privé de mon commandant : { gold, barracks, workers, train, depot, hero }
let workers = [];         // mes ouvriers (workers.js parseWorkers de me.workers)
let crew = new Set();     // ouvriers CHOISIS (numéros d'unité) ; jamais en même temps que des régiments
let mineAt = 0;           // heure de réception du dernier message « me » (recharges décomptées localement)
let aimAbil = null;       // compétence de troupe en visée (barricade) : { slot, ids, def }, ou null
let aiming = null;        // numéro du sort en visée, ou null
let wallFrom = null;      // Mur de lumière du Paladin : début du tracé [x, y] (carte), bouton gauche enfoncé
const drakeFx = new DrakeFx();   // effets du héros Drake en cours (heroes/drakefx.js)
let aimHarass = false;           // zone de « Harceler » en cours de choix (steppes)
const lassos = new Lassos();     // monstres pris au lasso
const drakeMarks = new Marks();  // monstres ralentis / enflammés par son cri
let drakeBurnAt = 0;
const boutefeuFx = new BoutefeuFx();   // explosifs du héros Boutefeu (heroes/boutefeufx.js)
const frozen = new Frozen();
const gamblerFx = [];     // duels et cartes abattues du Gambler en cours d'animation (heroes/gamblerfx.js)
const dice = new DiceTable();   // ses dés au sol
const vfxList = [];       // effets visuels en cours (voir vfx.js)
let prevBuffs = {};       // game.buffs du message précédent : un nouvel effet = une compétence qui vient de partir
const RAISE_SIZE = 44;      // px de carte : largeur de l'effet de relève des morts (cdx/bloom) autour d'un soldat relevé
let lastAoe = {};
const bossAoes = [];      // attaques de zone de boss annoncées (message « aoe » : bossaoe.js), tracées au sol qui se remplit
const spellFx = [];       // effets reçus (message « fx ») en cours d'affichage
// Impacts (impacts.js) : unités qui clignotent quand un tir ou un sort les touche, explosions entendues à l'impact
const pendingHits = [];   // { at, x, y, r, monsters }
const pendingBooms = [];  // { at, x, big }
let hitUntil = new Float64Array(0);   // par unité : heure (s) jusqu'à laquelle elle clignote
const unitGrid = new UnitGrid();
let sparkTokens = 0;      // étincelles de balles : au plus SPARK_RATE par seconde (beaucoup de tirs)
let sparkAt = 0;
const SPARK_RATE = 30;
const attackKinds = new Float32Array(64);   // attaquants visibles par type depuis la dernière image (sons d'attaque)
const rebelsAt = [];
const REBEL_TINT = 0xff8f7a;                  // révoltés de l'Empire : rougeâtres, avec un anneau rouge aux pieds
const mineMask = new Uint8Array(64);        // types de MES troupes (leur son passe en priorité)
const mineKinds = { has: (k) => mineMask[k] === 1 };
let spellSig = '';         // barre de sorts : signature des boutons affichés
let spellBarAt = 0;
let myHeroPrev = null;    // dernier `me.hero` reçu (pour repérer les montées de niveau)
const localFeed = [];     // messages du fil propres à ce joueur : { html, until (ms, performance.now) }
let pickedHq = false;     // château choisi d'un clic : le panneau propose de former des ouvriers
const alerts = new AlertTracker();   // « on m'attaque » (différences d'états, voir alerts.js)
let pings = [];                      // cercles de la mini-carte : { x, y, loud, t }
let lastAlert = null;                // { x, y } de la dernière alerte (touche « dernière alerte »)
let alertAt = 0;
function alertTick(now) {
  if (me === null || !state?.synced || !info || now - alertAt < 250) return;
  alertAt = now;
  if (game?.phase === 'lobby') { alerts.reset(); return; }        // un choix de faction refait la partie : pas des morts
  const snap = {
    owner: me,
    buildings: buildings.map((b) => ({ id: b.id, owner: b.owner, type: b.type, x: b.x, y: b.y, hp: b.hp, done: b.done,
      wall: !!info.buildings?.[b.type]?.wall })),
    regs: state.regs.map((r) => ({ id: r.id, owner: r.owner, kind: r.kind, cx: r.cx, cy: r.cy, alive: r.alive })),
    workers: workersAt(), hq: info.base && game ? { x: info.base[0], y: info.base[1], hp: game.hq } : null,
  };
  for (const a of alerts.update(now, snap)) {
    pings.push({ x: a.x, y: a.y, loud: a.loud, t: now });
    lastAlert = { x: a.x, y: a.y };
    sound.alert(a.loud);
    const name = a.cat === 'regiment' ? regName(a.what) : a.cat === 'building' ? info.buildings[a.what]?.name : a.cat === 'worker' ? 'Ouvrier' : 'Château';
    if (a.cat === 'building' && a.destroyed) continue;          // le serveur le dit déjà (« Votre … est détruit »)
    const text = a.cat === 'regiment' ? `${name} attaqués` : a.cat === 'hq' ? 'Le château est attaqué !'
      : a.cat === 'worker' ? 'Un de vos ouvriers est mort' : `${name} attaqué`;
    localFeed.push({ html: `<span class="lvl">⚠ ${escape(text)}</span>`, until: now + 6000 });
  }
  pings = pings.filter((p) => now - p.t < PING_MS);
}
const upClicks = new UpgradeClicks();   // bouton « Améliorer » : un double-clic n'annule pas
let pickedBld = null;     // bâtiment à moi choisi d'un clic (panneau : file de recrutement, recherche…)
let pickedDep = null;     // gisement choisi d'un clic (le panneau dit ce qu'il rapporte)
let buildings = [];       // bâtiments (message « buildings », commun à tous ; buildings.js parseBuildings)
let placing = null;       // bâtiment en cours de placement : { type, kind, from? } (fantôme ; palissade : from = début du tracé)
const bldSprites = new Map();   // place du bâtiment -> { c: Container, key } (sprites dans la couche du décor)
let placeGhost = null;    // fantôme du placement (sprite de caserne translucide)
let game = null;          // état de la partie (message « game ») : phase, vague, PV du QG, bilan

function drawMap(h) {
  ground.clear();
  nature.build(h);                          // sol, chemins, forêts des obstacles, flore, animaux
  buildDecor(decorTex, h, plateauLayer, decor);
  bldSprites.clear();                       // (buildDecor a vidé la couche du décor)
  placeGhost = null;
  lamps.setDecor(decor.children, h.base);
  lamps.setNature(nature);
  air.setMap(h);
  syncBuildings();
}

// --- Bâtiments (étape C1) : un sprite par bâtiment, refait quand son type / commandant / modèle / niveau change
function syncBuildings() {
  const seen = new Set();
  const welds = jointsOf(buildings);                       // raccords entre murs voisins, par tronçon qui les dessine
  for (const b of buildings) {
    const bone = factions[b.owner] === 'undead';           // sa barricade à lui est un mur d'os
    const gate = b.type === 6 ? { open: b.gate?.[0] >= OPEN, part: gatePart(buildings, b) } : null;
    const key = `${b.type}:${b.owner}:${b.hall}:${b.tier}:${b.ang}:${bone}:${gate ? `${gate.open}${gate.part}` : ''}:${welds.get(b.id)?.key ?? ''}`;
    let e = bldSprites.get(b.id);
    if (e && e.key !== key) { e.c.destroy({ children: true }); e = null; }
    if (!e) {
      e = { c: buildingSprite(decorTex, b.type, b.owner, b.hall, b.ang, b.tier, bone, gate, welds.get(b.id)), key };
      decor.addChild(e.c);
      bldSprites.set(b.id, e);
    }
    e.c.position.set(b.x, b.y);
    e.c.zIndex = b.y;
    e.c.alpha = b.done ? 1 : 0.45 + 0.4 * (b.prog / 100);
    seen.add(b.id);
  }
  for (const [id, e] of bldSprites) if (!seen.has(id)) { e.c.destroy({ children: true }); bldSprites.delete(id); }
  lamps.setBuildings(buildings.filter((b) => b.done).map((b) => ({ b, c: bldSprites.get(b.id).c })));
  air.setBuildings(info?.base && game ? [...buildings, { id: 991, type: 3, x: info.base[0], y: info.base[1] - 40, hp: (100 * game.hq) / game.hq_max, done: true }] : buildings);
}
/** Mes ouvriers vivants et leur position affichée : [{ id, x, y }]. */
function workersAt() {
  if (!state || me === null) return [];
  return workers.filter((w) => state.alive[w.id] && WORKER_KINDS.has(state.kind[w.id]) && ((state.flags[w.id] >> 5) & 3) === me)
    .map((w) => ({ id: w.id, x: sprites[w.id].x, y: sprites[w.id].y }));
}
function selectArmy(ids) {
  selected = new Set(ids);
  crew.clear();
  unpick();
}
function selectCrew(ids) {
  crew = new Set(ids);
  selected.clear();
  unpick();
}
function unpick() {
  pickedDep = null;
  pickedHq = false;
  pickedBld = null;
}
function centerOnWorkers(ids) {
  const at = workersAt().filter((w) => ids.includes(w.id));
  if (!at.length) return;
  const mean = (k) => at.reduce((a, w) => a + w[k], 0) / at.length;
  centerOn(cam, mean('x'), mean('y'), app.screen.width, app.screen.height, ...bars());
}
/** Ouvriers choisis disparus (tués, partie finie) : hors de la sélection ; plus personne pour bâtir = placement annulé. */
function pruneCrew() {
  if (!crew.size) return;
  const live = new Set(workersAt().map((w) => w.id));
  const n = crew.size;
  for (const id of crew) if (!live.has(id)) crew.delete(id);
  if (crew.size === n) return;
  if (!crew.size) stopPlacing();
  renderSelection();
}
/** Ouvrier suivant (touche N, bouton « Ouvrier ») : sans travail d'abord ; la caméra va sur lui. */
function selectNextWorker() {
  const id = wk.nextWorker(workers, crew.size === 1 ? [...crew][0] : -1);
  if (id < 0) return;
  selectCrew([id]);
  centerOnWorkers([id]);
  updateGroups();
  renderSelection();
}
/** Clic droit avec des ouvriers choisis : récolter, aider un chantier ou s'y rendre (workers.js orderAt). */
function orderCrew(x, y, queue) {
  const o = wk.orderAt(x, y, me, info.deposits, buildings, info.buildings, info.dep_r);
  net.send({ t: 'work', u: [...crew], queue, ...o });
  const at = o.do === 'mine' ? info.deposits[o.id] : o.do === 'build' ? buildings.find((b) => b.id === o.id) : null;
  const [px, py] = !at ? [x, y] : Array.isArray(at) ? at : [at.x, at.y];
  vfx.spawn(vfxList, 'burst', px, py, performance.now() / 1000, { r: at ? 40 : 18 / Math.min(1, cam.z),
    color: o.do === 'mine' ? 0xfacc15 : o.do === 'build' ? 0x4ade80 : 0xffffff });
}
function startPlacing(type, kind) {
  stopPlacing();
  if (!crew.size) {                                    // seuls les ouvriers bâtissent
    localFeed.push({ html: '<span class="lvl">Choisissez d’abord un ouvrier (touche N)</span>', until: performance.now() + 4000 });
    return;
  }
  placing = { type, kind };
  updateEco();
}
/** Modèles de caserne de ma faction. */
const myHalls = () => hallsOf(info?.halls, factions[me] || myFaction);
/** Raccourcis de construction : lance le placement s'il est permis (même règle que les boutons grisés du panneau). */
function buildHotkey(act) {
  const defs = info.buildings;
  let b = -1;
  let kind = -1;
  if (act === 'buildBarracks') {
    kind = nextBarracks(myHalls(), buildings, me);
    b = kind >= 0 ? 0 : -1;
  } else {
    b = defs.findIndex((d) => !d.hall && (act === 'buildWall' ? d.wall : act === 'buildTower' ? d.dps && !d.wall
      : act === 'buildWorkshop' ? !d.wall && !d.dps : false));
  }
  const d = defs[b];
  if (!d || (crew.size && (mine?.gold ?? 0) < d.cost) || (d.limit && wallCount(info, buildings, me, b) >= d.limit)) return;
  startPlacing(b, kind);
}
function stopPlacing() {
  placing = null;
  if (placeGhost) { placeGhost.destroy({ children: true }); placeGhost = null; }   // refait au prochain placement
  const tip = document.getElementById('place-tip');
  if (tip) tip.hidden = true;
}


const VEIL = 40000;                    // px : le voile de nuit déborde de la carte (caméra au bord, très dézoomée)
function setup(h) {
  info = h;
  setSpreads(h.spreads);
  aimAbil = null;
  aimHarass = false;
  lassos.clear();
  tideFx.clear();
  nightVeil.clear().rect(-VEIL, -VEIL, h.w + 2 * VEIL, h.h + 2 * VEIL).fill(0xffffff);
  unpick();                                          // (carte changée : ni les mêmes gisements, ni les mêmes bâtiments)
  basileFx.clear();                                  // (reconnexion : l'effet en cours revient par `me`)
  paladinFx.clear();
  stopTaiko();
  alerts.reset();
  state = new WorldState(h.cap);
  playback = new Playback(state, h.tick_rate, 0.2);
  for (const s of sprites) s.destroy();
  sprites = new Array(h.cap);
  for (let i = 0; i < h.cap; i++) {
    const s = new Sprite(textures[0]);
    s.anchor.set(0.5, ANCHOR_Y);
    s.visible = false;
    sprites[i] = s;
    unitsLayer.addChild(s);
  }
  drawMap(h);
  minimap.setup(h);
  renderBestiary();                                        // ouvert avant la connexion, ou stats changées au salon
  setupCorpses(h);
  fitCamera();
  buildEco();
  // Jeton de siège (sessionStorage : survit au rafraîchissement, propre à l'onglet) : on était en partie, on la
  // reprend directement ; sinon on reste au menu principal (la partie en cours se voit derrière).
  if (sessionStorage.getItem(SEAT_KEY) || wantPlay) joinGame();
}

let wantPlay = false;     // le joueur a cliqué « Rejoindre » (on rejoint aussi après une reconnexion)
let myColour = null;      // couleur (commandant) demandée au salon, gardée pour une reconnexion
let joining = false;      // demande partie, réponse « you » attendue
function joinGame() {
  wantPlay = true;
  joining = true;
  const name = (localStorage.getItem('commandants.name') || 'Commandant').slice(0, 16);
  const seat = sessionStorage.getItem(SEAT_KEY);
  const join = { t: 'join', name, faction: myFaction, hero: myHeroPick };
  if (seat) join.seat = seat;
  if (myColour !== null) join.owner = myColour;
  if (authToken()) join.auth = authToken();      // compte connecté : la partie compte pour son profil
  net.send(join);
}

// --- Caméra
const cam = { x: 0, y: 0, z: 0.25 };
// Hauteurs des barres du haut et du bas (zone visible de la carte entre les deux), relues au redimensionnement
let barsCache = null;
const bars = () => (barsCache ||= [document.getElementById('topbar').offsetHeight,
  document.getElementById('bottombar').offsetHeight]);
window.addEventListener('resize', () => { barsCache = null; });
function fitCamera() {
  if (!info) return;
  // la carte tient entre la barre du haut et la barre de commandes du bas
  const [top, bottom] = bars();
  const h = app.screen.height - top - bottom;
  cam.z = Math.min(app.screen.width / info.w, h / info.h) * 0.98;
  cam.x = (app.screen.width - info.w * cam.z) / 2;
  cam.y = top + (h - info.h * cam.z) / 2;
}
const toWorld = (sx, sy) => [(sx - cam.x) / cam.z, (sy - cam.y) / cam.z];

app.canvas.addEventListener('wheel', (e) => {
  e.preventDefault();
  const k = Math.exp(-e.deltaY * 0.0015);
  const z = Math.min(3, Math.max(0.1, cam.z * k));
  cam.x = e.clientX - ((e.clientX - cam.x) * z) / cam.z;
  cam.y = e.clientY - ((e.clientY - cam.y) * z) / cam.z;
  cam.z = z;
}, { passive: false });
app.canvas.addEventListener('contextmenu', (e) => e.preventDefault());

// Défilement au bord (étape C2) : réglages du menu, gardés dans ce navigateur
const CAM_KEY = 'commandants.camera';
const camOpts = { edge: true, speed: 1, lock: true, ...JSON.parse(localStorage.getItem(CAM_KEY) || '{}') };
const mouse = { x: -1, y: -1 };                    // -1 = hors de la fenêtre
window.addEventListener('pointermove', (e) => { mouse.x = e.clientX; mouse.y = e.clientY; });
document.documentElement.addEventListener('pointerleave', () => { mouse.x = mouse.y = -1; });
window.addEventListener('blur', () => { mouse.x = mouse.y = -1; });
{
  const on = document.getElementById('edge-on');
  const speed = document.getElementById('edge-speed');
  const show = () => { speed.nextElementSibling.textContent = `${Math.round(camOpts.speed * 100)} %`; speed.disabled = !camOpts.edge; };
  const save = () => { localStorage.setItem(CAM_KEY, JSON.stringify(camOpts)); show(); };
  const keep = document.getElementById('mouse-lock');
  keep.checked = camOpts.lock;
  keep.addEventListener('change', () => { camOpts.lock = keep.checked; save(); });
  on.checked = camOpts.edge;
  speed.value = Math.round(camOpts.speed * 100);
  on.addEventListener('change', () => { camOpts.edge = on.checked; save(); });
  speed.addEventListener('input', () => { camOpts.speed = speed.value / 100; save(); });
  show();
}

// Décor animé (nature.js) : réglage du menu, gardé dans ce navigateur ; coupé d'office si le système demande moins d'animations
{
  const on = document.getElementById('scenery-on');
  const saved = localStorage.getItem('commandants.scenery');
  on.checked = nature.animated = saved === null ? !matchMedia('(prefers-reduced-motion: reduce)').matches : saved === '1';
  on.addEventListener('change', () => { nature.animated = on.checked; localStorage.setItem('commandants.scenery', on.checked ? '1' : '0'); });
}

// Tambour : rythme facile, et réglage du décalage du son (on tape sur 10 bips, le jeu mesure le retard)
{
  const easy = document.getElementById('taiko-easy'), btn = document.getElementById('taiko-lag'), say = document.getElementById('taiko-lag-say');
  const save = () => localStorage.setItem(TAIKO_KEY, JSON.stringify(taikoOpts));
  const show = () => { say.textContent = `retard corrigé : ${taikoOpts.lag} ms`; };
  easy.checked = taikoOpts.easy;
  easy.addEventListener('change', () => { taikoOpts.easy = taiko.easy = easy.checked; save(); });
  show();
  let taps = null;
  const tap = (e) => {
    if (e.type === 'keydown' && (e.repeat || e.code !== 'Space')) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    taps.push(performance.now());
    say.textContent = `${taps.length} frappes`;
  };
  btn.addEventListener('click', () => {
    if (taps) return;
    if (!sound.ready) { say.textContent = 'le son est coupé : rétablissez-le d’abord'; return; }
    taps = [];
    const start = performance.now() + 1200, beats = Array.from({ length: 10 }, (_, i) => start + 500 * i);
    sound.taikoSong(beats.map((_, i) => ({ t: 0.5 * i, kind: 'tick', accent: i % 4 === 0 })), (start - performance.now()) / 1000);
    btn.textContent = 'Tapez sur Espace (ou ici) à chaque bip';
    say.textContent = '';
    window.addEventListener('keydown', tap, true);
    btn.addEventListener('pointerdown', tap);
    setTimeout(() => {
      window.removeEventListener('keydown', tap, true);
      btn.removeEventListener('pointerdown', tap);
      const lag = lagFrom(taps, beats);
      taps = null;
      btn.textContent = 'Régler le décalage du son';
      if (lag === null) say.textContent = 'trop peu de frappes, ou trop irrégulières : recommencez';
      else { taikoOpts.lag = lag; save(); show(); }
    }, 1200 + 500 * 10 + 300);
  });
}

// Plein écran : la souris ne peut plus passer sur un autre écran (mouselock.js) tant qu'on joue ; les menus rendent le
// curseur normal.
const mouseLock = new MouseLock(app.canvas, {
  wanted: () => camOpts.lock && !!document.fullscreenElement && menuEl.hidden, frozen: () => !!pan });
// Clic droit : jamais le menu du navigateur, où que ce soit (sauf dans un champ de texte, pour coller un code)
window.addEventListener('contextmenu', (e) => { if (!keepsMenu(e.target)) e.preventDefault(); });
function toggleFullscreen() {
  if (document.fullscreenElement) document.exitFullscreen?.();
  else document.documentElement.requestFullscreen?.().catch(() => {});
}
document.getElementById('fullscreen-btn').addEventListener('click', toggleFullscreen);

// Mini-carte : clic gauche (ou glisser) = centrer la caméra ; clic droit = envoyer les régiments choisis
const minimapEl = document.getElementById('minimap');
const minimap = new Minimap(minimapEl, OWNER_COLORS);
let miniDrag = false;
function miniPoint(e) {
  const r = minimapEl.getBoundingClientRect();
  return miniToWorld(e.clientX - r.left, e.clientY - r.top, r.width, r.height, info.w, info.h);
}
minimapEl.addEventListener('contextmenu', (e) => e.preventDefault());
minimapEl.addEventListener('pointerdown', (e) => {
  if (!info) return;
  e.preventDefault();
  const [wx, wy] = miniPoint(e);
  if (e.altKey && e.button !== 1) { sendPing(e.button === 2 ? 'help' : 'here', wx, wy); return; }
  if (e.button === 0) {
    miniDrag = true;
    try { minimapEl.setPointerCapture(e.pointerId); } catch { /* souris verrouillée : mouselock.js garde le glisser */ }
    const [top, bottom] = bars();
    centerOn(cam, wx, wy, app.screen.width, app.screen.height, top, bottom);
  } else if (e.button === 2 && crew.size && me !== null) orderCrew(wx, wy, e.shiftKey);
  else if (e.button === 2 && selected.size && me !== null) {
    const nest = nestAt(raidable(), wx, wy, 8 * info.w / minimapEl.width - NEST_R);
    if (nest) sendRaid(nest);
    else net.send({ t: 'line', regs: [...selected], ax: wx, ay: wy, bx: wx, by: wy, queue: e.shiftKey });   // = clic droit : avancer (Maj : à la suite)
  }
});
minimapEl.addEventListener('pointermove', (e) => {
  if (!miniDrag) return;
  const [wx, wy] = miniPoint(e);
  const [top, bottom] = bars();
  centerOn(cam, wx, wy, app.screen.width, app.screen.height, top, bottom);
});
minimapEl.addEventListener('pointerup', () => { miniDrag = false; });

// --- Souris : gauche = sélection, droit = ordre, molette (bouton du milieu) = déplacer la caméra
let pan = null;
let box = null;           // { x0, y0, x1, y1 } en coordonnées écran
let order = null;         // { ax, ay, bx, by } en coordonnées monde
app.canvas.addEventListener('pointerdown', (e) => {
  if (e.altKey && e.button !== 1) {                  // Alt + clic = ping aux alliés, sans toucher à la sélection
    e.preventDefault();
    sendPing(e.button === 2 ? 'help' : 'here', ...toWorld(e.clientX, e.clientY));
    return;
  }
  if (placing && e.button !== 1) {                 // placement d'un bâtiment : clic gauche = poser, clic droit = annuler
    if (e.button === 0 && info.buildings[placing.type]?.wall) {   // palissade : on trace en glissant, posée au relâcher
      placing.from = toWorld(e.clientX, e.clientY);
      return;
    }
    if (e.button === 0) {
      const [x, y] = toWorld(e.clientX, e.clientY);
      net.send({ t: 'construct', b: placing.type, x: Math.round(x), y: Math.round(y), kind: placing.kind, u: [...crew],
        queue: e.shiftKey || !!placing.next });
      if (e.shiftKey) { placing.next = true; return; }                // Maj : à la suite, et on continue à poser
    }
    stopPlacing();
    return;
  }
  if (aimAbil) {                                  // visée d'une compétence de troupe : mêmes gestes qu'un sort
    if (e.button === 0) sendAbilityAt(...toWorld(e.clientX, e.clientY));
    if (e.button !== 1) { aimAbil = null; return; }
  }
  if (aimHarass) {                                // zone à harceler
    if (e.button === 0) sendHarass(...toWorld(e.clientX, e.clientY));
    if (e.button !== 1) { aimHarass = false; return; }
  }
  if (aiming !== null) {                          // visée d'un sort : clic gauche = lancer, clic droit = annuler
    if (e.button === 0 && mine?.hero?.spells?.[aiming]?.id === 'paladin_wall' && heroAt[me]) {   // le mur se trace : il part au relâcher
      wallFrom = clampToRange(...heroAt[me], ...toWorld(e.clientX, e.clientY), mine.hero.spells[aiming].range);
      return;
    }
    if (e.button === 2) wallFrom = null;
    if (e.button === 0 && !castAt(aiming, ...toWorld(e.clientX, e.clientY))) return;   // rien à viser là : on continue
    if (e.button !== 1) { aiming = null; return; }
  }
  if (e.button === 1) {
    pan = { x: e.clientX, y: e.clientY };
    e.preventDefault();
    // Curseur verrouillé pendant le glisser : il ne sort plus sur l'autre écran (Échap relâche). Repli : capture du pointeur.
    if (!mouseLock.on) {
      try {
        const lock = app.canvas.requestPointerLock?.();
        lock?.catch?.(() => {});
      } catch { /* refusé : on garde le pan normal */ }
    }
    try { app.canvas.setPointerCapture(e.pointerId); } catch { /* pas grave */ }
  }
  else if (e.button === 0) {
    box = { x0: e.clientX, y0: e.clientY, x1: e.clientX, y1: e.clientY, add: e.shiftKey, same: e.ctrlKey };
  }
  else if (e.button === 2 && crew.size && me !== null) orderCrew(...toWorld(e.clientX, e.clientY), e.shiftKey);
  else if (e.button === 2 && selected.size) {
    const [x, y] = toWorld(e.clientX, e.clientY);
    order = { ax: x, ay: y, bx: x, by: y, nest: me !== null ? nestAt(raidable(), x, y, 10 / cam.z) : null };
  }
});
document.addEventListener('pointerlockchange', () => {   // Échap (ou perte du focus) relâche le curseur : fin du pan
  if (document.pointerLockElement !== app.canvas) pan = null;
});
window.addEventListener('pointermove', (e) => {
  if (pan) {
    const { dx, dy } = panDelta(e, pan, document.pointerLockElement === app.canvas);
    cam.x += dx;
    cam.y += dy;
    pan = { x: e.clientX, y: e.clientY };
  }
  if (box) { box.x1 = e.clientX; box.y1 = e.clientY; }
  if (order) {
    [order.bx, order.by] = toWorld(e.clientX, e.clientY);
    if (order.nest && Math.hypot(order.bx - order.ax, order.by - order.ay) * cam.z > 25) order.nest = null;   // il trace une ligne
  }
});
window.addEventListener('pointerup', (e) => {
  if (e.button === 0 && wallFrom) {                // fin du tracé du Mur de lumière
    const from = wallFrom;
    wallFrom = null;
    const sp = aiming !== null ? mine?.hero?.spells?.[aiming] : null;
    if (sp?.id === 'paladin_wall') net.send(castMessage(aiming, sp, ...from, undefined, toWorld(e.clientX, e.clientY)));
    aiming = null;
    return;
  }
  if (e.button === 0 && placing?.from) {           // fin du tracé d'une palissade
    const [ax, ay] = placing.from;
    const [bx, by] = toWorld(e.clientX, e.clientY);
    net.send({ t: 'construct', b: placing.type, x: Math.round(ax), y: Math.round(ay), x2: Math.round(bx), y2: Math.round(by),
      u: [...crew], queue: e.shiftKey || !!placing.next });
    const again = e.shiftKey ? placing.type : -1;                         // Maj : on continue à tracer, à la suite
    stopPlacing();
    if (again >= 0) { startPlacing(again, -1); if (placing) placing.next = true; }
    return;
  }
  if (e.button === 1) {
    pan = null;
    if (document.pointerLockElement === app.canvas && !mouseLock.on) document.exitPointerLock();
  }
  if (e.button === 0 && box) {
    finishSelection(box, e.timeStamp);
    box = null;
  }
  if (e.button === 2 && order) {
    if (order.nest) sendRaid(order.nest);
    else net.send({ t: 'line', regs: [...selected], ax: order.ax, ay: order.ay, bx: order.bx, by: order.by, queue: e.shiftKey });
    order = null;
  }
});

const workClick = doubleClicker();  // … et sur un ouvrier
const regClick = doubleClicker();   // double-clic sur un régiment (heure de l'ÉVÉNEMENT : une image lente ne le fausse pas)
/** Mon Drake sous le point (il est dessiné bien plus grand que sa case, et plus haut), ou -1. */
function pickDrake(x, y) {
  const p = heroAt[me];
  if (!p || heroPicks[me] !== 'drake' || Math.hypot(x - p[0], y - (p[1] - ALTITUDE)) > 60) return -1;
  return heroInfo(me)?.reg ?? -1;
}
function finishSelection(b, t) {
  if (me === null || !state) return;
  const sp = info.spacing;
  const [x0, y0] = toWorld(b.x0, b.y0);
  const [x1, y1] = toWorld(b.x1, b.y1);
  const small = Math.abs(b.x1 - b.x0) < 6 && Math.abs(b.y1 - b.y0) < 6;
  let ids = small ? [pickSigil(state.regs, x1, y1, me, cam.z), pickRegiment(state.regs, x1, y1, me, sp, 40 / Math.min(1, cam.z)), pickDrake(x1, y1)]
    .filter((i) => i >= 0).slice(0, 1)   // le sigle d'abord, puis l'emprise
    : boxSelect(state.regs, x0, y0, x1, y1, me, sp);
  // Ctrl + clic sur un régiment : tous mes régiments du même type
  if (small && b.same && ids.length) {
    const kind = state.regById[ids[0]].kind;
    ids = sameKind(state.regs, kind, me);
    activeSub = kind;
  }
  // Double-clic sur un régiment (< 350 ms, même régiment) : ses semblables visibles à l'écran
  const double = regClick(small && ids.length && !b.same ? ids[0] : -1, t);
  if (double) {
    const kind = state.regById[ids[0]].kind;
    const [vt, vb] = bars();
    ids = sameKindInView(state.regs, kind, me, viewRect(cam, app.screen.width, app.screen.height, vt, vb));
    activeSub = kind;
  }
  // Ouvriers : un clic dessus le choisit (double clic : tous ceux à l'écran) ; un rectangle ne les prend que s'il ne
  // contient aucun régiment (l'armée d'abord, comme dans tout RTS)
  const at = workersAt();
  let men = [];
  if (small) {
    const w = ids.length && pickSigil(state.regs, x1, y1, me, cam.z) === ids[0] ? -1 : wk.pickWorker(at, x1, y1, Math.max(16, 12 / cam.z));
    if (w >= 0) {
      ids = [];
      men = [w];
      if (workClick(w, t) || b.same) {
        const [vx0, vy0, vx1, vy1] = viewRect(cam, app.screen.width, app.screen.height, ...bars());
        men = wk.boxWorkers(at, vx0, vy0, vx1, vy1);
      }
    }
  } else if (!ids.length) men = wk.boxWorkers(at, x0, y0, x1, y1);
  if (men.length) {
    if (!b.add || !crew.size) selectCrew(men);
    else { unpick(); for (const i of men) (small && men.length === 1 && crew.has(i) ? crew.delete(i) : crew.add(i)); }
    updateEco();
    renderSelection();
    return;
  }
  const found = small && !ids.length ? relicAt(game?.relics?.ground, x1, y1, 8 / cam.z) : null;
  if (found) { relicOpen = { id: found.id, mine: false }; renderRelic(); return; }    // relique au sol : sa fiche (la sélection reste)
  unpick();
  if (b.add && !ids.length) return;                 // Maj + clic à côté : la sélection reste
  crew.clear();
  if (small && !ids.length) {                       // ni troupe ni ouvrier : un de mes bâtiments, un gisement, le château
    pickedBld = buildingAt(buildings, me, x1, y1, info.buildings)?.id ?? null;
    const d = pickedBld !== null ? -1 : (info.deposits || []).findIndex(([dx, dy]) => Math.hypot(dx - x1, dy - y1) < info.dep_r + 6);
    if (d >= 0) pickedDep = d;
    else if (pickedBld === null && info.base && Math.hypot(info.base[0] - x1, info.base[1] - y1) < info.base[2] + 30) pickedHq = true;
  }
  if (!b.add) selected = new Set(ids);
  else for (const i of ids) (small && selected.has(i) && !b.same && !double ? selected.delete(i) : selected.add(i));
  updateEco();
  renderSelection();
}

document.getElementById('form').addEventListener('click', () => {      // ouvre la fiche du château : on y choisit quoi former
  unpick();
  crew.clear();
  selected = new Set();
  pickedHq = true;
  updateEco();
  renderSelection();
});
document.getElementById('refill').addEventListener('click', () => {
  const v = refillView(selectedRegs().map((r) => r.id), mine?.refill, game?.levels);
  if (v?.ok) net.send({ t: 'refill', regs: v.ids });
});
document.getElementById('next-worker').addEventListener('click', selectNextWorker);

// Son : le navigateur n'en autorise qu'après une action de l'utilisateur
for (const ev of ['pointerdown', 'keydown']) window.addEventListener(ev, () => sound.unlock());
const soundEl = document.getElementById('snd');
const showSound = (on) => { if (soundEl) soundEl.textContent = on ? 'activé' : 'coupé'; };
sound.onChange = showSound;
showSound(sound.on);

/** Rectangle du monde visible à l'écran [x0, y0, x1, y1] et proximité 0,25..1 selon le zoom (pour le son). */
function view() {
  return [-cam.x / cam.z, -cam.y / cam.z, (app.screen.width - cam.x) / cam.z, (app.screen.height - cam.y) / cam.z];
}
const nearness = () => Math.min(1, Math.max(0.25, cam.z));
const panOf = (x, v) => ((x - v[0]) / (v[2] - v[0])) * 2 - 1;
const inView = (x, y, v) => x > v[0] && x < v[2] && y > v[1] && y < v[3];
// Son d'événement placé sur la carte : panoramique selon x, plus bas de loin ou hors de l'écran
function playCue(name, x, y, loud = 1) {
  if (!name) return;
  const v = view();
  sound.cue(name, panOf(x, v), inView(x, y, v) ? nearness() : 0.15, loud);
}
// Événement (gamefx.EVENTS) : animation pixelfx au point (x, y) + son ; `loud` > 1 pour ce qui touche le joueur
function eventFx(ev, x, y, { delay = 0, loud = 1, size } = {}) {
  const e = gamefx.EVENTS[ev];
  vfx.spawn(vfxList, 'anim', x, y, performance.now() / 1000, { anim: e.anim, size: screenFloor(size ?? e.size, cam.z), delay });
  if (delay > 0) setTimeout(() => playCue(e.cue, x, y, loud), delay * 1000);
  else playCue(e.cue, x, y, loud);
}

// --- Raccourcis (étape C1) : défauts + surcharges du joueur. Invité : gardées dans ce navigateur ; connecté :
// enregistrées avec le compte (PUT /api/keybinds) et retrouvées sur un autre ordinateur.
const BINDS_KEY = 'commandants.keybinds';
let accountBinds = null;               // surcharges du compte connecté (null = invité)
let layout = null;                     // carte du clavier (lettres réellement gravées), si le navigateur la donne
let overrides = guestBinds();          // surcharges en vigueur (celles du compte, ou de l'invité)
let capturing = null;                  // { action, slot } : on attend la nouvelle touche
function guestBinds() {
  try { return JSON.parse(localStorage.getItem(BINDS_KEY)) || {}; } catch { return {}; }
}
let binds = resolve(overrides);
function applyOverrides(o) {
  overrides = o;
  binds = resolve(o, layout);
  renderKeybinds();
}
function setBinds(next) {
  const o = overridesOf(next, layout);
  if (accountBinds) { accountBinds = o; saveKeybinds(o).catch(() => {}); }
  else localStorage.setItem(BINDS_KEY, JSON.stringify(o));
  applyOverrides(o);
}
// Connexion : les raccourcis du compte remplacent ceux de l'invité ; un compte qui n'en a pas encore (nouveau)
// adopte ceux que le joueur s'était réglés en invité. Déconnexion (null) : retour à ceux de l'invité.
function useAccountKeybinds(o) {
  const guest = guestBinds();
  if (o === null) { accountBinds = null; applyOverrides(guest); }
  else if (!Object.keys(o).length && Object.keys(guest).length) {
    accountBinds = guest;
    saveKeybinds(guest).catch(() => {});
    applyOverrides(guest);
  } else { accountBinds = o; applyOverrides(o); }
}
function renderKeybinds() {
  const list = document.getElementById('keybind-list');
  const bad = conflicts(binds);
  list.replaceChildren();
  const soundKey = document.getElementById('snd-key');
  if (soundKey) soundKey.textContent = binds.sound.length ? keyLabel(binds.sound[0], layout) : '(aucune touche)';
  for (const a of ACTIONS) {
    const row = document.createElement('div');
    row.className = 'kb-row';
    row.append(Object.assign(document.createElement('span'), { textContent: a.label }));
    const keys = binds[a.id];
    for (let slot = 0; slot < 2; slot++) {
      const b = document.createElement('button');
      const combo = keys[slot];
      const waiting = capturing && capturing.action === a.id && capturing.slot === slot;
      b.textContent = waiting ? 'Appuyez…' : combo ? keyLabel(combo, layout) : '—';
      b.className = `kb-key${waiting ? ' wait' : ''}${combo && bad[combo] ? ' clash' : ''}`;
      if (combo && bad[combo]) b.title = 'Touche utilisée par plusieurs actions';
      b.disabled = slot > keys.length;                    // pas de 2e touche tant que la 1re est vide
      b.addEventListener('click', () => { capturing = { action: a.id, slot: Math.min(slot, keys.length) }; renderKeybinds(); });
      row.append(b);
    }
    list.append(row);
  }
}
// Pendant la saisie d'une touche : elle est captée AVANT le jeu et le menu (phase de capture).
// Échap annule, Retour arrière / Suppr efface ; un modificateur seul (Ctrl, Maj…) attend la touche qui suit.
window.addEventListener('keydown', (e) => {
  if (!capturing) return;
  e.preventDefault();
  e.stopImmediatePropagation();
  const { action, slot } = capturing;
  if (e.code === 'Escape') { capturing = null; renderKeybinds(); return; }
  if (e.code === 'Backspace' || e.code === 'Delete') { capturing = null; setBinds(rebind(binds, action, slot, null)); return; }
  const combo = comboOf(e);
  if (!combo) return;
  capturing = null;
  setBinds(rebind(binds, action, slot, combo));
}, true);
document.getElementById('keybind-reset').addEventListener('click', () => { capturing = null; setBinds(resolve({}, layout)); });
keyboardLayout().then((m) => { layout = m; applyOverrides(overrides); });
renderKeybinds();

// --- Clavier : raccourcis modifiables (keybinds.js), liés aux touches PHYSIQUES (e.code), pas aux lettres
const pressed = new Set();             // codes physiques enfoncés (caméra)
window.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    if (!bestiaryEl.hidden) { showBestiary(false); return; }
    if (!scoresEl.hidden && menuEl.hidden) { showScores(null); return; }
    if ((aiming !== null || aimAbil || aimHarass) && menuEl.hidden) { aiming = null; aimAbil = null; aimHarass = false; return; }
    if (placing && menuEl.hidden) { stopPlacing(); return; }
    if (!draftEl.hidden && menuEl.hidden) { foldDraft(true); return; }
    if (!cardsEl.hidden && menuEl.hidden) { cardsEl.hidden = true; return; }
    if (!forgeEl.hidden && menuEl.hidden) { forgeEl.hidden = true; return; }
    if (!relicEl.hidden && menuEl.hidden) { relicOpen = null; renderRelic(); return; }
    if (!talentsEl.hidden && menuEl.hidden) { showTalents(false); return; }
    if (!menuEl.hidden) { menuBack(); }
    else if (selected.size || crew.size || order) { selected.clear(); crew.clear(); order = null; updateEco(); renderSelection(); }
    else showMenu(true);
    return;
  }
  pressed.add(e.code);
  const g = groupFor(binds, e);
  if (g !== null) {
    const mode = groupMode(e);
    if (mode && state && me !== null) { e.preventDefault(); useGroup(g, mode, performance.now()); }
    return;
  }
  const act = actionFor(binds, e);
  if (!act) return;
  e.preventDefault();
  if (act === 'sound') sound.toggle();
  else if (act.startsWith('ping')) {
    if (!e.repeat && mouse.x >= 0) sendPing(act.slice(4).toLowerCase(), ...toWorld(mouse.x, mouse.y));
  }
  else if (act === 'overview') fitCamera();
  else if (act === 'stats') statsEl.hidden = !statsEl.hidden;
  else if (act === 'nextWorker') { if (state && me !== null) selectNextWorker(); }
  else if (act === 'talents') showTalents(talentsEl.hidden);
  else if (act === 'scores') { if (!e.repeat && menuEl.hidden) showScores(scoresOpen === 'pin' ? null : 'hold'); }
  else if (act === 'bestiary') showBestiary(bestiaryEl.hidden);
  else if (act === 'fullscreen') toggleFullscreen();
  else if (act === 'alertJump') { if (lastAlert) centerOn(cam, lastAlert.x, lastAlert.y, app.screen.width, app.screen.height, ...bars()); }
  else if (act === 'nextSub' || act === 'prevSub') {
    activeSub = cycle(currentSubs(), activeSub, act === 'nextSub' ? 1 : -1);
    renderSelection();
  } else if (act === 'taiko1' || act === 'taiko2') {
    if (!e.repeat) {
      const key = act === 'taiko1' ? 0 : 1;
      const hit = taiko.press(key, performance.now());
      if (hit?.msg) net.send(hit.msg);
      if (hit) sound.drum(key, hit.grade === 'roll' ? 'good' : hit.grade, hit.grade === 'miss' ? null : melodyNote(hit.mode, hit.i, key));
    }
  } else if (act === 'keepFervor') { if (!e.repeat) toggleFervor(); }
  else if (act.startsWith('build')) { if (me !== null && info?.buildings) buildHotkey(act); }
  else if (act.startsWith('spell')) startCast(Number(act.slice(5)) - 1);
  else if (act.startsWith('ability')) castAbility(Number(act.slice(7)) - 1);
  else if (act.startsWith('formation')) setFormation(Number(act.slice(9)) - 1);
  else if (act === 'orderStop' && crew.size) stopCrew();
  else if (act === 'orderSupply') sendSupply(false);
  else if (act === 'orderStop' || act === 'orderHold') sendHalt(act === 'orderHold');
  else if (act === 'orderHarass') startHarass();
  else if (act === 'selectAll' && state && me !== null) {
    selectArmy(state.regs.filter((r) => r.owner === me).map((r) => r.id));
    updateEco();
    renderSelection();
  } else if (act === 'selectHero' && state && me !== null) selectMyHero(performance.now());
});

// Héros (étape H2) : ² = le choisir (mort ou vivant : le panneau montre alors le compte à rebours) ; deux appuis
// rapprochés = la caméra va sur lui (s'il est en vie)
const heroTap = doubleTapper();
function selectMyHero(now) {
  const h = myHero(state.regs, me);
  if (!h) return;
  selectArmy([h.id]);
  updateEco();
  activeSub = h.kind;
  if (heroTap(now) && h.alive) centerOnRegs([h.id]);
  updateGroups();
  renderSelection();
}
/** État public du héros d'un commandant (message « game ») ou null. */
const heroInfo = (owner) => game?.heroes?.find((h) => h.owner === owner) ?? null;
window.addEventListener('keyup', (e) => {
  pressed.delete(e.code);
  if (scoresOpen === 'hold' && !held(binds, 'scores', pressed)) showScores(null);
  if (e.key === 'Alt') e.preventDefault();             // pas de menu du navigateur
});
window.addEventListener('blur', () => { pressed.clear(); if (scoresOpen === 'hold') showScores(null); });

// --- Réseau et mesures
const meter = { bytes: 0, snaps: 0, rate: 0, snapRate: 0, last: performance.now() };
// Carte demandée par l'éditeur (lien « Jouer sur cette carte » : /?map=<id>) : choisie au salon dès qu'on y est assis,
// une seule fois ; si une partie est en cours, elle attend le prochain salon.
let pendingMap = new URLSearchParams(location.search).get('map');
function applyPendingMap() {
  if (!pendingMap || me === null || game?.phase !== 'lobby' || !info?.maps) return;
  const cur = game.map ?? info.map?.id;
  if (pendingMap !== cur && info.maps.some((m) => m.id === pendingMap)) net.send({ t: 'map', map: pendingMap });
  pendingMap = null;
  history.replaceState(null, '', roomUrl(location.origin, ROOM));      // on garde le salon, pas la carte
}
// État du menu (le premier message réseau le redessine : il doit exister avant la connexion)
const draftEl = document.getElementById('draft');
const pillEl = document.getElementById('draft-pill');
const cardsEl = document.getElementById('cards');
const cardsBtn = document.getElementById('cards-btn');
const forgeEl = document.getElementById('forge');
const forgeBtn = document.getElementById('forge-btn');
let draftFolded = false;
let draftWasOpen = false;
let draftAt = 0;                                     // ouverture du panneau (les clics trop rapides sont ignorés)
let draftResult = null;                              // carte commune qui vient d'être acquise : { html, until }
const htmlOf = new WeakMap();                       // dernier HTML écrit dans chaque élément (setHtml)
let roomsData = null;
const mapViews = new Map();
const OPEN_LOBBY = 'commandants.lobby';              // on arrive sur la page d'un salon : droit à la préparation
let gone = false;                                    // le salon de cette page n'existe plus
let wantScreen = ROOM || pendingMap || sessionStorage.getItem(SEAT_KEY) || sessionStorage.getItem(OPEN_LOBBY) ? 'lobby' : 'games';
sessionStorage.removeItem(OPEN_LOBBY);
let settingsOpen = false;
let seatError = '';
let picking = null;                                  // volet ouvert : { what: 'hero'|'faction'|'map'|'params', id }
const net = connect({
  room: ROOM,
  onGone() { roomGone(); },
  onHello: setup,
  onMessage(msg) {
    if (msg.t === 'ping') { onTeamPing(msg); }
    else if (msg.t === 'you') {
      me = msg.owner;
      if (me !== null) myColour = me;
      else if (joining) {                                  // la couleur vient d'être prise par un autre
        wantPlay = false;
        myColour = null;
        seatError = 'Cette place vient d’être prise : choisissez-en une autre.';
      }
      joining = false;
      bodies.clear();
      myHeroPrev = null;                                   // autre commandant : pas de « montée de niveau » à tort
      loadGroups(me);
      updateGroups();
      if (msg.seat) sessionStorage.setItem(SEAT_KEY, msg.seat);
      else sessionStorage.removeItem(SEAT_KEY);
      buildEco();
      if (me !== null && game?.phase !== 'lobby') showMenu(false);   // au salon, le menu sert de salon
      updateMenu();
      applyPendingMap();
    }
    else if (msg.t === 'me') {
      mine = msg; workers = wk.parseWorkers(msg.workers); mineAt = performance.now(); if (applyMods(info, msg.augs?.mods)) buildEco(); updateEco(); renderDraft(); renderForge(); if (crew.size) renderSelection(); heroProgress(msg.hero); renderTalents();
      market.update(msg.hero?.mech, msg.gold, [0, 1, 2, 3].filter((o) => o !== me).map((o) => ({ owner: o, name: players[o] || OWNER_NAMES[o], color: OWNER_COLORS[o] })));
      basileFx.sync(me, msg.hero?.mech, mineAt / 1000);
      tideFx.sync(me, msg.hero?.mech, mineAt / 1000);
      paladinFx.sync(me, msg.hero?.mech, mineAt / 1000);
    }
    else if (msg.t === 'notice') {
      localFeed.push({ html: `<span class="lvl">${escape(msg.text)}</span>`, until: performance.now() + 7000 });
    }
    else if (msg.t === 'prompt') showPrompt(msg);
    else if (msg.t === 'corpses') bodies.apply(msg);
    else if (msg.t === 'raise') {         // relève des morts (content/factions/undead.py : _raise) : un cercle par soldat relevé
      const t = performance.now() / 1000;
      for (const [x, y] of msg.pts) vfx.spawn(vfxList, 'anim', x, y, t, { anim: 'cdx/bloom', size: screenFloor(RAISE_SIZE, cam.z) });
      if (msg.pts.length) playCue('raise', msg.pts[0][0], msg.pts[0][1], 0.8);
    }
    else if (msg.t === 'elf') elfFx.heal(msg.heal, performance.now() / 1000);   // soins nés des marques
    else if (msg.t === 'revolt') revoltMessage(msg);
    else if (msg.t === 'waver') waverMessage(msg);
    else if (msg.t === 'augment') augmentMessage(msg);
    else if (msg.t === 'nest') nestMessage(msg);
    else if (msg.t === 'lich') lichMessage(msg);
    else if (msg.t === 'dragon') dragonMessage(msg);
    else if (msg.t === 'champion') championMessage(msg);
    else if (msg.t === 'boar') mobs.hear(msg, performance.now() / 1000);
    else if (msg.t === 'sapper' || msg.t === 'prowl' || msg.t === 'bolt') raiderMessage(msg);
    else if (msg.t === 'relic') relicMessage(msg);
    else if (msg.t === 'breath') {        // carte « Second souffle » : le héros survit
      eventFx('heroBack', msg.x, msg.y, { loud: msg.owner === me ? 1.2 : 0.5 });
      floatTexts.push({ text: 'SECOND SOUFFLE', x: msg.x, y: msg.y, color: '#fcd34d', t0: performance.now() });
    }
    else if (msg.t === 'level') {                          // un de mes régiments gagne un niveau
      const r = state?.regById[msg.reg];
      const name = msg.kind === MIXED ? 'Mixtes' : regName(msg.kind);
      localFeed.push({ html: `<span class="lvl">▲ ${escape(name)} : niveau ${msg.level}</span>`, until: performance.now() + 5000 });
      renderFeed();
      if (r) floatTexts.push({ text: `NIVEAU ${msg.level}`, x: r.cx, y: r.cy, color: '#fcd34d', t0: performance.now() });
    }
    else if (msg.t === 'rupture') {       // Royaume : un régiment lié s'est débandé ou est mort
      eventFx('rupture', msg.x, msg.y, { loud: msg.owner === me ? 1 : 0.4 });
      floatTexts.push({ text: `lien rompu : −${msg.lost} moral`, x: msg.x, y: msg.y, color: '#ff8f7a', t0: performance.now() });
    }
    else if (msg.t === 'aoe') {           // attaque de zone d'un boss (sim.py : _update_bosses) : forme annoncée, elle tombe dans `dur` s
      bossAoes.push(bossaoe.makeAoe(msg, performance.now()));
      if (state && (state.kind[msg.u] & KIND_MASK) === ash.DRAGON) dragons.aoe(msg, performance.now() / 1000);
      else if (state && (state.kind[msg.u] & KIND_MASK) === lich.LICH) liches.hear(msg, performance.now() / 1000);
      else if (state && (state.kind[msg.u] & KIND_MASK) === WORM) worms.hear(msg, performance.now() / 1000);
      else colossi.hear(msg, performance.now() / 1000);
      if (msg.u === undefined || lastAoe.u !== msg.u || performance.now() - lastAoe.t > 300) {   // éboulement : un seul avis pour ses cercles
        localFeed.push({ html: `<span class="lvl">⚠ ${escape(msg.name)} !</span>`, until: performance.now() + 3500 });
        sound.alert(true);
      }
      lastAoe = { u: msg.u, t: performance.now() };
    }
    else if (msg.t === 'fx') {
      if (msg.spell === 'gambler_die') dice.add(msg, performance.now());
      if (msg.spell === 'gambler_roll' || msg.spell === 'gambler_hand') gamblerFx.push(makeFx(msg, performance.now()));
      if (msg.spell === 'gambler_hand') {
        for (const [card] of combos(msg.cards)) {
          const a = vfx.cardAnim(card, msg.r);
          if (a) vfx.spawn(vfxList, 'anim', msg.x, msg.y, performance.now() / 1000, { ...a, delay: 0.15 });
        }
      }
      if (msg.spell === 'ability') abilityFx(msg);
      flashFx(msg, performance.now() / 1000);
      if (msg.spell === 'basile_burst') msg.delay = DRAKE_DELAY;           // éclat et son quand la graine AFFICHÉE touche le sol
      if (LATE.has(msg.spell)) msg.delay = DRAKE_DELAY;
      if (TIDE_FX.has(msg.spell)) tideFx.add(msg, performance.now() / 1000);
      if (BASILE_FX.has(msg.spell)) basileFx.add(msg, performance.now() / 1000);
      if (PALADIN_FX.has(msg.spell)) startPaladinFx(msg, performance.now() / 1000);
      if (TAIKO_FX.has(msg.spell)) startTaikoFx(msg, performance.now() / 1000);
      if (msg.spell === 'modern_shell') modernShells(msg, performance.now() / 1000 + DRAKE_DELAY);
      if (DRAKE_FX.has(msg.spell)) startDrakeFx(msg, performance.now() / 1000);
      if (msg.spell === 'drake_meteor') msg.delay += DRAKE_DELAY;          // son et monstres touchés : quand la météorite AFFICHÉE tombe
      if (BOUTEFEU_FX.has(msg.spell)) startBoutefeuFx(msg, performance.now() / 1000);
      const ground = msg.spell === 'ability' ? null : vfx.fxAnim(msg);   // null : sort tu (sa mécanique envoie ses effets) ou sans zone
      const cue = gamefx.spellCue(msg);
      if (cue && msg.spell !== 'ability') {                // son du sort, au moment de l'effet (délai du sort ou du lancer compris)
        const later = (msg.delay || 0) * 1000;
        if (later > 0) setTimeout(() => playCue(cue, msg.x, msg.y, msg.owner === me ? 1.3 : 1), later);
        else playCue(cue, msg.x, msg.y, msg.owner === me ? 1.3 : 1);
      }
      if (ground) {
        if (!cue) sound.spells(1, 0, 1);
        vfx.spawn(vfxList, 'anim', msg.x, msg.y, performance.now() / 1000, { ...ground, delay: msg.delay || 0 });
        if (msg.r > 0) {
          spellFx.push({ ...msg, t0: performance.now() });
          vfx.spawn(vfxList, 'burst', msg.x, msg.y, performance.now() / 1000, { r: msg.r, color: SPELL_COLORS[msg.spell] ?? 0xffffff, delay: msg.delay || 0 });
        }
      }
      if (DAMAGE_SPELLS.has(msg.spell) || gamblerHurts(msg)) spellImpact(msg, performance.now() / 1000);
    }
    else if (msg.t === 'buildings') {
      const next = parseBuildings(msg.b);
      if (game && game.phase !== 'lobby') {
        for (const { ev, x, y, owner, type } of buildingEvents(buildings, next)) {
          if (info.buildings?.[type]?.wall) continue;            // (pas d'effet par tronçon de palissade)
          eventFx(ev === 'built' ? 'mineUp' : 'mineDown', x, y, { loud: owner === me ? 1.4 : 0.8 });
        }
      }
      buildings = next;
      upClicks.seen(next, performance.now());
      syncBuildings();
      updateEco();
    }
    else if (msg.t === 'game') {
      if (game && msg.games !== game.games) resetBattlefield();   // nouvelle partie / retour au salon : table rase
      const backToLobby = game && game.phase !== 'lobby' && msg.phase === 'lobby';
      if (game && msg.games === game.games) gameEvents(game, msg);
      bossaoe.setMarks(bossAoes, msg.marks);
      elfFx.set(msg.marked);
      game = msg; updateGame(); meetMonsters(msg.present);
      applyPendingMap();
      if (backToLobby && me !== null) showMenu(true);   // retour au salon : on ouvre le menu (faction, héros, carte)
    }
    else if (msg.t === 'drum') {                            // phrase ou solo du Taiko : la musique part, calée sur la 1re note
      const song = taiko.drum(msg, performance.now());
      if (song) sound.taikoSong(backing(song.mode, song.bpm, song.beats, { ...song, trance: mine?.hero?.mech?.trance ?? 0 }), song.delay - taikoOpts.lag / 1000);
      else sound.taikoStop();
    }
    else if (msg.t === 'scores' && scoresFinal) { /* le bilan de fin ne bouge plus : ses boutons restent cliquables */ }
    else if (msg.t === 'scores') { scoresFinal = wasOver; scoreHistory = remember(scoreHistory, msg); scores = msg; renderScores(); }
    else if (msg.t === 'profile') {
      account.setProfile(msg.profile);
      const g = msg.profile?.gain;
      if (g) {                                             // bilan de compte en fin de partie
        const up = g.levels > 0 ? ` : niveau ${msg.profile.level} atteint !` : '';
        if (g.xp) localFeed.push({ html: `<span class="lvl">Compte : +${g.xp} XP${up}</span>`, until: performance.now() + 15000 });
        if (g.record) localFeed.push({ html: `<span class="lvl">${recordText(g.record)}</span>`, until: performance.now() + 15000 });
      }
    }   // fin de partie : profil à jour
    else if (msg.t === 'players') {
      const before = me !== null ? factions[me] : null;
      players = msg.names;
      away = new Set(msg.away || []);
      factions = msg.factions || [];
      heroPicks = msg.heroes || [];
      records = msg.records || {};
      if (me !== null && factions[me] !== before) buildEco();     // nouvelles casernes
      updateMenu();
    }
  },
  onSnapshot(buf) {
    meter.bytes += buf.byteLength;
    meter.snaps += 1;
    playback?.push(buf, performance.now() / 1000);
  },
  onStatus(s) {
    document.getElementById('status').textContent = s;
    if (s !== 'connecté') { me = null; mine = null; workers = []; crew.clear(); stopPlacing(); selected.clear(); buildEco(); updateMenu(); }
  },
});

// --- Pings aux alliés (teamping.js ; le serveur les borne et les rediffuse à tout le salon)
function sendPing(kind, x, y) {
  if (me === null || !info || x < 0 || y < 0 || x > info.w || y > info.h) return;
  net.send({ t: 'ping', x: Math.round(x), y: Math.round(y), kind });
}
function onTeamPing(msg) {
  const k = PING_KINDS[msg.kind];
  if (!k) return;
  const now = performance.now();
  teamPings = addPing(teamPings, msg, now);
  pings = [...pings.filter((p) => now - p.t < PING_MS), { x: msg.x, y: msg.y, loud: true, t: now, color: k.color }];
  if (msg.owner === me) return;
  lastAlert = { x: msg.x, y: msg.y };                // Retour arrière : la caméra y va
  sound.alert(k.loud);
  localFeed.push({ html: `<b style="color:${OWNER_COLORS[msg.owner]}">${escape(players[msg.owner] || OWNER_NAMES[msg.owner])}</b> ${k.feed}`,
    until: now + 6000 });
}
function drawTeamPings(now) {
  teamPings = prunePings(teamPings, now);
  pingGfx.clear();
  const z = cam.z;
  while (pingLabels.children.length < teamPings.length) {
    const t = new Text({ text: '', style: { fontFamily: 'sans-serif', fontSize: 15, fontWeight: 'bold', fill: '#ffffff',
      stroke: { color: '#111111', width: 4 } }, resolution: 2 });
    t.anchor.set(0.5, 1);
    pingLabels.addChild(t);
  }
  pingLabels.children.forEach((t, i) => { t.visible = i < teamPings.length; });
  teamPings.forEach((p, i) => {
    const k = PING_KINDS[p.kind];
    const { wave, alpha } = pingWave(p, now);
    const color = OWNER_COLORS[p.owner];
    pingGfx.circle(p.x, p.y, (10 + 34 * wave) / z).stroke({ width: 3 / z, color: k.color, alpha: alpha * (1 - wave) });
    pingGfx.circle(p.x, p.y, 7 / z).fill({ color: k.color, alpha }).stroke({ width: 2 / z, color, alpha });
    const t = pingLabels.children[i];
    if (t.text !== k.label) t.text = k.label;
    t.style.fill = color;
    t.position.set(p.x, p.y - 12 / z);
    t.scale.set(1 / z);
    t.alpha = alpha;
  });
}

// --- Don d'or : bouton de la barre du haut, visible pour un joueur assis pendant une partie
const GIFTS = [50, 200];
let giftSig = '';
function renderAllies() {
  const box = document.getElementById('allies');
  const list = document.getElementById('gift');
  box.hidden = me === null || !(game?.phase === 'pause' || game?.phase === 'wave');
  if (box.hidden) { list.hidden = true; return; }
  const gold = Math.floor(mine?.gold ?? 0);
  const sig = `${me}|${players.join()}|${GIFTS.map((n) => gold >= n).join()}`;
  if (sig === giftSig) return;                       // recréés seulement si ça change (sinon un clic peut se perdre)
  giftSig = sig;
  list.innerHTML = [0, 1, 2, 3].filter((o) => o !== me).map((o) => `<div><b style="color:${OWNER_COLORS[o]}">${
    escape(players[o] || `${OWNER_NAMES[o]} (IA)`)}</b>${GIFTS.map((n) =>
    `<button data-to="${o}" data-amount="${n}" ${gold >= n ? '' : 'disabled'}>${n}</button>`).join('')}</div>`).join('');
}
document.getElementById('gift-btn').addEventListener('click', () => {
  const list = document.getElementById('gift');
  list.hidden = !list.hidden;
});
document.getElementById('gift').addEventListener('click', (e) => {
  const b = e.target.closest('button[data-to]');
  if (b) net.send({ t: 'give', to: Number(b.dataset.to), amount: Number(b.dataset.amount) });
});

// --- Salons (rooms.js) : la page = un salon ; en changer recharge la page sur sa nouvelle adresse
const roomError = (text) => { document.getElementById('room-error').textContent = text; };
function goToRoom(code) {
  if (code === ROOM && me === null) { openLobby(); return; }
  if (code === ROOM) return;
  if (me !== null) {
    if (game && game.phase !== 'lobby' && !confirm('Quitter cette partie pour en rejoindre une autre ?')) return;
    net.send({ t: 'leave' });                        // le commandant retourne tout de suite à l'IA
  }
  sessionStorage.setItem(OPEN_LOBBY, '1');
  location.assign(roomUrl(location.origin, code));
}
function roomGone() {
  sessionStorage.removeItem(SEAT_KEY);
  gone = true;
  wantScreen = 'games';
  showMenu(true);
  roomError('Cette partie n’existe plus. Créez-en une, ou choisissez-en une autre.');
}
/** N'écrit le HTML que s'il change : un clic n'est jamais perdu pendant une mise à jour. */
function setHtml(el, html) {
  if (htmlOf.get(el) === html) return false;
  el.innerHTML = html;
  htmlOf.set(el, html);
  return true;
}
// Aperçus de cartes : terrain, places et arrivées de la horde, demandés une fois par carte
function mapView(id) {
  if (!mapViews.has(id)) {
    mapViews.set(id, null);
    fetch(`/api/maps/${encodeURIComponent(id)}/view`).then((r) => (r.ok ? r.json() : null)).then((v) => {
      if (!v) { mapViews.delete(id); return; }
      mapViews.set(id, v);
      renderRooms();
      updateMenu();
    }).catch(() => mapViews.delete(id));
  }
  return mapViews.get(id);
}
/** Dessine une carte entière dans un <canvas data-map> (aux proportions de la carte, centrée). */
function drawMapThumb(canvas) {
  const v = mapView(canvas.dataset.map);
  if (!v || canvas.dataset.done === canvas.dataset.map) return;
  const g = canvas.getContext('2d');
  const k = Math.min(canvas.width / v.w, canvas.height / v.h);
  g.fillStyle = '#14120e';
  g.fillRect(0, 0, canvas.width, canvas.height);
  g.save();
  g.translate((canvas.width - v.w * k) / 2, (canvas.height - v.h * k) / 2);
  drawTerrain(g, v, k);
  v.seats.forEach(([x, y], o) => { g.fillStyle = OWNER_COLORS[o]; g.beginPath(); g.arc(x * k, y * k, 5, 0, 7); g.fill(); });
  g.restore();
  canvas.dataset.done = canvas.dataset.map;
}
async function refreshRooms() {
  try {
    roomsData = await (await fetch('/api/rooms')).json();
  } catch { return; }                                // serveur injoignable : le statut le dit déjà
  renderRooms();
}
function renderRooms() {
  if (!roomsData) return;
  const make = document.getElementById('room-create');
  make.disabled = roomsData.full;
  make.textContent = roomsData.full ? 'Serveur complet pour l’instant' : 'Créer la partie';
  const el = document.getElementById('room-list');
  const card = (r) => {
    const st = roomStatus(r);
    const here = r.names.map((n, o) => `<li class="${n ? 'on' : ''}" style="--c:${OWNER_COLORS[o]}"><i></i>${n ? escape(n) : 'Libre'}</li>`).join('');
    return `<button class="game-card" data-room="${escape(r.code)}" ${st.full ? 'disabled' : ''}>
      <canvas width="380" height="230" data-map="${escape(r.map_id)}"></canvas>
      <span class="body"><b class="name">${r.code ? escape(r.name) : 'Partie publique'}</b>
        <span class="state ${st.live ? 'live' : ''}">${st.text}</span><span class="mapname">Carte : ${escape(r.map)}</span>
        <ul>${here}</ul><span class="cta">${st.full ? 'Complète' : st.live ? 'Rejoindre la bataille' : 'Rejoindre'}<em>${r.players} / 4</em></span></span></button>`;
  };
  setHtml(el, roomsData.rooms.map(card).join('') + (roomsData.rooms.length > 1 ? ''
    : '<p class="no-room">Aucune autre partie ouverte pour l’instant.<br>Créez la vôtre pour jouer entre amis.</p>'));
  el.querySelectorAll('canvas').forEach(drawMapThumb);
}
document.getElementById('room-list').addEventListener('click', (e) => {
  const b = e.target.closest('button[data-room]');
  if (b) goToRoom(b.dataset.room);
});
document.getElementById('code-form').addEventListener('submit', (e) => {
  e.preventDefault();
  const code = normalizeCode(document.getElementById('room-code').value);
  if (!code) { roomError('Code incorrect : 5 lettres ou chiffres.'); return; }
  roomError('');
  goToRoom(code);
});
document.getElementById('create-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  roomError('');
  const res = await fetch('/api/rooms', { method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name: document.getElementById('room-name').value, public: document.getElementById('room-public').checked }) })
    .catch(() => null);
  const body = await res?.json().catch(() => null);
  if (!res?.ok) { roomError(body?.detail ?? 'Impossible de créer la partie.'); return; }
  goToRoom(body.code);
});
document.getElementById('room-copy').addEventListener('click', () => {
  const link = roomUrl(location.origin, ROOM);
  const say = (t) => { document.querySelector('#room-current > span').textContent = t; };
  navigator.clipboard?.writeText(link).then(() => say('Lien copié !'), () => say(link)) ?? say(link);   // sans HTTPS : on l'affiche
});
refreshRooms();
setInterval(() => { if (!menuEl.hidden) refreshRooms(); }, 5000);

// --- Menu : écrans « parties », « préparation », « pause » et « réglages » (lobby.js décide lequel)
function openLobby() { roomError(''); wantScreen = 'lobby'; updateMenu(); }
function showMenu(on) {
  menuEl.hidden = !on;
  if (!on) { settingsOpen = false; closePicker(); }
  if (on) refreshRooms();
  updateMenu();
  mouseLock.sync();
}
/** Échap dans le menu : ferme le volet, puis les réglages, puis (assis) le menu. */
function menuBack() {
  if (picking) closePicker();
  else if (settingsOpen) { settingsOpen = false; updateMenu(); }
  else if (me !== null) showMenu(false);
}
function updateMenu() {
  renderAllies();
  if (menuEl.hidden) return;
  const base = screenFor(gone ? 'games' : wantScreen, me !== null, game?.phase);
  menuEl.dataset.screen = settingsOpen ? 'settings' : base;
  menuEl.querySelectorAll('.crumbs li').forEach((li) => li.classList.toggle('on', li.dataset.for === base));
  if (base !== 'lobby' && picking) closePicker();
  setHtml(document.getElementById('menu-account'), authToken() ? 'Mon compte' : 'Invité · se connecter');
  if (base === 'lobby') renderLobby();
  if (base === 'pause') {
    const g = game;
    document.getElementById('pause-info').textContent = `${OWNER_NAMES[me]} · ${FACTION_NAMES[factions[me]] ?? ''} · ${
      g.phase === 'won' ? 'victoire' : g.phase === 'lost' ? 'le QG est tombé' : g.endless ? `vague ${g.wave}, partie déjà gagnée` : g.wave ? `vague ${g.wave} sur ${g.waves}` : 'la horde arrive'}`;
  }
}
const heroOf = (id) => info?.heroes?.find((h) => h.id === id);
const heroSrc = (id, owner = me ?? 0) => mobSrc(heroSprite(id), owner);
const myPicks = () => ({ faction: me !== null ? factions[me] ?? myFaction : myFaction, hero: me !== null ? heroPicks[me] ?? myHeroPick : myHeroPick });

function renderLobby() {
  if (!info || !game) return;
  const lobby = game.phase === 'lobby';
  const { faction, hero } = myPicks();
  const room = roomsData?.rooms.find((r) => r.code === ROOM);
  document.getElementById('lobby-title').textContent = !ROOM ? 'Partie publique' : room?.name ?? 'Partie privée';
  document.getElementById('lobby-state').textContent = lobby ? '' : roomStatus({ ...game, players: 0 }).text;
  document.getElementById('room-current').hidden = !ROOM;
  const code = document.querySelector('#room-current > span');
  if (!code.textContent) code.textContent = `Code : ${ROOM}`;
  renderSeats();
  // Les deux cases : personnage et faction (une seule s'ouvre à la fois)
  const locked = !lobby;                               // partie lancée : on reprend l'armée de l'IA
  const f = FACTION_SHEETS[faction];
  const h = heroOf(hero);
  const colour = me ?? 0;
  const tail = '<span class="cta">Changer</span>';
  const taken = (kind, what) => `<span class="kind">${kind}</span><b class="late">Déjà sur le terrain</b><p>La bataille est lancée : vous reprenez ${what} de la place que vous choisissez.</p>`;
  setHtml(document.getElementById('box-hero'), locked ? taken('Personnage', 'le personnage') : `<span class="kind">Personnage</span><img class="face" src="${heroSrc(hero, colour)}" alt="">
    <b>${escape(h?.name ?? '')}</b><small class="role">${escape(h?.role ?? '')}</small><p>${HERO_SHEETS[hero]?.style ?? ''}</p>${tail}`);
  setHtml(document.getElementById('box-faction'), locked ? taken('Faction', 'l’armée') : `<span class="kind">Faction</span><span class="faces">${(info.factions[faction] ?? [])
    .slice(0, 6).map((k) => `<img src="${mobSrc(k, colour)}" alt="">`).join('')}</span>
    <b>${escape(FACTION_NAMES[faction] ?? '')}</b><small class="role">${f?.rule ?? ''}</small><p>${f?.motto ?? ''}</p>${tail}`);
  for (const id of ['box-hero', 'box-faction']) document.getElementById(id).disabled = locked;
  // Carte et difficulté : communes à tous, réglables par un joueur assis
  const cur = game.map ?? info.map?.id;
  const m = info.maps?.find((x) => x.id === cur);
  const mapBox = document.getElementById('box-map');
  setHtml(mapBox, `<canvas width="150" height="100" data-map="${escape(cur)}"></canvas><span><span class="kind">Carte</span><b>${escape(m?.name ?? cur)}</b></span>`);
  mapBox.querySelectorAll('canvas').forEach(drawMapThumb);
  const preset = PRESETS.find((p) => p.id === activePreset(info.params ?? {}));
  setHtml(document.getElementById('box-params'), `<span><span class="kind">Difficulté</span><b>${preset?.label ?? 'Personnalisée'}</b>
    <small>Force de la horde, vitesse, aide aux IA</small></span>`);
  for (const id of ['box-map', 'box-params']) {
    const b = document.getElementById(id);
    b.disabled = me === null || locked;
    b.title = me === null && lobby ? 'Choisissez d’abord votre couleur' : '';
  }
  const start = document.getElementById('start');
  start.disabled = me === null;
  start.textContent = lobby ? 'Commencer la partie' : 'Choisissez une place';
  document.getElementById('look').hidden = me === null;
  document.getElementById('go-hint').textContent = seatError || (me === null
    ? (lobby ? 'Choisissez d’abord votre couleur.' : 'La bataille a commencé : cliquez une place libre pour en prendre le commandement.')
    : 'Prêt ? Un seul joueur suffit pour lancer.');
  document.getElementById('go-hint').classList.toggle('bad', !!seatError);
  if (locked) closePicker();
  if (picking) renderPicker();
}
/** Les quatre places : sur la carte autour du QG, et en cases dessous. */
function renderSeats() {
  const view = mapView(game.map ?? info.map?.id);
  const cell = (o, inside) => {
    const st = seatState(o, me, players, away);
    const who = st === 'me' ? 'Vous' : st === 'free' ? 'Libre' : `${escape(players[o])}${st === 'away' ? ' (absent)' : ''}`;
    return { st, who, attrs: `data-seat="${o}" class="${st}" style="--c:${OWNER_COLORS[o]};${inside ?? ''}" ${st === 'free' ? '' : 'disabled'}` };
  };
  if (view) {
    const win = seatWindow(view);
    const canvas = document.querySelector('#seatmap canvas');
    const sig = `${game.map}|${me}`;
    if (canvas.dataset.sig !== sig) {
      canvas.dataset.sig = sig;
      drawSeatMap(canvas, view, win);
    }
    setHtml(document.getElementById('seatmarks'), view.seats.map((p, o) => {
      const [x, y] = inWindow(win, p);
      const c = cell(o, `left:${x.toFixed(1)}%;top:${y.toFixed(1)}%`);
      return `<button ${c.attrs} aria-label="${OWNER_NAMES[o]} : ${c.who}">${c.st === 'free' ? '+' : `<img src="${heroSrc(heroPicks[o] ?? 'socle', o)}" alt="">`}</button>`;
    }).join('') + hordeArrows(view).map((a) => `<i class="horde" title="La horde arrive par ici" style="left:${a.x}%;top:${a.y}%;transform:translate(-50%,-50%) rotate(${a.deg}deg)">➤</i>`).join(''));
  }
  setHtml(document.getElementById('seats'), [0, 1, 2, 3].map((o) => {
    const c = cell(o);
    const best = bestRecord(records[o]);
    const dir = view ? direction(view.base, view.seats[o]) : '';
    return `<button role="radio" aria-checked="${o === me}" ${c.attrs}><b>${OWNER_NAMES[o]}</b><small>${dir}</small>
      <span>${c.who}${best ? ` <i class="record" title="Meilleures vagues : ${best.tip}">record ${best.wave}</i>` : ''}</span><em>${c.st === 'free' && game.phase === 'lobby' ? '' : FACTION_NAMES[factions[o]] ?? ''}</em></button>`;
  }).join(''));
}
function drawSeatMap(canvas, view, [x0, y0, side]) {
  const g = canvas.getContext('2d');
  const k = canvas.width / side;
  g.setTransform(1, 0, 0, 1, 0, 0);
  g.fillStyle = '#0d0f0a';
  g.fillRect(0, 0, canvas.width, canvas.height);
  g.translate(-x0 * k, -y0 * k);
  drawTerrain(g, view, k);
  const [bx, by] = view.base;
  view.arcs.forEach(([a, b], o) => {                    // secteur de chaque commandant, le mien plus vif
    g.fillStyle = OWNER_COLORS[o];
    g.globalAlpha = o === me ? 0.42 : 0.2;
    g.beginPath();
    g.moveTo(bx * k, by * k);
    g.arc(bx * k, by * k, side * 0.4 * k, a, b);
    g.fill();
  });
  g.globalAlpha = 1;
  g.fillStyle = '#1c1913';
  g.strokeStyle = '#d9b45a';
  g.lineWidth = 4;
  g.beginPath();
  g.arc(bx * k, by * k, 46, 0, 7);
  g.fill();
  g.stroke();
  g.fillStyle = '#d9b45a';
  g.font = 'bold 34px system-ui, sans-serif';
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.fillText('QG', bx * k, by * k + 2);
}
function takeSeat(o) {
  seatError = '';
  if (me === null) { myColour = o; joinGame(); }
  else if (game?.phase === 'lobby') net.send({ t: 'seat', owner: o });
  updateMenu();
}
for (const id of ['seats', 'seatmarks']) {
  document.getElementById(id).addEventListener('click', (e) => {
    const b = e.target.closest('button[data-seat]');
    if (b && !b.disabled) takeSeat(Number(b.dataset.seat));
  });
}

// --- Volet de choix : personnage, faction, carte ou difficulté. Cliquer une vignette montre sa fiche ; le bouton du bas
// valide (on peut donc tout lire sans rien changer).
const pickerEl = document.getElementById('picker');
function openPicker(what) {
  picking = { what, id: what === 'map' ? game.map ?? info.map?.id : myPicks()[what] };
  pickerEl.dataset.what = what;
  pickerEl.hidden = false;
  htmlOf.delete(pickerEl);
  renderPicker();
  pickerEl.querySelector('.on, .close')?.focus();
}
function closePicker() {
  if (!picking) return;
  picking = null;
  pickerEl.hidden = true;
  pickerEl.innerHTML = '';
}
function renderPicker() {
  const { what, id } = picking;
  const head = (title) => `<header><h2>${title}</h2><button class="close" aria-label="Fermer">✕</button></header>`;
  const colour = me ?? 0;
  if (what === 'params') {
    if (!pickerEl.querySelector('#paramchoice')) pickerEl.innerHTML = `<div class="sheetbox narrow">${head('Difficulté de la partie')}<div id="paramchoice"></div></div>`;
    renderParamChoice(pickerEl.querySelector('#paramchoice'));
    return;
  }
  const now = what === 'map' ? game.map ?? info.map?.id : myPicks()[what];
  const tile = (key, img, name, sub) => `<button data-id="${escape(key)}" class="tile ${key === id ? 'on' : ''}">${img}<span><b>${escape(name)}</b><small>${escape(sub)}</small></span>${
    key === now ? '<i class="now">choisi</i>' : ''}</button>`;
  const key = (i) => (binds[`spell${i}`]?.length ? keyLabel(binds[`spell${i}`][0], layout) : '');
  let title, tiles, sheet, name;
  if (what === 'faction') {
    title = 'Choisir une faction';
    name = FACTION_NAMES[id];
    tiles = Object.keys(info.factions).map((f) => tile(f, `<img src="${mobSrc(info.factions[f][0], colour)}" alt="">`, FACTION_NAMES[f] ?? f, FACTION_SHEETS[f]?.rule ?? ''));
    sheet = factionSheetHtml(info, id, { name, icon: (k) => mobSrc(k, colour), abilityIcon: iconUrl, tint: tintOf, plural: KIND_PLURAL, regName,
      squad: (k) => mod.squadText(info, k, KIND_NAMES, KIND_PLURAL) });
  } else if (what === 'hero') {
    title = 'Choisir un personnage';
    name = heroOf(id)?.name;
    tiles = info.heroes.map((h) => tile(h.id, `<img src="${heroSrc(h.id, colour)}" alt="">`, h.name, h.role));
    sheet = heroSheetHtml(info, id, { icon: heroSrc(id, colour), abilityIcon: iconUrl, tint: tintOf, keys: [1, 2, 3, 4].map(key) });
  } else {
    title = 'Choisir une carte';
    const m = info.maps.find((x) => x.id === id);
    name = m?.name ?? id;
    tiles = info.maps.map((x) => tile(x.id, `<canvas width="96" height="64" data-map="${escape(x.id)}"></canvas>`, x.name, `${x.size[0]} x ${x.size[1]}`));
    sheet = `<div class="intro"><h3>${escape(name)}</h3><p>${escape(m?.desc || 'Pas de description.')}</p></div><canvas class="bigmap" width="900" height="560" data-map="${escape(id)}"></canvas>
      <p class="small">Points de couleur : la place des quatre commandants. Carrés jaunes : les gisements d’or. Traits bruns : les chemins de la horde.</p>`;
  }
  const scroll = pickerEl.querySelector('.tiles')?.scrollTop ?? 0;
  const same = pickerEl.dataset.id === id ? pickerEl.querySelector('.sheet')?.scrollTop ?? 0 : 0;
  if (setHtml(pickerEl, `<div class="sheetbox">${head(title)}<div class="tiles">${tiles.join('')}</div><div class="sheet" tabindex="0">${sheet}</div>
    <footer><button class="close2">Annuler</button><button class="primary big" data-choose>${id === now ? 'Garder' : 'Choisir'} : ${escape(name ?? '')}</button></footer></div>`)) {
    pickerEl.querySelector('.tiles').scrollTop = scroll;
    pickerEl.querySelector('.sheet').scrollTop = same;
  }
  pickerEl.dataset.id = id;
  pickerEl.querySelectorAll('canvas').forEach(drawMapThumb);
}
pickerEl.addEventListener('click', (e) => {
  if (e.target === pickerEl || e.target.closest('.close, .close2')) { closePicker(); return; }
  const id = e.target.closest('.tile')?.dataset.id;
  if (id) { picking.id = id; renderPicker(); pickerEl.querySelector('.tile.on')?.focus(); return; }
  if (!e.target.closest('[data-choose]')) return;
  const { what, id: picked } = picking;
  if (what === 'faction') {
    myFaction = picked;
    localStorage.setItem('commandants.faction', picked);
    if (me !== null && factions[me] !== picked) net.send({ t: 'faction', faction: picked });     // le serveur n'accepte qu'au salon
  } else if (what === 'hero') {
    myHeroPick = picked;
    localStorage.setItem('commandants.hero', picked);
    if (me !== null) net.send({ t: 'hero', hero: picked });                // le serveur confirme (message « players »)
  } else if (picked !== (game.map ?? info.map?.id)) net.send({ t: 'map', map: picked });
  closePicker();
  updateMenu();
});
menuEl.addEventListener('click', (e) => {
  const what = e.target.closest('button[data-pick]')?.dataset.pick;
  if (what && info) openPicker(what);
});
document.getElementById('back-games').addEventListener('click', () => {
  if (me !== null) net.send({ t: 'leave' });              // la place redevient libre
  wantPlay = joining = false;
  myColour = null;
  seatError = '';
  wantScreen = 'games';
  refreshRooms();
  updateMenu();
});
for (const id of ['menu-settings', 'menu-account']) {
  document.getElementById(id).addEventListener('click', () => { settingsOpen = true; closePicker(); updateMenu(); });
}
document.getElementById('settings-back').addEventListener('click', () => { settingsOpen = false; updateMenu(); });
document.getElementById('look').addEventListener('click', () => showMenu(false));
// Session de jeu : commencer (salon), arrêter (retour au salon) ou recommencer une partie neuve
function sessionAction(action) {
  if (me === null) return;
  if (action === 'stop' && game?.phase !== 'won' && game?.phase !== 'lost'
    && !confirm('Arrêter la partie en cours ? Tout le monde retourne au salon.')) return;
  if (action === 'restart' && game?.phase !== 'won' && game?.phase !== 'lost'
    && !confirm('Recommencer une partie neuve ? La partie en cours est perdue.')) return;
  net.send({ t: 'session', action });
  if (action !== 'stop' && !menuEl.hidden) showMenu(false);   // la partie démarre ou reprend : place au jeu
}
for (const a of ['start', 'stop']) document.getElementById(a).addEventListener('click', () => sessionAction(a));
// Paramètres de partie (salon) : réglages rapides + curseurs ; tout joueur assis peut les changer, le serveur relance
// alors la partie avec ces réglages et renvoie `hello` à tout le monde (valeurs dans info.params)
function renderParamChoice(el) {
  const cur = info?.params;
  if (!cur) return;
  const sig = `${me === null}|${PARAMS.map((p) => cur[p.id]?.[0]).join()}`;
  if (el.dataset.sig === sig) return;
  el.dataset.sig = sig;
  const off = me === null ? 'disabled' : '';
  const active = activePreset(cur);
  el.innerHTML = `<div class="presets">${PRESETS.map((p) => `<button data-preset="${p.id}"
      class="${p.id === active ? 'on' : ''}" ${off}>${p.label}</button>`).join('')}</div>
    ${PARAMS.filter((p) => cur[p.id]).map((p) => `<label class="row" title="${escape(p.hint)}"><span>${p.label}</span>
      <input type="range" data-param="${p.id}" min="${cur[p.id][1]}" max="${cur[p.id][2]}" step="${p.step}"
        value="${cur[p.id][0]}" ${off}><output>${formatParam(p, cur[p.id][0])}</output></label>`).join('')}
    <div class="small note">Changer un réglage relance la partie au salon. Les réglages « IA » ne touchent que les commandants IA.</div>`;
  el.querySelectorAll('[data-preset]').forEach((b) => b.addEventListener('click', () => {
    net.send({ t: 'params', values: presetValues(PRESETS.find((p) => p.id === b.dataset.preset), cur) });
  }));
  el.querySelectorAll('input[data-param]').forEach((inp) => {
    const def = PARAMS.find((p) => p.id === inp.dataset.param);
    inp.addEventListener('input', () => { inp.nextElementSibling.textContent = formatParam(def, Number(inp.value)); });
    inp.addEventListener('change', () => {
      const [, lo, hi] = cur[def.id];
      net.send({ t: 'params', values: { [def.id]: snap(def, Number(inp.value), lo, hi) } });
    });
  });
}
document.getElementById('resume').addEventListener('click', () => showMenu(false));
document.getElementById('leave').addEventListener('click', () => {
  wantPlay = joining = false;
  myColour = null;
  wantScreen = 'games';
  net.send({ t: 'leave' });            // le commandant retourne tout de suite à l'IA
});
document.getElementById('menu-btn').addEventListener('click', () => showMenu(true));
// Les touches tapées dans le menu (curseurs, formulaire) ne pilotent pas le jeu ; Échap reste traité
menuEl.addEventListener('keydown', (e) => { if (e.key !== 'Escape') e.stopPropagation(); });

// Volumes (général, musique, effets), mémorisés par audio.js
for (const input of document.querySelectorAll('input[data-vol]')) {
  const kind = input.dataset.vol;
  const label = input.nextElementSibling;
  const show = () => { label.textContent = `${input.value} %`; };
  input.value = Math.round(sound.volumes[kind] * 100);
  show();
  input.addEventListener('input', () => { sound.unlock(); sound.setVolume(kind, input.value / 100); show(); });
}

// --- Compte joueur (dans le menu ; invité, ou connecté : la partie compte pour son profil)
const account = mountAccount(document.getElementById('account'), {
  onAuth(token) { if (me !== null) net.send(token ? { t: 'auth', token } : { t: 'auth' }); },
  onKeybinds: useAccountKeybinds,
  onBestiary: useAccountBestiary,
});

// --- Bestiaire (bestiary.js) : fiches des monstres, à tout moment ; seuls ceux déjà rencontrés sont lisibles
function useAccountBestiary(ids) {
  const guest = guestSeen();
  if (ids === null) seenMobs = guest;                       // déconnecté : le bestiaire de ce navigateur
  else {
    seenMobs = new Set(ids);
    if (!ids.length && guest.size) {                        // compte neuf : il adopte les rencontres de l'invité
      seenMobs = guest;
      saveBestiary([...guest]).catch(() => {});
    }
  }
  renderBestiary();
}
/** Monstres présents sur le champ de bataille : les nouveaux entrent au bestiaire (seulement si je joue). */
function meetMonsters(present) {
  if (me === null || !present?.length || !info?.bestiary) return;
  const fresh = discoveries(info.bestiary, seenMobs, present);
  if (!fresh.length) return;
  for (const s of fresh) seenMobs.add(s.id);
  const key = binds.bestiary.length ? ` (${keyLabel(binds.bestiary[0], layout)})` : '';
  localFeed.push({ html: `<span class="lvl">Nouveau au bestiaire${key} : ${fresh.map((s) => KIND_NAMES[s.kind]).join(', ')}</span>`,
    until: performance.now() + 9000 });
  pickedMob = fresh[fresh.length - 1].id;                   // le bestiaire s'ouvrira sur la dernière découverte
  if (!authToken()) saveGuestSeen(seenMobs);                // compte : le serveur l'a déjà noté
  bestiaryDot.hidden = !bestiaryEl.hidden;
  renderFeed();
  renderBestiary();
}
function showBestiary(on) {
  bestiaryEl.hidden = !on;
  if (on) { bestiaryDot.hidden = true; showTalents(false); }
  renderBestiary();
}
function renderBestiary() {
  if (bestiaryEl.hidden || !info?.bestiary) return;
  bestiaryEl.innerHTML = bestiaryHtml(info.bestiary, seenMobs, pickedMob, { icon: mobSrc, names: KIND_NAMES, plural: KIND_PLURAL,
    key: binds.bestiary.length ? keyLabel(binds.bestiary[0], layout) : '' });
}
bestiaryEl.addEventListener('click', (e) => {
  if (e.target.closest('.close')) { showBestiary(false); return; }
  const id = e.target.closest('[data-mob]')?.dataset.mob;
  if (id) { pickedMob = id; renderBestiary(); }
});
for (const id of ['bestiary-btn', 'menu-bestiary']) {
  document.getElementById(id).addEventListener('click', () => showBestiary(bestiaryEl.hidden));
}

// --- Barre de commandes du bas : recrutement, et panneau de CONTEXTE à droite (ordres, construction, bâtiment choisi)
function unitIcon(kind, owner = me ?? 0) {
  // une image de l'atlas (marche, vers le bas), agrandie sans lissage
  const c = document.createElement('canvas');
  c.width = c.height = 32;
  if (kind === DRAKE) {                              // Drake : sa tête, de face, gueule ouverte
    c.getContext('2d').drawImage(drakeSheets[owner], 6 * DRAKE_CELL + 24, 2 * DRAKE_CELL + 34, 32, 32, 0, 0, 32, 32);
    return c;
  }
  try {
    const f = atlas.frames[frameIndex(kind, owner, 2, ANIM.IDLE, 0)];
    const ctx = c.getContext('2d');
    ctx.imageSmoothingEnabled = false;
    // le personnage n'occupe que le centre de sa case : on recadre dessus
    ctx.drawImage(atlas.pages[f.page], f.x + f.w * 0.22, f.y + f.h * 0.12, f.w * 0.56, f.h * 0.56, 0, 0, 32, 32);
  } catch { /* pas d'icône */ }
  return c;
}
// Même portrait en image (data URL, gardée par type et commandant) : les cartes du panneau de sélection sont du HTML
// réécrit toutes les 0,5 s.
const iconSrcs = new Map();
function iconSrc(kind, owner) {
  const k = `${kind}:${owner}`;
  let u = iconSrcs.get(k);
  if (!u) { u = unitIcon(kind, owner).toDataURL(); iconSrcs.set(k, u); }
  return u;
}
/** Vignette d'une caserne à ce niveau, aux couleurs d'un commandant. */
function hallSrc(hall, tier, owner) {
  const k = `hall:${hall}:${tier}:${owner}`;
  if (!iconSrcs.has(k)) iconSrcs.set(k, hallThumb(decorTex, hall, tier, owner).toDataURL());
  return iconSrcs.get(k);
}
/** Miniature d'une unité : son image SANS les marges vides (chaque planche a les siennes). */
function mobSrc(kind, owner = 0) {
  const k = `mob:${kind}:${owner}`;
  if (iconSrcs.has(k)) return iconSrcs.get(k);
  const src = document.createElement('canvas');
  const g = src.getContext('2d', { willReadFrequently: true });
  if (kind === NEST) {
    [src.width, src.height] = NEST_CELL;
    g.drawImage(nestImg, NEST_CELL[0], 0, ...NEST_CELL, 0, 0, ...NEST_CELL);
  } else if (kind === ash.DRAGON) {
    src.width = src.height = ash.CELL;
    g.drawImage(ashImg, 0, ash.CELL, ash.CELL, ash.CELL, 0, 0, ash.CELL, ash.CELL);
  } else if (kind === lich.LICH) {
    src.width = src.height = lich.CELL;
    g.drawImage(lichImg, 0, 2 * lich.CELL, lich.CELL, lich.CELL, 0, 0, lich.CELL, lich.CELL);
  } else if (kind === lich.PHYLACTERY) {
    [src.width, src.height] = lich.SHRINE_CELL;
    g.drawImage(shrineImg, 0, 0, ...lich.SHRINE_CELL, 0, 0, ...lich.SHRINE_CELL);
  } else if (kind === COLOSSUS) {
    src.width = src.height = COL_CELL;
    g.drawImage(colossusImg, 0, 2 * COL_CELL, COL_CELL, COL_CELL, 0, 0, COL_CELL, COL_CELL);
  } else if (kind === WORM) {
    src.width = src.height = WORM_CELL;
    g.drawImage(wormImg, 0, 2 * WORM_CELL, WORM_CELL, WORM_CELL, 0, 0, WORM_CELL, WORM_CELL);
  } else if (kind === DRAKE) {                              // le Drake a sa planche à part : tout son corps, de face
    src.width = src.height = DRAKE_CELL;
    g.drawImage(drakeSheets[owner], 0, 2 * DRAKE_CELL, DRAKE_CELL, DRAKE_CELL, 0, 0, DRAKE_CELL, DRAKE_CELL);
  } else {
    const f = atlas.frames[frameIndex(kind, owner, 2, ANIM.IDLE, 0)];
    src.width = f.w;
    src.height = f.h;
    g.drawImage(atlas.pages[f.page], f.x, f.y, f.w, f.h, 0, 0, f.w, f.h);
  }
  const d = g.getImageData(0, 0, src.width, src.height).data;
  let [x0, y0, x1, y1] = [src.width, src.height, 0, 0];
  for (let i = 3; i < d.length; i += 4) {
    if (d[i] < 128) continue;                          // (les ombres translucides ne comptent pas)
    const x = ((i - 3) / 4) % src.width;
    const y = Math.floor((i - 3) / 4 / src.width);
    x0 = Math.min(x0, x); x1 = Math.max(x1, x + 1); y0 = Math.min(y0, y); y1 = Math.max(y1, y + 1);
  }
  const side = Math.max(1, x1 - x0, y1 - y0);
  const out = document.createElement('canvas');
  out.width = out.height = side;
  out.getContext('2d').drawImage(src, x0, y0, x1 - x0, y1 - y0, Math.floor((side - x1 + x0) / 2), side - y1 + y0, x1 - x0, y1 - y0);
  const url = out.toDataURL();
  iconSrcs.set(k, url);
  return url;
}
function buildEco() {
  if (!info) return;
  document.getElementById('bottombar').classList.toggle('spectating', me === null);
  if (me === null) {
    recruitEl.innerHTML = '<span class="spectator">Vous regardez la partie. Ouvrez le menu pour la rejoindre.</span>';
    actionsEl.innerHTML = '';
    document.getElementById('gold').textContent = '—';
    document.getElementById('income').textContent = '';
    document.getElementById('queue').textContent = '';
    updateContext();
    return;
  }
  recruitEl.innerHTML = '';
  document.getElementById('build-list').dataset.sig = '';
  const roster = myHalls().flatMap((h) => info.halls[h].tiers);       // caserne par caserne, du T1 au T3
  const wkind = workerKind();
  const card = document.createElement('button');        // l'ouvrier de la faction, formé au château
  card.className = 'card worker';
  card.dataset.kind = wkind;
  card.append(unitIcon(wkind));
  card.insertAdjacentHTML('beforeend', `<span>${KIND_PLURAL[wkind]}</span><span class="cost">${info.worker.cost}</span><span class="q"></span><i class="tp"></i>`);
  card.addEventListener('click', () => net.send({ t: 'train' }));
  recruitEl.append(card);
  for (const k of roster) {
    const b = document.createElement('button');
    b.className = 'card';
    b.dataset.kind = k;
    b.append(unitIcon(k));
    b.insertAdjacentHTML('beforeend', `<span>${regName(k)}</span><span class="cost">${info.costs[k]}</span><span class="tier"></span><span class="q"></span>`);
    b.addEventListener('click', () => net.send({ t: 'recruit', kind: k }));
    recruitEl.append(b);
  }
  actionsEl.innerHTML = '<div id="bld-box" class="ctx" hidden><div class="troops"></div><div class="btns"></div><div class="lines"></div></div>';
  document.getElementById('bld-box').addEventListener('click', (e) => {
    const el = e.target.closest('button[data-act]');
    if (!el) return;
    const { act, i } = el.dataset;
    if (act === 'train') { net.send({ t: 'train' }); return; }
    if (act === 'form') { net.send({ t: 'form', kind: Number(el.dataset.kind) }); return; }
    if (act === 'untrain') { net.send({ t: 'train', n: -1 }); return; }
    const b = buildings.find((x) => x.id === pickedBld);
    if (!b) return;
    if (act.startsWith('wall-')) {
      const what = act.slice(5);
      net.send({ t: 'wall', b: b.id, do: what === 'raise1' ? 'raise' : what, one: what === 'raise1' });
    }
    else if (act === 'recruit') net.send({ t: 'recruit', kind: Number(el.dataset.kind), b: b.id });
    else if (act === 'upgrade') {
      // Même bouton pour lancer et annuler : juste après l'avoir lancée, un double-clic ne doit pas l'annuler
      const what = upClicks.click(b, performance.now());
      if (what) net.send({ t: 'upgrade', b: b.id, cancel: what === 'cancel' });
    }
    else if (act === 'cancel') net.send({ t: 'cancel_recruit', b: b.id, i: Number(i) });
    else if (act === 'scrap') net.send({ t: 'scrap', b: b.id });
    else if (act === 'help') {
      const w = wk.helperFor(workers, workersAt(), b.x, b.y);
      if (w >= 0) net.send({ t: 'work', do: 'build', id: b.id, u: [w] });
    }
  });
  updateEco();
}
/** Type de l'ouvrier de ma faction. */
const workerKind = () => info.worker.kinds[factions[me] || myFaction] ?? 51;

// Armée moderne : caisses de munitions (compteur du haut) et livraison d'urgence
const cratesEl = document.getElementById('crates');
cratesEl.querySelector('button').addEventListener('click', () => net.send({ t: 'ammo' }));
{
  const g = cratesEl.querySelector('canvas').getContext('2d');
  for (const [x, y, w, h, c] of mod.crateRects(7, 10, 1)) { g.fillStyle = c; g.fillRect(x, y, w, h); }
}
function renderCrates() {
  const v = me === null ? null : mod.crateView(info, mine);
  const sig = JSON.stringify(v);
  if (cratesEl.dataset.sig === sig) return;
  cratesEl.dataset.sig = sig;
  cratesEl.hidden = !v;
  if (!v) return;
  const btn = cratesEl.querySelector('button');
  cratesEl.classList.toggle('low', v.low);
  cratesEl.querySelector('b').textContent = v.count;
  cratesEl.title = v.tip;
  btn.textContent = v.label;
  btn.title = v.buy;
  btn.disabled = v.off;
}
function updateEco() {
  if (me === null || !mine || !info) return;
  updateContext();
  document.getElementById('gold').textContent = mine.gold;
  renderCrates();
  const reg = (k) => {
    const men = mod.squadText(info, k, KIND_NAMES, KIND_PLURAL);
    return men ? `l’escouade « ${regName(k)} » : ${men} (${info.reg_time} s)`
      : `un régiment de ${info.reg_sizes?.[k] ?? info.reg_size} ${regName(k).toLowerCase()} (${info.reg_time} s)`;
  };
  for (const b of recruitEl.querySelectorAll('button[data-kind]:not(.worker)')) {
    const k = Number(b.dataset.kind);
    const st = recruitState(mine.barracks, buildings, info.halls, k, info.queue_max);
    const site = !st.halls && !st.low && barracksOf(buildings, me, st.need?.hall, false).length > 0;
    const from = info.halls[st.need?.hall]?.name ?? 'caserne';
    b.classList.toggle('nobarracks', !st.halls);
    b.title = st.halls ? `Recruter ${reg(k)} · ${from}${st.halls > 1 ? ` (${st.halls} : la moins chargée le forme)` : ''} · clic droit : annuler le dernier en file`
      : st.rising ? `${regName(k)} : « ${from} » passe au niveau T${st.need.tier}, recrutement ouvert à la fin de l'amélioration`
        : st.low ? `${regName(k)} : améliorez votre bâtiment « ${from} » au niveau T${st.need.tier} (cliquez dessus)`
        : site ? `« ${from} » en chantier : ${st.need.tier > 1 ? `une fois fini, améliorez-le au niveau T${st.need.tier}` : 'le recrutement ouvre quand le bâtiment est fini'}`
          : `${regName(k)} : il faut le bâtiment « ${from} »${st.need?.tier > 1 ? ` au niveau T${st.need.tier}` : ''}. Choisissez un ouvrier (N) pour le bâtir`;
    const men = st.halls ? '' : mod.squadText(info, k, KIND_NAMES, KIND_PLURAL);
    if (men) b.title += `\nEscouade : ${men}`;
    b.querySelector('.tier').textContent = !st.halls && st.need?.tier > 1 ? `T${st.need.tier}` : '';
    b.disabled = !st.halls || mine.gold < info.costs[k] || st.full;
    b.querySelector('.q').textContent = st.queued ? `×${st.queued}` : '';
  }
  // Ouvriers : effectif, formation en cours, combien sont sans travail
  const [tn, tp] = mine.train;
  const w = info.worker;
  const card = recruitEl.querySelector('button.worker');
  if (card) {
    card.disabled = mine.gold < w.cost || tn >= w.queue || workers.length + tn >= w.max;
    card.title = `Former un ouvrier au château (${w.time} s) : il récolte l’or et bâtit. ${workers.length} / ${w.max} · clic droit : annuler`;
    card.querySelector('.q').textContent = tn ? `×${tn}` : '';
    card.querySelector('.tp').style.width = `${tn ? tp : 0}%`;
  }
  const idle = workers.filter((x) => x.task === wk.IDLE).length;
  const next = document.getElementById('next-worker');
  next.classList.toggle('alert', idle > 0);
  const nk = binds.nextWorker?.[0] ? keyLabel(binds.nextWorker[0], layout) : '—';
  const label = `<kbd>${nk}</kbd>${idle ? `${idle} sans travail` : `Ouvriers ${workers.length}/${w.max}`}`;
  if (next.dataset.html !== label) { next.innerHTML = label; next.dataset.html = label; }
  const out = mine.barracks.filter((s) => s[3] >= 0).map((s) => `${regName(s[5])} : encore ${s[3]}`);
  if (mine.forming >= 0) out.push(`survivants : encore ${mine.forming}`);
  const blocked = mine.barracks.some((s) => s[4]) ? ' · place d’armes occupée : déplacez le régiment qui y est' : '';
  document.getElementById('queue').textContent = (out.length ? `sortent : ${out.join(' · ')}` : '') + blocked;
  const total = mine.depot.reduce((a, b) => a + b, 0);
  document.getElementById('form').hidden = !total;
  document.getElementById('depot').textContent = total
    ? `Survivants : ${mine.depot.map((n, k) => (n ? `${n} ${(n > 1 ? KIND_PLURAL : KIND_NAMES)[k].toLowerCase()}` : null)).filter(Boolean).join(', ')}`
    : 'Aucun survivant au château';
  const gain = wk.income(workers, info.deposits, w.team, mine.yield ?? 1, w.base ?? 0);
  const miners = workers.filter(wk.isHarvesting).length;
  const incomeEl = document.getElementById('income');
  incomeEl.textContent = gain > 0 ? `+${fmt(gain.toFixed(1))}/s` : '';
  incomeEl.title = `${miners} ouvrier${miners > 1 ? 's' : ''} à la récolte (l’or compte quand il arrive au château)`;
}
/** Panneau de droite, selon ce qui est choisi : des ouvriers = construction ; un bâtiment, le château ou un gisement = sa
 * fiche ; sinon = ordres des régiments (compétences, formations). */
function updateContext() {
  const pb = pickedBld !== null ? buildings.find((x) => x.id === pickedBld) : null;
  if (pickedBld !== null && !pb) pickedBld = null;               // détruit ou disparu
  const ctx = me === null ? 'none' : crew.size ? 'work' : pb ? 'bld' : pickedHq ? 'hq' : info.deposits[pickedDep] ? 'dep' : 'army';
  const show = (id, on) => { document.getElementById(id).hidden = !on; };
  const box = document.getElementById('bld-box');
  const def = pb && info.buildings[pb.type];
  show('build-list', ctx === 'work');
  show('research-list', ctx === 'bld' && pb.done && def.research);
  show('abil', ctx === 'army');
  show('hint', ctx === 'army' && !selected.size);
  actionsEl.hidden = !['bld', 'hq', 'dep'].includes(ctx);
  if (box) box.hidden = actionsEl.hidden;
  let title = 'Ordres';
  if (ctx === 'work') { title = 'Bâtir'; renderBuildList(); }
  else if (!actionsEl.hidden && box && mine) {
    const sm = ctx === 'bld' && def.wall && !def.life && pb.done ? wallSummary(pb, buildings, info, mine.gold)
      : ctx === 'bld' ? bldSummary(pb, def, mine, info, regName) : ctx === 'hq' ? hqSummary() : depSummary();
    title = sm.title;
    const btn = (bt) => `<button data-act="${bt.act}" ${bt.disabled ? 'disabled' : ''} title="${escape(bt.title)}">${escape(bt.label)}</button>`;
    const html = `${sm.buttons.map(btn).join('')}${(sm.queue ?? []).map((k, i) => `<button class="qi" data-act="cancel" data-i="${i}"
      title="Annuler ${escape(regName(k).toLowerCase())} (remboursé)"><img src="${iconSrc(k, me)}" alt=""></button>`).join('')}`;
    // boutons à part des lignes (pourcentages qui changent) : pas recréés sous la souris, un clic en cours aboutit
    const [troops, btns, lines] = box.children;
    renderTroops(troops, sm);
    if (btns.dataset.html !== html) { btns.innerHTML = html; btns.dataset.html = html; }
    lines.innerHTML = sm.lines.map((l) => `<span class="small">${escape(l)}</span>`).join('');
    if (def?.research) renderResearch();
  }
  document.getElementById('ctx-title').textContent = title;
  renderFormations();
  renderRefill();
}
/** Caserne choisie : une carte par troupe (grisée tant que son niveau n'est pas atteint), puis l'amélioration. */
function renderTroops(el, sm) {
  if (sm.forms) { renderForms(el, sm.forms); return; }
  const up = sm.upgrade;
  const cards = (sm.troops ?? []).map((c) => `<button class="troop${c.locked ? ' locked' : ''}" data-act="recruit" data-kind="${c.kind}"
    ${c.disabled ? 'disabled' : ''} title="${escape(c.title)}"><img src="${iconSrc(c.kind, me)}" alt=""><span>${escape(regName(c.kind))}</span>
    <b>${c.cost}</b>${c.tier > 1 || c.locked ? `<em>T${c.tier}</em>` : ''}</button>`);
  if (up) {
    cards.push(`<button class="upg${up.running ? ' on' : ''}" data-act="upgrade" ${up.disabled ? 'disabled' : ''} title="${escape(up.title)}">
      <i>▲</i><span>${up.running ? `T${up.tier} : <u></u> %` : `Améliorer T${up.tier}`}</span>${up.running ? '' : `<b>${up.cost}</b>`}</button>`);
  }
  const html = cards.join('');
  if (el.dataset.html !== html) { el.innerHTML = html; el.dataset.html = html; }
  el.hidden = !html;
  if (up?.running) {                                   // l'avancement change sans recréer le bouton sous la souris
    const b = el.querySelector('.upg');
    b.style.setProperty('--p', `${up.prog}%`);
    b.querySelector('u').textContent = up.prog;
  }
}
/** Château choisi : une carte par régiment que les survivants peuvent former ; un clic le forme. */
function renderForms(el, forms) {
  const why = formWhy(mine.form);
  const html = forms.map((c) => `<button class="fcard" data-act="form" data-kind="${c.kind}" ${why ? 'disabled' : ''} title="${escape(why || c.tip)}">
    <span class="faces">${c.faces.map((k) => `<img src="${iconSrc(k, me)}" alt="">`).join('')}</span>
    <span class="t"><span>${c.mixed ? '◆ ' : ''}${escape(c.title)} <u>${c.count}</u></span><small>${escape(c.detail)}</small></span></button>`).join('');
  if (el.dataset.html !== html) { el.innerHTML = html; el.dataset.html = html; }
  el.hidden = !html;
}
/** Régiments choisis entamés, et des survivants de leur type au château : bouton « Compléter », ou ce qui l'empêche. */
function renderRefill() {
  const el = document.getElementById('refill');
  const v = me === null || !actionsEl.hidden || crew.size ? null : refillView(selectedRegs().map((r) => r.id), mine?.refill, game?.levels);
  el.hidden = !v;
  if (!v) return;
  const html = `<i>✚</i><b>${v.label}</b><small>${escape(v.note)}</small>`;
  if (el.dataset.html !== html) { el.innerHTML = html; el.dataset.html = html; }
  el.disabled = !v.ok;
  el.classList.toggle('warn', v.warn);
  el.title = v.ok ? 'Les survivants du même type sortent du château et rejoignent ce régiment (gratuit). Ils arrivent sans expérience : le niveau du régiment peut baisser.'
    : `Des survivants peuvent compléter ce régiment, mais : ${v.note}`;
}
/** Sur la carte : combien de survivants attendent au château ; et, pour un régiment choisi à compléter trop loin, le cercle où le ramener. */
function drawSurvivors(z) {
  if (me === null || !mine || !info?.base) return;
  const [bx, by, br] = info.base;
  const n = mine.depot.reduce((a, b) => a + b, 0);
  if (n) mapText(`✚ ${n} survivant${n > 1 ? 's' : ''}`, bx, by - br - 14 / z, '#86efac');
  if (!refillView(selectedRegs().map((r) => r.id), mine.refill, game?.levels)?.far) return;
  orders.circle(bx, by, info.refill_r).fill({ color: '#4ade80', alpha: 0.06 }).stroke({ width: 3 / z, color: '#4ade80', alpha: 0.8 });
  mapText('Ramenez le régiment ici pour le compléter', bx, by - info.refill_r - 6 / z, '#86efac');
}
/** Château choisi : former un régiment avec les survivants, former des ouvriers. */
function hqSummary() {
  const w = info.worker;
  const [n, p] = mine.train;
  const full = workers.length + n >= w.max;
  const forms = formCards(mine.form, (k, m) => (m > 1 ? KIND_PLURAL : KIND_NAMES)[k], (k) => info.abilities?.[k]?.[0]?.name ?? null);
  const why = forms.length ? formWhy(mine.form) : '';
  return { title: forms.length ? 'Château · former un régiment avec les survivants' : 'Château', forms, buttons: [
    { act: 'train', label: `Former un ouvrier · ${w.cost}`, disabled: full || n >= w.queue || mine.gold < w.cost,
      title: full ? `${w.max} ouvriers au plus` : `${w.time} s ; il part tout seul récolter le gisement le plus proche` },
    { act: 'untrain', label: 'Annuler', disabled: !n, title: 'Annule le dernier ouvrier en formation (remboursé)' }],
  lines: [...(why ? [why] : []), `Ouvriers : ${workers.length} / ${w.max}${n ? ` · en formation : ${n} (${p} %)` : ''}`,
    ...(forms.length ? [] : ['Les ouvriers de tous les commandants y rapportent leur or.'])] };
}
/** Gisement choisi : ce qu'il rapporte. */
function depSummary() {
  const g = info.deposits[pickedDep][2];
  const here = workers.filter((w) => wk.isHarvesting(w) && w.target === pickedDep).length;
  return { title: 'Gisement d’or', buttons: [], lines: [`${fmt(info.loads[pickedDep])} or par voyage · +${fmt(g)}/s pour ${info.worker.team} ouvriers`,
    `Vos ouvriers ici : ${here}. Commun à tous les commandants, inépuisable.`, 'Pour récolter : choisissez des ouvriers, clic droit sur le gisement.'] };
}
const fmt = (v) => String(v).replace('.', ',');
// Ouvriers choisis : une case par bâtiment, une par modèle de caserne (buildings.js buildMenu)
function renderBuildList() {
  const el = document.getElementById('build-list');
  if (!el || !info?.buildings || me === null) return;
  const items = buildMenu(info, myHalls(), buildings, me, mine?.gold ?? 0, regName);
  const keyOf = (x) => {
    const d = info.buildings[x.b];
    const a = x.hall >= 0 ? null : d.wall ? 'buildWall' : d.dps ? 'buildTower' : 'buildWorkshop';
    return a && binds[a]?.[0] ? keyLabel(binds[a][0], layout) : '';
  };
  const sig = JSON.stringify(items.map((x) => [x.label, x.cost, x.why, x.n, keyOf(x)]));
  if (el.dataset.sig === sig) return;
  el.dataset.sig = sig;
  el.innerHTML = items.map((x) => {
    const id = info.buildings[x.b].id;
    const face = x.hall >= 0 ? `<img src="${hallSrc(x.hall, 1, me)}" alt="">` : `<i class="ic" style="background-image:${iconUrl(id)}"></i>`;
    const key = keyOf(x);
    return `<button data-b="${x.b}" ${x.hall >= 0 ? `data-hall="${x.hall}"` : ''} ${x.why ? 'disabled' : ''}`
      + ` title="${escape(x.tip + (x.why ? ` — ${x.why}` : ''))}">${key ? `<kbd>${key}</kbd>` : ''}${face}`
      + `<span>${escape(x.label)}</span><b>${x.cost}</b>${x.n ? `<em>${x.n}${x.limit ? `/${x.limit}` : ''}</em>` : ''}</button>`;
  }).join('');
  el.querySelectorAll('button[data-b]').forEach((b) => b.addEventListener('click',
    () => startPlacing(Number(b.dataset.b), b.dataset.hall ? Number(b.dataset.hall) : -1)));
}

// Atelier choisi : ses « Recherches » (étape C4) : une à la fois, payée au fil de l'avancement
function renderResearch() {
  const el = document.getElementById('research-list');
  if (!el || !info?.research || !mine?.research) return;
  const st = mine.research;
  const sig = researchSig(st);
  if (el.dataset.sig === sig) return;
  el.dataset.sig = sig;
  const rows = researchRows(info.research, st);
  const head = st.shop ? 'Recherches (or prélevé au fil de la recherche) :'
    : 'Recherches : bâtissez un atelier' + (st.cur >= 0 ? ` (« ${escape(info.research[st.cur].name)} » attend)` : '');
  el.innerHTML = `<span class="small">${head}</span>` + (st.shop ? rows : []).map((r) => {   // sans atelier : la phrase seule
    const tip = escape(`${r.desc} (${r.time} s)${r.why ? ` — ${r.why}` : ''}`);
    if (r.status === 'done') return `<button class="done" disabled title="${tip}">✓ ${escape(r.name)}</button>`;
    if (r.status === 'cur') {
      return `<button class="cur${r.stall ? ' stall' : ''}" data-cancel title="${tip} — cliquer pour abandonner (l’or dépensé est perdu)"`
        + ` style="--p:${r.prog}%">${escape(r.name)} · ${r.prog} %${r.stall ? ` · ${r.stall}` : ''}</button>`;
    }
    return `<button data-r="${r.i}" ${r.status === 'locked' ? 'disabled' : ''} title="${tip}">${escape(r.name)} · ${r.cost}</button>`;
  }).join('');
  el.querySelectorAll('button[data-r]').forEach((b) => b.addEventListener('click',
    () => net.send({ t: 'research', r: Number(b.dataset.r) })));
  el.querySelector('button[data-cancel]')?.addEventListener('click', () => {
    if (confirm('Abandonner cette recherche ? L’or déjà dépensé est perdu.')) net.send({ t: 'research', r: -1 });
  });
}

// Effectif d'un régiment complet : selon son type (15 cavaliers / mages, 30 gardiens / arquebusiers, 40 les autres) ;
// un régiment MIXTE (type 255) compte toujours 40
/** Jauge de faction d'un régiment (regbadge.js gaugeView), ou null. game.gauges = { id: [valeur, numéro de jauge] }. */
const gaugeOf = (r) => { const g = game?.gauges?.[r.id]; return g ? gaugeView(g[0], info?.gauges?.[g[1]]) : null; };
const regCap = (r) => (r.kind === 255 ? info.reg_size : info.reg_sizes?.[r.kind] ?? info.reg_size);

// --- Partie : vague en cours, PV du QG (barre du haut) ; compte à rebours et écran de fin (bandeau au centre)
const waveEl = document.getElementById('wave');
const hqEl = document.getElementById('hq');
const banner = document.getElementById('banner');

// Entre deux vagues : une vignette par arrivée, posée dessus (ou au bord de l'écran, avec une flèche, si elle est hors
// de la vue) ; clic = y amener la caméra. HTML refait seulement quand la composition change, place refaite à chaque image.
const incomingEl = document.getElementById('incoming');
let vignettes = [];           // [{ s, el, w, h }]
let incomingSig = '';
function updateIncoming(list = [], g = {}) {
  const nests = g.phase === 'pause' || g.phase === 'wave' ? g.nests ?? [] : [];
  minimap.worms = [...wormsAt.filter((w) => w.under), ...dragonsAt.map((d) => ({ ...d, color: '#ea580c' })),
    ...[...champs.map.values()].map((c) => ({ x: c.x, y: c.y, color: champ.colorOf(c.trait) }))];
  syncCreep(g.creep);
  minimap.creep = g.creep ?? [];
  minimap.nests = nests.map((n) => ({ x: n.x, y: n.y, urgent: urgent(n, g) }));
  const shrines = g.phase === 'pause' || g.phase === 'wave' ? lich.shrinesOf(g) : [];
  minimap.shrines = shrines;
  const rels = info?.relics ? g.relics?.ground ?? [] : [];
  minimap.relics = rels;
  const sig = JSON.stringify([list, nests.map((n) => nestChip(n, g, '') + n.id), shrines.map((s) => s.id), rels]);
  if (sig === incomingSig) return;
  incomingSig = sig;
  incomingEl.replaceChildren();
  vignettes = list.map((s) => {
    const el = document.createElement('button');
    el.className = `vig${s.main ? ' main' : ''}`;
    el.title = `Par ${s.dir}${s.main ? ' : attaque principale' : ''} · clic : y aller`;
    el.innerHTML = `${(s.champs ?? []).map(([k, t]) => champ.championChip(k, t, mobSrc, KIND_NAMES, info?.champions)).join('')}${vignetteHtml(s, mobSrc, KIND_NAMES)}<i class="arrow">➤</i>`;
    el.addEventListener('click', () => {
      const [top, bottom] = bars();
      centerOn(cam, s.x, s.y, app.screen.width, app.screen.height, top, bottom);
    });
    el.addEventListener('contextmenu', (e) => e.preventDefault());   // (clic droit : pas de menu du navigateur)
    incomingEl.append(el);
    return { s, el, w: el.offsetWidth, h: el.offsetHeight };
  });
  for (const n of nests) {                                   // nid hors de la vue : une vignette au bord, pour y aller
    const el = document.createElement('button');
    el.className = `vig nest${urgent(n, g) ? ' urgent' : ''}`;
    el.innerHTML = `${nestChip(n, g, mobSrc(NEST))}<i class="arrow">➤</i>`;
    el.addEventListener('click', () => centerOn(cam, n.x, n.y, app.screen.width, app.screen.height, ...bars()));
    el.addEventListener('pointerenter', () => { el.title = chipTitle(game?.nests?.find((q) => q.id === n.id) ?? n, game ?? g); });
    el.addEventListener('contextmenu', (e) => e.preventDefault());
    incomingEl.append(el);
    vignettes.push({ s: n, el, w: el.offsetWidth, h: el.offsetHeight, nest: true });
  }
  for (const s of shrines) {
    const el = document.createElement('button');
    el.className = 'vig nest shrine';
    el.innerHTML = `${lich.shrineChip(mobSrc(lich.PHYLACTERY))}<i class="arrow">➤</i>`;
    el.addEventListener('click', () => centerOn(cam, s.x, s.y, app.screen.width, app.screen.height, ...bars()));
    el.addEventListener('pointerenter', () => { el.title = lich.shrineTitle(lich.shrinesOf(game).find((q) => q.id === s.id) ?? s); });
    el.addEventListener('contextmenu', (e) => e.preventDefault());
    incomingEl.append(el);
    vignettes.push({ s, el, w: el.offsetWidth, h: el.offsetHeight, nest: true });
  }
  for (const r of rels) {                                    // relique au sol hors de la vue : pareil
    const el = document.createElement('button');
    el.className = 'vig relic';
    el.title = `${info.relics[r.id].desc} Clic : y aller`;
    el.innerHTML = `${relicChip(r, info.relics)}<i class="arrow">➤</i>`;
    el.addEventListener('click', () => centerOn(cam, r.x, r.y, app.screen.width, app.screen.height, ...bars()));
    el.addEventListener('contextmenu', (e) => e.preventDefault());
    incomingEl.append(el);
    vignettes.push({ s: r, el, w: el.offsetWidth, h: el.offsetHeight, nest: true });
  }
}
function placeIncoming() {
  if (!vignettes.length) return;
  const [top, bottom] = bars();
  const area = [16, top + 16, app.screen.width - 16, app.screen.height - bottom - 16];
  const blocked = [waveEl, clockEl, document.getElementById('spellbar')].filter((el) => el.offsetWidth).map((el) => {
    const r = el.getBoundingClientRect();
    return { x: r.x - 10, y: r.y - 14, w: r.width + 20, h: r.height + 28 };
  });
  const shown = vignettes.filter(({ s, el, nest }) => {
    const [x, y] = [s.x * cam.z + cam.x, s.y * cam.z + cam.y];
    const seen = nest && x > 40 && x < app.screen.width - 40 && y > top + 30 && y < app.screen.height - bottom - 20;   // déjà étiqueté sur la carte
    if (el.hidden !== !!seen) el.hidden = !!seen;
    return !seen;
  });
  const spots = placeBoxes(shown.map(({ s, w, h }) => ({ x: s.x * cam.z + cam.x, y: s.y * cam.z + cam.y, w, h })), area, blocked);
  shown.forEach(({ el, w, h }, i) => {
    const p = spots[i];
    el.style.transform = `translate(${p.x}px, ${p.y}px)`;
    const arrow = el.lastElementChild;
    arrow.hidden = !p.off;
    if (!p.off) return;
    const c = Math.cos(p.angle);                             // la flèche sur le bord de la boîte, vers l'arrivée
    const n = Math.sin(p.angle);
    const k = Math.min(w / 2 / Math.max(1e-6, Math.abs(c)), h / 2 / Math.max(1e-6, Math.abs(n))) + 8;
    arrow.style.transform = `translate(-50%, -50%) translate(${c * k}px, ${n * k}px) rotate(${p.angle}rad)`;
  });
}
let prevPhase = null;

// --- Jour et nuit (dayclock.js) : horloge, voile de lumière, annonce du changement
const clockEl = document.getElementById('dayclock');
const clockCanvas = clockEl.querySelector('canvas');
const clockLabel = clockEl.querySelector('span');
const clockCtx = clockCanvas.getContext('2d');
const CLOCK = 72;                      // px (style.css, #dayclock)
const clockDpr = Math.max(1, Math.min(3, window.devicePixelRatio || 1));
clockCanvas.width = clockCanvas.height = CLOCK * clockDpr;
clockCtx.scale(clockDpr, clockDpr);
let wasNight = null;
let dayWave = 0;
let clockAt = 0;
function updateDay(g) {
  const d = dayInfo(g, info?.night);
  clockEl.hidden = !d;
  if (g.wave < dayWave) dayTime.t = null;            // nouvelle partie : l'aiguille ne défile pas
  dayWave = g.wave;
  dayTime.set(d ? g.day : 0.25);                     // sans vagues, plein jour
  if (!d) return;
  if (clockEl.title !== d.tip) {
    clockEl.title = d.tip;
    clockLabel.textContent = d.label;
    clockEl.classList.toggle('night', d.night);
  }
  if (wasNight !== null && wasNight !== d.night && g.phase === 'pause' && g.wave > 0) {
    localFeed.push({ html: `<span class="lvl">${d.night ? `🌙 La nuit tombe${info?.night ? ` : ${nightText(info.night)}` : ''}` : '☀ Le jour se lève'}</span>`, until: performance.now() + 7000 });
    sound.cue(d.night ? 'soul' : 'chime', 0, 1, 0.8);
  }
  wasNight = d.night;
}
// --- Lumières (lighting.js, lightlayer.js) : tout ce qui éclaire à cette image, en dehors des bâtiments et des torches
let gfx = readGfx(localStorage.getItem(GFX_KEY), window.matchMedia?.('(prefers-reduced-motion: reduce)').matches);
lamps.show(gfx.light);
for (const [id, key] of [['gfx-light', 'light'], ['gfx-waves', 'waves'], ['gfx-halo', 'halo']]) {
  const box = document.getElementById(id);
  box.checked = gfx[key];
  box.disabled = !lamps.ok;                              // (sans WebGL : l'ancien voile de nuit)
  box.addEventListener('change', () => {
    gfx = { ...gfx, [key]: box.checked };
    localStorage.setItem(GFX_KEY, JSON.stringify(gfx));
    lamps.show(gfx.light);
  });
}
const flashes = [];                        // éclairs des sorts de héros (message `fx`)
const LANTERN = { undead: 0x9be37a, elfes: 0x9fe8ff };                 // lueur des morts, lanternes elfiques ; sinon des torches
function flashFx(msg, t) {
  const f = FLASHES[msg.spell];
  if (f) flashes.push({ x: msg.x, y: msg.y, t0: t + (msg.delay || DRAKE_DELAY), dur: f[0], a: f[1], r: Math.max(120, (msg.r || 80) * f[2]), color: SPELL_COLORS[msg.spell] ?? 0xffc070 });
}
function lightsNow(t, alpha) {
  const out = [];
  for (const f of vfxList) { const l = fxLight(f, t); if (l) out.push(l); }
  for (let i = flashes.length - 1; i >= 0; i--) {
    const l = flashLight(flashes[i], t);
    if (l) out.push(l);
    else if (t > flashes[i].t0) flashes.splice(i, 1);
  }
  for (const b of drakeFx.burning(t)) out.push({ x: b.x, y: b.y, r: 150, color: 0xff8a30, a: 0.7, glow: 0.3 });
  for (const f of dragons.fires) {
    if (t < f.t0 || t > f.t0 + f.dur) continue;
    for (let d = 60; d < f.len; d += 170) out.push({ x: f.x + Math.cos(f.ang) * d, y: f.y + Math.sin(f.ang) * d, r: 230, color: 0xff7a28, a: 0.9, glow: 0.35 });
  }
  air.lights(out);
  if (!lamps.sky.dark) return out;                                    // en plein jour, le reste ne se verrait pas
  let shots = 0;
  for (const f of flying) {
    if (!f.mage && !f.gun) continue;
    if (++shots > 40) break;
    const u = f.gun ? 0 : Math.min(1, (t - f.t0) / f.dur);             // un fusil éclaire d'où il tire
    out.push({ x: f.sx + (f.tx - f.sx) * u, y: f.sy + (f.ty - f.sy) * u, r: f.gun ? 60 : 80, color: f.mage && !f.holy ? 0x6cc8ff : 0xffd27a, a: 0.55, glow: 0.2 });
  }
  for (const r of state.regs) {
    if (!r.alive || r.hero) continue;
    const at = { ...r, ...regPose(r, alpha) };
    const [x, y] = middle(at, info.spacing);
    out.push({ x, y, r: 110 + 0.5 * extent(r.form, r.files, r.alive, gapOf(r.kind, info.spacing)).width, color: LANTERN[factions[r.owner]] ?? 0xffb468, a: 0.5 });
  }
  heroAt.forEach((p, o) => { if (p) out.push({ x: p[0], y: p[1], r: heroPicks[o] === 'helior' ? 260 : 160, color: 0xffd9a0, a: 0.6 }); });
  for (const n of game?.nests ?? []) out.push({ x: n.x, y: n.y - 10, r: 200, color: 0xc060ff, a: 0.7 + 0.15 * Math.sin(t * 2), glow: 0.15 });
  for (const n of lich.shrinesOf(game)) out.push({ x: n.x, y: n.y - 20, r: 200, color: 0x5ce8a8, a: 0.75, glow: 0.2 });
  for (const p of lichAt.values()) out.push({ x: p.x, y: p.y - 20, r: 220, color: 0x5ce8a8, a: 0.7, glow: 0.15 });
  for (const g of game?.relics?.ground ?? []) out.push({ x: g.x, y: g.y, r: 90, color: 0xffdf80, a: 0.8, glow: 0.3 });
  return out;
}
/** Fumées et braises du moment (ambiencelayer.js), en plus des cheminées et des bâtiments abîmés. */
function smokesNow(t) {
  const out = lamps.on ? lamps.torchAt.map((l) => ({ kind: 'sparks', x: l.f.x, y: l.f.y - 14, seed: l.f.flame + 1 })) : [];
  for (const n of game?.nests ?? []) out.push({ kind: 'spores', x: n.x, y: n.y, seed: n.x % 89 });
  for (const f of dragons.fires) {
    if (t < f.t0 + f.run || t > f.t0 + f.dur) continue;
    for (let d = 80; d < f.len; d += 220) {
      const at = { x: f.x + Math.cos(f.ang) * d, y: f.y + Math.sin(f.ang) * d, seed: d };
      out.push({ kind: 'burning', ...at }, { kind: 'blaze', ...at });
    }
  }
  drakeFx.burning(t).forEach((b, i) => { if (i % 2 === 0) out.push({ kind: 'blaze', x: b.x, y: b.y, seed: i }); });
  return out;
}
/** Teinte d'un boss (placé à part) à la lumière de l'endroit où il est. */
const lampLit = (s) => {
  s.shown = -1;                                         // ce numéro servira peut-être à un soldat : teinte à reposer
  if (lamps.on) s.tint = lamps.tint(s.tint, s.x, s.y);
};
/** Le château soigne mon héros (hello.hero_rest) : dit quand il en a besoin et qu'il est assez près ; blessé, le rayon s'affiche. */
function drawHeroRest(z) {
  const p = me !== null ? heroAt[me] : null;
  const h = me !== null ? heroInfo(me) : null;
  if (!p || !h || h.dead || !info?.hero_rest || !info.base) return;
  const spent = (mine?.hero?.mana_max ?? 0) - (mine?.hero?.mana ?? 0);
  const hurt = h.hp < h.hp_max * 0.99;
  if (!hurt && spent <= 1) return;
  const { r } = info.hero_rest;
  const d = Math.hypot(p[0] - info.base[0], p[1] - info.base[1]);
  if (d < r + 250) marks.circle(info.base[0], info.base[1], r).stroke({ width: 2 / z, color: '#4ade80', alpha: d < r ? 0.6 : 0.3 });
  if (d < r) mapText(`✚ ${[hurt && 'PV', spent > 1 && 'mana'].filter(Boolean).join(' et ')}`, p[0], p[1] + 24 / z + 14, hurt ? '#86efac' : '#7dd3fc');
}
const DAYLIT = [dyingLayer, unitsLayer, iceLayer, bitLayer, flyLayer];
function drawDay(now, dt) {
  drawCreep(dt);
  const t = dayTime.step(dt);
  const c = gfx.light && lamps.ok ? skyAt(t).unit : light(t);
  nightVeil.visible = !lamps.on && c !== 0xffffff;
  nature.shade.visible = !lamps.on;                      // (le shader a ses propres nuages)
  nightVeil.tint = c;
  for (const l of DAYLIT) {                              // unités : chacune a sa propre lumière (lampLit), pas le calque
    const k = lamps.on && (l === unitsLayer || l === flyLayer) ? 0xffffff : c;
    if (l.tint !== k) l.tint = k;
  }
  if (now - clockAt > 100 && !clockEl.hidden) { clockAt = now; drawClock(clockCtx, CLOCK, t); }
}
let lastEventTick = null;
/** Sons des événements de partie : début et fin de vague, déroutes, victoire / défaite. */
function gameSounds(g) {
  const evs = g.events || [];
  const newest = evs.length ? evs[evs.length - 1].tick : 0;
  if (lastEventTick !== null && g.tick < lastEventTick) lastEventTick = newest;   // nouvelle partie : tick remis à 0
  if (prevPhase !== null) {
    if (g.phase === 'wave' && prevPhase === 'pause') sound.waveStart();
    else if (g.phase === 'pause' && prevPhase === 'wave') sound.waveCleared();
    else if ((g.phase === 'won' || g.phase === 'lost') && prevPhase !== g.phase) sound.end(g.phase === 'won');
    const fresh = evs.filter((e) => e.tick > lastEventTick);
    if (fresh.length) sound.rout(fresh.some((e) => e.owner === me));
  }
  prevPhase = g.phase;
  lastEventTick = Math.max(lastEventTick ?? 0, newest);
}

// Fil (en haut à droite) : déroutes des 20 dernières secondes (message « game ») + messages propres à ce joueur
// (montée de niveau de son héros), les plus récents en haut
function renderFeed() {
  const g = game;
  const now = performance.now();
  while (localFeed.length && localFeed[0].until < now) localFeed.shift();
  const recent = g ? (g.events || []).filter((e) => g.tick - e.tick < 20 * g.tick_rate).reverse() : [];
  document.getElementById('feed').innerHTML = [...localFeed].reverse().map((m) => `<div>${m.html}</div>`).join('')
    + recent.map((e) => `<div>⚑ <span style="color:${OWNER_COLORS[e.owner]}">${
      e.kind === 255 ? 'Mixtes' : regName(e.kind)} ${OWNER_NAMES[e.owner]}</span> en déroute : ${e.reason}</div>`).join('');
}

// Héros (étape H3) : montée de niveau de MON héros = un son court + un message dans le fil
function heroProgress(hero) {
  const ups = levelUps(myHeroPrev, hero);
  myHeroPrev = hero ?? null;
  if (!ups.length) return;
  const n = ups[ups.length - 1];
  localFeed.push({ html: `<span class="lvl">★ Votre héros passe niveau ${n}</span>`, until: performance.now() + 8000 });
  renderFeed();
}

// --- Effets d'événements (gamefx.js) : compétences de troupe, héros, régénération, fin de partie
// Compétence de troupe lancée (message fx « ability », diffusé) : animation de sa famille au milieu du régiment + son
function abilityFx(msg) {
  const r = state?.regById[msg.reg];
  if (!r || !info) return;
  elfFx.ability(msg, performance.now() / 1000, unitAt);
  const [mx, my] = msg.wall ?? msg.at ?? middle(r, info.spacing);      // barricade, saignée : l'effet est sur le mur, sur le régiment saigné
  const fx = gamefx.abilityFx(msg, extent(r.form, r.files, r.alive, gapOf(r.kind, info.spacing)).width);
  vfx.spawn(vfxList, 'anim', mx, my, performance.now() / 1000, { anim: fx.anim, size: screenFloor(fx.size, cam.z) });
  playCue(fx.cue, mx, my, msg.owner === me ? 1.3 : 0.6);
  if (msg.lasso) lassos.add(msg, mx, my, performance.now() / 1000);
  for (const b of bodyFx(msg)) vfx.spawn(vfxList, 'anim', b.x, b.y, performance.now() / 1000, { anim: b.anim, size: screenFloor(b.size, cam.z), delay: b.delay, alpha: b.alpha ?? 1 });
  const pts = gamefx.abilityShape(msg.ability === 'bloodletting' ? { x: mx, y: my, ring: fx.size / 2 + 20 } : msg);
  const area = mod.abilityArea(msg);
  const color = msg.ability === 'shockwave' ? 0x67e8f9 : msg.ring || msg.ability === 'bloodletting' ? 0xef4444 : 0xfbbf24;
  const base = { t0: performance.now(), ms: area?.ms ?? ABIL_SHAPE_MS, color: area?.color ?? color };
  for (const p of [pts, ...(area?.polys ?? [])]) if (p) abilShapes.push({ ...base, pts: p });
}
// Cadavres utilisables (joueur mort-vivant) : un anneau vert pâle chacun, redessiné seulement si la liste ou le zoom change ;
// pendant la visée d'une explosion, ceux de la zone sont remplis (drawAbilityAim).
const bodies = new Corpses();
let ringSig = '';
function drawCorpseRings() {
  const z = cam.z;
  const sig = `${bodies.version}:${Math.round(Math.log2(z) * 4)}`;
  if (sig === ringSig) return;
  ringSig = sig;
  corpseRings.clear();
  if (!bodies.at.size) return;
  const r = Math.max(12, 4 / z);
  for (const [x, y] of bodies.at.values()) corpseRings.ellipse(x, y + 6, r, r * 0.62);          // (le corps est couché sous ses pieds)
  corpseRings.stroke({ width: Math.max(1.6, 1.4 / z), color: '#a7f3b0', alpha: 0.85 });
}
/** Position AFFICHÉE d'une unité, ou null si elle est cachée. */
function unitAt(id) {
  const s = sprites[id];
  return s?.visible ? [s.x, s.y] : null;
}
// Elfes : marques au-dessus des monstres, éclats, sève, portée de la détonation des Arcanistes choisis
function drawElves(t, v) {
  elfFx.prune(t, state.alive);
  elfGround.clear();
  elfAir.clear();
  if (elfFx.marked.size) {
    drawMarkSigns(elfAir, elfFx.marked, (id) => { const p = unitAt(id); return p && inView(p[0], p[1], v) ? p : null; }, t, cam.z);
    for (const id of selected) {
      const r = state.regById[id];
      if (r?.kind === ARCANIST && r.owner === me && info?.elves) elfGround.circle(r.cx, r.cy, info.elves.blast).stroke({ width: 1.5 / cam.z, color: '#86ff5a', alpha: 0.55 });
    }
  }
  if (!elfFx.list.length) return;
  drawBasile(elfGround, elfFx.ground(t, (id) => { const r = state.regById[id]; return r ? [r.cx, r.cy] : null; }), cam.z);
  drawBasile(elfAir, elfFx.air(t, cam.z), cam.z);
}
// Textes qui montent et s'effacent au-dessus d'un point de la carte
const floatTexts = [];
const FLOAT_MS = 2200;
function drawFloatTexts(now, z) {
  for (let i = floatTexts.length - 1; i >= 0; i--) {
    const f = floatTexts[i];
    const k = (now - f.t0) / FLOAT_MS;
    if (k >= 1) floatTexts.splice(i, 1);
    else mapText(f.text, f.x, f.y - (34 + 26 * k) / z, f.color);
  }
}
// Royaume (factions/royaume.js) : trait doré entre deux régiments liés ; pointillé = lien qui se fera à l'arrivée
function drawLinks(alpha, z, t) {
  for (const [a, b] of game?.links ?? []) {
    const [p, q] = [state.regById[a], state.regById[b]];
    if (!p?.alive || !q?.alive || p.state !== REG_STATE.LINE || q.state !== REG_STATE.LINE) continue;
    const [ax, ay, bx, by] = linkEnds({ ...p, ...regPose(p, alpha) }, { ...q, ...regPose(q, alpha) }, info.spacing);
    orders.moveTo(ax, ay).lineTo(bx, by).stroke({ width: 7 / z, color: '#3b2a08', alpha: 0.75, cap: 'round' });
    orders.moveTo(ax, ay).lineTo(bx, by).stroke({ width: 3.5 / z, color: '#fcd34d', alpha: 0.8 + 0.2 * Math.sin(t * 3 + a), cap: 'round' });
    orders.circle(ax, ay, 4.5 / z).circle(bx, by, 4.5 / z).fill({ color: '#fde68a' });
  }
}
function drawLinkPreview(plan, z) {
  for (const l of previewLinks(state.regs, plan, info?.royaume, info.spacing)) {
    const [ax, ay, bx, by] = linkEnds(l.pa, l.pb, info.spacing);
    const d = Math.hypot(bx - ax, by - ay);
    const [ux, uy] = [(bx - ax) / d, (by - ay) / d];
    orders.moveTo(ax, ay).lineTo(bx, by).stroke({ width: 7 / z, color: '#3b2a08', alpha: 0.6, cap: 'round' });
    for (let k = 0; k < d; k += 12 / z) {
      const e = Math.min(d, k + 7 / z);
      orders.moveTo(ax + ux * k, ay + uy * k).lineTo(ax + ux * e, ay + uy * e);
    }
    orders.stroke({ width: 3.5 / z, color: '#fde047' });
    orders.circle(ax, ay, 5 / z).circle(bx, by, 5 / z).fill({ color: '#fde047' });
    mapText('lien', (ax + bx) / 2, (ay + by) / 2 - 8 / z, '#fde047');
  }
}
// Empire (factions/empire.js) : révolte annoncée, écrasée, ou consommée
const tensionOf = (r) => game?.gauges?.[r.id]?.[0] ?? 0;
function revoltMessage(msg) {
  const own = msg.owner === me;
  localFeed.push({ html: `<span class="lvl">${escape(empire.revoltText(msg.stage, KIND_PLURAL[msg.kind], own))}</span>`, until: performance.now() + 7000 });
  renderFeed();
  eventFx(msg.stage === 'warn' ? 'revoltWarn' : msg.stage === 'crushed' ? 'revoltCrushed' : 'revolt', msg.x, msg.y);
  if (own && msg.stage !== 'crushed') sound.alert(true);
}
/** Régiment chancelant (waver.js) : fil et bip pour les miens, cercle sur la mini-carte pour tous, éclat quand il est sauvé. */
function waverMessage(msg) {
  const text = waverText({ ...msg, secs: info?.waver?.secs }, me, msg.kind === MIXED ? 'mixtes' : KIND_PLURAL[msg.kind].toLowerCase(), OWNER_NAMES);
  const mine = msg.owner === me;
  if (text) {
    localFeed.push({ html: `<span class="lvl">${escape(text)}</span>`, until: performance.now() + 7000 });
    renderFeed();
  }
  if (msg.stage === 'start') {
    pings.push({ x: msg.x, y: msg.y, loud: mine, t: performance.now() });
    if (mine) { lastAlert = { x: msg.x, y: msg.y }; sound.alert(true); }
  } else eventFx('waverSaved', msg.x, msg.y, { loud: text ? 1.3 : 0.5 });
}
// --- Corruption (creep.js) : une image par tache, redessinée quand son bord a avancé d'un pixel
const creep = new Creep();
const creepArt = new Map();                                 // tache -> { s, canvas, ctx, img }
function syncCreep(list) {
  const { fresh, gone } = creep.sync(list);
  for (const p of gone) {
    creepArt.get(p).s.destroy({ texture: true, textureSource: true });
    creepArt.delete(p);
  }
  for (const p of fresh) {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = CREEP_SIZE;
    const ctx = canvas.getContext('2d');
    const s = new Sprite(Texture.from(canvas));
    s.texture.source.scaleMode = 'nearest';
    s.anchor.set(0.5);
    s.position.set(p.x, p.y);
    s.scale.set(CREEP_PX);
    creepLayer.addChild(s);
    creepArt.set(p, { s, ctx, img: ctx.createImageData(CREEP_SIZE, CREEP_SIZE) });
  }
}
function drawCreep(dt) {
  for (const [p, a] of creepArt) {
    if (!p.step(dt)) continue;
    p.paint(a.img.data);
    a.ctx.putImageData(a.img, 0, 0);
    a.s.texture.source.update();
  }
}
// --- Nids de monstres (nests.js) : sprite par âge, étiquette, anneau de visée, annonces
const nestSprites = [];
function nestMessage(msg) {
  const news = nestNews(msg);
  localFeed.push({ html: `<span class="lvl">${escape(news.text)}</span>`, until: performance.now() + 9000 });
  renderFeed();
  pings.push({ x: msg.x, y: msg.y, loud: true, t: performance.now(), color: 0xe879f9 });
  lastAlert = { x: msg.x, y: msg.y };                     // Retour arrière : la caméra y va
  if (news.loud) sound.alert(true);
  eventFx(msg.stage === 'born' ? 'nestBorn' : 'nestDown', msg.x, msg.y - 20, { loud: 1.3 });
  if (msg.stage === 'razed') floatTexts.push({ text: `NID RASÉ : +${msg.gold} or`, x: msg.x, y: msg.y, color: '#fcd34d', t0: performance.now() });
}
// --- Sapeurs, rôdeurs, balistes (raiders.js)
function raiderMessage(msg) {
  const now = performance.now();
  const what = raiders.hear(msg, now / 1000);
  if (what === 'boom') eventFx('barrel', msg.x, msg.y);
  if (msg.t !== 'bolt') return;
  bossAoes.push(bossaoe.makeAoe({ shape: 'circle', x: msg.x, y: msg.y, p: [msg.r], dur: msg.secs }, now));     // la zone touchée se remplit
  if (what === 'new') {                                              // (une fois par machine)
    lastAlert = { x: msg.fx, y: msg.fy };
    localFeed.push({ html: '<span class="lvl">⚠ Une baliste orque ouvre le feu : allez la détruire, ou écartez-vous</span>', until: now + 7000 });
    renderFeed();
    sound.alert(true);
  }
}
// --- Champions de la horde (champions.js) : anneau, signe du pouvoir, nom et barre de vie
function championMessage(msg) {
  const now = performance.now();
  champs.hear(msg, state?.tick ?? 0);
  if (msg.stage === 'arrive') lastAlert = { x: msg.x, y: msg.y };
  else {
    eventFx('championDown', msg.x, msg.y, { loud: 1.1 });
    floatTexts.push({ text: `CHAMPION ABATTU : ${msg.gold} or`, x: msg.x, y: msg.y - 20, color: '#fcd34d', t0: now });
  }
  localFeed.push({ html: `<span class="lvl">${escape(champ.championNews(msg, KIND_NAMES, info?.champions))}</span>`, until: now + 9000 });
  renderFeed();
  if (msg.stage === 'arrive') sound.alert(true);
}
function drawChampions(t, z) {
  champGround.clear();
  champAir.clear();
  raiders.prune(t, (u) => !state?.alive[u]);
  drawShapes(champAir, raiders.flying(t));
  drawShapes(champGround, blocks.shapes(t - blocksT));
  blocksT = t;
  for (const m of mobAt) {
    if (m[1] === SPECTRE) { drawShapes(champGround, mist(m[0], m[2], m[3], m[4], t)); continue; }
    drawShapes(champAir, mobs.shapes(...m.slice(0, 5), t));
    drawShapes(champAir, raiders.shapes(...m.slice(0, 5), t));
    drawShapes(champGround, raiders.ground(m[0], m[1], m[2], m[5], t));
  }
  for (const { c, x, y, h } of champAt) {
    drawShapes(champGround, champ.ground(c, x, y, t, info.champions?.[c.trait]?.r));
    drawShapes(champAir, champ.air(c, x, y, t));
    const w = Math.max(70, 56 / z);
    const top = y - h;
    orders.rect(x - w / 2 - 1.5 / z, top - 1.5 / z, w + 3 / z, 8 / z).fill({ color: 0x111111, alpha: 0.9 });
    orders.rect(x - w / 2, top, (w * c.hp) / 100, 5 / z).fill(champ.LOOK[c.trait].color);
    mapText(`${champ.LOOK[c.trait].sign} ${champ.champName(c.kind, c.trait, KIND_NAMES, info.champions)}`, x, top - 5 / z, champ.colorOf(c.trait));
  }
}
// --- Dragon de cendre (ashdragon.js) : au-dessus de tout, son ombre au sol dit où il est vraiment
function dragonMessage(msg) {
  const now = performance.now();
  dragons.hear(msg, now / 1000);
  if (msg.stage === 'arrive') lastAlert = { x: msg.x, y: msg.y };
  if (msg.stage === 'arrive' || msg.stage === 'fury') playCue('roar', msg.x, msg.y, 1.3);
  if (msg.stage === 'fire') playCue('fireball', msg.x, msg.y, 1.2);
  if (msg.stage === 'up') eventFx('dragonUp', msg.x, msg.y, { loud: 1.2 });
  if (msg.stage === 'land') eventFx('dragonLand', msg.x, msg.y, { loud: 1.2 });
  const text = ash.shout(msg.stage);
  if (text) floatTexts.push({ text, x: msg.x, y: msg.y - (msg.stage === 'fury' ? 110 : 60), color: msg.stage === 'land' ? '#fcd34d' : '#ff8f7a', t0: now });
  const news = ash.dragonNews(msg);
  if (!news) return;
  localFeed.push({ html: `<span class="lvl">${escape(news.text)}</span>`, until: now + 9000 });
  renderFeed();
  if (news.loud) sound.alert(true);
}
function placeAshDragon(s, id, d8, anim, t) {
  const v = dragons.see(id, anim === ANIM.ROUT, anim === ANIM.WALK, s.x, s.y, t);
  const d = v.ang === null ? d8 : (Math.round(v.ang / (Math.PI / 4)) + 8) % 8;
  s.texture = ashTex[d][v.col];
  s.anchor.set(0.5, ash.FEET);
  s.scale.set(ash.SCALE * (1 + v.alt / 900));                 // plus haut = un peu plus près de nous
  s.alpha = 1;
  s.tint = hitUntil[id] > t ? HIT_TINT : drakeMarks.tint(id) || tideMarks.tint(id) || 0xffffff;
  s.position.set(v.x, v.y + 14 - v.alt);
  if (s.parent !== flyLayer) flyLayer.addChild(s);
  dragonsAt.push({ id, x: v.x, y: v.y, alt: v.alt, tex: s.texture, burn: v.burn, ang: v.ang });
}
function drawDragons(t, z) {
  const list = [...dragonsAt.filter((d) => d.alt > 4).map((d) => ({ x: d.x + d.alt * 0.15, y: d.y + 14, tex: d.tex, a: 0.32, dark: true })),
    ...dragons.fallen(t).map((r) => ({ ...r, y: r.y + 14, tex: ashTex[r.d8][r.col] }))];
  while (ashSprites.length < list.length) {
    const s = new Sprite();
    s.anchor.set(0.5, ash.FEET);
    nestLayer.addChild(s);
    ashSprites.push(s);
  }
  ashSprites.forEach((s, i) => {
    const r = list[i];
    s.visible = !!r;
    if (!r) return;
    s.texture = r.tex;
    s.position.set(r.x, r.y);
    s.scale.set(ash.SCALE, ash.SCALE * (r.dark ? 0.75 : 1));
    s.alpha = r.a;
    s.tint = r.dark ? 0x000000 : 0xffffff;
  });
  ashGround.clear();
  ashAir.clear();
  drawShapes(ashGround, dragons.ground(t));
  drawShapes(ashAir, dragons.flames(t));
  for (const d of dragonsAt) {
    if (d.burn) {                                            // le jet de feu, de la gueule au sol
      const [mx, my] = [d.x + Math.cos(d.ang) * 85, d.y + Math.sin(d.ang) * 60 - d.alt + 6];
      drawShapes(ashAir, Array.from({ length: 9 }, (_, i) => {
        const k = ((i / 9) + t * 3) % 1;
        return { k: 'blob', x: mx - Math.cos(d.ang) * 50 * k, y: my + (d.y - my) * k, r: 7 + 20 * k, color: k < 0.4 ? 0xfff0b0 : k < 0.7 ? 0xfba33a : 0xd9480f, a: 0.9 - 0.3 * k };
      }));
    }
    const k = game?.dragon?.find((q) => q.u === d.id);
    if (k) mapText(ash.phaseText(k), d.x, d.y + 40 + 18 / z, k.phase === 'ground' ? '#fcd34d' : '#ffb4a8');
  }
}
// --- Roi-liche (lich.js) : au-dessus de la mêlée ; ses reliquaires au sol, reliés à lui par un fil d'âme
const raidable = () => [...(game?.nests ?? []), ...lich.shrinesOf(game)];     // ce qu'un clic droit peut faire raser
function lichMessage(msg) {
  const now = performance.now();
  if (msg.stage === 'raise') { liches.cast(msg.u, now / 1000); return; }
  if (msg.stage === 'arrive') {
    lastAlert = { x: msg.x, y: msg.y };
    for (const [x, y] of msg.at) { eventFx('shrineUp', x, y - 20, { loud: 0.6 }); pings.push({ x, y, loud: true, t: now, color: 0x34d399 }); }
  } else {
    liches.broke(msg.x, msg.y, now / 1000);
    eventFx('shrineDown', msg.x, msg.y - 30, { loud: msg.stage === 'broken' ? 1.3 : 0.5 });
  }
  if (msg.stage === 'broken') floatTexts.push({ text: 'RELIQUAIRE BRISÉ', x: msg.x, y: msg.y, color: '#6ee7b7', t0: now });
  const news = lich.lichNews(msg);
  if (!news) return;
  localFeed.push({ html: `<span class="lvl">${escape(news.text)}</span>`, until: now + 9000 });
  renderFeed();
  if (news.loud) sound.alert(true);
}
function placeLich(s, id, d8, anim, t) {
  s.texture = lichTex[d8][liches.col(id, anim === ANIM.WALK, t)];
  s.anchor.set(0.5, lich.FEET);
  s.scale.set(lich.SCALE);
  s.alpha = 1;
  s.tint = hitUntil[id] > t ? HIT_TINT : drakeMarks.tint(id) || tideMarks.tint(id) || 0xffffff;
  s.y += 14;                                                // ses pieds au bord bas de son corps
  if (s.parent !== flyLayer) flyLayer.addChild(s);
  lichAt.set(id, { x: s.x, y: s.y });
}
function drawLiches(t, z) {
  const list = [...lich.shrinesOf(game).map((n) => ({ n, x: n.x, y: n.y + 16, tex: shrineTex[lich.shrineCol(n, t)], a: 1 })),
    ...liches.ruins(t).map((r) => ({ ...r, y: r.y + 16, tex: shrineTex[3] })),
    ...liches.fallen(t).map((r) => ({ ...r, y: r.y + 14, tex: lichTex[r.d8][r.col], king: true }))];
  while (shrineSprites.length < list.length) {
    const s = new Sprite();
    nestLayer.addChild(s);
    shrineSprites.push(s);
  }
  const over = me !== null && selected.size && !aimAbil && aiming === null && !placing && mouse.x >= 0
    ? order ? order.nest : nestAt(raidable(), ...toWorld(mouse.x, mouse.y), 10 / z) : null;
  shrineSprites.forEach((s, i) => {
    const r = list[i];
    s.visible = !!r;
    if (!r) return;
    s.texture = r.tex;
    s.anchor.set(0.5, r.king ? lich.FEET : 0.85);
    s.scale.set(r.king ? lich.SCALE : lich.SHRINE_SCALE);
    s.position.set(r.x, r.y);
    s.alpha = r.a;
    s.tint = r.n && hitUntil[r.n.u] > t ? HIT_TINT : 0xffffff;
    if (!r.n) return;
    const w = Math.max(80, 60 / z);
    const top = r.n.y - 112;
    orders.rect(r.x - w / 2 - 1.5 / z, top - 1.5 / z, w + 3 / z, 9 / z).fill({ color: 0x111111, alpha: 0.9 });
    orders.rect(r.x - w / 2, top, w * r.n.hp / 100, 6 / z).fill(0x34d399);
    mapText(lich.shrineLabel(r.n), r.x, top - 5 / z, '#a7f3d0');
    if (over?.id !== r.n.id) return;
    orders.ellipse(r.n.x, r.n.y, 62, 44).stroke({ width: 3 / z, color: 0xff5a4d, alpha: 0.7 + 0.3 * Math.sin(t * 6) });
    mapText('Clic droit : briser le reliquaire', r.n.x, r.n.y + 44 + 22 / z, '#ffb4a8');
  });
  for (const k of game?.lich ?? []) {
    const at = lichAt.get(k.u);
    if (!at) continue;
    for (const n of k.shrines) {                             // le fil d'âme : il montre où sont les reliquaires
      orders.moveTo(n.x, n.y - 50).lineTo(at.x, at.y - 60).stroke({ width: Math.max(2, 1.5 / z), color: 0x34d399, alpha: 0.28 });
      const b = lich.beads({ x: n.x, y: n.y - 50 }, at.x, at.y - 60, t);
      for (let i = 0; i < b.length; i += 2) orders.circle(b[i], b[i + 1], Math.max(4, 2.5 / z)).fill({ color: 0x86efac, alpha: 0.7 });
    }
    if (k.bodies && k.raise < 4) orders.circle(at.x, at.y - 14, k.r).stroke({ width: 2 / z, color: 0x86efac, alpha: 0.35 + 0.3 * Math.sin(t * 8) });
    mapText(lich.shieldText(k), at.x, at.y + 16 + 18 / z, k.shrines.length ? '#a7f3d0' : '#fcd34d');
    mapText(lich.raiseText(k), at.x, at.y + 16 + 36 / z, '#d8b4fe');
  }
}
// --- Colosse de pierre (colossus.js) : au-dessus de la mêlée, son dos fragile marqué au sol
function placeColossus(s, id, d8, anim, t) {
  s.texture = colossusTex[d8][colossi.col(id, anim === ANIM.WALK, t)];
  s.anchor.set(0.5, COL_FEET);
  s.scale.set(COL_SCALE);
  s.alpha = 1;
  s.tint = hitUntil[id] > t ? HIT_TINT : drakeMarks.tint(id) || tideMarks.tint(id) || 0xffffff;
  if (s.parent !== flyLayer) flyLayer.addChild(s);
  colossusAt.push({ x: s.x, y: s.y, d8, secs: colossi.stuck(id, t) });
}
/** Dos fragile : arc bleu au sol, plus vif tant que son poing est coincé. */
function drawBackArcs(t) {
  for (const c of colossusAt) {
    const beat = 0.5 + 0.5 * Math.sin(t * (c.secs ? 9 : 2.5));
    groundFx.poly(backArc(c.x, c.y, c.d8, 62, c.secs ? 92 : 78)).fill({ color: 0x5cc8fc, alpha: c.secs ? 0.55 + 0.35 * beat : 0.3 + 0.15 * beat });
  }
}
function drawRuins(t) {
  const list = colossi.fallen(t);
  while (ruinSprites.length < list.length) {
    const s = new Sprite();
    s.anchor.set(0.5, COL_FEET);
    s.scale.set(COL_SCALE);
    nestLayer.addChild(s);
    ruinSprites.push(s);
  }
  ruinSprites.forEach((s, i) => {
    const r = list[i];
    s.visible = !!r;
    if (!r) return;
    s.texture = colossusTex[r.d8][r.col];
    s.position.set(r.x, r.y);
    s.alpha = r.a;
  });
}
// --- Ver des sables (sandworm.js) : bosse de terre sous les unités, puis le ver au-dessus de la mêlée
function placeWorm(s, id, d8, anim, t) {
  const under = anim === ANIM.ROUT;
  const was = worms.acts.get(id)?.under;
  const v = worms.see(id, under, s.x, s.y, d8, t);
  if (was === true && !under) eventFx('wormRise', s.x, s.y, { loud: 1.3 });
  s.texture = wormTex[d8][v.col];
  s.anchor.set(0.5, WORM_FEET);
  s.scale.set(WORM_SCALE);
  s.alpha = 1;
  s.visible = !v.hidden;
  s.tint = under ? 0xffffff : hitUntil[id] > t ? HIT_TINT : drakeMarks.tint(id) || tideMarks.tint(id) || 0xffffff;
  if (v.wait) s.x += Math.sin(t * 47) * 2.5;                // il monte : la terre tremble
  const layer = under ? nestLayer : flyLayer;
  if (s.parent !== layer) layer.addChild(s);
  wormsAt.push({ x: s.x, y: s.y, ...v });
}
function drawWorms(t, z) {
  const list = worms.remains(t);
  while (wormSprites.length < list.length) {
    const s = new Sprite();
    s.anchor.set(0.5, WORM_FEET);
    s.scale.set(WORM_SCALE);
    nestLayer.addChild(s);
    wormSprites.push(s);
  }
  wormSprites.forEach((s, i) => {
    const r = list[i];
    s.visible = !!r;
    if (!r) return;
    s.texture = wormTex[r.d8][r.col];
    s.position.set(r.x, r.y);
    s.alpha = r.a;
  });
  for (const c of worms.clods(t)) {
    orders.poly(bossaoe.rockShape(c)).fill({ color: 0x70503a }).stroke({ width: 2, color: 0x2c1c18 });
  }
  const pct = game?.bosses?.find(([k]) => k === WORM)?.[1] ?? 100;
  for (const w of wormsAt) mapText(wormText(w, pct), w.x, w.y + 34 + 18 / z, w.wait ? '#ff8f7a' : w.under ? '#e7c9a0' : '#fcd34d');
}
/** Jet d'acide : gouttes puis flaques (appelé après l'effacement de groundFx). */
function drawAcid(t) {
  for (const d of worms.drops(t)) {
    if (d.flat) groundFx.ellipse(d.x, d.y, d.r, d.r * 0.6).fill({ color: 0x9be22e, alpha: 0.6 * d.a });
    else orders.circle(d.x, d.y - d.z, d.r).fill({ color: 0xc4f25a }).stroke({ width: 2, color: 0x3f7a18 });
  }
}
function drawNests(t, z) {
  const list = game?.nests ?? [];
  while (nestSprites.length < list.length) {
    const s = new Sprite();
    s.anchor.set(0.5, 0.86);
    nestLayer.addChild(s);
    nestSprites.push(s);
  }
  const over = me !== null && selected.size && !aimAbil && aiming === null && !placing && mouse.x >= 0
    ? order ? order.nest : nestAt(raidable(), ...toWorld(mouse.x, mouse.y), 10 / z) : null;
  nestSprites.forEach((s, i) => {
    const n = list[i];
    s.visible = !!n;
    if (!n) return;
    const beat = Math.sin(t * (1.4 + n.stage * 0.9)) * 0.012 * (1 + n.stage);              // il palpite, de plus en plus vite
    s.texture = nestTex[n.stage - 1];
    s.position.set(n.x, n.y + 18);
    s.scale.set(NEST_SCALE * (1 + beat), NEST_SCALE * (1 - beat));
    s.tint = hitUntil[n.u] > t ? HIT_TINT : 0xffffff;
    const soon = urgent(n, game);
    const w = Math.max(90, 64 / z);
    const top = n.y - 62 - 22 * n.stage;
    orders.rect(n.x - w / 2 - 1.5 / z, top - 1.5 / z, w + 3 / z, 9 / z).fill({ color: 0x111111, alpha: 0.9 });
    orders.rect(n.x - w / 2, top, w * n.hp / 100, 6 / z).fill(soon ? 0xef4444 : 0xc026d3);
    mapText(nestLabel(n, game), n.x, top - 5 / z, soon ? '#ff9b8f' : '#f5c2ff');
    if (over?.id !== n.id) return;
    orders.ellipse(n.x, n.y, NEST_R + 12, (NEST_R + 12) * 0.7).stroke({ width: 3 / z, color: 0xff5a4d, alpha: 0.7 + 0.3 * Math.sin(t * 6) });
    mapText('Clic droit : attaquer le nid', n.x, n.y + 60 + 22 / z, '#ffb4a8');
  });
}
// --- Reliques (relics.js) : au sol, fiche (poser, donner, envoyer le héros), annonces
const relicEl = document.getElementById('relic');
const relicSprites = [];
const relicTex = new Map();
let relicOpen = null;                                // { id, mine } : fiche ouverte
function relicTexture(id) {
  if (!relicTex.has(id)) {
    const c = document.createElement('canvas');
    c.width = c.height = SIZE;
    const g = c.getContext('2d');
    ICONS[iconOf(id)].forEach((row, y) => [...row].forEach((p, x) => {
      if (PALETTE[p]) { g.fillStyle = PALETTE[p]; g.fillRect(x, y, 1, 1); }
    }));
    const t = Texture.from(c);
    t.source.scaleMode = 'nearest';
    relicTex.set(id, t);
  }
  return relicTex.get(id);
}
function relicMessage(msg) {
  if (!info?.relics?.[msg.id]) return;
  const mine = me !== null && (msg.owner === me || msg.to === me);
  localFeed.push({ html: relicNews(msg, me, info.relics, cardWho), until: performance.now() + (msg.stage === 'drop' || mine ? 11000 : 7000) });
  renderFeed();
  if (msg.stage === 'drop') {
    eventFx('relicDrop', msg.x, msg.y, { loud: 1 });
    pings.push({ x: msg.x, y: msg.y, loud: true, t: performance.now(), color: 0xfcd34d });
    lastAlert = { x: msg.x, y: msg.y };                    // Retour arrière : la caméra y va
  } else if (msg.stage === 'pick') {
    floatTexts.push({ text: info.relics[msg.id].name, x: msg.x, y: msg.y, color: '#fcd34d', t0: performance.now() });
  }
  if (msg.stage !== 'drop' && mine) sound.cue('levelup', 0, 1, 0.7);
}
function renderRelic() {
  const rel = game?.relics;
  const ok = relicOpen && me !== null && rel && info?.relics && menuEl.hidden && game.phase !== 'lobby'
    && (relicOpen.mine ? rel.own[me].includes(relicOpen.id) : rel.ground.some((g) => g.id === relicOpen.id));
  if (!ok) relicOpen = null;
  relicEl.hidden = !ok;
  if (!ok) return;
  const h = myHero(state?.regs ?? [], me);
  setHtml(relicEl, sheetHtml({ ...relicOpen, rel, me, cat: info.relics, slots: info.relic_slots, alive: myHeroAlive(), who: cardWho,
    near: !!h && Math.hypot(h.cx - info.base[0], h.cy - info.base[1]) <= info.refill_r }));
}
relicEl.addEventListener('click', (e) => {
  const b = e.target.closest('button');
  if (!b || !relicOpen) return;
  const { id } = relicOpen;
  if (b.dataset.fetch !== undefined) {
    const g = game.relics.ground.find((q) => q.id === id);
    if (g) net.send({ t: 'line', regs: [myHero(state.regs, me).id], ax: Math.round(g.x), ay: Math.round(g.y), bx: Math.round(g.x), by: Math.round(g.y), queue: false });
  } else if (b.dataset.put !== undefined) net.send({ t: 'relic', id });
  else if (b.dataset.give !== undefined) net.send({ t: 'relic', id, to: Number(b.dataset.give) });
  relicOpen = null;
  renderRelic();
});
function drawRelics(t, z) {
  const list = info?.relics ? game?.relics?.ground ?? [] : [];
  while (relicSprites.length < list.length) {
    const s = new Sprite();
    s.anchor.set(0.5, 0.5);
    relicLayer.addChild(s);
    relicSprites.push(s);
  }
  relicSprites.forEach((s, i) => {
    const g = list[i];
    s.visible = !!g;
    if (!g) return;
    const size = Math.max(44, 26 / z);                       // reste visible de loin
    s.texture = relicTexture(g.id);
    s.width = s.height = size;
    s.position.set(g.x, g.y - size * 0.25 + Math.sin(t * 2.2 + i) * size * 0.06);
    const pulse = 0.5 + 0.5 * Math.sin(t * 3);
    marks.ellipse(g.x, g.y + size * 0.35, size * 0.75, size * 0.34).fill({ color: 0xfcd34d, alpha: 0.18 + 0.12 * pulse })
      .stroke({ width: 2 / z, color: 0xfcd34d, alpha: 0.9 });
    if (z > 0.55 || relicAt([g], ...toWorld(mouse.x, mouse.y), 8 / z)) mapText(info.relics[g.id].name, g.x, g.y - size * 0.85, '#fde68a');   // de loin : au survol (les noms se chevauchent)
  });
}
/** Crieurs choisis : cercle du Discours, et au-dessus de chaque régiment qui l'entendrait, son risque de révolte. */
function drawSpeech(z) {
  const emp = info?.empire;
  if (!emp || aimAbil || me === null) return;
  const criers = [...selected].map((i) => state.regById[i]).filter((r) => r && r.kind === emp.crier && r.owner === me && r.state === REG_STATE.LINE && r.alive);
  if (!criers.length) return;
  for (const c of criers) orders.circle(c.cx, c.cy, emp.speech_r).stroke({ width: 1.5 / z, color: '#fcd34d', alpha: 0.5 });
  for (const r of empire.audience(state.regs, criers, emp)) riskTag(r, emp.speech, z);
}
function riskTag(r, amount, z) {
  const revolting = game?.revolt?.[r.id] > 0;
  const l = empire.riskLabel(r, tensionOf(r), amount, info.empire, revolting && amount === info.empire.repress);
  const [x, y] = sigilAt(r, z);
  mapText(l.text, x, y - 15 / z, l.color);
}
// Zone touchée par une compétence instantanée : une tache au sol qui s'efface
const abilShapes = [];
const ABIL_SHAPE_MS = 700;
function drawAbilityShapes(now) {
  for (let i = abilShapes.length - 1; i >= 0; i--) {
    const s = abilShapes[i];
    const t = (now - s.t0) / s.ms;
    if (t >= 1) { abilShapes.splice(i, 1); continue; }
    groundFx.poly(s.pts.flat()).fill({ color: s.color, alpha: 0.38 * (1 - t) })
      .stroke({ width: 2 / cam.z, color: s.color, alpha: 0.9 * (1 - t) });
  }
}
// Héros revenu : on attend qu'il soit de nouveau AFFICHÉ (lecture différée de 0,2 s) pour poser le faisceau sur lui
const pendingHeroFx = [];
function heroPos(owner) {
  const h = heroInfo(owner);
  const r = h && h.reg !== null ? state?.regById[h.reg] : null;
  return r && r.alive ? [r.cx, r.cy] : null;
}
function flushHeroFx(nowMs) {
  for (let i = pendingHeroFx.length - 1; i >= 0; i--) {
    const f = pendingHeroFx[i];
    if (nowMs < f.at) continue;
    pendingHeroFx.splice(i, 1);
    const p = heroPos(f.owner);
    if (p) eventFx(f.ev, p[0], p[1], { loud: f.loud });
  }
}
// Différences entre deux messages « game » de la même partie : héros (niveau, mort, retour), régiments qui commencent
// à régénérer (cri de ralliement), victoire (feux d'artifice au-dessus du QG) ou défaite (le QG explose)
function gameEvents(prev, g) {
  for (const { owner, ev } of gamefx.heroEvents(prev.heroes, g.heroes)) {
    const loud = owner === me ? 1.5 : 0.6;
    if (ev === 'heroBack') { pendingHeroFx.push({ owner, ev, at: performance.now() + 350, loud }); continue; }
    const p = heroAt[owner] ?? heroPos(owner);
    if (p) eventFx(ev, p[0], p[1], { loud });
  }
  if (info) {
    for (const id of gamefx.regenStarts(prev.buffs, g.buffs)) {
      const r = state?.regById[id];
      if (!r || !r.alive) continue;
      const [mx, my] = middle(r, info.spacing);
      eventFx('regen', mx, my, { loud: r.owner === me ? 1 : 0.5, size: Math.max(70, extent(r.form, r.files, r.alive, info.spacing).width * 0.7) });
    }
  }
  if (prev.phase !== g.phase && info?.base && (g.phase === 'won' || g.phase === 'lost')) {
    const [bx, by, br] = info.base;
    if (g.phase === 'lost') eventFx('defeat', bx, by, { loud: 1.2 });
    else for (let i = 0; i < 7; i++) {
      const a = (i / 7) * 2 * Math.PI;
      eventFx('victory', bx + Math.cos(a) * br * 1.6, by - br * 0.6 + Math.sin(a) * br * 0.8, { delay: i * 0.5, loud: 0.8 });
    }
    if (g.phase === 'won') eventFx('relic', bx, by, { loud: 0.6 });
  }
}

let wasLobby = false;
// Une compétence de troupe qui vient de partir (nouvelle entrée de game.buffs) : on note l'instant pour que la lueur de
// chaque soldat « éclate » un court moment (drawHalos) ; ensuite elle brille tant que dure l'effet.
const buffStart = {};     // régiment -> instant (s) du début de son effet
function startBuffFx(g) {
  const buffs = g.buffs || {};
  const t = performance.now() / 1000;
  for (const id of Object.keys(buffs)) if (!prevBuffs[id]) buffStart[id] = t;
  for (const id of Object.keys(buffStart)) if (!buffs[id]) delete buffStart[id];
  prevBuffs = buffs;
}

function updateGame() {
  if (!game) return;
  const g = game;
  minimap.focus = g.focus && (g.phase === 'wave' || g.phase === 'pause') ? [g.focus.x, g.focus.y] : null;
  champs.sync(g.champs, g.tick);
  mobs.sync(g.mobs, performance.now() / 1000);
  blocks.sync(g.blocks);
  gameSounds(g);
  startBuffFx(g);
  if (wasLobby && g.phase !== 'lobby' && me !== null) showMenu(false);   // la partie commence : place au jeu
  if (!wasLobby && g.phase === 'lobby' && me !== null) showMenu(true);   // partie arrêtée : retour au salon
  wasLobby = g.phase === 'lobby';
  if (!menuEl.hidden) updateMenu();
  const hp = g.hq / g.hq_max;
  const hpColor = hp > 0.5 ? '#4ade80' : hp > 0.25 ? '#facc15' : '#ef4444';
  // Fil des déroutes (20 dernières secondes) : qui, et pourquoi
  renderFeed();
  waveEl.innerHTML = counterHtml(g) + bossNotice(g, { icon: mobSrc, names: KIND_NAMES,
    known: (k) => seenMobs.has(info?.bestiary?.find((s) => s.kind === k)?.id) })
    + champ.championNotice(g, { icon: mobSrc, names: KIND_NAMES, traits: info?.champions }) + bossBars(g.bosses, KIND_NAMES, g.final, g.lich, g.dragon, !!g.endless)
    + (g.endless && g.phase === 'pause' ? `<div class="grown">${strength(g)}</div>` : '');
  hqEl.innerHTML = `<span>QG</span><div class="bar"><i style="width:${(100 * hp).toFixed(1)}%;background:${hpColor}"></i></div><b>${g.hq}</b>`;
  updateIncoming(g.incoming, g);
  renderDraft();
  updateDay(g);
  // Effets en cours des autres Excanor / Dracula, si on arrive au milieu (leur message fx est passé)
  for (const h of g.heroes ?? []) if (h.owner !== me && !h.dead) tideFx.sync(h.owner, { ...h, kind: heroPicks[h.owner] }, performance.now() / 1000);
  let html = null;                               // le bandeau n'est réécrit que s'il change (un clic sur un bouton aboutit)
  if (g.phase === 'lobby') {
    html = me === null ? '<h2>Salon</h2>La partie n\'a pas commencé<br><small>Échap : choisir sa place</small>'
      : '<h2>Salon</h2><button data-session="start" class="primary">Commencer la partie</button><br><small>Échap : couleur, personnage, faction, carte</small>';
  } else if (g.phase === 'won' || g.phase === 'lost') {
    const e = ending(g);
    html = `<h2 class="${e.cls}">${e.title}</h2>${e.text}<br>
      <small>${g.kills} monstres tués · ${g.lost} régiments perdus · ${g.leaks} monstres au QG</small>
      ${me === null ? '' : `<div class="banner-actions">${endButtons(g)}</div>${g.phase === 'won' ? `<small>${CONTINUE_NOTE}</small>` : ''}`}`;
  }
  const over = g.phase === 'won' || g.phase === 'lost';
  if (over && !wasOver) { scoresOnly = null; showScores('pin'); }      // fin de partie : le bilan s'ouvre tout seul
  if (wasOver && !over && scoresOpen === 'pin') showScores(null);       // partie continuée : place au jeu
  if (g.phase === 'lobby') { scores = null; scoreHistory = []; if (scoresOpen) showScores(null); }
  wasOver = over;
  if (!over) scoresFinal = false;
  scoresBtn.hidden = !scores;
  endHtml = over ? `<h2 class="${ending(g).cls}">${ending(g).title}</h2>${me === null ? '' : `<div class="end-actions">${endButtons(g)}</div>`}` : '';
  if (over) html = `${html}<div class="banner-actions"><button data-scores>Voir les scores</button></div>`;
  banner.hidden = html === null || (over && !scoresEl.hidden);
  if (html !== null && banner.dataset.html !== html) { banner.innerHTML = html; banner.dataset.html = html; }
}
// --- Tableau des scores (scoreboard.js) : Tab maintenu (« hold »), ou épinglé par le bouton et en fin de partie (« pin »)
const scoresEl = document.getElementById('scores');
const scoresBtn = document.getElementById('scores-btn');
let scores = null;             // dernier message « scores »
let scoreHistory = [];         // de quoi calculer les dégâts par seconde
let scoresOpen = null;         // null | 'hold' | 'pin'
let scoresSort = 'kills';
let scoresOnly = null;         // commandant dont on regarde les troupes (null = tous)
let wasOver = false;
let scoresFinal = false;       // le relevé affiché est celui de la fin de partie
let endHtml = '';
function showScores(mode) {
  scoresOpen = mode;
  renderScores();
}
function renderScores() {
  scoresEl.hidden = !scoresOpen || !scores || !atlas;
  scoresBtn.setAttribute('aria-pressed', String(scoresOpen === 'pin'));
  if (scoresEl.hidden) return;
  const key = binds.scores.length ? keyLabel(binds.scores[0], layout) : '';
  setHtml(scoresEl, boardHtml(scores, {
    who: cardWho, me, history: scoreHistory, sort: scoresSort, only: scoresOnly, end: endHtml, note: wasOver && game?.phase === 'won' && me !== null ? CONTINUE_NOTE : '',
    faction: (o) => FACTION_NAMES[factions[o]] ?? '', hero: (o) => heroSrc(heroPicks[o] ?? 'socle', o),
    name: (k, o) => (k === HERO ? (o === undefined ? 'Héros' : info.heroes.find((h) => h.id === heroPicks[o])?.name ?? 'Héros') : k >= KIND_PLURAL.length ? 'Tours' : KIND_PLURAL[k]),
    icon: (k, o) => (k === HERO ? heroSrc(heroPicks[o] ?? 'socle', o) : k >= KIND_PLURAL.length ? iconUrl('tower') : mobSrc(k, o)),
    hint: scoresOpen === 'hold' ? `Relâchez ${key} pour fermer` : key ? `${key} maintenu : coup d’œil rapide` : '',
  }));
}
scoresBtn.addEventListener('click', () => showScores(scoresOpen === 'pin' ? null : 'pin'));
scoresEl.addEventListener('click', (e) => {
  const session = e.target.closest('[data-session]')?.dataset.session;
  const sort = e.target.closest('[data-sort]')?.dataset.sort;
  const owner = e.target.closest('[data-owner]')?.dataset.owner;
  if (session) { sessionAction(session); return; }
  if (e.target.closest('[data-close]')) { showScores(null); updateGame(); return; }
  if (sort) scoresSort = sort;
  else if (e.target.closest('[data-all]')) scoresOnly = null;
  else if (owner !== undefined) scoresOnly = scoresOnly === Number(owner) ? null : Number(owner);
  else return;
  renderScores();
});
banner.addEventListener('click', (e) => {
  if (e.target.closest('[data-scores]')) { showScores('pin'); updateGame(); return; }
  const a = e.target.closest('[data-session]')?.dataset.session;
  if (a) sessionAction(a);
});

// --- Augmentations (augments.js) : panneau de choix pendant certaines pauses, liste des cartes acquises
const cardWho = (o) => ({ name: escape(players[o] || `${OWNER_NAMES[o]} (IA)`), color: OWNER_COLORS[o] });
function foldDraft(on) {
  draftFolded = on;
  if (on) draftResult = null;
  renderDraft();
}
function renderDraft() {
  const augs = game?.augs;
  const playing = me !== null && !!augs && !!info?.augments && (game.phase === 'pause' || game.phase === 'wave');
  const now = performance.now();
  if (draftResult && now > draftResult.until) draftResult = null;
  const offer = mine?.augs?.offer ?? [];
  const open = playing && game.phase === 'pause' && draftOpen(augs, offer);
  if (open && !draftWasOpen) {
    draftFolded = false;
    draftAt = now;
    draftResult = null;
    sound.cue('card', 0, 1, 1);
  }
  draftWasOpen = open;
  const show = playing && menuEl.hidden && (open || !!draftResult);
  draftEl.hidden = !show || draftFolded;
  pillEl.hidden = !(show && open && draftFolded);
  const left = `${Math.ceil(game?.timer ?? 0)} s`;
  if (!pillEl.hidden) {
    const step = todo(augs, offer, me);
    pillEl.textContent = `${step === 'pick' ? 'Choisir une augmentation' : step ? 'Voter' : 'Voir le vote'} · ${left}`;
    pillEl.classList.toggle('todo', !!step);
  }
  if (!draftEl.hidden) {
    draftEl.querySelector('header span').textContent = open ? `${left} · sans réponse, le sort décide` : '';
    setHtml(draftEl.querySelector('.body'), open ? draftHtml(augs, offer, me, info.augments, cardWho) : draftResult.html);
  }
  const n = playing ? countOwned(augs, me) + game.relics.own[me].length : 0;
  cardsBtn.hidden = !n && !(playing && game.relics.own.some((o) => o.length));
  cardsBtn.querySelector('b').textContent = n || '';
  if (cardsBtn.hidden) cardsEl.hidden = true;
  if (!cardsEl.hidden) setHtml(cardsEl, bearersHtml(game.relics, me, info.relics, cardWho) + ownedHtml(augs, me, info.augments, cardWho));
}
function augmentMessage(msg) {
  const c = info?.augments?.[msg.id];
  if (!c || me === null) return;
  const team = msg.owner < 0;
  if (!team && !players[msg.owner]) return;                  // (le choix d'une IA se lit dans « Cartes »)
  const by = team ? 'Toute l’équipe' : cardWho(msg.owner).name;
  localFeed.push({ html: `<b style="color:${team ? '#fcd34d' : OWNER_COLORS[msg.owner]}">${by}</b> : ${c.name}`, until: performance.now() + 9000 });
  renderFeed();
  if (team) {
    draftResult = { html: resultHtml(msg, info.augments), until: performance.now() + 5000 };
    sound.cue('levelup', 0, 1, 0.8);
  }
}
draftEl.addEventListener('click', (e) => {
  if (e.target.closest('[data-min]')) { foldDraft(true); return; }
  const b = e.target.closest('[data-pick], [data-vote]');
  if (!b || performance.now() - draftAt < 700) return;       // le panneau vient d'apparaître sous un clic destiné à la carte
  const { pick, vote } = b.dataset;
  if (pick && mine?.augs) mine.augs.offer = [];              // (pas de 2e clic pendant l'aller-retour)
  net.send({ t: 'augment', id: pick ?? vote, team: !pick });
});
pillEl.addEventListener('click', () => foldDraft(false));
cardsBtn.addEventListener('click', () => { cardsEl.hidden = !cardsEl.hidden; forgeEl.hidden = true; renderDraft(); });

// --- Forge (forge.js) : améliorations sans fin d'une partie continuée. Elle s'ouvre toute seule la première fois.
let forgeSeen = false;
function renderForge() {
  const st = mine?.forge;
  const on = !!st && me !== null && (game?.phase === 'pause' || game?.phase === 'wave');
  forgeBtn.hidden = !on;
  if (!st) forgeSeen = false;
  if (!on) { forgeEl.hidden = true; return; }
  if (!forgeSeen) { forgeSeen = true; forgeEl.hidden = false; cardsEl.hidden = true; }
  const n = affordable(st, mine.gold);
  forgeBtn.querySelector('b').textContent = n || '';
  if (!forgeEl.hidden) setHtml(forgeEl, forgeHtml(info.forge, st, mine.gold, game.endless, strength(game)));
}
forgeBtn.addEventListener('click', () => { forgeEl.hidden = !forgeEl.hidden; cardsEl.hidden = true; renderForge(); });
forgeEl.addEventListener('click', (e) => {
  const b = e.target.closest('[data-forge]');
  if (!b) return;
  net.send({ t: 'forge', id: b.dataset.forge, n: Number(b.dataset.n) });
  sound.cue('card', 0, 1, 0.7);
});

const STATE_LABEL = ['en ligne', 'en déroute', 'se rassemble'];
// Cartes du panneau de sélection : clic = ne garder que ce régiment, Maj+clic = le retirer, double clic = caméra dessus
hud.addEventListener('click', (e) => {
  const man = e.target.closest('[data-w]');
  if (man) {                                              // carte d'ouvrier : ne garder que lui, Maj = le retirer
    const w = Number(man.dataset.w);
    if (e.shiftKey) crew.delete(w);
    else crew = new Set([w]);
    updateEco();
    renderSelection();
    return;
  }
  const id = Number(e.target.closest('[data-reg]')?.dataset.reg);
  if (!Number.isInteger(id) || !state?.regById[id]) return;
  if (e.shiftKey) selected.delete(id);
  else selected = new Set([id]);
  renderSelection();
});
hud.addEventListener('dblclick', (e) => {
  const man = e.target.closest('[data-w]');
  if (man) { centerOnWorkers([Number(man.dataset.w)]); return; }
  const id = Number(e.target.closest('[data-reg]')?.dataset.reg);
  if (Number.isInteger(id) && state?.regById[id]) centerOnRegs([id]);
});
// Tendance du moral (▲ / ▼, 1 à 3 flèches selon la vitesse) : mesurée à chaque image dans drawMarks (regbadge.js)
let moraleTrend = new MoraleTrend();
let hudHtml = '';
function updateHud(now) {
  if (now - meter.last < 500) return;
  const dt = (now - meter.last) / 1000;
  meter.rate = meter.bytes / 1024 / dt;
  meter.snapRate = meter.snaps / dt;
  meter.bytes = meter.snaps = 0;
  meter.last = now;
  if (!state) return;
  // Barre du haut : moi et les autres joueurs
  const who = me === null ? 'Spectateur' : `<b style="color:${OWNER_COLORS[me]}" title="Votre commandant">● ${OWNER_NAMES[me]}</b>`;
  const others = players.map((n, i) => (n && i !== me
    ? `<span style="color:${OWNER_COLORS[i]}">${escape(n)}${away.has(i) ? ' (déconnecté)' : ''}</span>` : null))
    .filter(Boolean);
  document.getElementById('players').innerHTML = `${who}${others.length ? ` · ${others.join(', ')}` : ''}`;
  renderAllies();
  // Panneau de sélection : un régiment par ligne, effectif et moral en barres
  updateGroups();
  renderSelection();
  if (!statsEl.hidden) {
    statsEl.textContent = `${app.ticker.FPS.toFixed(0)} images/s · ${state.count} unités · ${meter.rate.toFixed(0)} Ko/s · `
      + `serveur ${state.simMs.toFixed(1)} ms/pas · monstres arrivés au QG : ${state.leaks}`;
  }
  moraleTrend.prune(state.regs);
}

// --- Sélection (étape C4) : sous-groupes par type (portraits cliquables), régiments, carte de commandes
function currentSubs() {
  return state ? subgroups([...selected].map((i) => state.regById[i]).filter(Boolean)) : [];
}
function renderSelection() {
  if (!state || !info) return;
  const subs = currentSubs();
  activeSub = activeKind(subs, activeSub);
  const subsEl = document.getElementById('subs');
  subsEl.replaceChildren(...(subs.length > 1 ? subs : []).map((s) => {
    const b = document.createElement('button');
    b.className = `sub${s.kind === activeSub ? ' on' : ''}`;
    const name = s.kind === MIXED ? 'Mixtes' : regName(s.kind);
    b.title = `${name} : ${s.ids.length} régiment${s.ids.length > 1 ? 's' : ''} (clic : activer · Maj : retirer · Ctrl : ne garder qu'eux)`;
    if (s.kind !== MIXED) b.append(unitIcon(s.kind));
    b.append(`${s.kind === MIXED ? 'Mixtes ' : ''}×${s.ids.length}`);
    b.addEventListener('click', (e) => {
      if (e.shiftKey) for (const i of s.ids) selected.delete(i);
      else if (e.ctrlKey) selected = new Set(s.ids);
      activeSub = e.shiftKey ? activeSub : s.kind;
      renderSelection();
    });
    return b;
  }));
  const sel = [...selected].map((i) => state.regById[i]).filter(Boolean);
  const mixedSel = subs.length > 1;
  // Une CARTE par régiment, à la Total War : portrait, effectif restant, tendance du moral et deux jauges (effectif
  // bleu, moral vert -> rouge) dans la même case. Clic = ne garder que lui, Maj+clic = le retirer, double clic = caméra.
  hud.classList.toggle('cards', sel.length > 0);
  const now = performance.now();
  const html = sel.length ? sel.map((r) => {
    const tags = groups.of(r.id).map((n) => `<span class="gtag">${groupLabel(n)}</span>`).join('');
    const off = mixedSel && r.kind !== activeSub ? ' off' : '';
    if (r.hero) {
      // Héros : ses PV (vert -> jaune -> rouge) à la place de l'effectif et du moral ; mort : le compte à rebours.
      // Niveau (public) ; pour MON héros : mana, XP, points de talent, stats en infobulle (message « me »).
      const h = heroInfo(r.owner);
      const detail = r.owner === me ? mine?.hero : null;
      const lvl = h?.level ?? detail?.level ?? 1;
      const pts = detail?.points ? ` · ${detail.points} point${detail.points > 1 ? 's' : ''} de talent` : '';
      const dead = !h || h.dead;
      const f = dead ? 0 : Math.max(0, Math.min(1, h.hp / h.hp_max));
      const tip = `Héros · niveau ${lvl}${pts}${dead ? ` · mort, réapparaît dans ${Math.ceil(h?.respawn ?? 0)} s` : ` · PV ${h.hp} / ${h.hp_max}`}`
        + (detail ? `\n${statsTitle(detail)}` : '');
      const mana = detail?.mana_max ? `<div class="bar mana"><i style="width:${(100 * detail.mana / detail.mana_max).toFixed(0)}%"></i></div>` : '';
      const xp = detail ? `<div class="bar xp"><i style="width:${(100 * xpProgress(detail)).toFixed(0)}%"></i></div>` : '';
      return `<div class="rc hero${off}${dead ? ' dead' : ''}" data-reg="${r.id}" title="${escape(tip)}">${tags}
        <img src="${iconSrc(heroSprite(heroPicks[r.owner]), r.owner)}" alt="">
        <span class="n">${dead ? `${Math.ceil(h?.respawn ?? 0)} s` : `N${lvl}`}</span>${detail?.points ? '<span class="pts">+</span>' : ''}
        <div class="bar"><i style="width:${(100 * f).toFixed(0)}%;background:${hpColor(f)}"></i></div>${mana}${xp}</div>`;
    }
    const core = mine?.cores?.[r.id];
    const name = r.kind === MIXED ? (core === undefined ? 'Mixtes' : `Mixtes, surtout ${KIND_PLURAL[core].toLowerCase()}`) : regName(r.kind);
    const d = cardData(r, regCap(r), moraleTrend.level(r, now));
    const wall = onWall(buildings, r.cx, r.cy);
    const high = wall || onHigh(info?.plateaus, r.cx, r.cy);
    const st = r.state === REG_STATE.ROUT ? ' rout' : r.state === REG_STATE.REFORM ? ' reform' : '';
    const tip = `${name} · ${d.count} / ${regCap(r)} · moral ${d.morale}${d.arrows ? ` ${d.arrows}` : ''}${r.state ? ` · ${STATE_LABEL[r.state]}` : ''}${wall ? ' · SUR UNE MURAILLE : portée de tir +25 %, tirs venus d’en bas x 0,7, hors d’atteinte de la mêlée du dehors' : high ? ' · SUR UN PLATEAU : portée de tir +25 %, tirs venus d’en bas x 0,7, inaccessible sauf par la rampe' : ''}`;
    const gauge = gaugeOf(r);
    const pips = gauge ? `<div class="gauge${gauge.low ? ' low' : ''}">${gauge.fill.map((f, i) => `<i style="background:linear-gradient(90deg,${gauge.colors[i]} ${(100 * f).toFixed(0)}%,#2a2622 0)"></i>`).join('')}</div>` : '';
    const trip = mod.supplyView(game, r.id);
    const squad = mod.squadText(info, r.kind, KIND_NAMES, KIND_PLURAL);
    const note = FURY_NOTE[game?.fury?.[r.id] ?? 0];
    const gaugeTip = gauge ? `\n${gauge.tip}${note ? ` · ${note}` : ''}${trip?.step ? ` · ${trip.text}` : ''}${game?.setup?.[r.id] ? ` · mortiers en place dans ${game.setup[r.id]} s` : ''}` : '';
    const squadTip = squad ? `\nAu complet : ${squad}` : '';
    const nb = bodyCount(r, game?.bodies, info?.corpse);     // morts-vivants : cadavres à portée, armure d'os
    const bone = game?.bone?.[r.id];
    const bodyTag = nb ? `<span class="bodies${nb.ok ? ' ok' : ''}">☠${nb.n}</span>` : '';
    const boneBar = bone ? `<div class="bar bone"><i style="width:${bone}%"></i></div>` : '';
    const boneTip = `${nb ? `\n${nb.tip}` : ''}${bone ? `\nArmure d'os : ${bone} %` : ''}`;
    const risk = empire.cardRisk(r, tensionOf(r), info?.empire);
    const revolt = game?.revolt?.[r.id];
    const steady = game?.steady?.[r.id];
    const empireTip = (risk ? `\n${risk.tip}` : '') + (revolt ? `\nVA SE RÉVOLTER dans ${Math.ceil(revolt)} s` : '')
      + (steady ? `\nNe peut pas se débander : ${Math.ceil(steady)} s` : '');
    const shaky = waverView(game?.waver?.[r.id], info?.waver?.secs, 0);
    const waverTip = shaky ? `\nCHANCELLE, débandade dans ${shaky.secs} s. ${WAVER_TIP}` : '';
    const arms = game?.bonds?.[r.id];
    const bonds = arms ? `<span class="bonds">${arms.map((k) => `<img src="${iconSrc(k, r.owner)}" alt="">`).join('')}</span>` : '';
    const lv = game?.levels?.[r.id];
    const lvTag = lv?.[0] > 1 ? `<span class="lv">N${lv[0]}</span>` : '';
    const lvBar = r.state === REG_STATE.LINE && info?.levels ? `<div class="bar xp"><i style="width:${lv?.[1] ?? 0}%"></i></div>` : '';
    const lvTip = info?.levels ? `\n${levelTip(lv, info.levels)}` : '';
    const extra = lvTag + bonds + (shaky ? `<span class="rk" style="color:#fff;background:#c2410c">⚠ ${shaky.secs} s</span>`
      : revolt ? `<span class="rk" style="color:#fff;background:#b91c1c">révolte ${Math.ceil(revolt)}</span>`
      : risk ? `<span class="rk" style="color:${empire.riskColor(risk.speech.p)}">⚑${empire.percent(risk.speech.p)}</span>` : '');
    const bondsTip = arms ? `\n${bondTip(arms, info?.royaume, KIND_PLURAL)}` : '';
    const face = r.kind === MIXED && core === undefined ? '<span class="mx">◆</span>' : `<img src="${iconSrc(core ?? r.kind, r.owner)}" alt="">${core === undefined ? '' : '<span class="mxs">◆</span>'}`;
    return `<div class="rc${off}${st}${revolt || shaky ? ' rout' : ''}${steady ? ' steady' : ''}" data-reg="${r.id}" title="${escape(tip + lvTip + gaugeTip + squadTip + boneTip + empireTip + waverTip + bondsTip)}">${tags}${face}${bodyTag}${extra}${high ? '<span class="hi">⛰</span>' : ''}${trip?.step ? `<span class="trip">${trip.short}</span>` : ''}
      <span class="tr ${d.dir}">${d.arrows}</span><span class="n">${d.count}</span>
      <div class="bar s"><i style="width:${(100 * d.strength).toFixed(0)}%"></i></div>
      <div class="bar"><i style="width:${d.morale}%;background:${d.moraleColor}"></i></div>${pips}${boneBar}${lvBar}</div>`;
  }).join('') : (me === null ? '—' : '<span class="small">Cliquez un régiment ou un ouvrier, ou tracez un rectangle.</span>');
  if (crew.size) { renderCrew(); return; }
  if (html !== hudHtml) { hud.innerHTML = html; hudHtml = html; }   // inchangé : on garde les nœuds (infobulle, double clic)
  renderAbilities(subs);
}
/** Ouvriers choisis : une carte chacun (portrait, tâche, or porté). */
const TASK_SHORT = ['libre', 'marche', 'récolte', 'attend', 'récolte', 'rapporte', 'chantier', 'bâtit'];
function renderCrew() {
  const kind = workerKind();
  const nameOf = (id) => { const b = buildings.find((x) => x.id === id); return b ? info.buildings[b.type].name.toLowerCase() : ''; };
  const html = workers.filter((w) => crew.has(w.id)).map((w) => `<div class="rc man${w.task === wk.IDLE ? ' idle' : ''}" data-w="${w.id}"
    title="${escape(`${KIND_NAMES[kind]} : ${wk.taskText(w, nameOf)}`)}"><img src="${iconSrc(kind, me)}" alt="">
    ${w.cargo ? `<span class="n">${w.cargo}</span>` : ''}<span class="tk">${TASK_SHORT[w.task] ?? ''}</span></div>`).join('');
  hud.classList.add('cards');
  if (html !== hudHtml) { hud.innerHTML = html; hudHtml = html; }
  renderAbilities([]);
}
// Carte de commandes : les compétences du sous-groupe actif (étape H6), sur la grille de touches Z X C V (places
// physiques). Le serveur décide (recharge, droits) ; les cases affichent la recharge reçue dans `me.abil`.
let abilSubs = [];
function activeDefs() {
  const s = abilSubs.find((x) => x.kind === activeSub);
  const core = s?.kind === MIXED ? mixedCore(s.ids, mine?.cores) : null;    // mixte où un type domine : ses compétences
  if (core) return { s: { ...s, ids: core.ids }, defs: defsFor(info?.abilities, core.kind) };
  return { s, defs: s && !s.hero ? defsFor(info?.abilities, s.kind) : [] };
}
function renderAbilities(subs) {
  abilSubs = subs;
  const el = document.getElementById('abil');
  if (!el) return;
  const { s, defs } = activeDefs();
  document.getElementById('hint').hidden = me === null || selected.size > 0 || crew.size > 0 || !actionsEl.hidden;
  const name = !s ? 'Rien de choisi' : s.kind === MIXED ? 'Mixtes' : regName(s.kind);
  const keys = [1, 2, 3, 4].map((n) => binds[`ability${n}`]?.[0]);
  const sig = name + keys.join() + defs.map((d) => d?.id).join();
  if (el.dataset.sig !== sig) {                        // rien n'a changé : on ne recrée pas les boutons
    el.dataset.sig = sig;
    el.innerHTML = keys.map((k, i) => {
      const d = defs[i];
      const key = k ? keyLabel(k, layout) : '—';
      if (!d) return '';                               // pas de compétence sur cette case : rien à montrer
      return `<button class="slot has" data-slot="${i}" style="--tint:${tintOf(d.id)};background-image:${iconUrl(d.id)}"
        title="${escape(d.name)} : ${escape(d.desc)} (recharge ${d.cooldown} s)"><kbd>${key}</kbd>
        <span class="nm">${escape(d.name)}</span><span class="cdn"></span></button>`;
    }).join('');
    el.querySelectorAll('.slot.has').forEach((b) => b.addEventListener('click', () => castAbility(Number(b.dataset.slot))));
  }
  updateAbilities();
  renderFormations();
}
// Formations (ligne, coin, colonne, carré, tortue) : pour TOUTE la sélection ; le serveur n'applique une formation qu'aux
// régiments qui y ont droit. Pastilles dans l'en-tête « Ordres », touches formation1..5 (A S D F G, places physiques).
function selectedRegs() {
  return [...selected].map((i) => state?.regById[i]).filter((r) => r && r.owner === me);
}
function renderFormations() {
  renderHalts();
  const el = document.getElementById('forms');
  if (!el) return;
  const other = !actionsEl.hidden || crew.size > 0;                      // le panneau montre autre chose que l'armée
  const choices = me === null || other ? [] : formChoices(selectedRegs(), info?.formations?.kinds);
  const keys = [1, 2, 3, 4, 5].map((n) => binds[`formation${n}`]?.[0]);
  const sig = keys.join() + choices.map((c) => `${c.form}${c.allowed}${c.current}`).join();
  if (el.dataset.sig === sig) return;
  el.dataset.sig = sig;
  el.hidden = !choices.length;
  // seulement celles qu'un régiment choisi peut prendre (la place manque à 1 280 px de large)
  el.innerHTML = choices.map((c, i) => (c.allowed ? `<button data-form="${c.form}" class="${c.current ? 'on' : ''}"
    title="${c.label} : ${escape(info?.formations?.descs?.[c.form] ?? '')}"><kbd>${keys[i] ? keyLabel(keys[i], layout) : '—'}</kbd>${c.label}</button>` : '')).join('');
  el.querySelectorAll('button[data-form]').forEach((b) => b.addEventListener('click', () => setFormation(Number(b.dataset.form))));
}
// Ordres classiques : « Arrêter » (s'immobiliser sur place) et « Tenir position » (en plus : ne plus reculer de soi-même).
// Maj + clic droit (file d'ordres) : voir `order` plus bas.
function stopCrew() { if (me !== null && crew.size) net.send({ t: 'work', do: 'stop', u: [...crew] }); }
function sendHalt(hold) {
  const regs = selectedRegs().map((r) => r.id);
  if (me === null || !regs.length) return;
  net.send({ t: 'stop', regs, hold });
}
// Attaquer un nid : le serveur poste chaque régiment à sa portée (World.order_raid)
function sendRaid(nest) {
  net.send({ t: 'raid', regs: [...selected], nest: nest.id });
}
// « Harceler » (steppes) : bouton ou touche, puis un clic sur la zone ; les tireurs montés tournent autour jusqu'à un autre ordre
function startHarass() {
  if (me === null || !harassers(selectedRegs(), info).length) return;
  if (aimHarass && mouse.x >= 0) { sendHarass(...toWorld(mouse.x, mouse.y)); aimHarass = false; return; }
  aiming = null;
  aimAbil = null;
  aimHarass = true;
}
function sendHarass(x, y) {
  const regs = harassers(selectedRegs(), info).map((r) => r.id);
  if (regs.length) net.send({ t: 'harass', regs, x: Math.round(Math.max(0, x)), y: Math.round(Math.max(0, y)) });
}
function drawHarass(t, z) {
  for (const [id, [x, y, r]] of Object.entries(game?.harass ?? {})) {      // mes zones en cours (celles choisies : plus nettes)
    if (state.regById[id]?.owner === me) drawBasile(orders, harassShapes(x, y, r, t, selected.has(Number(id))), z);
  }
  if (!aimHarass) return;
  const radii = harassRadii(selectedRegs(), info);
  if (!radii.length) aimHarass = false;
  else if (mouse.x >= 0) for (const r of radii) drawBasile(orders, harassShapes(...toWorld(mouse.x, mouse.y), r, t), z);
}
function sendSupply(auto) {
  const s = me === null ? null : mod.supplyButtons(game, selectedRegs().map((r) => r.id));
  if (s) net.send({ t: 'supply', regs: s.ids, ...(auto ? { auto: !s.auto } : {}) });
}
function renderHalts() {
  const el = document.getElementById('halts');
  if (!el) return;
  const work = me !== null && crew.size > 0;
  const show = work || (me !== null && actionsEl.hidden && selectedRegs().length > 0);
  const keys = ['orderStop', 'orderHold', 'orderHarass', 'orderSupply'].map((a) => binds[a]?.[0]);
  const circling = show && !work ? harassers(selectedRegs(), info) : [];
  const harass = circling.length ? (circling.every((r) => game?.harass?.[r.id]) ? 'on' : 'off') : '';
  const sup = show && !work ? mod.supplyButtons(game, selectedRegs().map((r) => r.id)) : null;     // escouades modernes
  const sig = `${show}${work}${harass}${keys.join()}${sup ? `${sup.auto}${sup.busy}` : ''}`;
  if (el.dataset.sig === sig) return;
  el.dataset.sig = sig;
  el.hidden = !show;
  const k = (i) => (keys[i] ? keyLabel(keys[i], layout) : '—');
  el.innerHTML = work ? `<button data-hold="0" title="Arrêter : l'ouvrier lâche ce qu'il fait ; son chantier est mis en PAUSE (rien n'est perdu, un ouvrier peut le reprendre)">
    <kbd>${k(0)}</kbd>Arrêter</button><span class="tipline">clic droit : gisement = récolter · chantier = aider</span>` : show ? `<button data-hold="0" title="Arrêter : le régiment s'immobilise sur place et oublie sa file d'ordres">
    <kbd>${k(0)}</kbd>Arrêter</button><button data-hold="1" title="Tenir position : arrêté, et ne recule plus de lui-même (tir parthe) jusqu'au prochain ordre">
    <kbd>${k(1)}</kbd>Tenir</button>${harass ? `<button data-harass class="${harass}" title="Harceler : cliquez une zone, le régiment tourne autour à portée de tir et s'écarte de la horde, jusqu'au prochain ordre">
    <kbd>${k(2)}</kbd>Harceler</button>` : ''}${sup ? `<button data-supply="go" ${sup.busy ? 'disabled' : ''} title="Se ravitailler : l'escouade va au dépôt le plus proche (QG ou caserne moderne terminée), refait le plein à l'arrêt (${info.supply?.secs} s de 0 à 100 %, sur votre réserve de caisses : première arrivée, première servie) puis revient à son poste">
    <kbd>${k(3)}</kbd>Ravitailler</button><button data-supply="auto" class="${sup.auto ? 'on' : ''}" title="Auto : à sec (0 %), l'escouade part se ravitailler d'elle-même puis revient. Clic : ${sup.auto ? 'couper' : 'activer'} pour les escouades choisies">Auto ${sup.auto ? '✓' : '✗'}</button>` : ''}` : '';
  el.querySelector('button[data-harass]')?.addEventListener('click', startHarass);
  el.querySelectorAll('button[data-supply]').forEach((b) => b.addEventListener('click', () => sendSupply(b.dataset.supply === 'auto')));
  el.querySelectorAll('button[data-hold]').forEach((b) => b.addEventListener('click', () => (crew.size ? stopCrew() : sendHalt(b.dataset.hold === '1'))));
}
function setFormation(form) {
  const regs = selectedRegs().filter((r) => !r.hero).map((r) => r.id);
  if (me === null || !regs.length) return;
  net.send({ t: 'formation', regs, form });
}
// Recharges : relues 5 fois par seconde (le serveur n'envoie `me` que toutes les 0,5 s ; le décompte est local)
function updateAbilities() {
  const el = document.getElementById('abil');
  const { s, defs } = activeDefs();
  if (!el || !s) return;
  const elapsed = (performance.now() - mineAt) / 1000;
  el.querySelectorAll('.slot.has').forEach((b) => {
    const d = defs[Number(b.dataset.slot)];
    const v = slotView(d, mine?.abil, s.ids, Number(b.dataset.slot), elapsed);
    b.classList.toggle('cooling', v.ready === 0);
    b.classList.toggle('active', v.active);
    b.querySelector('.cdn').textContent = v.ready === 0 && v.cd > 0 ? Math.ceil(v.cd) : '';
  });
}
setInterval(updateAbilities, 200);
function castAbility(slot) {
  const { s, defs } = activeDefs();
  if (me === null || !s || !defs[slot]) { flashSlot(slot); return; }
  flashSlot(slot);
  if (!defs[slot].range) { net.send({ t: 'ability', regs: s.ids, slot }); return; }
  if (aimAbil?.slot === slot && mouse.x >= 0) { sendAbilityAt(...toWorld(mouse.x, mouse.y)); aimAbil = null; return; }
  const waited = (performance.now() - mineAt) / 1000;       // tous en recharge : rien à viser
  if (!s.ids.some((i) => (mine?.abil?.[i]?.[slot] ?? 0) <= waited)) return;
  aiming = null;
  aimHarass = false;
  aimAbil = { slot, ids: [...s.ids], def: defs[slot] };
}
// Compétence visée : le serveur la confie au régiment prêt le plus proche du point
function sendAbilityAt(x, y) {
  if (me !== null && aimAbil) net.send({ t: 'ability', regs: aimAbil.ids, slot: aimAbil.slot, x: Math.round(Math.max(0, x)), y: Math.round(Math.max(0, y)) });
}
// Aperçu : cercle de portée de chaque régiment choisi, et le mur à sa place (en travers de la direction du tir)
function drawAbilityAim(z) {
  const regs = aimAbil.ids.map((i) => state?.regById[i]).filter((r) => r && r.owner === me && r.state === REG_STATE.LINE);
  if (!regs.length) { aimAbil = null; return; }
  for (const r of regs) orders.circle(r.cx, r.cy, aimAbil.def.range).stroke({ width: 1.5 / z, color: '#fcd34d', alpha: 0.5 });
  if (mouse.x < 0) return;
  const [mx, my] = toWorld(mouse.x, mouse.y);
  const elapsed = (performance.now() - mineAt) / 1000;
  const ready = regs.filter((r) => (mine?.abil?.[r.id]?.[aimAbil.slot] ?? 0) <= elapsed);
  if (aimAbil.def.id === 'bloodletting') { drawBleedAim(z, ready, mx, my); return; }
  const dist = (r) => Math.hypot(r.cx - mx, r.cy - my);
  const r = (ready.length ? ready : regs).reduce((a, b) => (dist(b) < dist(a) ? b : a));
  if (aimAbil.def.ally) {                           // Répression : le régiment visé, et ce qu'il risque
    const color = ready.length ? '#fcd34d' : '#ef4444';
    const to = info.empire && empire.repressTarget(state.regs, r, mx, my, aimAbil.def.range, info.empire);
    orders.circle(to ? to.cx : mx, to ? to.cy : my, to ? 46 : 8 / z).stroke({ width: 3 / z, color: to ? color : '#ef4444' });
    if (to) riskTag(to, info.empire.repress, z);
    else mapText('visez un de vos régiments, dans le cercle', mx, my - 14 / z, '#ef4444');
    return;
  }
  if (aimAbil.def.line) {                           // tir en ligne : le couloir touché, toujours sur toute la portée
    const ang = Math.atan2(my - r.cy, mx - r.cx);
    const [ox, oy] = [-Math.sin(ang) * aimAbil.def.line, Math.cos(ang) * aimAbil.def.line];
    const [ex, ey] = [r.cx + Math.cos(ang) * aimAbil.def.range, r.cy + Math.sin(ang) * aimAbil.def.range];
    const color = ready.length ? '#fcd34d' : '#ef4444';
    orders.poly([r.cx + ox, r.cy + oy, ex + ox, ey + oy, ex - ox, ey - oy, r.cx - ox, r.cy - oy])
      .fill({ color, alpha: 0.22 }).stroke({ width: 2 / z, color, alpha: 0.9 });
    return;
  }
  const [x, y] = clampToRange(r.cx, r.cy, mx, my, aimAbil.def.range);
  const a = Math.atan2(y - r.cy, x - r.cx) + Math.PI / 2;
  if (aimAbil.def.radius) {                         // zone visée au sol : un cercle, rouge si personne n'est prêt
    const least = mod.aimLeast(info, aimAbil.def.id);
    if (least) orders.circle(r.cx, r.cy, least).stroke({ width: 1.5 / z, color: '#ef4444', alpha: 0.6 });
    const color = ready.length && Math.hypot(x - r.cx, y - r.cy) >= least ? '#fcd34d' : '#ef4444';
    if (aimAbil.def.id === 'corpse_blast') for (const [bx, by] of bodies.within(x, y, aimAbil.def.radius)) orders.circle(bx, by, Math.max(7, 4 / z)).fill({ color: '#a7f3b0', alpha: 0.8 });
    orders.circle(x, y, aimAbil.def.radius).fill({ color, alpha: 0.18 }).stroke({ width: 2 / z, color, alpha: 0.9 });
    return;
  }
  const half = aimAbil.def.wall * 16;
  orders.moveTo(x - Math.cos(a) * half, y - Math.sin(a) * half).lineTo(x + Math.cos(a) * half, y + Math.sin(a) * half)
    .stroke({ width: Math.max(14, 4 / z), color: ready.length ? '#fcd34d' : '#ef4444', alpha: 0.75 });
}
// Saignée : le régiment orque désigné par la souris, relié aux chamans qui la lanceront ; rouge = le serveur refuserait
function drawBleedAim(z, ready, mx, my) {
  const target = targetAt(state.regs.filter((r) => r.state === REG_STATE.LINE), game?.gauges, info.gauges, mx, my, info.fury?.pick_r ?? 0);
  if (!target) {
    orders.circle(mx, my, 9 / z).stroke({ width: 2 / z, color: '#ef4444', alpha: 0.8 });
    return;
  }
  const f = furyOf(target.id, game.gauges, info.gauges);
  const from = ready.find((r) => Math.hypot(r.cx - target.cx, r.cy - target.cy) <= aimAbil.def.range);
  const color = from && f.value < f.def.at.at(-1) ? '#fcd34d' : '#ef4444';
  const e = extent(target.form, target.files, target.alive, info.spacing);
  const [x, y] = middle(target, info.spacing);
  orders.circle(x, y, Math.max(e.width, e.depth) / 2 + 22).fill({ color, alpha: 0.14 }).stroke({ width: 2.5 / z, color, alpha: 0.95 });
  if (from) orders.moveTo(from.cx, from.cy).lineTo(x, y).stroke({ width: 1.5 / z, color, alpha: 0.6 });
}
function flashSlot(i) {
  const b = document.querySelectorAll('#abil .slot')[i];
  if (!b) return;
  b.animate([{ background: '#5a4d38' }, { background: '' }], { duration: 250 });
}
function escape(s) {
  return String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

// --- Repères des régiments : emprise, drapeau, moral ; objectif des régiments choisis ; ligne en cours de tracé
// Aperçu d'un régiment à l'arrivée : un point par soldat à sa place (formations.js slotPoints, mêmes places que le
// serveur) et un chevron devant le milieu du premier rang (le côté « avant »). Un héros : un anneau. Taille minimale
// à l'écran pour rester lisible dézoomé.
function drawGhosts(g, r, sp, z, alpha) {
  if (r.hero) {
    g.circle(r.cx, r.cy, Math.max(10, 5 / z)).stroke({ width: 2 / z, color: '#ffffff', alpha });
    return;
  }
  const rad = Math.max(sp * 0.24, 1.4 / z);
  for (const [x, y] of slotPoints(r, sp)) g.circle(x, y, rad);
  g.fill({ color: '#ffffff', alpha });
  const fx = Math.cos(r.face);
  const fy = Math.sin(r.face);
  const d = sp * 0.6 + 4 / z;
  const a = 7 / z;
  const tx = r.cx + fx * (d + a);
  const ty = r.cy + fy * (d + a);
  g.poly([tx, ty, r.cx + fx * d - fy * a, r.cy + fy * d + fx * a, r.cx + fx * d + fy * a, r.cy + fy * d - fx * a])
    .fill({ color: '#ffffff', alpha: Math.min(1, alpha + 0.25) });
}

function drawMarks(t, alpha = 1) {
  marks.clear();
  orders.clear();
  for (const lbl of regTexts) if (lbl) lbl.visible = false;
  for (const lbl of mapTexts) lbl.visible = false;
  mapTextN = 0;
  if (!state) return;
  const sp = info.spacing;
  const now = performance.now();
  for (const r of state.regs) if (!r.hero) moraleTrend.sample(r, now);
  const z = cam.z;
  const lw = 2 / z;
  if (pickedDep !== null && info.deposits[pickedDep]) {
    const [x, y] = info.deposits[pickedDep];
    marks.circle(x, y, info.dep_r + 8).stroke({ width: lw * 1.5, color: '#ffffff' });
  }
  if (crew.size) {                                        // ouvriers choisis : anneau aux pieds
    for (const w of workersAt()) {
      if (crew.has(w.id)) marks.ellipse(w.x, w.y + 2, Math.max(11, 7 / z), Math.max(6, 4 / z)).stroke({ width: lw, color: '#ffffff' });
    }
  }
  if (pickedHq && info.base) marks.circle(info.base[0], info.base[1], info.base[2] + 16).stroke({ width: lw * 1.5, color: '#ffffff' });
  const pbld = pickedBld !== null ? buildings.find((x) => x.id === pickedBld) : null;
  if (pbld && info.buildings[pbld.type]?.wall && pbld.done) {       // mur : tout l'ouvrage, ou les tronçons de la porte
    for (const p of pbld.gate ? gatePieces(buildings, pbld) : wallRun(buildings, pbld)) {
      marks.circle(p.x, p.y, 20).stroke({ width: lw * (p === pbld ? 1.5 : 1), color: '#ffffff', alpha: p === pbld ? 1 : 0.5 });
    }
  } else if (pbld) marks.circle(pbld.x, pbld.y, (info.buildings[pbld.type]?.r ?? 20) + 10).stroke({ width: lw * 1.5, color: '#ffffff' });
  drawBuildings(lw);
  drawDepots(lw);
  drawLinks(alpha, z, t);
  drawFloatTexts(now, z);
  drawNests(now / 1000, z);
  drawHeroRest(z);
  for (const b of boutefeuFx.timers(now / 1000)) mapText(b.text, b.x, b.y - 8 / z, b.color);
  drawRuins(now / 1000);
  for (const c of colossusAt) if (c.secs) mapText(`Coincé ${Math.ceil(c.secs)} s : frappez son dos !`, c.x, c.y + 40 + 18 / z, '#a5e4ff');
  drawWorms(now / 1000, z);
  drawLiches(now / 1000, z);
  drawDragons(now / 1000, z);
  drawChampions(now / 1000, z);
  drawRelics(now / 1000, z);
  for (const reg of state.regs) {
    if (reg.alive === 0) continue;
    const mine = reg.owner === me;
    const sel = selected.has(reg.id);
    const color = OWNER_COLORS[reg.owner];
    if (reg.hero) {
      // Héros : ni emprise ni drapeau (barre de vie au-dessus de lui, dessinée avec les sprites) ; objectif s'il marche
      if (sel && reg.moving) drawGhosts(orders, { ...reg, cx: reg.tx, cy: reg.ty, face: reg.tface }, sp, z, 0.45);
      continue;
    }
    // Plus de rectangle d'emprise (17/12) : le régiment choisi se voit à l'anneau sous chaque soldat (drawHalos) et au
    // sigle cerclé de blanc. Drapeau, sigle et étiquette suivent la position INTERPOLÉE du régiment (pas de saccade).
    const r = { ...reg, ...regPose(reg, alpha) };
    // Drapeau planté devant le régiment + étiquette (taille constante à l'écran)
    const fx = r.cx + Math.cos(r.face) * 14;
    const fy = r.cy + Math.sin(r.face) * 14;
    const s = 1 / z;
    const routing = r.state === REG_STATE.ROUT;
    if (r.state !== REG_STATE.REFORM) {
      const flagColor = routing && Math.floor(t * 4) % 2 ? '#ffffff' : color;
      marks.rect(fx - 1 * s, fy - 22 * s, 2 * s, 22 * s).fill('#2a1d12');
      marks.poly([fx + s, fy - 22 * s, fx + 13 * s, fy - 18 * s, fx + s, fy - 14 * s]).fill(flagColor)
        .stroke({ width: s, color: mine ? '#ffffff' : '#111111' });
      drawBadge(r, fx, fy, s, mine, now);
      drawSigil(marks, ...sigilAt(r, z), s, SIGIL[r.kind] ?? r.kind, flagColor, sel ? '#ffffff' : mine ? '#e5e7eb' : null);
    }
    // Objectif des régiments choisis : chaque soldat à sa place d'arrivée, dans la formation du régiment
    if (sel && r.moving) drawGhosts(orders, { cx: r.tx, cy: r.ty, face: r.tface, files: r.tfiles, alive: r.alive, form: r.form, kind: r.kind }, sp, z, 0.35);
  }
  drawHarass(t, z);
  drawSurvivors(z);
  drawSpeech(z);
  // Ordre en cours (clic droit, glissé ou non) : APERÇU de l'arrivée = chaque soldat à sa place, dans la formation
  // de son régiment, avec la largeur que le serveur choisira (controls.js planLine = sim.py order_line)
  if (order && !order.nest) {
    const regs = [...selected].map((id) => state.regById[id]).filter((r) => r && r.owner === me && r.state === REG_STATE.LINE && r.alive);
    const plan = planLine(regs, order.ax, order.ay, order.bx, order.by, sp, regCap, info?.plateaus, buildings);
    for (const p of plan) drawGhosts(orders, p, sp, z, 0.6);
    drawLinkPreview(plan, z);
  }
}

function drawBox() {
  screenLayer.clear();
  if (box && (Math.abs(box.x1 - box.x0) > 5 || Math.abs(box.y1 - box.y0) > 5)) {
    screenLayer.rect(Math.min(box.x0, box.x1), Math.min(box.y0, box.y1), Math.abs(box.x1 - box.x0),
      Math.abs(box.y1 - box.y0)).fill({ color: '#ffffff', alpha: 0.08 }).stroke({ width: 1, color: '#ffffff' });
  }
}

// --- Morts et cadavres. Le serveur ne fait que retirer les unités : le client joue l'animation de mort à l'endroit
// où l'unité a disparu, puis « cuit » le cadavre et une tache de sang dans une image de la taille de la carte
// (RenderTexture, technique de Barricade) : des milliers de cadavres pour le prix d'un seul sprite.
// Exception : les disparitions dans le cercle du QG (fuyards rentrés au dépôt, monstres qui frappent le QG).
const DEATH_FPS = 8;
const MAX_DYING = 600;                    // au-delà, les morts sont cuites tout de suite (pas d'animation)
let corpseRT = null;
let lastTick = 0;
const dying = [];                         // { s, kind, owner, d8, t0 }
const spritePool = [];
const bake = new Container();
const blood = new Graphics();
bake.addChild(blood);

function setupCorpses(h) {
  if (corpseRT) corpseRT.destroy(true);
  // pleine résolution si la carte graphique l'accepte (4800 px), sinon réduite
  const gl = app.renderer.gl;
  const maxTex = gl ? gl.getParameter(gl.MAX_TEXTURE_SIZE) : 4096;
  corpseRT = RenderTexture.create({ width: h.w, height: h.h, resolution: Math.min(1, maxTex / Math.max(h.w, h.h)) });
  corpseRT.source.scaleMode = 'nearest';
  corpses.texture = corpseRT;
  clearCorpses();
}

/** Nouvelle partie (le serveur garde son compteur de pas, `state.tick` ne recule donc pas) : on efface tout ce que le
 * client avait gardé de la précédente : cadavres, tirs en vol, sorts, effets, sélection. */
// Bâtiments : barre d'avancement (chantier ; orange : plus d'or, grise : en pause) ou de PV (abîmé) ; placement en cours :
// zone constructible et fantôme vert / rouge sous la souris
// Dépôts de munitions de l'armée moderne : une caisse au pied du QG et de chaque caserne moderne ; leur rayon quand une
// escouade est choisie
function drawDepots(lw) {
  const near = [...selected].some((id) => mod.supplyView(game, id));
  for (const [x, y, r] of mod.depots(info, game, buildings)) {
    for (const [cx, cy, w, h, color] of mod.crateRects(x + r * 0.75, y + r + 14)) marks.rect(cx, cy, w, h).fill(color);
    if (near) marks.circle(x, y, info.supply.r).stroke({ width: lw, color: '#e8c94a', alpha: 0.55 });
  }
}
function drawBuildings(lw) {
  for (const b of buildings) {
    const r = info.buildings?.[b.type]?.r ?? 30;
    const w = 2 * r;
    const y = b.y + (b.hall >= 0 ? 40 : r + 6);           // (sous la façade d'une caserne)
    if (!b.done) {
      marks.rect(b.x - r, y, w, 6).fill('#111111');
      marks.rect(b.x - r, y, (w * b.prog) / 100, 6).fill(b.stall === 1 ? '#f59e0b' : b.stall === 2 ? '#9ca3af' : '#e8d27a');
      if (b.stall === 2) {                                // en pause (personne n'y travaille) : deux barres
        marks.rect(b.x - 9, b.y - 12, 6, 20).rect(b.x + 3, b.y - 12, 6, 20).fill({ color: '#ffffff', alpha: 0.85 });
      }
    } else if (b.hp < 100) {
      marks.rect(b.x - r, y, w, 6).fill('#111111');
      marks.rect(b.x - r, y, (w * b.hp) / 100, 6).fill(b.hp > 50 ? '#4ade80' : b.hp > 25 ? '#facc15' : '#ef4444');
    }
    if (b.up >= 0) {                                      // amélioration en cours : barre bleue, sous celle des PV
      const uy = b.done && b.hp < 100 ? y + 8 : y;
      marks.rect(b.x - r, uy, w, 6).fill('#111111');
      marks.rect(b.x - r, uy, (w * b.up) / 100, 6).fill('#60a5fa');
    }
  }
  if (!placing || me === null || mouse.x < 0) return;
  const [bx, by] = info.base;
  marks.circle(bx, by, info.build_r).stroke({ width: lw * 1.5, color: '#e8d27a', alpha: 0.5 });
  for (const b of buildings) {
    if (b.owner === me && b.done) marks.circle(b.x, b.y, info.build_near).stroke({ width: lw, color: '#e8d27a', alpha: 0.25 });
  }
  const [x, y] = toWorld(mouse.x, mouse.y);
  const def = info.buildings[placing.type];
  if (def.wall) { drawWallPreview(def, x, y, lw); return; }
  const why = placeProblem(info, buildings, me, placing.type, x, y);
  const r = def.r;
  if (def.reach) marks.circle(x, y, def.reach).stroke({ width: lw * 1.5, color: '#ffffff', alpha: 0.45 });
  marks.circle(x, y, r + 6).fill({ color: why ? '#ef4444' : '#4ade80', alpha: 0.3 })
    .stroke({ width: lw * 2, color: why ? '#ef4444' : '#4ade80' });
  if (!placeGhost) {
    placeGhost = buildingSprite(decorTex, placing.type, me, placing.kind);
    decor.addChild(placeGhost);
  }
  placeGhost.visible = true;
  placeGhost.alpha = 0.55;
  placeGhost.position.set(x, y);
  placeGhost.zIndex = y;
  const tip = document.getElementById('place-tip');
  if (tip) {
    tip.hidden = false;
    const what = def.hall ? info.halls[placing.kind]?.name ?? def.name : def.name;
    tip.textContent = why ? `Impossible : ${why}` : `${what} · clic : bâtir · Maj + clic : à la suite · clic droit : annuler`;
    tip.className = why ? 'bad' : '';
    tip.style.left = `${mouse.x + 16}px`;
    tip.style.top = `${mouse.y + 16}px`;
  }
}

// Palissade : avant le clic, un tronçon sous la souris ; pendant le glisser, tous les tronçons du tracé (vert = posé,
// rouge = refusé, avec la première raison dans la bulle)
function drawWallPreview(def, x, y, lw) {
  const [ax, ay] = placing.from ?? [x, y];
  const segs = wallPreview(info, buildings, me, placing.type, ax, ay, x, y);
  for (const p of segs) {
    marks.circle(p.x, p.y, def.r).fill({ color: p.why ? '#ef4444' : '#4ade80', alpha: 0.35 })
      .stroke({ width: lw * 1.5, color: p.why ? '#ef4444' : '#4ade80' });
  }
  const ok = segs.filter((p) => !p.why).length;
  const bad = segs.find((p) => p.why);
  const tip = document.getElementById('place-tip');
  if (!tip) return;
  tip.hidden = false;
  tip.className = ok ? '' : 'bad';
  tip.textContent = !placing.from ? `${def.name} : cliquez et glissez pour tracer · ${def.cost} or le tronçon · clic droit : annuler`
    : `${ok} tronçon(s), ${ok * def.cost} or${bad ? ` · ${segs.length - ok} refusé(s) : ${bad.why}` : ''} · Maj : continuer`;
  tip.style.left = `${mouse.x + 16}px`;
  tip.style.top = `${mouse.y + 16}px`;
}

function resetBattlefield() {
  bodies.clear();
  clearCorpses();
  flying.length = 0;
  spellFx.length = 0;
  bossAoes.length = 0;
  colossi.clear();
  worms.clear();
  liches.clear();
  dragons.clear();
  champs.clear();
  mobs.clear();
  blocks.clear();
  raiders.clear();
  gamblerFx.length = 0;
  dice.clear();
  drakeFx.clear();
  drakeMarks.clear();
  tideFx.clear();
  tideMarks.clear();
  elfFx.clear();
  vampires.clear();
  basileFx.clear();
  paladinFx.clear();
  stopTaiko();
  boutefeuFx.clear();
  frozen.clear();
  vfxList.length = 0;
  pendingHits.length = 0;
  pendingBooms.length = 0;
  hitUntil.fill(0);
  selected.clear();
  crew.clear();
  workers = [];
  unpick();
  stopPlacing();
  alerts.reset();
  order = null;
  moraleTrend = new MoraleTrend();
}

function clearCorpses() {
  for (const d of dying) release(d.s);
  dying.length = 0;
  if (corpseRT) app.renderer.render({ container: new Container(), target: corpseRT, clear: true });
}

function release(s) {
  s.parent?.removeChild(s);
  spritePool.push(s);
}

function bakeDead(list) {
  if (!list.length || !corpseRT) return;
  blood.clear();
  for (const d of list) {
    const s = d.s;
    const k = d.kind;
    s.texture = d.drake ? drakeTex[d.owner][d.d8][4] : textures[frameIndex(d.look, d.owner, d.d8, DEATH, 99)];
    if (d.drake) s.y = d.y;
    s.alpha = 1;
    s.tint = 0xb0a8a0;                    // cadavre un peu éteint : il se lit comme du décor
    const r = 5 + KIND_SCALE[k] * 4;
    blood.ellipse(s.x + (Math.random() - 0.5) * 4, s.y + 3, r * (1 + Math.random() * 0.6), r * 0.6)
      .fill({ color: BLOOD[k], alpha: 0.55 });
    bake.addChild(s);
  }
  app.renderer.render({ container: bake, target: corpseRT, clear: false });
  for (const d of list) {
    d.s.tint = 0xffffff;
    release(d.s);
  }
}

function updateDeaths(t) {
  if (state.tick < lastTick) clearCorpses();          // nouvelle partie : on efface le champ de bataille
  lastTick = state.tick;
  const scale = 1 / (info.pos_scale || 8);
  const [bx, by, br] = info.base;
  const now = [];
  const v = view();
  let seen = 0;
  let seenX = 0;
  const seenKind = new Array(KIND_NAMES.length).fill(0);           // morts visibles par type (chaque espèce a sa voix)
  for (const g of state.gone) {
    tideMarks.forget(g.id);
    elfFx.forget(g.id);
    frozen.forget(g.id);
    lassos.forget(g.id);
    drakeMarks.forget(g.id);
    if (g.kind === HERO) { tideFx.drop((g.flags >> 5) & 3); paladinFx.drop((g.flags >> 5) & 3); taikoFx.drop((g.flags >> 5) & 3); }
    if (g.kind === HERO) basileFx.drop((g.flags >> 5) & 3);          // mort : ni géant ni halo à son retour
    const x = g.x * scale;
    const y = g.y * scale;
    if (Math.hypot(x - bx, y - by) < br + 12) continue;
    if (isRebel(g.kind)) g.kind &= KIND_MASK;                          // un révolté tombe comme le soldat qu'il était
    if (g.kind === NEST || g.kind === lich.PHYLACTERY) continue;                                     // (son effondrement : nestMessage)
    if (g.kind & VAMPIRE) { vampires.gone(g.id, x, y, t); continue; }
    if (g.kind === COLOSSUS) { colossi.die(g.id, x, y, g.flags & 7, t); eventFx('bossDeath', x, y); continue; }
    if (g.kind === ash.DRAGON) { dragons.die(g.id, x, y, g.flags & 7, t); eventFx('bossDeath', x, y); continue; }
    if (g.kind === lich.LICH) { liches.die(g.id, x, y, g.flags & 7, t); eventFx('bossDeath', x, y); continue; }
    if (g.kind === WORM) { worms.die(g.id, x, y, g.flags & 7, t); eventFx('bossDeath', x, y); continue; }
    if (inView(x, y, v)) { seen++; seenX += x; seenKind[g.kind]++; }
    const big = gamefx.deathEvent(g.kind);
    if (big) eventFx(big, x, y);
    const s = spritePool.pop() || new Sprite();
    s.anchor.set(0.5, ANCHOR_Y);
    s.position.set(x, y);
    const lead = champs.get(g.id, state.tick);
    s.scale.set(KIND_SCALE[g.kind] * (lead ? champ.scaleOf(g.kind) : 1));
    s.tint = KIND_TINT[g.kind] ?? 0xffffff;
    s.rotation = 0;
    const drake = g.kind === HERO && heroPicks[(g.flags >> 5) & 3] === 'drake';
    // sans animation de mort (soldats MiniWorld), le soldat bascule d'un côté ou de l'autre
    const d = { s, kind: g.kind, owner: (g.flags >> 5) & 3, d8: g.flags & 7, t0: t, side: Math.random() < 0.5 ? -1 : 1, drake, y };
    d.look = d.kind === HERO && !drake ? heroSprite(heroPicks[d.owner]) : d.kind;   // image du héros choisi
    if (g.kind === HERO) boutefeuFx.drop(d.owner);  // (sans effet pour les autres héros)
    if (drake) {                                    // le dragon s'abat : il tombe de sa hauteur de vol
      drakeFx.drop(d.owner, t);
      s.anchor.set(0.5);
      s.scale.set(DRAKE_SCALE);
    }
    if (dying.length >= MAX_DYING) {
      if (d.drake) s.texture = drakeTex[d.owner][d.d8][3];
      else if (falls(d.kind)) s.rotation = d.side * Math.PI / 2;
      now.push(d);
      continue;
    }
    s.texture = d.drake ? drakeTex[d.owner][d.d8][3] : textures[frameIndex(d.look, d.owner, d.d8, DEATH, 0)];
    dyingLayer.addChild(s);
    dying.push(d);
  }
  state.gone.length = 0;
  if (seen) sound.deaths(seenKind, panOf(seenX / seen, v), nearness());
  // Animation de mort ; les volants tombent (ils rapetissent en s'éteignant)
  for (let i = dying.length - 1; i >= 0; i--) {
    const d = dying[i];
    const phase = (t - d.t0) * DEATH_FPS;
    const len = d.drake ? 7 : Math.max(deathLength(d.kind), 3);
    if (phase >= len) {
      now.push(d);
      dying[i] = dying[dying.length - 1];
      dying.pop();
      continue;
    }
    if (d.drake) {                                  // chute accélérée, les ailes s'affaissent, il noircit
      const k = Math.min(1, phase / len);
      d.s.texture = drakeTex[d.owner][d.d8][k < 0.4 ? 2 : k < 0.8 ? 3 : 4];
      d.s.y = d.y - ALTITUDE * (1 - k * k);
      d.s.tint = k < 0.5 ? 0xffffff : 0x9a8f8a;
      continue;
    }
    d.s.texture = textures[frameIndex(d.look, d.owner, d.d8, DEATH, phase)];
    if (d.kind === 7) d.s.scale.set(KIND_SCALE[7] * (1 - phase / len * 0.35));
    if (falls(d.kind)) d.s.rotation = d.side * (Math.PI / 2) * Math.min(1, phase / len * 1.5);
  }
  bakeDead(now);
}

// --- Flèches et sorts. Le serveur décide QUI tire et SUR QUEL POINT (tirs visibles, voir SHOT_PERIOD dans
// sim.py) ; le client ne fait que dessiner le trajet : flèche en cloche, sort en ligne droite puis éclat de la
// taille de la zone touchée (dégâts de zone des mages).
const ARROW_SPEED = 650;                  // px/s
const SPELL_SPEED = 380;
const BULLET_SPEED = 1800;                // balle d'arquebuse : en ligne droite, un trait jaune
const MAX_FLYING = 1500;
const flying = [];                        // { sx, sy, tx, ty, t0, dur, mage, gun, spit, lob }
const GRENADIER = 27;                     // grenade : lancée en cloche, explose à l'arrivée (impacts.js)
const MORTAR = 66;                        // mortier : obus de 1,5 s de vol (factions/moderne.js)
const shells = [];                        // obus et grenades de l'armée moderne en vol
let attackX = 0;                          // sons d'attaque : position moyenne des attaquants visibles (panoramique)
let attackN = 0;

function updateShots(t, alpha) {
  const scale = 1 / (info.pos_scale || 8);
  const { alive, x, y, px, py, kind } = state;
  const v = view();
  if (hitUntil.length < alive.length) hitUntil = new Float64Array(alive.length);
  sparkTokens = Math.min(SPARK_RATE, sparkTokens + (t - sparkAt) * SPARK_RATE);
  sparkAt = t;
  for (const sh of state.shots) {
    const id = sh.id;
    if (id >= TOWER_SHOT - 255) { towerShot(sh, t, v); continue; }   // tir d'une tour (étape C2) : pas une unité
    if (!alive[id] || flying.length >= MAX_FLYING) continue;
    const k = kind[id] & KIND_MASK;
    const seen = inView(sh.x, sh.y, v);
    if (seen) { attackKinds[k]++; attackX += sh.x; attackN++; }
    if (k === MORTAR) continue;                                      // son obus vole à part (message modern_shell)
    const sx = (px[id] + (x[id] - px[id]) * alpha) * scale;
    const sy = (py[id] + (y[id] - py[id]) * alpha) * scale - 6;     // depuis les mains, pas les pieds
    const holy = k === CLERIC;                             // lumière dorée, sans zone
    const mage = MAGES.has(k) || holy;
    const gun = GUNS.has(k);
    const spit = k === SPITTER;
    const dist = Math.hypot(sh.x - sx, sh.y - sy);
    // petite dispersion des flèches : elles ne se plantent pas toutes au même pixel
    const j = mage ? 0 : 6;
    const lob = k === GRENADIER;
    const f = { sx, sy, tx: sh.x + (Math.random() - 0.5) * j, ty: sh.y + (Math.random() - 0.5) * j, t0: t,
      dur: Math.max(gun ? 0.06 : 0.12, dist / (mage ? SPELL_SPEED : lob ? 420 : gun ? BULLET_SPEED : spit ? 420 : ARROW_SPEED)),
      mage, holy, gun: gun && !lob, spit: spit || lob, lob };
    flying.push(f);
    if (seen) shotImpact(k, f, t, isFoe(kind[id]));
  }
  state.shots.length = 0;
  fx.clear();
  const zw = 1 / cam.z;                  // 1 px d'écran : un projectile reste visible en dézoomant
  for (let i = flying.length - 1; i >= 0; i--) {
    const f = flying[i];
    const u = (t - f.t0) / f.dur;
    if (u >= 1) {
      flying[i] = flying[flying.length - 1];
      flying.pop();
      continue;
    }
    if (f.mage) {
      const cx = f.sx + (f.tx - f.sx) * u;
      const cy = f.sy + (f.ty - f.sy) * u;
      fx.circle(cx, cy, Math.max(6, 3 * zw)).fill({ color: f.holy ? '#facc15' : '#38bdf8', alpha: 0.25 });
      fx.circle(cx, cy, Math.max(2.5, 1.2 * zw)).fill(f.holy ? '#fffbe0' : '#e0f2ff');
      continue;
    }
    if (f.spit) {                                         // boule de bave (verte) ou grenade (sombre) : en cloche
      const arc = f.lob ? Math.min(60, Math.hypot(f.tx - f.sx, f.ty - f.sy) * 0.3) : 14;
      const [ax, ay] = [f.sx + (f.tx - f.sx) * u, f.sy + (f.ty - f.sy) * u - Math.sin(Math.PI * u) * arc];
      const rr = Math.max(3.2, 1.2 * zw);
      if (f.lob) fx.circle(ax, ay, rr).fill({ color: '#3f3f2a', alpha: 0.95 }).circle(ax, ay, rr * 0.4).fill('#fbbf24');
      else fx.circle(ax, ay, rr).fill({ color: '#84cc16', alpha: 0.9 }).circle(ax, ay, rr * 0.45).fill('#ecfccb');
      continue;
    }
    if (f.gun) {
      const ax = f.sx + (f.tx - f.sx) * u;
      const ay = f.sy + (f.ty - f.sy) * u;
      const len = Math.hypot(f.tx - f.sx, f.ty - f.sy) || 1;
      const k = Math.min(18, len * u) / len;
      fx.moveTo(ax - (f.tx - f.sx) * k, ay - (f.ty - f.sy) * k).lineTo(ax, ay).stroke({ width: Math.max(1.6, zw), color: '#fde68a' });
      continue;
    }
    // Flèche : trajectoire en cloche (hauteur = 15 % de la distance), dessinée dans le sens du vol
    const dist = Math.hypot(f.tx - f.sx, f.ty - f.sy);
    const at = (w) => [f.sx + (f.tx - f.sx) * w, f.sy + (f.ty - f.sy) * w - Math.sin(Math.PI * w) * dist * 0.15];
    const [ax, ay] = at(u);
    const [bx, by] = at(Math.max(0, u - 0.04));
    const len = Math.hypot(ax - bx, ay - by) || 1;
    const k = 10 / len;
    fx.moveTo(ax - (ax - bx) * k, ay - (ay - by) * k).lineTo(ax, ay).stroke({ width: Math.max(1.8, zw), color: '#f5edd6' });
  }
  drawShells(t);
}

// Impact d'un tir visible (impacts.js) : à l'heure où le projectile arrive, les unités du camp visé autour du point
// clignotent ; zone colorée au sol pour les dégâts de zone, animation d'explosion / d'étincelle, brûlure, détonation.
// Tir d'une tour : une flèche part du haut de la tour (serveur : tireur = TOWER_SHOT - place du bâtiment)
const TOWER_SHOT = 0xFFFF;
const ARCHER = 2;                         // son et impact d'une flèche d'archer
function towerShot(sh, t, v) {
  const b = buildings.find((e) => e.id === TOWER_SHOT - sh.id);
  if (!b || flying.length >= MAX_FLYING) return;
  const sx = b.x;
  const sy = b.y - 58;                    // sommet de la tour
  const tx = sh.x + (Math.random() - 0.5) * 6;
  const ty = sh.y + (Math.random() - 0.5) * 6;
  const f = { sx, sy, tx, ty, t0: t, dur: Math.max(0.12, Math.hypot(tx - sx, ty - sy) / ARROW_SPEED) };
  flying.push(f);
  if (inView(sh.x, sh.y, v)) { attackKinds[ARCHER]++; attackX += sh.x; attackN++; shotImpact(ARCHER, f, t); }
}
function modernShells(msg, t) {
  if (shells.length > 200) return;
  for (const s of mod.shellsOf(msg, t)) {
    shells.push(s);
    shotImpact(s.frag ? GRENADIER : MORTAR, s, t, false, s.r);
  }
}
function drawShells(t) {
  const zw = 1 / cam.z;
  for (let i = shells.length - 1; i >= 0; i--) {
    const s = shells[i];
    const u = (t - s.t0) / s.dur;
    if (u < 0) continue;
    if (u >= 1) { shells.splice(i, 1); continue; }
    const p = mod.shellAt(s, u);
    if (!s.frag) fx.circle(s.tx, s.ty, s.r).stroke({ width: Math.max(1.5, zw), color: '#fb923c', alpha: 0.25 + 0.5 * u });   // où il tombe
    fx.ellipse(p.x, p.gy, 5, 2.5).fill({ color: '#000000', alpha: 0.3 });
    for (const [x, y, r, a] of mod.shellTrail(s, u)) fx.circle(x, y, Math.max(r, zw)).fill({ color: '#d6d3c8', alpha: a });
    fx.circle(p.x, p.y, Math.max(4, 1.6 * zw)).fill('#24261a').circle(p.x - 1, p.y - 1, Math.max(1.6, 0.7 * zw)).fill('#fbbf24');
  }
}
function shotImpact(k, f, t, foe = false, hitR = 0) {
  const imp = hitR ? { ...impactOf(k), hitR } : impactOf(k);
  const at = t + f.dur;
  pendingHits.push({ at, x: f.tx, y: f.ty, r: imp.hitR, monsters: !foe });
  if (imp.boom) pendingBooms.push({ at, x: f.tx, big: imp.boom > 1 });
  if (imp.spark) {
    if (sparkTokens < 1) return;
    sparkTokens -= 1;
  }
  const opts = { delay: f.dur };
  if (imp.zone) vfx.spawn(vfxList, 'zone', f.tx, f.ty, t, { ...opts, r: imp.hitR, color: imp.zone });
  if (imp.scorch) vfx.spawn(vfxList, 'scorch', f.tx, f.ty, t, { ...opts, r: imp.scorch, color: 0x1a130c });
  if (imp.anim) vfx.spawn(vfxList, 'anim', f.tx, f.ty, t, { ...opts, anim: imp.anim, size: screenFloor(imp.size, cam.z) });
}

// Sort de héros qui fait des dégâts (message fx) : sa zone se marque au sol et les monstres dedans clignotent.
function spellImpact(msg, t) {
  const r = msg.r || 40;
  const at = t + (msg.delay || 0);
  pendingHits.push({ at, x: msg.x, y: msg.y, r, monsters: true });
  vfx.spawn(vfxList, 'zone', msg.x, msg.y, t, { r, color: SPELL_COLORS[msg.spell] ?? 0xffffff, delay: msg.delay || 0, dur: 0.7 });
  if (r >= 80) vfx.spawn(vfxList, 'scorch', msg.x, msg.y, t, { r: r * 0.6, delay: msg.delay || 0 });
}

// --- Boucle d'affichage
const heroAt = [null, null, null, null];  // position affichée du héros de chaque commandant (voir drawHeroBars)
// Une exception dans la boucle d'affichage arrête le ticker de Pixi pour toujours (l'image se fige alors que le serveur
// continue) : on l'attrape, on la signale une fois par seconde au plus, et la boucle repart à l'image suivante.
let lastFrameError = 0;
function frameFailed(e) {
  const t = performance.now();
  if (t - lastFrameError > 1000) console.error('image ignorée :', e);
  lastFrameError = t;
}
/** Sans ombre portée : le Drake et le Dragon de cendre ont déjà la leur, le ver sous terre n'est qu'une bosse. */
const noShadow = (id) => {
  const k = state.kind[id] & KIND_MASK;
  return k === ash.DRAGON || k === WORM || (k === HERO && heroPicks[(state.flags[id] >> 5) & 3] === 'drake');
};
const liveWorker = (id) => !!state.alive[id] && WORKER_KINDS.has(state.kind[id]) && ((state.flags[id] >> 5) & 3) === me;
function frame(ticker) {
  const now = performance.now();
  const step = (700 * ticker.deltaMS) / 1000;
  // Régiments disparus (déroute finie…) : hors de la sélection et des groupes À CHAQUE IMAGE, avant que leur numéro
  // ne serve à un nouveau régiment
  if (state) {
    for (const i of selected) if (!state.regById[i]) selected.delete(i);
    if (me !== null && groups.prune((i) => (i >= wk.WID ? liveWorker(i - wk.WID) : state.regById[i]?.owner === me))) { saveGroups(); updateGroups(); }
  }
  pruneCrew();
  if (held(binds, 'camLeft', pressed)) cam.x += step;
  if (held(binds, 'camRight', pressed)) cam.x -= step;
  if (held(binds, 'camUp', pressed)) cam.y += step;
  if (held(binds, 'camDown', pressed)) cam.y -= step;
  mouseLock.tick(performance.now());
  const [top, bottom] = bars();
  if (camOpts.edge && menuEl.hidden && !pan && !miniDrag) {
    const [dx, dy] = edgeDir(mouse.x, mouse.y, app.screen.width, app.screen.height);
    const edgeStep = (EDGE_SPEED * camOpts.speed * ticker.deltaMS) / 1000;
    cam.x -= dx * edgeStep;
    cam.y -= dy * edgeStep;
  }
  if (info) clampCamera(cam, app.screen.width, app.screen.height, top, bottom, info.w, info.h);
  if (placing && !crew.size) stopPlacing();                       // plus d'ouvrier choisi : rien à poser
  alertTick(now);
  minimap.draw(now, state, me, viewRect(cam, app.screen.width, app.screen.height, top, bottom), 120, pings);
  world.position.set(cam.x, cam.y);
  world.scale.set(cam.z);
  const dtDay = Math.min(0.1, ticker.deltaMS / 1000);
  drawDay(now, dtDay);
  placeIncoming();
  nature.update(now / 1000, dtDay, view(), cam.z, state, game?.nests?.length ? [...buildings, ...game.nests] : buildings,
    info?.pos_scale || 8, darkness(dayTime.t ?? 0.25));
  updateHud(now);
  updateSpellbar(now);
  updateTaiko(now);
  drawBox();
  if (!playback) return;

  const alpha = playback.update(now / 1000);
  updateDeaths(now / 1000);
  attackKinds.fill(0);
  mineMask.fill(0);
  attackX = 0;
  attackN = 0;
  updateShots(now / 1000, alpha);
  const t = now / 1000;
  applyHits(pendingHits, t, () => unitGrid.build(state.alive, state.x, state.y, state.alive.length, 1 / (info.pos_scale || 8),
    info.w, info.h), state.kind, hitUntil);
  for (let i = pendingBooms.length - 1; i >= 0; i--) {
    const b = pendingBooms[i];
    if (b.at > t) continue;
    sound.explosion(b.big, panOf(b.x, view()), nearness());
    pendingBooms[i] = pendingBooms[pendingBooms.length - 1];
    pendingBooms.pop();
  }
  flushHeroFx(now);
  updateFury(t);
  drawMarks(t, alpha);
  const scale = 1 / (info.pos_scale || 8);
  const { alive, x, y, px, py, kind, flags } = state;
  const v = view();
  let fighters = 0;
  let fightX = 0;
  tideMarks.prune(t, alive);
  vampires.prune(t, alive, kind);
  markTide(t);                                                      // avant l'effacement : positions des héros à l'image d'avant
  const heat = tideFx.heat(t, heroAt);
  if (lamps.on) lamps.begin(dayTime.t ?? 0.25, t, viewRect(cam, app.screen.width, app.screen.height), lightsNow(t, alpha));
  heroAt.fill(null);
  for (const s of drakeShadows) s.visible = false;
  drakeFx.prune(t);
  drakeMarks.prune(t, alive);
  basileFx.prune(t);
  paladinFx.prune(t);
  taikoFx.prune(t);
  tideFx.prune(t);
  tideFx.grow([0, 1, 2, 3].map((o) => ({ hero: heroPicks[o], power: heroInfo(o)?.power })), dtDay);
  for (const [id, secs] of basileFx.freezes(t)) frozen.add(id, t, secs);
  boutefeuFx.prune(t);
  frozen.prune(t, alive);
  lassos.prune(t, alive);
  colossusAt.length = 0;
  wormsAt.length = 0;
  lichAt.clear();
  dragonsAt.length = 0;
  champAt.length = 0;
  mobAt.length = 0;
  for (let id = 0; id < sprites.length; id++) {
    const s = sprites[id];
    if (!alive[id]) {
      if (s.visible) s.visible = false;
      continue;
    }
    const rebel = isRebel(kind[id]);
    const vamp = !rebel && (kind[id] & VAMPIRE) > 0;
    const k = kind[id] & KIND_MASK;
    const fl = flags[id];
    const owner = (fl >> 5) & 3;
    // Pose de lancer : le héros qui joue du tambour (Taiko) ou lance dés / cartes (Gambler) fait son geste d'attaque
    const chop = k === HERO && heroPicks[owner] === 'helior' ? tideFx.swing(owner, t) : null;   // coup de hache d'Excanor
    const anim = chop ? ANIM.ATTACK : k === HERO && heroPicks[owner] === 'helior' && ((fl >> 3) & 3) === ANIM.ATTACK ? ANIM.IDLE
      : k === HERO && (taikoFx.playing(owner, t) || dice.rolling(owner, now) || gamblerFx.some((g) => g.owner === owner && now - g.t0 < 400)) ? ANIM.ATTACK : (fl >> 3) & 3;
    s.visible = true;
    s.x = (px[id] + (x[id] - px[id]) * alpha) * scale;
    s.y = (py[id] + (y[id] - py[id]) * alpha) * scale;
    if (k !== HERO) for (const h of heat) {                            // mirage : l'air chaud fait onduler les silhouettes
      if (Math.hypot(s.x - h.x, s.y - h.y) < h.r) { s.x += Math.sin(t * 9 + s.y * 0.16) * 3; break; }
    }
    if (k === NEST || k === lich.PHYLACTERY) { s.visible = false; continue; }                   // dessiné à part (drawNests)
    if (k === COLOSSUS) { placeColossus(s, id, fl & 7, anim, t); lampLit(s); continue; }
    if (k === ash.DRAGON) { placeAshDragon(s, id, fl & 7, anim, t); lampLit(s); continue; }
    if (k === lich.LICH) { placeLich(s, id, fl & 7, anim, t); lampLit(s); continue; }
    if (k === WORM) { placeWorm(s, id, fl & 7, anim, t); lampLit(s); continue; }
    if (k === HERO && heroPicks[owner] === 'drake') { placeDrake(s, owner, fl & 7, anim, t, hitUntil[id] > t); lampLit(s); continue; }
    // Pas de rotation : l'image de la direction la plus proche (8 directions). Animation décalée par unité
    // pour éviter que toute la horde marche au pas ; les volants battent des ailes en permanence.
    const a = k === 7 && anim === ANIM.IDLE ? ANIM.WALK : anim;
    const work = WORKER_KINDS.has(k);                                // « déroute » d'un ouvrier = il porte de l'or
    const fps = a === ANIM.ROUT ? (work ? 8 : 12) : a === ANIM.ATTACK ? 7 : a === ANIM.IDLE ? 2 : 8;
    s.texture = textures[frameIndex(k === HERO ? heroSprite(heroPicks[owner]) : k, owner, chop ? chop.d8 : fl & 7, a, chop ? chop.col : (frozen.has(id) || lassos.has(id) ? 0 : t * fps) + id * 0.37)];
    if (owner === me && !rebel && !MONSTER_KINDS.has(k)) mineMask[k] = 1;
    if (a === ANIM.ATTACK && !work && !RANGED.has(k) && inView(s.x, s.y, v)) {
      if (rebel || MONSTER_KINDS.has(k)) { fighters++; fightX += s.x; }                 // mêlée des monstres : fond sonore
      else { attackKinds[k]++; attackX += s.x; attackN++; }                    // troupes : signature de leur type
    }
    const lead = (champs.map.size || champs.gone.size) && isFoe(kind[id]) ? champs.get(id, state.tick) : null;                    // champion : plus gros, teinté
    s.scale.set(KIND_SCALE[k] * (lead ? champ.scaleOf(k) : 1) * (k === HERO ? basileFx.scale(owner, t) * tideFx.scale(owner) : 1));
    const own = vamp ? VAMP_TINT : rebel ? REBEL_TINT : (k === HERO ? basileFx.heroTint(owner, t) : 0) || drakeMarks.tint(id) || tideMarks.tint(id) || fury.tint(id) || (lead && champ.LOOK[lead.trait].tint) || (KIND_TINT[k] ?? 0xffffff);
    const seenAs = hitUntil[id] > t ? HIT_TINT : lamps.on ? lamps.tint(own, s.x, s.y) : own;
    if (s.shown !== seenAs) s.tint = s.shown = seenAs;                 // (changer la teinte d'un Sprite coûte cher : 4 500 fois par image)
    if (s.anchor.y !== ANCHOR_Y) s.anchor.set(0.5, ANCHOR_Y);          // ce numéro était celui d'un Drake
    s.alpha = anim === ANIM.ROUT && !work ? 0.75 : k === HERO ? tideFx.alpha(owner, t) : vamp ? vampires.alpha(id, t) : k === SPECTRE ? ghostAlpha(id, t, anim === 2) : 1;
    if (vamp) vampires.see(id, t);
    if ((k === BOAR || k === SWAMP || k === SAPPER || k === PROWLER || k === SPECTRE) && !vamp) mobAt.push([id, k, s.x, s.y, s.height * 0.8, s.y]);
    if (k === PROWLER) s.y -= raiders.lift(id, t);
    if (lead) champAt.push({ c: lead, x: s.x, y: s.y, h: s.height * (k === 14 ? 0.45 : 0.6) });
    if (rebel) rebelsAt.push(s.x, s.y + 1);
    if (k === 7 && s.parent !== flyLayer) flyLayer.addChild(s);
    else if (k !== 7 && s.parent !== unitsLayer) unitsLayer.addChild(s);
    const roll = k === HERO && heroPicks[owner] === 'boutefeu' ? boutefeuFx.roll(owner, t) : null;
    if (roll) {                                                        // Boutefeu roulé en boule
      s.texture = bitTex[owner][roll.col];
      s.position.set(roll.x, roll.y - 14);
      s.scale.set(2.3);
      s.anchor.set(0.5);
    }
    if (k === HERO) heroAt[owner] = roll ? [roll.x, roll.y] : [s.x, s.y];
  }
  if (lamps.on) lamps.end(cam, sprites, noShadow);
  air.update(cam, t, viewRect(cam, app.screen.width, app.screen.height), dayTime.t ?? 0.25, { live: nature.animated, halo: gfx.halo, extra: smokesNow(t),
    nests: (game?.nests ?? []).map((n) => ({ x: n.x, y: n.y, r: 300, a: 0.9 })), fxs: vfxList, light: (c) => c });
  lamps.shock(world, gfx.waves ? vfxList.map((f) => fxWave(f, t)).filter(Boolean) : [], cam);
  drawDrake(t);
  drawBoutefeu(t);
  basileLayer.draw(t, heroAt, cam.z);
  tideLayer.draw(t, heroAt, cam.z);
  taikoFx.regAt = paladinFx.regAt = (id) => {        // régiment lié ou qui entend le Chant : son emprise, à sa position affichée
    const r = state.regById[id];
    if (!r?.alive) return null;
    const at = { ...r, ...regPose(r, alpha) };
    const [x, y] = middle(at, info.spacing);
    return { pts: footprint(at, info.spacing).flat(), x, y };
  };
  paladinLayer.draw(t, heroAt, cam.z);
  taikoFx.me = me;
  taikoFx.beat = taiko.stage(now);
  taikoLayer.draw(t, heroAt, cam.z);
  drawSteppes(t, alpha, v);
  drawElves(t, v);
  for (const id of new Set([...tideMarks.weak.keys(), ...tideMarks.bleed.keys()])) {
    const s = sprites[id];
    if (s?.visible && inView(s.x, s.y, v)) drawBasile(tideLayer.air, tideMarks.shapes(id, s.x, s.y, t), cam.z);
  }
  for (const id of vampires.born.keys()) {
    const s = sprites[id];
    if (!s?.visible || !inView(s.x, s.y, v)) continue;
    const size = Math.max(0.7, s.height / 40);
    drawBasile(tideLayer.ground, vampires.ground(id, s.x, s.y, t, size), cam.z);
    drawBasile(tideLayer.air, vampires.air(id, s.x, s.y, t, size), cam.z);
  }
  drawBasile(tideLayer.air, vampires.ashes(t), cam.z);
  drawHalos(t, alpha);
  drawSteam(t, alpha);
  for (let i = 0; i < rebelsAt.length; i += 2) {
    halos.ellipse(rebelsAt[i], rebelsAt[i + 1], Math.max(8, 4 / cam.z), Math.max(4, 2 / cam.z)).stroke({ width: 1.6 / cam.z, color: '#ef4444', alpha: 0.9 });
  }
  rebelsAt.length = 0;
  drawHeroBars();
  drawSpells(now);
  drawGambler(now);
  sound.battle(fighters, fighters ? panOf(fightX / fighters, v) : 0, nearness());
  if (attackN) sound.attacks(attackKinds, me === null ? null : mineKinds, panOf(attackX / attackN, v), nearness());
}
app.ticker.add((ticker) => { try { frame(ticker); } catch (e) { frameFailed(e); } });

// --- Héros Drake (heroes/drakefx.js) : un dragon large comme un régiment, dessiné au-dessus des troupes avec son ombre
function startDrakeFx(msg, t) {
  drakeFx.add(msg, t);
  if (msg.spell === 'drake_land') {
    vfx.spawn(vfxList, 'anim', msg.x, msg.y, t, { anim: 'cdx/quake', size: msg.r * 2.2, delay: DRAKE_DELAY });
    pendingBooms.push({ at: t + DRAKE_DELAY, x: msg.x, big: true });
  } else if (msg.spell === 'drake_meteor') {
    vfx.spawn(vfxList, 'anim', msg.x, msg.y, t, { anim: 'cdx/fireball', size: msg.r * 2.2, delay: DRAKE_DELAY + msg.delay });
  } else if (msg.spell === 'drake_cry' && state && info) {
    unitGrid.build(state.alive, state.x, state.y, state.alive.length, 1 / (info.pos_scale || 8), info.w, info.h)
      .query(msg.x, msg.y, msg.r, (id) => { if (isFoe(state.kind[id])) drakeMarks.add(id, t, msg.dur, msg.ember); });
  }
}
/** Coups et marques d'Excanor et de Dracula, quand l'image affichée a rattrapé le serveur (tidefx.js due). */
function markTide(t) {
  const due = tideFx.due(t, heroAt);
  if (!due.length || !state || !info) return;
  const scale = 1 / (info.pos_scale || 8);
  unitGrid.build(state.alive, state.x, state.y, state.alive.length, scale, info.w, info.h);
  for (const m of due) {
    unitGrid.query(m.x, m.y, m.r, (id) => {
      if (!isFoe(state.kind[id])) return;
      if (m.half !== undefined) {                                     // cône : écart à l'axe
        const d = Math.atan2(state.y[id] * scale - m.y, state.x[id] * scale - m.x) - m.ang;
        if (Math.abs(Math.atan2(Math.sin(d), Math.cos(d))) > m.half) return;
      }
      if (m.hit && hitUntil[id] < t + 0.16) hitUntil[id] = t + 0.16;
      tideMarks.add(id, t, m);
    });
  }
}
function placeDrake(s, owner, d8, anim, t, hit) {
  const fly = drakeFx.flight(owner, t);
  const x = fly ? fly.x : s.x;
  const y = fly ? fly.y : s.y;
  const alt = fly ? fly.alt : ALTITUDE + 3 * Math.sin(t * 3 + owner);
  const [col, row] = drakeFx.frame(owner, d8, t, anim === ANIM.ATTACK);
  const tex = drakeTex[owner][row][col];
  const big = DRAKE_SCALE * (1 + (alt - ALTITUDE) / 900);             // plus haut = un peu plus près de nous
  if (s.anchor.y !== 0.5) s.anchor.set(0.5);
  if (s.parent !== flyLayer) flyLayer.addChild(s);
  s.texture = tex;
  s.position.set(x, y - alt);
  s.scale.set(big);
  s.tint = hit ? HIT_TINT : 0xffffff;
  s.alpha = 1;
  const sh = drakeShadows[owner];
  sh.visible = true;
  sh.texture = tex;
  sh.tint = 0x000000;
  sh.alpha = 0.3 - 0.1 * Math.min(1, alt / 170);
  sh.position.set(x + alt * 0.15, y + 6);
  sh.scale.set(DRAKE_SCALE * 0.95, DRAKE_SCALE * 0.8);
  heroAt[owner] = [x, y];
}
/** Formes simples rendues par les modules d'effets des héros (drakefx.js, boutefeufx.js). */
function drawShapes(g, list) {
  for (const p of list) {
    if (p.k === 'rect') g.rect(p.x, p.y, p.w, p.h).fill({ color: p.color, alpha: p.a });
    else if (p.k === 'blob') g.poly(blob(p.x, p.y, p.r)).fill({ color: p.color, alpha: p.a });
    else if (p.k === 'disc') g.circle(p.x, p.y, p.r).fill({ color: p.color, alpha: p.a });
    else {
      g.circle(p.x, p.y, p.r);
      if (p.fill) g.fill({ color: p.color, alpha: p.fill * p.a });
      g.stroke({ width: p.w / cam.z, color: p.color, alpha: p.a });
    }
  }
}
// --- Héros Boutefeu (heroes/boutefeufx.js) : après drawDrake, qui vide les deux calques de formes
function startBoutefeuFx(msg, t) {
  boutefeuFx.add(msg, t);
  const at = t + BOUTEFEU_DELAY;
  if (msg.spell === 'boutefeu_blast') {
    const [r, d, l, u] = msg.arms;                                     // les monstres des deux bras clignotent
    for (let k = -l; k <= r; k += msg.w) pendingHits.push({ at, x: msg.x + k, y: msg.y, r: msg.w, monsters: true });
    for (let k = -u; k <= d; k += msg.w) pendingHits.push({ at, x: msg.x, y: msg.y + k, r: msg.w, monsters: true });
  } else if (msg.spell === 'boutefeu_boom') {
    pendingHits.push({ at, x: msg.x, y: msg.y, r: msg.r, monsters: true });
    pendingBooms.push({ at, x: msg.x, big: true });
  } else if (msg.spell === 'boutefeu_ice') {
    vfx.spawn(vfxList, 'anim', msg.x, msg.y, t, { anim: 'px/explosion-frost-48', size: msg.r * 2, delay: BOUTEFEU_DELAY });
    if (state && info) {
      unitGrid.build(state.alive, state.x, state.y, state.alive.length, 1 / (info.pos_scale || 8), info.w, info.h)
        .query(msg.x, msg.y, msg.r, (id) => { if (isFoe(state.kind[id]) && !BOSS_KINDS.has(state.kind[id])) frozen.add(id, t, msg.dur + BOUTEFEU_DELAY); });
    }
  }
}
/** Image n° `i` d'un calque, créée au besoin (les images en trop sont cachées par hideFrom). */
function poolSprite(layer, i) {
  const s = layer.children[i] ?? layer.addChild(new Sprite());
  s.visible = true;
  return s;
}
function hideFrom(layer, n) { for (let i = n; i < layer.children.length; i++) layer.children[i].visible = false; }
function drawBoutefeu(t) {
  if (boutefeuFx.list.length) {
    drawShapes(drakeGround, boutefeuFx.ground(t));
    drawShapes(drakeAir, boutefeuFx.air(t));
  }
  let n = 0;
  for (const p of boutefeuFx.props(t)) {
    const s = poolSprite(bitLayer, n++);
    s.texture = bitTex[p.owner][p.col];
    s.anchor.set(0.5, 0.7);
    s.position.set(p.x, p.y);
    s.scale.set(p.size / BIT_CELL);
  }
  hideFrom(bitLayer, n);
  n = 0;
  for (const id of frozen.until.keys()) {
    const u = sprites[id];
    if (!u?.visible) continue;
    const s = poolSprite(iceLayer, n++);
    s.texture = bitTex[0][ICE_COL];
    s.anchor.set(0.5);
    s.position.set(u.x, u.y);
    const k = state.kind[id] & KIND_MASK;
    s.scale.set(KIND_SCALE[k] * (k > 12 ? 0.6 : 0.8));
  }
  hideFrom(iceLayer, n);
}
/** Effets du Taiko : dessinés par taikofx.js ; ici, les monstres touchés qui clignotent. */
function startTaikoFx(msg, t) {
  taikoFx.add(msg, t);
  if (msg.spell === 'taiko_wave' && msg.n) {
    for (const k of [0.2, 0.5, 0.8]) pendingHits.push({ at: t + 0.3 * k, x: msg.from[0] + (msg.x - msg.from[0]) * k, y: msg.from[1] + (msg.y - msg.from[1]) * k, r: msg.r, monsters: true });
  } else if (msg.spell === 'taiko_loot') floatTexts.push({ text: `+${msg.bonus} % d’or`, color: '#facc15', x: msg.x, y: msg.y - msg.r * 0.5, t0: performance.now() });
  else if (msg.spell === 'taiko_beat' || msg.spell === 'taiko_blast') pendingHits.push({ at: t + 0.1, x: msg.x, y: msg.y, r: msg.r, monsters: true });
}
function stopTaiko() { taiko.reset(); taikoFx.clear(); sound.taikoStop(); }
/** Effets du Paladin : dessinés par paladinfx.js ; ici, ce qui touche le reste (monstres qui clignotent, textes). */
function startPaladinFx(msg, t) {
  paladinFx.add(msg, t);
  if (msg.spell === 'paladin_shove') {
    const at = t + DRAKE_DELAY;
    const mid = (k) => [msg.from[0] + (msg.x - msg.from[0]) * k, msg.from[1] + (msg.y - msg.from[1]) * k];
    for (const [k, r] of [[0.35, 0.35], [0.8, 0.45]]) pendingHits.push({ at, x: mid(k)[0], y: mid(k)[1], r: msg.r * r, monsters: true });
    for (const [x, y] of msg.hops) pendingHits.push({ at: at + 0.2, x, y, r: 12, monsters: true });
  }
  if (msg.spell === 'paladin_unlink') {
    const say = unlinkText(msg);
    if (say) floatTexts.push({ ...say, x: msg.x, y: msg.y, t0: performance.now() });
  }
}
// Clans des steppes (factions/steppes.js) : poussière de l'élan, monstres appâtés ou ralentis, cordes. Après
// tideLayer.draw, qui vide ces deux calques
function drawSteppes(t, alpha, v) {
  const mom = info.gauges?.findIndex((g) => g.id === 'momentum') ?? -1;
  for (const [id, [value, n]] of Object.entries(game?.gauges ?? {})) {
    const r = n === mom ? state.regById[id] : null;
    if (!r || !r.alive || r.state !== REG_STATE.LINE || !inView(r.cx, r.cy, v)) continue;
    const p = regPose(r, alpha);
    const width = extent(r.form, r.files, r.alive, gapOf(r.kind, info.spacing)).width;
    drawBasile(tideLayer.ground, dust(r.id, p.cx, p.cy, (r.cx - r.pcx) * 10, (r.cy - r.pcy) * 10, value, width, t), cam.z);
  }
  for (const kind of ['barbed', 'baited']) {
    for (const id of game?.[kind] ?? []) {
      const s = sprites[id];
      if (s?.visible && MONSTER_KINDS.has(state.kind[id]) && inView(s.x, s.y, v)) drawBasile(tideLayer.air, markShapes(kind, s.x, s.y, t), cam.z);
    }
  }
  if (lassos.held.size) {
    drawBasile(tideLayer.air, lassos.shapes(t, (id) => (sprites[id]?.visible ? [sprites[id].x, sprites[id].y] : null),
      (id) => { const r = state.regById[id]; if (!r?.alive) return null; const p = regPose(r, alpha); return [p.cx, p.cy]; }), cam.z);
  }
}
function drawDrake(t) {
  drakeGround.clear();
  drakeAir.clear();
  if (drakeFx.list.length && t - drakeBurnAt > 0.35) {                // les monstres dans le feu clignotent
    drakeBurnAt = t;
    for (const b of drakeFx.burning(t)) pendingHits.push({ at: t, ...b, monsters: true });
  }
  if (drakeFx.list.length) {
    drawShapes(drakeGround, drakeFx.ground(t));
    drawShapes(drakeAir, drakeFx.air(t));
  }
  for (const id of drakeMarks.fire.keys()) {                          // monstres enflammés par le cri
    const s = sprites[id];
    if (s?.visible) for (const p of flame(s.x, s.y + 2, t, (id * 0.37) % 1, 0.8, 0.8)) drakeAir.rect(p.x, p.y, p.w, p.h).fill({ color: p.color, alpha: p.a });
  }
}

// Héros : position affichée (interpolée) de chacun, relevée dans la boucle des sprites ; barre de vie au-dessus de
// la tête (taille constante à l'écran, comme les drapeaux), lue dans game.heroes ; cercle blanc si je l'ai choisi.
// SIGLE de régiment (étape « icônes », docs/HEROES_DESIGN.md § 10) : pastille à la couleur du commandant plantée au-dessus
// du drapeau, de taille CONSTANTE à l'écran (lisible de loin), avec la silhouette du type (épée, lance, arc, étoile,
// chevrons de cavalerie, bouclier, hache, arquebuse ; losange = régiment mixte).
// Étiquette sous le drapeau (taille constante à l'écran, `s` = 1 / zoom) : effectif restant écrit à gauche, jauges
// d'effectif (bleu) et de moral (vert -> rouge) l'une sur l'autre, flèches de tendance du moral à droite (1 à 3 ▲ / ▼).
// Grande, OPAQUE et identique pour tous les régiments (lisible de loin) ; les miens ont un liseré blanc.
const BADGE_W = 54;       // px d'écran
const BADGE_BAR = 6;      // hauteur de chaque jauge (px d'écran)
function drawBadge(r, fx, fy, s0, mine, now) {
  const s = s0 * Math.min(1, Math.max(0.65, 0.55 + 0.6 * cam.z));   // très dézoomé : un peu plus petite (chevauchements)
  const w = BADGE_W * s;
  const bh = BADGE_BAR * s;
  const x0 = fx - w / 2;
  const y0 = fy + 4 * s;
  const d = cardData(r, regCap(r), moraleTrend.level(r, now));
  const revolt = game?.revolt?.[r.id];                      // Empire : va passer à l'ennemi (cadre rouge qui clignote)
  const steady = game?.steady?.[r.id];                      // Répression : ne peut pas se débander (cadre doré)
  const shaky = waverView(game?.waver?.[r.id], info.waver?.secs, now);
  if (r.owner === me && game?.setup?.[r.id]) mapText(`en place dans ${game.setup[r.id]} s`, fx, y0 + 34 * s, '#f0dc8c');   // mortiers
  if (shaky) {                                             // chancelant : décompte, et cercle où un héros le sauve
    marks.rect(x0 - 6 * s, y0 - 6 * s, w + 12 * s, 2 * bh + 13 * s).fill(shaky.on ? '#f97316' : '#7c2d12');
    marks.circle(r.cx, r.cy, mine?.hero?.mech?.rescue_r ?? info.waver.hero_r).stroke({ width: 2.5 / cam.z, color: '#fb923c', alpha: shaky.on ? 0.95 : 0.55 });
    mapText(`CHANCELLE ${shaky.secs}`, fx, fy - 30 * s, '#fdba74');
  }
  if (revolt) {
    if (Math.floor(now / 160) % 2) marks.rect(x0 - 7 * s, y0 - 7 * s, w + 14 * s, 3 * bh + 17 * s).fill('#dc2626');
    mapText(`RÉVOLTE ${Math.ceil(revolt)}`, fx, fy - 30 * s, '#ff6b6b');
  }
  marks.rect(x0 - 2 * s, y0 - 2 * s, w + 4 * s, 2 * bh + 5 * s).fill('#111111')
    .stroke({ width: (steady ? 3 : 1.5) * s, color: steady ? '#fcd34d' : mine ? '#ffffff' : '#3a3a3a' });
  marks.rect(x0, y0, w, bh).fill('#1e293b');
  marks.rect(x0, y0, w * d.strength, bh).fill('#60a5fa');
  marks.rect(x0, y0 + bh + s, w, bh).fill('#2a1d12');
  marks.rect(x0, y0 + bh + s, w * d.morale / 100, bh).fill(d.moraleColor);
  const gauge = gaugeOf(r);
  if (gauge) {                                             // jauge de faction : ses cases sous le moral
    const y1 = y0 + 2 * bh + 3 * s;
    const cw = (w - (gauge.fill.length - 1) * s) / gauge.fill.length;
    const trip = mod.supplyView(game, r.id)?.step;
    marks.rect(x0 - 2 * s, y1 - s, w + 4 * s, bh + 3 * s).fill(gauge.low && now % 600 < 300 ? '#ef4444' : '#111111');
    if (trip) for (const [cx, cy, cw2, ch, c] of mod.crateRects(x0 + w + 12 * s, y1 + bh + s, s)) marks.rect(cx, cy, cw2, ch).fill(c);   // en ravitaillement
    gauge.fill.forEach((f, i) => {
      const cx = x0 + i * (cw + s);
      marks.rect(cx, y1, cw, bh).fill('#2a2622');
      if (f > 0) marks.rect(cx, y1, cw * f, bh).fill({ color: gauge.colors[i], alpha: f < 1 ? 0.55 : 1 });
    });
  }
  const frame = gauge && FURY_FRAME[game?.fury?.[r.id] ?? 0];             // tambour, hurlement, roulement : cadre de la jauge
  if (frame) marks.rect(x0 - 2 * s, y0 + 2 * bh + 2 * s, w + 4 * s, bh + 3 * s).stroke({ width: 1.5 * s, color: frame });
  const lvl = game?.levels?.[r.id]?.[0] ?? 1;               // niveau : un galon doré par niveau gagné, au-dessus des jauges
  for (let i = 0; i < lvl - 1; i++) {
    const gx = fx + (i - (lvl - 2) / 2) * 11 * s;
    const gy = y0 - 5 * s;
    marks.poly([gx - 5 * s, gy, gx, gy - 5 * s, gx + 5 * s, gy, gx + 5 * s, gy - 4 * s, gx, gy - 9 * s, gx - 5 * s, gy - 4 * s])
      .fill('#fcd34d').stroke({ width: 1.2 * s, color: '#111111' });
  }
  const n = Math.min(TREND_STEPS.length, d.arrows.length);
  const up = d.dir === 'up';
  for (let i = 0; i < n; i++) {
    const ax = fx + w / 2 + (9 + 11 * i) * s;
    const ay = y0 + bh + s / 2;
    const tip = up ? ay - 7 * s : ay + 7 * s;
    const base = up ? ay + 4 * s : ay - 4 * s;
    marks.poly([ax - 5 * s, base, ax + 5 * s, base, ax, tip])
      .fill(up ? '#4ade80' : '#ef4444').stroke({ width: 1.5 * s, color: '#111111' });
  }
  const lbl = regText(r.id);
  const txt = String(d.count);
  if (lbl.text !== txt) lbl.text = txt;
  lbl.visible = true;
  lbl.alpha = 1;
  lbl.scale.set(s);
  lbl.position.set(x0 - 5 * s, y0 + bh + s / 2);
}

function drawSigil(g, x, y, s, kind, color, edge) {
  const R = 11 * s;
  const lw = 1.8 * s;
  const white = '#ffffff';
  const line = (...pts) => {
    g.moveTo(pts[0] * s + x, pts[1] * s + y);
    for (let i = 2; i < pts.length; i += 2) g.lineTo(pts[i] * s + x, pts[i + 1] * s + y);
    g.stroke({ width: lw, color: white, cap: 'round', join: 'round' });
  };
  const shape = (...pts) => g.poly(pts.map((v, i) => v * s + (i % 2 ? y : x))).fill(white);
  g.circle(x, y, R).fill({ color: '#14110c', alpha: 0.88 }).stroke({ width: 2.6 * s, color });
  if (edge) g.circle(x, y, R + 2 * s).stroke({ width: 1.2 * s, color: edge });
  switch (kind) {
    case 0: line(0, -7, 0, 5); line(-4, 1, 4, 1); break;                                 // épée
    case 1: line(-5, 6, 4, -4); shape(2, -7, 7, -7, 6, -2); break;                      // lance
    case 2: g.moveTo(x - 3 * s, y - 7 * s).quadraticCurveTo(x + 7 * s, y, x - 3 * s, y + 7 * s)
      .stroke({ width: lw, color: white, cap: 'round' }); line(-3, -7, -3, 7); line(-6, 0, 5, 0); break;   // arc et flèche
    case 3: shape(0, -8, 2, -2, 8, 0, 2, 2, 0, 8, -2, 2, -8, 0, -2, -2); break;          // mage : étoile
    case 8: line(-5, -1, 0, -6, 5, -1); line(-5, 5, 0, 0, 5, 5); break;                  // cavalerie : chevrons
    case 9: shape(-5, -6, 5, -6, 5, 1, 0, 7, -5, 1); break;                              // gardien : bouclier
    case 10: line(-3, 7, 3, -7); shape(2, -7, 8, -4, 3, 0); break;                       // hache
    case 11: line(-7, 1, 6, -3); line(-7, 1, -4, 6); break;                              // arquebuse
    default: line(0, -7, 6, 0, 0, 7, -6, 0, 0, -7);                                      // mixte : losange
  }
}

// Halos par soldat : les régiments dont une compétence est en cours (game.buffs, public) ; chaque soldat (même
// commandant et même type, dans l'emprise du régiment) porte sa petite lueur. Une seule passe sur les unités, seulement
// quand un effet est en cours.
function drawHalos(t, alpha) {
  halos.clear();
  if (!state || !info) return;
  const buffs = game?.buffs || {};
  // un élément par régiment concerné : { reg (position interpolée), looks: [{ style, boost }] } ; un soldat prend tous les
  // styles du PREMIER régiment dont il est dans l'emprise (compétence, régénération, choisi)
  const byReg = new Map();
  const add = (reg, style, boost) => {
    let e = byReg.get(reg.id);
    if (!e) byReg.set(reg.id, e = { reg: { ...reg, ...regPose(reg, alpha) }, looks: [] });
    e.looks.push({ style, boost });
  };
  for (const id of Object.keys(buffs)) {
    const reg = state.regById[id];
    if (!reg || reg.state !== REG_STATE.LINE) continue;
    const boost = Math.max(0, 1 - (t - (buffStart[id] ?? 0)) / 0.8);
    for (const style of buffStyles(buffs[id])) add(reg, style, style.shape === 'heal' ? 0 : boost);
  }
  for (const id of Object.keys(game?.bone || {})) {
    const reg = state.regById[id];
    if (reg?.state === REG_STATE.LINE) add(reg, BONE_STYLE, 0);
  }
  for (const id of selected) {
    const reg = state.regById[id];
    if (reg && !reg.hero && reg.alive && reg.state === REG_STATE.LINE) add(reg, SELECT_STYLE, 0);
  }
  if (!byReg.size) return;
  const list = [...byReg.values()];
  const sp = info.spacing;
  const z = cam.z;
  const scale = 1 / (info.pos_scale || 8);
  const { alive, x, y, px, py, kind, flags } = state;
  const rr = 1.6 / z;
  for (let id = 0; id < sprites.length; id++) {
    if (!alive[id] || kind[id] & VAMPIRE) continue;                 // un vampire traverse les rangs sans en être
    const owner = (flags[id] >> 5) & 3;
    for (const h of list) {
      if (h.reg.owner !== owner || !mod.memberOf(info, h.reg.kind, kind[id])) continue;
      const ux = (px[id] + (x[id] - px[id]) * alpha) * scale;
      const uy = (py[id] + (y[id] - py[id]) * alpha) * scale - 3;
      if (!inFormation(h.reg, sp, ux, uy)) continue;
      for (const { style, boost } of h.looks) for (const p of haloPrims(style, ux, uy, t, id, z, boost)) {
        if (p.k === 'sel') halos.ellipse(p.x, p.y, p.r, p.r * 0.5).stroke({ width: rr * 0.9, color: '#ffffff', alpha: p.a });
        else if (p.k === 'plus') halos.rect(p.x - p.r, p.y - p.r * 0.3, p.r * 2, p.r * 0.6).rect(p.x - p.r * 0.3, p.y - p.r, p.r * 0.6, p.r * 2)
          .fill({ color: style.color, alpha: p.a });
        else if (p.k === 'disc') halos.circle(p.x, p.y, p.r).fill({ color: style.color, alpha: p.a });
        else if (p.k === 'ring') halos.circle(p.x, p.y, p.r).stroke({ width: rr, color: style.color, alpha: p.a });
        else if (p.k === 'dot') halos.circle(p.x, p.y, p.r).fill({ color: '#ffffff', alpha: p.a });
        else halos.moveTo(p.x, p.y).lineTo(p.x - p.dx * Math.cos(h.reg.face), p.y - p.dx * Math.sin(h.reg.face))
          .stroke({ width: rr, color: style.color, alpha: p.a });
      }
      break;
    }
  }
}

// --- Fureur des orcs (factions/orcs.js) : soldats qui rougissent, vapeur, battement des tambours
const fury = new FuryLook();
let furyRegs = [];                // [{ reg, cran }] : régiments orques en ligne, refaite à chaque image (64 au plus)
const drumBeat = {};              // tambours qui roulent : dernier coup entendu
function updateFury(t) {
  furyRegs = [];
  if (game?.gauges && state && info) {
    for (const reg of state.regs) {
      const f = reg.state === REG_STATE.LINE && reg.alive ? furyOf(reg.id, game.gauges, info.gauges) : null;
      if (f) furyRegs.push({ reg, cran: f.cran });
    }
  }
  if (state && info) fury.assign(t, state, furyRegs, info.spacing, 1 / (info.pos_scale || 8));
}
function drawSteam(t, alpha) {
  const v = view();
  for (const { reg, cran } of furyRegs) {
    if (cran < 2 || !inView(reg.cx, reg.cy, v)) continue;
    for (const p of steam({ ...reg, ...regPose(reg, alpha) }, info.spacing, cran, t, cam.z)) fx.circle(p.x, p.y, p.r).fill({ color: p.color, alpha: p.a });
  }
}
function drawDrums(t, z) {
  for (const { reg } of furyRegs) {
    if (reg.kind !== info.fury?.drummer) continue;
    const rolling = (game.buffs?.[reg.id] ?? null) !== null;
    const [x, y] = middle(reg, info.spacing);
    const b = beat(t, rolling, info.fury.drum_r, reg.id);
    groundFx.circle(x, y, b.r).stroke({ width: Math.max(3, 2 / z), color: rolling ? 0xef4444 : 0xd6a45a, alpha: b.a });
    if (selected.has(reg.id)) groundFx.circle(reg.cx, reg.cy, info.fury.drum_r).stroke({ width: 2 / z, color: 0xd6a45a, alpha: 0.7 });
    if (rolling && drumBeat[reg.id] !== b.n) playCue('slam', x, y, reg.owner === me ? 0.45 : 0.25);
    drumBeat[reg.id] = b.n;
  }
}

function drawHeroBars() {
  const z = cam.z;
  for (let o = 0; o < heroAt.length; o++) {
    const p = heroAt[o];
    const h = heroInfo(o);
    const label = levelTexts[o];
    label.visible = !!(p && h && !h.dead);
    if (!label.visible) continue;
    const reg = h.reg !== null ? state.regById[h.reg] : null;
    const drake = heroPicks[o] === 'drake';
    // Choisi : anneau blanc aplati sous les pieds (comme les soldats) ; plus d'anneau de couleur permanent
    if (reg && selected.has(reg.id)) orders.ellipse(p[0], p[1] + 3, Math.max(drake ? 52 : 14, 7 / z), Math.max(drake ? 26 : 7, 3.5 / z)).stroke({ width: 2 / z, color: '#ffffff' });
    // Barre de vie grande et opaque (taille constante à l'écran) + losange à la couleur du commandant au-dessus
    const w = 64 / z;
    const bh = 9 / z;
    const top = drake ? p[1] - (drakeFx.flight(o, performance.now() / 1000)?.alt ?? ALTITUDE) - 62 - 14 / z
      : p[1] - 32 * KIND_SCALE[HERO] * basileFx.scale(o, performance.now() / 1000) * tideFx.scale(o) * ANCHOR_Y - 14 / z;
    const frac = Math.max(0, Math.min(1, h.hp / h.hp_max));
    orders.rect(p[0] - w / 2 - 2 / z, top - 2 / z, w + 4 / z, bh + 4 / z).fill(o === me ? '#ffffff' : '#111111');
    orders.rect(p[0] - w / 2, top, w, bh).fill('#2a1010');
    orders.rect(p[0] - w / 2, top, w * frac, bh).fill(hpColor(frac));
    // Mon Drake : endurance de vol sous la barre de vie, visible tant qu'elle n'est pas pleine ; clignote en fin de course
    const wing = o === me && drake ? wings(mine?.hero?.mech, (performance.now() - mineAt) / 1000) : null;
    if (wing) {
      const wy = top + bh + 5 / z;
      const wh = 7 / z;
      const blink = wing.low && performance.now() % 400 < 200;
      orders.rect(p[0] - w / 2 - 2 / z, wy - 2 / z, w + 4 / z, wh + 4 / z).fill(blink ? '#ef4444' : '#111111');
      orders.rect(p[0] - w / 2, wy, w, wh).fill('#0b2530');
      orders.rect(p[0] - w / 2, wy, w * wing.frac, wh).fill(wing.low ? '#f97316' : '#67e8f9');
    }
    // Mon Basile : réserve de dégâts du halo, sous la barre de vie
    const glow = o === me ? haloGauge(mine?.hero?.mech) : null;
    if (glow) {
      const gy = top + bh + 5 / z;
      orders.rect(p[0] - w / 2 - 2 / z, gy - 2 / z, w + 4 / z, 11 / z).fill('#111111');
      orders.rect(p[0] - w / 2, gy, w * glow.frac, 7 / z).fill(glow.low ? '#f97316' : '#e879f9');
    }
    // Mon Paladin : Ferveur, avec le seuil de bénédiction ; dorée quand le prochain sort part béni
    const zeal = o === me ? fervorView(mine?.hero?.mech) : null;
    if (zeal) {
      const gy = top + bh + 5 / z;
      orders.rect(p[0] - w / 2 - 2 / z, gy - 2 / z, w + 4 / z, 11 / z).fill(zeal.blessed ? '#fff3c4' : '#111111');
      orders.rect(p[0] - w / 2, gy, w, 7 / z).fill('#2a2008');
      orders.rect(p[0] - w / 2, gy, w * zeal.frac, 7 / z).fill(zeal.ready ? '#ffc83d' : '#a8894a');
      orders.rect(p[0] - w / 2 + w * zeal.mark - 1 / z, gy, 2 / z, 7 / z).fill('#111111');
    }
    // Mon Excanor / Dracula : puissance de l'heure, sous la barre de vie
    const might = o === me ? powerGauge(mine?.hero?.mech) : null;
    if (might) {
      const gy = top + bh + 5 / z;
      orders.rect(p[0] - w / 2 - 2 / z, gy - 2 / z, w + 4 / z, 11 / z).fill('#111111');
      orders.rect(p[0] - w / 2, gy, w * might.frac, 7 / z).fill(might.color);
    }
    const dy = top - 15 / z;
    const dr = 10 / z;
    orders.poly([p[0], dy - dr, p[0] + dr * 0.8, dy, p[0], dy + dr, p[0] - dr * 0.8, dy])
      .fill(OWNER_COLORS[o]).stroke({ width: 1.5 / z, color: o === me ? '#ffffff' : '#111111' });
    const lvl = String(h.level ?? 1);
    if (label.text !== lvl) label.text = lvl;
    label.scale.set(0.8 / z);                                // ~18 px à l'écran quel que soit le zoom
    label.position.set(p[0] - w / 2 - 5 / z, top + bh / 2);
  }
}

// --- Sorts du héros (étape H4) : lancés sans le choisir (touches Q W E R physiques ou clic sur la barre). Un sort sans
// cible part tout de suite ; un sort ciblé passe en VISÉE (cercle de portée autour du héros, zone sous la souris) :
// clic gauche = lancer, clic droit / Échap = annuler, la même touche une 2e fois = lancer sous la souris.
function myHeroAlive() {
  const h = heroInfo(me);
  return me !== null && h && !h.dead && heroAt[me];
}
function startCast(slot) {
  const hero = mine?.hero;
  const sp = hero?.spells?.[slot];
  if (!sp || !myHeroAlive()) return;
  if (sp.id === 'gambler_dice' && dice.busy(me)) {                    // un dé est en jeu : la touche le double (ou le rattrape)
    if (dice.choice(me, performance.now())) net.send({ t: 'hero_input', data: { op: DOUBLE } });
    else flashSpell(slot);
    return;
  }
  if (blocker(hero, slot, mineAt, performance.now()) || stuck(sp.id, hero.mech) || (hero.mech?.kind === 'taiko' && taiko.busy(performance.now()))) { flashSpell(slot); return; }
  if (sp.target !== 'point') { net.send(castMessage(slot, sp)); return; }
  if (aiming === slot && mouse.x >= 0) { if (castAt(slot, ...toWorld(mouse.x, mouse.y))) aiming = null; return; }
  aimAbil = null;
  aimHarass = false;
  aiming = slot;
  wallFrom = null;
}
/** Lance vers (x, y) ; false = rien d'envoyé, la visée continue (Morsure sans cible). */
function castAt(slot, x, y) {
  const sp = mine?.hero?.spells?.[slot];
  const p = heroAt[me];
  if (!sp || !p) return true;
  if (sp.id === 'dracula_bite') {
    const b = biteAt(sp, x, y);
    if (b.kind === 'none' || b.kind === 'far') { flashSpell(slot); return false; }
    net.send(b.kind === 'ally' ? castMessage(slot, sp, b.reg.cx, b.reg.cy, b.reg.id) : castMessage(slot, sp, b.x, b.y));
    return true;
  }
  if (sp.id === 'paladin_oath') {
    const b = allyAt(sp, x, y);
    if (b.kind !== 'ally') { flashSpell(slot); return false; }
    net.send(castMessage(slot, sp, b.reg.cx, b.reg.cy, b.reg.id));
    return true;
  }
  const to = AIM_DIR.has(sp.id) ? aimFar(p[0], p[1], x, y, sp.range, info) : clampToRange(p[0], p[1], x, y, sp.range);
  net.send(castMessage(slot, sp, ...to));
  return true;
}
const AIM_DIR = new Set(['basile_frost', 'dracula_bats', 'helior_slam', 'paladin_bash', 'taiko_shot']);      // sorts qui n'ont besoin que d'une direction
/** Cible de la Morsure sous la souris (la même pour l'aperçu et pour le clic). */
function biteAt(sp, x, y) {
  const scale = 1 / (info.pos_scale || 8);
  const near = (mx, my, r) => {
    for (let id = 0; id < state.alive.length; id++) {
      if (state.alive[id] && isFoe(state.kind[id]) && Math.hypot(state.x[id] * scale - mx, state.y[id] * scale - my) <= r) return true;
    }
    return false;
  };
  return biteTarget(state.regs, x, y, ...heroAt[me], sp, info.spacing, cam.z, near);
}
/** Régiment allié sous la souris (Serment du Paladin). */
const allyAt = (sp, x, y) => biteTarget(state.regs, x, y, ...heroAt[me], sp, info.spacing, cam.z, () => false);
let biteTip = false;
/** Bulle à côté de la souris pendant la visée ; `ok` = le clic fera quelque chose. */
function aimTip(text, ok) {
  const tip = document.getElementById('place-tip');
  tip.hidden = false;
  biteTip = true;
  tip.className = ok ? '' : 'bad';
  tip.textContent = text;
  tip.style.left = `${mouse.x + 16}px`;
  tip.style.top = `${mouse.y + 16}px`;
}
const whose = (reg) => `${reg.kind === MIXED ? 'Mixtes' : regName(reg.kind)} (${reg.owner === me ? 'à vous' : OWNER_NAMES[reg.owner]})`;
function drawOathAim(sp, p, now) {
  const b = allyAt(sp, ...toWorld(mouse.x, mouse.y));
  const pts = (r) => footprint(r, info.spacing).flat();
  const at = b.reg ? middle(b.reg, info.spacing) : [0, 0];
  const open = preys(state.regs, p[0], p[1], sp.range, info.spacing).filter((c) => !c.far && c.reg !== b.reg).map((c) => pts(c.reg));
  const mech = mine.hero.mech;
  drawBasile(orders, oathShapes({ ...b, pts: b.reg && pts(b.reg), x: at[0], y: at[1] }, open, p[0], p[1], mech.blessed, now / 1000), cam.z);
  aimTip(b.kind === 'ally' ? `Protéger : ${whose(b.reg)} · ${mech.double ? 25 : 40} % de ses dégâts pour vous${mech.blessed ? ' · BÉNI' : ''}`
    : b.kind === 'far' ? `${whose(b.reg)} : trop loin` : 'Visez un régiment allié', b.kind === 'ally');
}
function drawBiteAim(sp, p, now) {
  const b = biteAt(sp, ...toWorld(mouse.x, mouse.y));
  const pts = (r) => footprint(r, info.spacing).flat();
  const at = b.reg ? middle(b.reg, info.spacing) : [b.x, b.y];
  const open = preys(state.regs, p[0], p[1], sp.range, info.spacing).filter((c) => !c.far && c.reg !== b.reg).map((c) => pts(c.reg));
  drawBasile(orders, biteShapes({ ...b, pts: b.reg && pts(b.reg), x: at[0], y: at[1] }, open, sp, p[0], p[1], now / 1000), cam.z);
  const who = b.reg && whose(b.reg);
  aimTip(b.kind === 'ally' ? `Boire le sang : ${who} · +${mine.hero.mech.bonus} % de dégâts`
    : b.kind === 'far' ? `${who} : trop loin` : b.kind === 'monster' ? 'Mordre le monstre le plus vigoureux de la zone'
      : 'Visez un régiment allié ou un monstre', b.kind === 'ally' || b.kind === 'monster');
}
/** Paladin : garder la Ferveur en réserve, ou la laisser bénir le prochain sort. */
function toggleFervor() {
  const mech = mine?.hero?.mech;
  if (mech?.kind !== 'paladin') return;
  net.send({ t: 'hero_input', data: { op: KEEP_OP, on: mech.keep ? 1 : 0 } });
}
function flashSpell(slot) {
  const b = document.querySelectorAll('#spellbar .sp')[slot];
  b?.animate([{ background: '#7f1d1d' }, { background: '' }], { duration: 300 });
}
// Arbre de talents (étape H5) : panneau ouvert par T (réglable) ou le bouton « Talents » de la barre de sorts. Un clic
// sur un talent achetable envoie {t: 'talent'} ; le serveur répond par un message « me » à jour (rangs, points, stats).
function showTalents(show) {
  talentsEl.hidden = !show || me === null || !mine?.hero;
  renderTalents();
}
function renderTalents() {
  if (talentsEl.hidden) return;
  const hero = mine?.hero;
  const tree = info?.talents?.[hero?.hero] ?? [];
  if (!hero || game?.phase === 'lobby') { talentsEl.hidden = true; return; }
  const spent = spentByBranch(tree, hero);
  const sig = JSON.stringify([hero.level, hero.points, hero.talents]);
  if (talentsEl.dataset.sig === sig) return;
  talentsEl.dataset.sig = sig;
  const cols = branches(tree).map((b) => `<div class="col"><h3>${escape(b.name)} <span class="small">${spent[b.name] ?? 0}</span></h3>
    ${b.tiers.map((t) => `<div class="tier"><span class="lvl">niv. ${t.level}</span>${t.nodes.map((n) => {
      const st = nodeState(n, hero, tree);
      const lock = st.state === 'locked' ? `<span class="why">🔒 ${escape(st.why)}</span>` : '';
      return `<button class="node ${st.state}" data-node="${n.id}" title="${escape(n.desc)}">
        <b>${escape(n.name)}</b><span class="rk">${st.rank} / ${n.ranks}</span><span class="d">${escape(n.desc)}</span>${lock}</button>`;
    }).join('')}</div>`).join('')}</div>`).join('');
  talentsEl.innerHTML = `<div class="head"><b>Talents du héros</b> · niveau ${hero.level} ·
    <span class="${hero.points ? 'up' : 'small'}">${hero.points} point${hero.points > 1 ? 's' : ''} à dépenser</span>
    <span class="small">(1 point par niveau)</span><button class="close" title="Fermer (Échap)">✕</button></div>
    <div class="cols">${cols}</div>`;
}
talentsEl.addEventListener('click', (e) => {
  if (e.target.closest('.close')) { showTalents(false); return; }
  const b = e.target.closest('.node');
  const tree = info?.talents?.[mine?.hero?.hero] ?? [];
  const node = b && tree.find((n) => n.id === b.dataset.node);
  const msg = node && learnMessage(node, mine.hero, tree);
  if (msg) net.send(msg);
});

// Tambour du Taiko : le canvas s'affiche pendant une phrase ou le solo
const taikoCv = document.getElementById('taiko');
const taikoCtx = taikoCv.getContext('2d');
function updateTaiko(now) {
  const msg = taiko.frame(now);
  if (msg) net.send(msg);
  const show = taiko.active && menuEl.hidden && me !== null;
  taikoCv.hidden = !show;
  taikoCv.classList.toggle('solo', !!taiko.solo && !taiko.phrases.length);           // solo : au-dessus du héros, pas dessus
  if (show && (taikoCv.width !== taikoCv.clientWidth || taikoCv.height !== taikoCv.clientHeight) && taikoCv.clientWidth) {
    taikoCv.width = taikoCv.clientWidth; taikoCv.height = taikoCv.clientHeight;      // 1 px de canvas = 1 px d'écran
  }
  if (show) drawTaiko(taikoCtx, taikoCv.width, taikoCv.height, taiko, now,
    [binds.taiko1?.[0], binds.taiko2?.[0]].map((c) => (c ? keyLabel(c, layout) : '—')));
}
// Demande d'un autre commandant (ex. duel de dés du Gambler) : une boîte avec Accepter / Refuser et un compte à rebours ;
// sans réponse, le serveur refuse tout seul au bout du délai.
let promptTimer = 0;
function showPrompt(msg) {
  const el = document.getElementById('prompt');
  clearTimeout(promptTimer);
  el.innerHTML = `<p>${escape(msg.text)}</p><div><button class="yes">Accepter</button><button class="no">Refuser</button></div>`;
  el.hidden = false;
  const answer = (ok) => { net.send({ t: 'prompt_answer', id: msg.id, ok }); el.hidden = true; clearTimeout(promptTimer); };
  el.querySelector('.yes').addEventListener('click', () => answer(true));
  el.querySelector('.no').addEventListener('click', () => answer(false));
  promptTimer = setTimeout(() => { el.hidden = true; }, msg.secs * 1000);
}
function updateSpellbar(now) {
  const bar = document.getElementById('spellbar');
  const hero = me !== null ? mine?.hero : null;
  bar.hidden = !hero?.spells?.length || !menuEl.hidden || game?.phase === 'lobby';
  if (bar.hidden || now - spellBarAt < 100) return;
  spellBarAt = now;
  const keys = hero.spells.map((_, i) => binds[`spell${i + 1}`]?.[0]);
  const sig = hero.spells.map((s) => s.id).join() + keys.join() + (binds.talents?.[0] ?? '');
  if (sig !== spellSig) {                                   // (re)création des boutons : seulement si ça change
    spellSig = sig;
    bar.innerHTML = `<div class="hand"></div><div class="row">${hero.spells.map((s, i) => `<button class="sp" data-slot="${i}" style="--tint:${tintOf(s.id)};background-image:${iconUrl(s.id)}" title="${escape(
      `${s.name} : ${s.desc}\n${s.mana} mana · recharge ${s.cd} s${s.level > 1 ? ` · niveau ${s.level}` : ''}`)}">
      <b>${keys[i] ? keyLabel(keys[i], layout) : '—'}</b><span class="nm">${escape(s.name)}</span><span class="cd"></span><span class="n"></span><i class="held"></i></button>`).join('')}
      <button class="sp tal" title="Arbre de talents du héros"><b>${binds.talents?.[0] ? keyLabel(binds.talents[0], layout) : '—'}</b><span class="nm">Talents</span><span class="pts"></span></button><div class="rels"></div></div>
      <div class="mana"><i></i></div>`;
    bar.querySelectorAll('.sp[data-slot]').forEach((b) => b.addEventListener('click', () => startCast(Number(b.dataset.slot))));
    bar.querySelector('.tal').addEventListener('click', () => showTalents(talentsEl.hidden));
    bar.querySelector('.rels').addEventListener('click', (e) => {
      const id = e.target.closest('[data-relic]')?.dataset.relic;
      if (!id) return;
      relicOpen = relicOpen?.id === id ? null : { id, mine: true };
      renderRelic();
    });
    bar.querySelector('.hand').addEventListener('pointerdown', (e) => { if (e.target.closest('.ferv-keep')) toggleFervor(); });   // (réécrit souvent : pas de « click »)
  }
  setHtml(bar.querySelector('.hand'), hero.mech?.kind === 'gambler' ? handHtml(hero.mech)
    : hero.mech?.kind === 'taiko' ? tranceHtml(hero.mech, taiko.stage(now), [binds.taiko1?.[0], binds.taiko2?.[0]].map((c) => (c ? escape(keyLabel(c, layout)) : '—')))
    : fervorHtml(hero.mech, binds.keepFervor?.[0] ? escape(keyLabel(binds.keepFervor[0], layout)) : '—'));
  if (info.relics) setHtml(bar.querySelector('.rels'), slotsHtml(game?.relics, me, info.relics, info.relic_slots, relicOpen?.mine ? relicOpen.id : null));
  if (relicOpen) renderRelic();
  const dead = !myHeroAlive();
  const tal = bar.querySelector('.tal');
  tal.classList.toggle('glow', hero.points > 0);
  tal.querySelector('.pts').textContent = hero.points > 0 ? hero.points : '';
  bar.querySelectorAll('.sp[data-slot]').forEach((b, i) => {
    const s = hero.spells[i];
    const left = cdLeft(s, mineAt, now);
    b.querySelector('.cd').style.height = `${(100 * Math.min(1, left / s.cd)).toFixed(0)}%`;
    b.querySelector('.n').textContent = left > 0.05 ? Math.ceil(left) : '';
    b.classList.toggle('locked', dead || hero.level < s.level);
    b.classList.toggle('nomana', hero.mana < s.mana);
    b.classList.toggle('aim', aiming === i);
    if (s.id === 'boutefeu_keg' && hero.mech) b.querySelector('.held').textContent = `${hero.mech.kegs_max - hero.mech.kegs}/${hero.mech.kegs_max}`;   // barils disponibles
    if (hero.mech?.kind === 'paladin') {                       // prochain sort béni : case dorée
      const on = blessedSpell(s.id, hero.mech) && hero.level >= s.level;
      b.classList.toggle('blessed', on);
      b.querySelector('.held').textContent = on ? 'BÉNI' : '';
    }
    if (s.id === 'dracula_bats') b.querySelector('.held').textContent = swarmPips(hero.mech);   // tous les 3 lancers : trois vagues
    if (s.id === 'gambler_dice') {                             // dé en jeu : la case propose de doubler
      const c = dice.choice(me, now);
      b.querySelector('.held').textContent = c ? (c.save ? 'RELANCER : 1 jeton' : `DOUBLER : x${c.mult}`) : '';
      b.classList.toggle('dare', !!c);
      if (c) { b.querySelector('.cd').style.height = '0%'; b.querySelector('.n').textContent = ''; }
    }
    const why = stuck(s.id, hero.mech);
    if (hero.mech?.kind === 'gambler') b.classList.toggle('locked', dead || hero.level < s.level || !!why);
  });
  bar.querySelector('.mana i').style.width = `${(100 * hero.mana / Math.max(1, hero.mana_max)).toFixed(0)}%`;
}
let aimT0 = null;          // début de la visée (ms) : l'animation de la zone repart de zéro à chaque visée
let aoeNow = 0;
function drawBossAoes(now) {
  const z = cam.z;
  bossaoe.glide(bossAoes, aoeNow ? (now - aoeNow) / 1000 : 0);
  aoeNow = now;
  for (let i = bossAoes.length - 1; i >= 0; i--) {
    const a = bossAoes[i];
    if (bossaoe.expired(a, now)) { bossAoes.splice(i, 1); continue; }
    const landed = bossaoe.progress(a, now) >= 1;
    if (landed && !a.landed) {
      a.landed = true;
      sound.explosion(true, panOf(a.x, view()), nearness());
    }
    const pulse = 0.5 + 0.5 * Math.sin(now / (landed ? 40 : 110));
    for (const p of bossaoe.primitives(a, now)) {
      if (p.k === 'band') {                              // anneau qui se remplit : disque rempli, puis le centre est découpé
        groundFx.circle(p.x, p.y, p.r1).fill({ color: landed ? 0xffffff : 0xff3b30, alpha: landed ? 0.55 : 0.22 + 0.16 * pulse });
        groundFx.circle(p.x, p.y, p.r0).cut();
        continue;
      }
      if (p.k === 'circle') groundFx.circle(p.x, p.y, p.r);
      else groundFx.poly(p.pts);
      if (p.outline) groundFx.stroke({ width: 2.5 / z, color: 0xff3b30, alpha: 0.9 });
      else groundFx.fill({ color: landed ? 0xffffff : 0xff3b30, alpha: landed ? 0.55 : 0.22 + 0.16 * pulse });
    }
    for (const b of bossaoe.boulders(a, now)) {
      groundFx.ellipse(b.x, b.y, b.r * (1 - b.z / 1100), b.r * 0.5).fill({ color: 0x000000, alpha: 0.35 * b.a });
      orders.poly(bossaoe.rockShape(b)).fill({ color: 0x5c5866, alpha: b.a }).stroke({ width: 2.5, color: 0x18161e, alpha: b.a });
      orders.poly(bossaoe.rockShape({ ...b, x: b.x - b.r * 0.2, y: b.y - b.r * 0.22 }, 0.55)).fill({ color: 0x9a958f, alpha: b.a });
    }
  }
}

function drawSpells(now) {
  const z = cam.z;
  let aimAt = null;
  const aimId = aiming !== null && mouse.x >= 0 && myHeroAlive() ? mine?.hero?.spells?.[aiming]?.id : null;
  const biting = aimId === 'dracula_bite';
  if (biteTip && !biting && aimId !== 'paladin_oath' && aimId !== 'paladin_wall') { biteTip = false; document.getElementById('place-tip').hidden = true; }
  if (aiming !== null) {
    const sp = mine?.hero?.spells?.[aiming];
    const p = heroAt[me];
    if (!sp || !p || !myHeroAlive()) { aiming = null; wallFrom = null; }
    else {
      orders.circle(p[0], p[1], aimRange(sp, mine.hero.mech)).stroke({ width: 1.5 / z, color: '#fcd34d', alpha: 0.6 });
      if (biting) drawBiteAim(sp, p, now);
      else if (aimId === 'paladin_oath') drawOathAim(sp, p, now);
      else if (mouse.x >= 0) {
        const [x, y] = clampToRange(p[0], p[1], ...toWorld(mouse.x, mouse.y), sp.range);
        const shapes = aimShapes(sp, mine.hero.mech, p[0], p[1], x, y, info) ?? tideAim(sp, mine.hero.mech, p[0], p[1], x, y)
          ?? paladinAim(sp, mine.hero.mech, p[0], p[1], ...(wallFrom ? toWorld(mouse.x, mouse.y) : [x, y]), wallFrom)
          ?? taikoAim(sp, p[0], p[1], x, y);      // Basile : rebonds, cône
        if (aimId === 'paladin_wall') aimTip(wallFrom ? 'Relâchez pour dresser le mur' : 'Glissez pour tracer le mur (un clic : face à vous)', true);
        if (shapes) drawBasile(orders, shapes, z);
        else {
          orders.circle(x, y, sp.radius).stroke({ width: 2 / z, color: SPELL_COLORS[sp.id] ?? 0xffffff, alpha: 0.9 });
          aimAt = [x, y, sp.radius];
        }
      }
    }
  }
  if (aimAbil) drawAbilityAim(z);
  vfx.prune(vfxList, now / 1000);
  groundFx.clear();
  drawAbilityShapes(now);
  drawCorpseRings();
  drawBackArcs(now / 1000);
  drawAcid(now / 1000);
  drawBossAoes(now);
  drawDrums(now / 1000, z);
  drawTeamPings(now);
  vfxSprites.begin();
  if (aimAt) {                                         // zone du sort visé : cercle rouge animé au sol
    if (aimT0 === null) aimT0 = now;
    const p = vfx.aimSprite(aimAt[0], aimAt[1], aimAt[2], (now - aimT0) / 1000);
    if (p) vfxSprites.sprite(p);
  } else aimT0 = null;
  for (const fx of vfxList) {
    if (fx.follow !== undefined) {                          // aura : suit son régiment
      const r = state?.regById[fx.follow];
      if (r) { fx.x = r.cx; fx.y = r.cy; }
    }
    for (const p of vfx.primitives(fx, now / 1000)) {
      const c = p.white ? 0xffffff : p.dark ? 0x1a130c : fx.color;
      const g = p.ground ? groundFx : orders;
      if (p.k === 'sprite') vfxSprites.sprite(p);
      else if (p.k === 'line') g.moveTo(p.x1, p.y1).lineTo(p.x2, p.y2).stroke({ width: p.w / z, color: c, alpha: p.a });
      else {
        g.circle(p.x, p.y, p.r);
        if (p.fill !== undefined) g.fill({ color: c, alpha: p.fill });
        if (p.stroke !== undefined) g.stroke({ width: p.w / z, color: c, alpha: p.stroke });
      }
    }
  }
  vfxSprites.end();
  for (let i = spellFx.length - 1; i >= 0; i--) {
    const f = spellFx[i];
    const age = (now - f.t0) / 1000 - f.delay;
    const color = SPELL_COLORS[f.spell] ?? 0xffffff;
    if (age > 0.6) { spellFx.splice(i, 1); continue; }
    if (age < 0) {                                          // effet retardé : la zone est annoncée au sol
      const pulse = 0.5 + 0.5 * Math.sin(now / 80);
      orders.circle(f.x, f.y, f.r).fill({ color, alpha: 0.08 + 0.08 * pulse }).stroke({ width: 2 / z, color, alpha: 0.7 });
      continue;
    }
    const k = age / 0.6;
    orders.circle(f.x, f.y, f.r * (0.4 + 0.6 * k)).fill({ color, alpha: 0.35 * (1 - k) })
      .stroke({ width: 3 / z, color, alpha: 1 - k });
  }
}

// Dés et cartes du Gambler : canvas 2D plein écran PAR-DESSUS le jeu. Le dé et les cartes abattues sont au point visé ; un
// duel ou un quitte ou double se joue en grand au milieu de l'écran des joueurs concernés, en petit au-dessus du héros.
const gfxCv = document.getElementById('gfx');
const gfxCtx = gfxCv.getContext('2d');
let gfxDirty = false;
function drawGambler(now) {
  for (let i = gamblerFx.length - 1; i >= 0; i--) if (isOver(gamblerFx[i], now)) gamblerFx.splice(i, 1);
  dice.prune(now);
  const busy = gamblerFx.length > 0 || dice.dice.size > 0;
  if (!busy && !gfxDirty) return;
  if (gfxCv.width !== innerWidth || gfxCv.height !== innerHeight) { gfxCv.width = innerWidth; gfxCv.height = innerHeight; }
  gfxCtx.clearRect(0, 0, gfxCv.width, gfxCv.height);
  gfxDirty = busy;
  const cs = getComputedStyle(document.documentElement);
  const topH = parseFloat(cs.getPropertyValue('--top-h')) || 44;
  const botH = parseFloat(cs.getPropertyValue('--bottom-h')) || 150;
  const cx = innerWidth / 2;
  const cy = (topH + innerHeight - botH) / 2;
  const zoom = Math.min(cam.z, 2);
  const key = binds.spell1?.[0] ? keyLabel(binds.spell1[0], layout) : 'clic';
  for (const d of dice.dice.values()) {
    const p = diePose(d, now);
    drawGroundDie(gfxCtx, d, now, p.x * cam.z + cam.x, p.y * cam.z + cam.y, (d.side ? 24 : 30) + 6 * zoom, d.owner === me && !d.side ? key : null);
  }
  for (const fx of gamblerFx) {
    if (fx.kind === 'hand') { drawHand(gfxCtx, fx, now, fx.x * cam.z + cam.x, fx.y * cam.z + cam.y - 40, 34 + 6 * zoom); continue; }
    const p = heroAt[fx.owner] ?? [fx.x, fx.y];
    if (fx.owner === me) drawFx(gfxCtx, fx, now, cx, cy, 84, { big: true });
    else if (fx.foeOwner === me) drawFx(gfxCtx, { ...fx, roll: fx.foe, foe: fx.roll }, now, cx, cy, 84, { big: true });
    else drawFx(gfxCtx, fx, now, p[0] * cam.z + cam.x, p[1] * cam.z + cam.y - 70 - 40 * zoom, 30);
  }
}

window.addEventListener('resize', () => { if (info && !pan) fitCamera(); });
if (import.meta.env.DEV) {
  window.__commandants = { app, net, nature, cam, sound, get buildings() { return buildings; }, get state() { return state; }, get me() { return me; },
    selected: () => selected, get info() { return info; }, get crew() { return crew; }, get workers() { return workers; }, workersAt, get mine() { return mine; }, taiko, dice, gamblerFx, vfxList, bossAoes, drakeFx, boutefeuFx, frozen, basileFx, tideFx, elfFx, tideMarks, vampires, biteAt, dayTime, lamps, air, world, drakeMarks, get game() { return game; },
    get hitUntil() { return hitUntil; }, get moraleTrend() { return moraleTrend; } };
}
