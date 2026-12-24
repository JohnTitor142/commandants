// Éditeur de cartes (editor.html) : on dessine la carte à la souris, le serveur la vérifie en direct
// (POST /api/maps/check : erreurs, avertissements et places des commandants), puis « Enregistrer » : en ligne, la
// carte est gardée sur le serveur au nom du compte connecté (connexion dans l'éditeur même), jouable tout de suite ;
// sur un serveur local lancé avec MAP_EDITOR_SAVE=1, elle est écrite dans server/app/maps/. Le lien « Jouer sur cette
// carte » ouvre le jeu avec ?map=<id> : au salon, le jeu la choisit tout seul (main.js, pendingMap).
import { authToken, mountAccount } from './account.js';
import { OWNER_COLORS } from './atlas.js';
import {
  BASE_R, dims, emptyMap, fromJSON, hitTest, HOME_DEPOSIT_R, itemPos, mapId, normRect, PATH_W, pathPoint, pathStarts,
  placeItem, removeItem, resizeMap, sectorEdges, snap, toJSON,
} from './mapedit.js';
import { cleanPlateau, CLIFF, middleRamp, newPlateau, rampRect, SIDE_NAMES, SIDES } from './plateau.js';

const $ = (id) => document.getElementById(id);
const canvas = $('view');
const ctx = canvas.getContext('2d');
const OWNER_NAMES = ['Bleu', 'Rouge', 'Vert', 'Jaune'];

const TOOLS = [
  { id: 'move', key: 'KeyV', label: 'Déplacer (V)', hint: 'Glisser un élément pour le déplacer ; clic droit : supprimer ; Suppr : supprimer la sélection ; Ctrl+Z : annuler.' },
  { id: 'base', key: 'KeyQ', label: 'QG (Q)', hint: 'Cliquer pour placer le QG (un seul).' },
  { id: 'obstacle', key: 'KeyO', label: 'Obstacle (O)', hint: 'Glisser pour tracer une forêt ou un rocher (rectangle infranchissable).' },
  { id: 'plateau', key: 'KeyP', label: 'Plateau (P)', hint: 'Glisser pour tracer un plateau (terrain en hauteur, 320 px de côté au moins) : falaises infranchissables tout autour, on n’y monte que par ses rampes (réglables une fois sélectionné). Les tireurs postés en haut tirent plus loin.' },
  { id: 'deposit', key: 'KeyG', label: 'Gisement (G)', hint: "Cliquer pour poser un gisement d'or, commun à tous les commandants et inépuisable (richesse réglable une fois sélectionné). En mettre au moins 3 ou 4 près du QG, à la même distance : tous les ouvriers y commencent." },
  { id: 'spawn', key: 'KeyA', label: 'Arrivée horde (A)', hint: 'Cliquer pour poser un point d’arrivée de la horde (au bord, loin du QG).' },
  { id: 'path', key: 'KeyC', label: 'Chemin horde (C)', hint: 'Facultatif. Cliquer point par point, de l’arrivée vers le QG (le 1er point se colle à l’arrivée) ; double-clic, Entrée ou clic droit : terminer ; Échap : annuler. Les monstres suivent le couloir (largeur réglable une fois sélectionné) et ne le quittent que pour attaquer un soldat ou un ouvrier tout proche.' },
];

let map = emptyMap();
let fileId = mapId(map.name);
let idTouched = false;                 // l'identifiant de fichier suit le nom tant qu'on ne l'a pas changé à la main
let tool = 'move';
let sel = null;                        // { kind, i } : élément sélectionné
let drag = null;                       // déplacement ou tracé en cours
let undo = [];
let check = { ok: true, errors: [], warnings: [], places: [] };
let checkSeq = 0;
let canSave = false;
let localSave = false;
let catalogMaps = [];                  // cartes du serveur (id, nom, builtin = carte du jeu, non remplaçable en ligne)
let lastGold = 2.5;
let lastWidth = PATH_W;                // largeur du dernier chemin réglé (reprise pour le suivant)
let trace = null;                      // chemin en cours de tracé : liste de points
let mouse = [0, 0];                    // position de la souris (terrain), pour l'aperçu du tracé
let fitted = '';                       // taille de carte pour laquelle le canevas est dimensionné
let view = { s: 0.25 };                // échelle terrain -> pixels CSS du canevas

// ------------------------------------------------------------------ modifications
function commit(next, keepSel = true) {
  undo.push(map);
  if (undo.length > 100) undo.shift();
  map = next;
  if (!keepSel) sel = null;
  changed();
}

function changed() {
  renderProps();
  draw();
  scheduleCheck();
}

function setMap(next, id) {
  map = next;
  fileId = id ?? mapId(next.name);
  idTouched = id !== undefined;
  sel = null;
  undo = [];
  syncForm();
  changed();
}

// ------------------------------------------------------------------ vérification par le serveur
let checkTimer = 0;
function scheduleCheck() {
  clearTimeout(checkTimer);
  checkTimer = setTimeout(runCheck, 200);
}

async function runCheck() {
  const seq = ++checkSeq;
  try {
    const r = await fetch('/api/maps/check', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(map),
    });
    const data = await r.json();
    if (seq !== checkSeq) return;                       // une vérification plus récente est partie
    check = r.ok ? data : { ok: false, errors: ['réponse inattendue du serveur'], warnings: [], places: [] };
  } catch {
    if (seq !== checkSeq) return;
    check = { ok: false, errors: ['serveur injoignable : la carte ne peut pas être vérifiée'], warnings: [], places: [] };
  }
  renderStatus();
  draw();
}

function renderStatus() {
  const lines = [];
  if (check.ok && !check.warnings.length) lines.push('<div class="ok">✔ Carte jouable</div>');
  else if (check.ok) lines.push('<div class="ok">✔ Carte jouable, mais :</div>');
  for (const e of check.errors) lines.push(`<div class="err">✖ ${escape(e)}</div>`);
  for (const w of check.warnings) lines.push(`<div class="warn">⚠ ${escape(w)}</div>`);
  $('status').innerHTML = lines.join('');
  $('save').disabled = !check.ok;
}

function escape(s) {
  return String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

// ------------------------------------------------------------------ panneaux
function renderTools() {
  $('tools').innerHTML = TOOLS.map((t) => `<button data-tool="${t.id}" class="${t.id === tool ? 'on' : ''}">${t.label}</button>`).join('');
  $('hint').textContent = TOOLS.find((t) => t.id === tool).hint;
}

function setTool(id) {
  tool = id;
  drag = null;
  trace = null;
  renderTools();
  draw();
}

function num(id, label, value, step = 20) {
  return `<label>${label} <input data-f="${id}" type="number" step="${step}" value="${value}" /></label>`;
}

function renderProps() {
  const el = $('props');
  if (!sel) { el.innerHTML = ''; return; }
  if (sel.kind === 'base') {
    el.innerHTML = `<b>QG</b><div class="grid">${num('x', 'x', map.base[0])}${num('y', 'y', map.base[1])}</div>`;
  } else if (sel.kind === 'obstacle') {
    const [x, y, w, h] = map.obstacles[sel.i];
    el.innerHTML = `<b>Obstacle ${sel.i}</b><div class="grid">${num('x', 'x', x)}${num('y', 'y', y)}`
      + `${num('w', 'largeur', w)}${num('h', 'hauteur', h)}</div>`;
  } else if (sel.kind === 'plateau') {
    const p = map.plateaus[sel.i];
    const [x, y, w, h] = p.rect;
    el.innerHTML = `<b>Plateau ${sel.i}</b><div class="grid">${num('x', 'x', x, CLIFF)}${num('y', 'y', y, CLIFF)}`
      + `${num('w', 'largeur', w, CLIFF)}${num('h', 'hauteur', h, CLIFF)}</div>`
      + SIDES.map((s) => {
        const r = p.ramps.find((q) => q.side === s);
        return `<label><input type="checkbox" data-f="ramp-${s}" ${r ? 'checked' : ''} /> rampe ${SIDE_NAMES[s]}</label>`
          + (r ? `<div class="grid">${num(`at-${s}`, 'position', r.at, CLIFF)}${num(`rw-${s}`, 'largeur', r.width, CLIFF)}</div>` : '');
      }).join('');
  } else if (sel.kind === 'path') {
    const p = map.paths[sel.i];
    const from = map.spawns.findIndex((_, k) => pathStarts(map, k).includes(sel.i));
    el.innerHTML = `<b>Chemin ${sel.i}</b> · ${p.points.length} points · `
      + `${from >= 0 ? `part de l’arrivée ${from}` : '<span class="warn">ne part d’aucune arrivée</span>'}`
      + `${num('pw', 'largeur du couloir (px)', p.width)}`
      + '<p class="small">Glisser un point pour le déplacer, le couloir pour tout déplacer ; clic droit sur un point : '
      + 'le retirer.</p>';
  } else if (sel.kind === 'pathpt') {
    const [x, y] = map.paths[sel.i].points[sel.j];
    el.innerHTML = `<b>Chemin ${sel.i} · point ${sel.j}</b><div class="grid">${num('x', 'x', x)}${num('y', 'y', y)}</div>`;
  } else if (sel.kind === 'deposit') {
    const [x, y, g] = map.deposits[sel.i];
    el.innerHTML = `<b>Gisement ${sel.i}</b><div class="grid">${num('x', 'x', x)}${num('y', 'y', y)}</div>`
      + `${num('g', 'or par seconde pour 4 ouvriers', g, 0.5)}`
      + '<p class="small">Trajet compris, 8 ouvriers au plus piochent en même temps. Près du QG = sûr ; loin = risqué, '
      + 'donc plus riche : 2 près du QG, puis 2,5, 3,5, 4,5 et 6 au plus loin.</p>';
  } else {
    const [x, y, dx, dy] = map.spawns[sel.i];
    el.innerHTML = `<b>Arrivée de la horde ${sel.i}</b><div class="grid">${num('x', 'x', x)}${num('y', 'y', y)}`
      + `${num('dx', 'écart en x', dx)}${num('dy', 'écart en y', dy)}</div>`;
  }
  el.insertAdjacentHTML('beforeend', '<button data-act="del">Supprimer</button>');
  if (sel.kind === 'base') el.lastChild.remove();
}

$('props').addEventListener('change', (e) => {
  const f = e.target.dataset.f;
  const v = e.target.type === 'checkbox' ? 0 : Number(e.target.value);
  if (!f || !sel || !Number.isFinite(v)) return;
  const m = structuredClone(map);
  if (sel.kind === 'plateau') {
    const p = m.plateaus[sel.i];
    const [what, side] = f.split('-');
    const ramp = p.ramps.find((r) => r.side === side);
    if (what === 'ramp') p.ramps = e.target.checked ? [...p.ramps, middleRamp(p, side)] : p.ramps.filter((r) => r.side !== side);
    else if (what === 'at') ramp.at = v;
    else if (what === 'rw') ramp.width = v;
    else p.rect[{ x: 0, y: 1, w: 2, h: 3 }[f]] = v;
    m.plateaus[sel.i] = cleanPlateau(p, ...dims(m));
    commit(m);
    return;
  }
  if (f === 'pw') {
    m.paths[sel.i].width = Math.min(1600, Math.max(40, Math.round(v)));
    lastWidth = m.paths[sel.i].width;
    commit(m);
    return;
  }
  const idx = { x: 0, y: 1, w: 2, h: 3, g: 2, dx: 2, dy: 3 }[f];
  const row = sel.kind === 'base' ? m.base : sel.kind === 'pathpt' ? m.paths[sel.i].points[sel.j]
    : m[{ obstacle: 'obstacles', deposit: 'deposits', spawn: 'spawns' }[sel.kind]][sel.i];
  row[idx] = f === 'g' ? Math.max(0.5, v) : Math.max(0, Math.round(v));
  if (f === 'g') lastGold = row[idx];
  commit(m);
});
$('props').addEventListener('click', (e) => {
  if (e.target.dataset.act === 'del') commit(removeItem(map, sel), false);
});

function syncForm() {
  $('name').value = map.name;
  $('desc').value = map.desc;
  $('mapid').value = fileId;
  [$('mapw').value, $('maph').value] = dims(map);
  $('facing').value = map.sectors.facing;
  $('arc').value = map.sectors.arc;
  $('ellipse').checked = !!map.sectors.ellipse;
  $('fan').value = map.sectors.fan;
}

function formChanged(e) {
  const m = structuredClone(map);
  m.name = $('name').value;
  m.desc = $('desc').value;
  const num = (id, def) => (Number.isFinite(Number($(id).value)) && $(id).value !== '' ? Number($(id).value) : def);
  m.sectors = {
    facing: num('facing', 0), arc: num('arc', 360), ellipse: $('ellipse').checked, fan: num('fan', 1),
  };
  if (e.target.id === 'mapid') { idTouched = true; fileId = $('mapid').value; }
  if (e.target.id === 'name' && !idTouched) { fileId = mapId(m.name); $('mapid').value = fileId; }
  // Les frappes dans le nom ou la description ne remplissent pas la pile d'annulation lettre par lettre.
  if (e.type === 'change' || ['facing', 'arc', 'ellipse', 'fan'].includes(e.target.id)) commit(m);
  else { map = m; scheduleCheck(); }
}
for (const id of ['name', 'desc', 'mapid', 'facing', 'arc', 'ellipse', 'fan']) {
  $(id).addEventListener('input', formChanged);
}
// Taille : appliquée quand on quitte le champ (corrigée en multiple de 160, dans les limites du serveur)
for (const id of ['mapw', 'maph']) {
  $(id).addEventListener('change', () => {
    const next = resizeMap(map, Number($('mapw').value) || 0, Number($('maph').value) || 0);
    [$('mapw').value, $('maph').value] = next.size;
    commit(next);
  });
}

// ------------------------------------------------------------------ souris
function toMap(e) {
  const r = canvas.getBoundingClientRect();
  return [(e.clientX - r.left) / view.s, (e.clientY - r.top) / view.s];
}

function defaultSpread(x, y) {
  const [W, H] = dims(map);
  const edgeX = Math.min(x, W - x), edgeY = Math.min(y, H - y);
  if (edgeY < 300 && edgeY <= edgeX) return [360, 40];       // bord haut ou bas : bouffée étalée en largeur
  if (edgeX < 300) return [40, 360];                          // bord gauche ou droit : étalée en hauteur
  return [200, 200];
}

canvas.addEventListener('contextmenu', (e) => e.preventDefault());
function finishTrace() {
  const pts = (trace ?? []).filter((p, k, a) => !k || p[0] !== a[k - 1][0] || p[1] !== a[k - 1][1]);
  trace = null;
  if (pts.length < 2) { draw(); return; }
  const m = structuredClone(map);
  m.paths = [...(m.paths ?? []), { points: pts, width: lastWidth }];
  sel = { kind: 'path', i: m.paths.length - 1 };
  commit(m);
}

canvas.addEventListener('pointerdown', (e) => {
  const [x, y] = toMap(e);
  mouse = [x, y];
  if (tool === 'path' && (e.button === 0 || e.button === 2)) {
    if (e.button === 2) { finishTrace(); return; }                 // clic droit : terminé
    trace = [...(trace ?? []), pathPoint(map, x, y, !trace)];
    draw();
    return;
  }
  if (e.button === 2) {                                       // clic droit : supprimer ce qui est sous la souris
    const hit = hitTest(map, x, y);
    if (hit && hit.kind !== 'base') commit(removeItem(map, hit), false);
    return;
  }
  if (e.button !== 0) return;
  canvas.setPointerCapture(e.pointerId);
  if (tool === 'move') {
    sel = hitTest(map, x, y);
    if (sel) {
      const [px, py] = itemPos(map, sel);
      drag = { kind: 'move', ox: px - x, oy: py - y, start: map, moved: false };
    }
    renderProps();
    draw();
  } else if (tool === 'base') {
    commit(placeItem(map, { kind: 'base', i: 0 }, x, y));
    sel = { kind: 'base', i: 0 };
    changed();
  } else if (tool === 'obstacle' || tool === 'plateau') {
    drag = { kind: 'rect', x0: x, y0: y, x1: x, y1: y };
  } else if (tool === 'deposit') {
    const m = structuredClone(map);
    m.deposits.push([snap(x), snap(y), lastGold]);
    sel = { kind: 'deposit', i: m.deposits.length - 1 };
    commit(m);
  } else if (tool === 'spawn') {
    const m = structuredClone(map);
    m.spawns.push([snap(x), snap(y), ...defaultSpread(x, y)]);
    sel = { kind: 'spawn', i: m.spawns.length - 1 };
    commit(m);
  }
});

// Double-clic : terminé (ses deux clics ont posé deux fois le même point : finishTrace n'en garde qu'un)
canvas.addEventListener('dblclick', () => { if (tool === 'path' && trace) finishTrace(); });

canvas.addEventListener('pointermove', (e) => {
  const [x, y] = toMap(e);
  $('coords').textContent = `x ${Math.round(x)} · y ${Math.round(y)}`;
  mouse = [x, y];
  if (trace) { draw(); return; }
  if (!drag) return;
  if (drag.kind === 'move') {
    map = placeItem(map, sel, x + drag.ox, y + drag.oy);
    drag.moved = true;
    renderProps();
  } else {
    drag.x1 = x;
    drag.y1 = y;
  }
  draw();
});

canvas.addEventListener('pointerup', () => {
  if (!drag) return;
  const d = drag;
  drag = null;
  if (d.kind === 'move' && d.moved) {
    undo.push(d.start);
    changed();
  } else if (d.kind === 'rect' && tool === 'plateau') {
    if (Math.hypot(d.x1 - d.x0, d.y1 - d.y0) >= CLIFF) {
      const m = structuredClone(map);
      m.plateaus = [...(m.plateaus ?? []), newPlateau(d.x0, d.y0, d.x1, d.y1, map.base, ...dims(map))];
      sel = { kind: 'plateau', i: m.plateaus.length - 1 };
      commit(m);
    } else {
      draw();
    }
  } else if (d.kind === 'rect') {
    const r = normRect(d.x0, d.y0, d.x1, d.y1, ...dims(map));
    if (r[2] >= 20 && r[3] >= 20) {
      const m = structuredClone(map);
      m.obstacles.push(r);
      sel = { kind: 'obstacle', i: m.obstacles.length - 1 };
      commit(m);
    } else {
      draw();
    }
  }
});

window.addEventListener('keydown', (e) => {
  if (['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName)) return;
  if ((e.ctrlKey || e.metaKey) && e.code === 'KeyZ') {
    if (undo.length) { map = undo.pop(); sel = null; syncForm(); changed(); }
    e.preventDefault();
    return;
  }
  if ((e.code === 'Delete' || e.code === 'Backspace') && sel) {
    commit(removeItem(map, sel), false);
    return;
  }
  if (e.code === 'Enter' && trace) { finishTrace(); return; }
  if (e.code === 'Escape') { sel = null; drag = null; trace = null; changed(); return; }
  const t = TOOLS.find((x) => x.key === e.code);
  if (t && !e.ctrlKey && !e.metaKey) setTool(t.id);
});

$('tools').addEventListener('click', (e) => {
  if (e.target.dataset.tool) setTool(e.target.dataset.tool);
});

// ------------------------------------------------------------------ dessin
function fit() {
  const [W, H] = dims(map);
  fitted = `${W}x${H}`;
  const st = $('stage');
  const s = Math.min((st.clientWidth - 20) / W, (st.clientHeight - 30) / H);
  view.s = s;
  const dpr = window.devicePixelRatio || 1;
  canvas.style.width = `${Math.round(W * s)}px`;
  canvas.style.height = `${Math.round(H * s)}px`;
  canvas.width = Math.round(W * s * dpr);
  canvas.height = Math.round(H * s * dpr);
  draw();
}

function alpha(hex, a) {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`;
}

function draw() {
  const [W, H] = dims(map);
  if (fitted !== `${W}x${H}`) { fit(); return; }      // la taille de la carte a changé : fit() redessine
  const dpr = window.devicePixelRatio || 1;
  const s = view.s * dpr;
  const px = 1 / view.s;                                      // 1 pixel à l'écran, en unités du terrain
  ctx.setTransform(s, 0, 0, s, 0, 0);
  ctx.fillStyle = '#3a5a30';
  ctx.fillRect(0, 0, W, H);
  ctx.strokeStyle = 'rgba(255,255,255,0.06)';
  ctx.lineWidth = px;
  for (let x = 400; x < W; x += 400) line(x, 0, x, H);
  for (let y = 400; y < H; y += 400) line(0, y, W, y);

  const [bx, by] = map.base;
  // Secteurs des commandants (part de l'arc autour du QG)
  const edges = sectorEdges(map.sectors);
  const k = map.sectors.ellipse ? 1.6 : 1;
  for (let o = 0; o < 4; o++) {
    ctx.save();
    ctx.translate(bx, by);
    ctx.scale(1, k);
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.arc(0, 0, 1150, edges[o], edges[o + 1]);
    ctx.closePath();
    ctx.restore();
    ctx.fillStyle = alpha(OWNER_COLORS[o], 0.13);
    ctx.fill();
  }
  // Distances : obstacles à 400 px du QG au moins, gisements « à l'abri » à moins de 700 px, arrivées à 1 000 px
  ctx.setLineDash([12 * px, 10 * px]);
  ctx.lineWidth = 1.5 * px;
  ctx.strokeStyle = 'rgba(255,255,255,0.35)';
  circle(bx, by, 400, false, true);
  ctx.strokeStyle = 'rgba(250,204,21,0.4)';
  circle(bx, by, HOME_DEPOSIT_R, false, true);
  ctx.strokeStyle = 'rgba(248,113,113,0.45)';
  circle(bx, by, 1000, false, true);
  ctx.setLineDash([]);

  // Obstacles
  map.obstacles.forEach(([x, y, w, h], i) => {
    ctx.fillStyle = '#1d3019';
    ctx.fillRect(x, y, w, h);
    ctx.strokeStyle = isSel('obstacle', i) ? '#fde047' : '#0e180c';
    ctx.lineWidth = (isSel('obstacle', i) ? 3 : 1.5) * px;
    ctx.strokeRect(x, y, w, h);
  });

  // Plateaux : falaises sombres, haut clair, rampes beiges
  (map.plateaus ?? []).forEach((p, i) => {
    const [x, y, w, h] = p.rect;
    ctx.fillStyle = '#4b4a3a';
    ctx.fillRect(x, y, w, h);
    ctx.fillStyle = '#6f8f4a';
    ctx.fillRect(x + CLIFF, y + CLIFF, w - 2 * CLIFF, h - 2 * CLIFF);
    ctx.fillStyle = '#c2b280';
    for (const r of p.ramps) ctx.fillRect(...rampRect(p, r));
    ctx.strokeStyle = isSel('plateau', i) ? '#fde047' : '#24231a';
    ctx.lineWidth = (isSel('plateau', i) ? 3 : 1.5) * px;
    ctx.strokeRect(x, y, w, h);
    label(`plateau ${i}`, x + w / 2, y + h / 2, '#f5f5dc', px);
  });

  // Chemins de la horde : couloir (largeur réelle), axe, flèche au bout ; en rouge s'il ne part d'aucune arrivée
  const used = new Set(map.spawns.flatMap((_, k) => pathStarts(map, k)));
  (map.paths ?? []).forEach((p, i) => {
    const on = sel && (sel.kind === 'path' || sel.kind === 'pathpt') && sel.i === i;
    drawPath(p.points, p.width, used.has(i) ? 'rgba(214,170,110,' : 'rgba(248,113,113,', on, px);
    label(`chemin ${i}`, p.points[0][0], p.points[0][1] + 26 * px + 20, '#f5deb3', px);
  });
  if (trace) drawPath([...trace, pathPoint(map, mouse[0], mouse[1], false)], lastWidth, 'rgba(253,224,71,', true, px);

  // Arrivées de la horde : zone de dispersion, ligne vers le QG (si aucun chemin ne part d'elle)
  map.spawns.forEach(([x, y, dx, dy], i) => {
    ctx.fillStyle = 'rgba(220,38,38,0.18)';
    ctx.fillRect(x - dx, y - 2 * dy, 2 * dx, 4 * dy);
    ctx.setLineDash([20 * px, 14 * px]);
    ctx.strokeStyle = 'rgba(248,113,113,0.5)';
    ctx.lineWidth = 1.5 * px;
    if (!pathStarts(map, i).length) line(x, y, bx, by);
    ctx.setLineDash([]);
    ctx.fillStyle = '#b91c1c';
    circle(x, y, 9 * px + 20, true);
    ctx.strokeStyle = isSel('spawn', i) ? '#fde047' : '#450a0a';
    ctx.lineWidth = (isSel('spawn', i) ? 3 : 1.5) * px;
    circle(x, y, 9 * px + 20, false, true);
    label(`☠ ${i}`, x, y - 14 * px - 30, '#fecaca', px);
  });

  // Gisements d'or
  map.deposits.forEach(([x, y, g], i) => {
    ctx.fillStyle = '#ca8a04';
    circle(x, y, 6 * px + 24, true);
    ctx.strokeStyle = isSel('deposit', i) ? '#fde047' : '#713f12';
    ctx.lineWidth = (isSel('deposit', i) ? 3 : 1.5) * px;
    circle(x, y, 6 * px + 24, false, true);
    label(String(g).replace('.', ','), x, y + 14 * px + 34, '#fde68a', px);
  });

  // Places des commandants calculées par le serveur (ligne de départ, casernes, héros)
  for (const p of check.places) {
    const c = OWNER_COLORS[p.owner];
    ctx.fillStyle = c;
    if (p.kind === 'ligne') {
      ctx.save();
      ctx.translate(p.x, p.y);
      ctx.rotate(p.face + Math.PI / 2);
      ctx.fillRect(-80, -22, 160, 44);
      ctx.restore();
    } else if (p.kind === 'caserne') {
      ctx.fillRect(p.x - 26, p.y - 26, 52, 52);
    } else {
      circle(p.x, p.y, 34, true);
      ctx.strokeStyle = '#fff';
      ctx.lineWidth = 2 * px;
      circle(p.x, p.y, 34, false, true);
    }
  }

  // QG
  ctx.fillStyle = '#6b4f2a';
  circle(bx, by, BASE_R, true);
  ctx.strokeStyle = isSel('base', 0) ? '#fde047' : '#2b1d0e';
  ctx.lineWidth = 3 * px;
  circle(bx, by, BASE_R, false, true);
  label('QG', bx, by + 6 * px, '#fff', px, 16);

  // Noms des commandants au bout de leur secteur
  for (let o = 0; o < 4; o++) {
    const a = (edges[o] + edges[o + 1]) / 2;
    label(OWNER_NAMES[o], bx + 1250 * Math.cos(a), by + 1250 * Math.sin(a) * k, OWNER_COLORS[o], px, 15);
  }

  if (drag?.kind === 'rect') {
    const [x, y, w, h] = normRect(drag.x0, drag.y0, drag.x1, drag.y1, W, H);
    ctx.fillStyle = 'rgba(29,48,25,0.7)';
    ctx.fillRect(x, y, w, h);
    ctx.strokeStyle = '#fde047';
    ctx.lineWidth = 2 * px;
    ctx.strokeRect(x, y, w, h);
  }
}

/** Chemin : couloir translucide, axe, points, flèche au bout. `rgba` = début de couleur « rgba(r,g,b, ». */
function drawPath(pts, width, rgba, on, px) {
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  ctx.strokeStyle = `${rgba}${on ? 0.32 : 0.2})`;
  ctx.lineWidth = width;
  polyline(pts);
  ctx.strokeStyle = `${rgba}0.9)`;
  ctx.lineWidth = (on ? 3 : 2) * px;
  ctx.setLineDash([16 * px, 10 * px]);
  polyline(pts);
  ctx.setLineDash([]);
  ctx.fillStyle = `${rgba}1)`;
  for (const [x, y] of pts) circle(x, y, (on ? 7 : 5) * px + 8, true);
  const n = pts.length;
  if (n >= 2) {
    const [ax, ay] = pts[n - 2], [bx, by] = pts[n - 1];
    const a = Math.atan2(by - ay, bx - ax), r = 18 * px + 30;
    ctx.beginPath();
    ctx.moveTo(bx + Math.cos(a) * r, by + Math.sin(a) * r);
    ctx.lineTo(bx + Math.cos(a + 2.5) * r, by + Math.sin(a + 2.5) * r);
    ctx.lineTo(bx + Math.cos(a - 2.5) * r, by + Math.sin(a - 2.5) * r);
    ctx.closePath();
    ctx.fill();
  }
}

function polyline(pts) {
  ctx.beginPath();
  pts.forEach(([x, y], k) => (k ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
  ctx.stroke();
}

function isSel(kind, i) {
  return sel && sel.kind === kind && sel.i === i;
}

function line(x0, y0, x1, y1) {
  ctx.beginPath();
  ctx.moveTo(x0, y0);
  ctx.lineTo(x1, y1);
  ctx.stroke();
}

function circle(x, y, r, fill, stroke) {
  ctx.beginPath();
  ctx.arc(x, y, r, 0, Math.PI * 2);
  if (fill) ctx.fill();
  if (stroke) ctx.stroke();
}

function label(text, x, y, color, px, size = 12) {
  ctx.font = `bold ${size * px}px system-ui, sans-serif`;
  ctx.textAlign = 'center';
  ctx.lineWidth = 3 * px;
  ctx.strokeStyle = 'rgba(0,0,0,0.7)';
  ctx.strokeText(text, x, y);
  ctx.fillStyle = color;
  ctx.fillText(text, x, y);
}

// ------------------------------------------------------------------ fichiers
$('new').addEventListener('click', () => {
  if (undo.length && !confirm('Abandonner la carte en cours ?')) return;
  setMap(emptyMap());
});

$('open').addEventListener('change', async (e) => {
  const id = e.target.value;
  e.target.value = '';
  if (!id || (undo.length && !confirm('Abandonner la carte en cours ?'))) return;
  const r = await fetch(`/api/maps/${id}`);
  if (!r.ok) return;
  // En ligne, une carte du jeu ne se remplace pas : on part d'une copie, sous un autre nom (modifiable)
  const builtin = !localSave && catalogMaps.find((m) => m.id === id)?.builtin;
  setMap(fromJSON(await r.text()), builtin ? `${id.slice(0, 26)}-perso` : id);
  $('saved').textContent = builtin
    ? `Carte du jeu : votre version sera enregistrée sous « ${fileId} » (champ Fichier).` : '';
});

$('load-file').addEventListener('click', () => $('file').click());
$('file').addEventListener('change', async (e) => {
  const f = e.target.files[0];
  e.target.value = '';
  if (!f) return;
  try {
    setMap(fromJSON(await f.text()), mapId(f.name.replace(/\.json$/i, '')));
  } catch (err) {
    alert(err.message);
  }
});

$('download').addEventListener('click', () => {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([toJSON(map)], { type: 'application/json' }));
  a.download = `${mapId(fileId)}.json`;
  a.click();
  URL.revokeObjectURL(a.href);
  $('saved').textContent = `Fichier ${a.download} téléchargé : mettez-le dans server/app/maps/ puis poussez-le pour `
    + "qu'il apparaisse dans le salon.";
});

$('save').addEventListener('click', async () => {
  const id = mapId(fileId);
  const token = authToken();                                   // jeton du compte (même origine que le jeu)
  if (!localSave && !token) {
    $('saved').textContent = 'Connectez-vous (ou créez un compte) ci-dessous, puis « Enregistrer ».';
    $('account-box').scrollIntoView({ behavior: 'smooth' });
    return;
  }
  const headers = { 'Content-Type': 'application/json' };
  if (token) headers.Authorization = `Bearer ${token}`;
  const r = await fetch(`/api/maps/${id}`, { method: 'PUT', headers, body: toJSON(map) });
  const data = await r.json().catch(() => ({}));
  if (r.ok) {
    const where = localSave ? `server/app/maps/${id}.json` : `le serveur (« ${id} »)`;
    $('saved').innerHTML = `Enregistrée sur ${escape(where)}. <a href="/?map=${encodeURIComponent(id)}" target="_blank">`
      + '▶ Jouer sur cette carte</a> (au salon, le jeu la choisit pour vous).';
    loadCatalog();
  } else {
    $('saved').textContent = r.status === 401 ? 'Connexion expirée : reconnectez-vous ci-dessous.'
      : `Échec : ${data.detail ?? r.status}`;
  }
});

async function loadCatalog() {
  try {
    const data = await (await fetch('/api/maps')).json();
    canSave = data.can_save || data.can_upload;
    localSave = data.can_save;
    catalogMaps = data.maps;
    $('save').hidden = !canSave;
    $('account-box').hidden = localSave || !canSave;          // serveur local : pas besoin de compte
    $('open').innerHTML = '<option value="">Ouvrir une carte…</option>'
      + data.maps.map((m) => `<option value="${escape(m.id)}">${escape(m.name)}</option>`).join('');
  } catch {
    // serveur injoignable : le statut de vérification le dira
  }
}

window.addEventListener('resize', fit);
renderTools();
syncForm();
fit();
changed();
loadCatalog();
mountAccount($('account'), { onAuth: () => { $('saved').textContent = ''; } });
window.__editor = { get map() { return map; }, get check() { return check; } };
