// Parcours de bout en bout : vrai serveur + vrai client + Chromium. Un seul joueur, une seule page, des étapes qui
// s'enchaînent (chaque étape suppose l'état laissé par la précédente) ; la dernière vérifie l'absence d'erreur JS.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { existsSync, mkdtempSync } from 'node:fs';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import test, { after, before } from 'node:test';
import { fileURLToPath } from 'node:url';

const { chromium } = createRequire(import.meta.url)('playwright');   // local (npm ci) ou global (NODE_PATH)
const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const API = 18100;
const WEB = 15174;
const children = [];
let browser;
let page;
const errors = [];

function start(cmd, args, opts) {
  const p = spawn(cmd, args, { stdio: ['ignore', 'pipe', 'pipe'], detached: true, ...opts });   // groupe à part : on tue tout
  let log = '';
  p.stdout.on('data', (d) => { log += d; });
  p.stderr.on('data', (d) => { log += d; });
  p.getLog = () => log;
  children.push(p);
  return p;
}
async function waitFor(url, what, srv) {
  for (let i = 0; i < 120; i++) {
    try { if ((await fetch(url)).ok) return; } catch { /* pas encore prêt */ }
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error(`${what} n'a pas démarré.\n${srv?.getLog().slice(-1500) ?? ''}`);
}

before(async () => {
  const venv = join(root, 'server/.venv/bin/python');
  const python = process.env.PYTHON || (existsSync(venv) ? venv : 'python3');
  const srv = start(python, ['-m', 'uvicorn', 'app.main:app', '--port', String(API)], {
    cwd: join(root, 'server'),
    env: { ...process.env, DATA_DIR: mkdtempSync(join(tmpdir(), 'commandants-e2e-')) },
  });
  await waitFor(`http://localhost:${API}/health`, 'Le serveur', srv);
  const web = start('npx', ['vite', '--port', String(WEB)], {
    cwd: join(root, 'client'), env: { ...process.env, PORT: String(WEB), API_PORT: String(API) } });
  await waitFor(`http://localhost:${WEB}/`, 'Le client (Vite)', web);
  browser = await chromium.launch({ headless: !process.env.E2E_HEADED, executablePath: process.env.CHROMIUM_PATH || undefined });
  page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(`http://localhost:${WEB}/`);
});

after(async () => {
  await browser?.close();
  for (const c of children) { try { process.kill(-c.pid); } catch { /* déjà arrêté */ } }   // tout le groupe (npx + vite)
});

const text = (sel) => page.evaluate((s) => document.querySelector(s)?.innerText ?? '', sel);
const gold = async () => Number((await text('#gold')).replace(/\D/g, ''));
const game = () => page.evaluate(() => {
  const c = window.__commandants;
  return { me: c.me, buildings: c.buildings, regs: c.state.regs, cam: { x: c.cam.x, y: c.cam.y, z: c.cam.z } };
});
/** Place la caméra pour que le point monde (x, y) soit au pixel (sx, sy) de l'écran, au zoom z. */
const aim = (x, y, sx, sy, z) => page.evaluate(([x, y, sx, sy, z]) => {
  const c = window.__commandants.cam; c.z = z; c.x = sx - x * z; c.y = sy - y * z;
}, [x, y, sx, sy, z]);

/** Clique au milieu de l'écran sur le point monde (x, y). */
async function clickAt(x, y, opts = {}, z = 0.8) {
  await aim(x, y, 640, 300, z);
  await page.waitForTimeout(250);
  await page.mouse.click(640, 300, opts);
}
const mineOf = (what) => page.evaluate((k) => window.__commandants.mine[k], what);

test('1. rejoindre la partie : 300 or, des ouvriers déjà là, aucune caserne', async () => {
  await page.waitForFunction(() => window.__commandants, null, { timeout: 60000 });   // PixiJS initialisé
  // Écran 1 : la liste des parties ; écran 2 : la préparation, où l'on choisit d'abord sa couleur
  await page.locator('.game-card', { hasText: 'Partie publique' }).click();
  await page.waitForSelector('#seats [data-seat="2"]');
  assert.equal(await page.locator('#start').isEnabled(), false, 'pas de départ sans couleur');
  await page.click('#seats [data-seat="2"]');
  await page.waitForFunction(() => window.__commandants.me === 2);
  await page.click('#seats [data-seat="0"]');                            // changer d'avis : la place d'avant se libère
  await page.waitForFunction(() => window.__commandants.me === 0 && window.__commandants.mine);
  // Personnage et faction : deux cases, une seule fiche ouverte à la fois ; annuler ne change rien
  await page.click('#box-hero');
  assert.equal(await page.locator('#picker .spell').count(), 4);
  await page.click('#picker .tile[data-id="taiko"]');
  await page.click('#picker [data-choose]');
  await page.waitForFunction(() => /Taiko/.test(document.getElementById('box-hero').innerText));
  await page.click('#box-faction');
  await page.click('#picker .tile[data-id="nains"]');
  assert.equal(await page.locator('#picker .troop').count(), 6);
  assert.equal(await page.locator('#picker .spell').count(), 0);
  await page.keyboard.press('Escape');                                  // ferme la fiche, pas le menu
  assert.match(await text('#box-faction'), /Royaume/);
  await page.click('#box-hero');
  await page.click('#picker .tile[data-id="socle"]');
  await page.click('#picker [data-choose]');
  await page.waitForFunction(() => /Polyvalent/.test(document.getElementById('box-hero').innerText) && !/Taiko/.test(document.getElementById('box-hero').innerText));
  await page.keyboard.press('Escape');                                  // ferme le menu : le salon reste ouvert
  await page.waitForFunction(() => document.getElementById('menu').hidden);
  assert.equal(await gold(), 300);
  assert.ok((await mineOf('workers')).length >= 4, 'on commence avec plusieurs ouvriers');
  assert.deepEqual(await mineOf('barracks'), []);
  assert.equal(await page.locator('#recruit button[data-kind]:not(.worker):not([disabled])').count(), 0, 'rien à recruter');
  assert.equal(await page.locator('#build-list').isVisible(), false, 'pas de construction sans ouvrier choisi');
});

test('2. raccourcis : sans ouvrier, B ne pose rien ; N en choisit un, le panneau « Bâtir » s\'ouvre', async () => {
  const wiggle = async () => { await page.mouse.move(600, 280); await page.mouse.move(640, 300, { steps: 3 }); };
  const tipHidden = () => page.evaluate(() => document.getElementById('place-tip').hidden);
  await page.keyboard.press('b');
  await wiggle();
  assert.equal(await tipHidden(), true);
  await page.keyboard.press('n');
  await page.waitForSelector('#build-list button');
  assert.match(await text('#build-list'), /Tour/);
  assert.match(await text('#build-list'), /Palissade/);
  await page.keyboard.press('b');
  await wiggle();
  await page.waitForFunction(() => !document.getElementById('place-tip').hidden);
  await page.keyboard.press('Escape');
  await page.waitForFunction(() => document.getElementById('place-tip').hidden);
  await page.keyboard.press('y');                                       // l'atelier coûte 400 : refusé avec 300 or
  await wiggle();
  assert.equal(await tipHidden(), true);
});

test('3. bestiaire (I) puis vague annoncée : les vignettes totalisent les ennemis attendus', async () => {
  await page.keyboard.press('i');
  await page.waitForSelector('#bestiary:not([hidden]) .mobtile');
  assert.match(await text('#bestiary .head'), /0 \/ \d+ rencontrés/);       // invité neuf : rien de découvert
  assert.match(await text('#bestiary .sheet'), /\?\?\?/);
  await page.keyboard.press('Escape');
  await page.waitForFunction(() => document.getElementById('bestiary').hidden);
  await page.evaluate(() => window.__commandants.net.send({ t: 'session', action: 'start' }));
  await page.waitForSelector('.vig.main');
  const sum = await page.evaluate(() => [...document.querySelectorAll('.vig b')]
    .reduce((n, b) => n + Number(b.textContent.replace(/\D/g, '')), 0));
  const announced = Number((await text('#wave .wm span')).replace(/\D/g, ''));
  assert.ok(announced > 0 && sum === announced, `${sum} dans les vignettes, ${announced} annoncés`);
  await page.waitForSelector('#scores-btn:not([hidden])');                   // tableau des scores : tant que Tab est tenu
  await page.keyboard.down('Tab');
  await page.waitForSelector('#scores:not([hidden]) .players');
  assert.equal(await page.locator('#scores [data-owner]').count(), 4);
  await page.keyboard.up('Tab');
  await page.waitForFunction(() => document.getElementById('scores').hidden);
});

test('4. un ouvrier pose une caserne et la bâtit ; arrêté, le chantier est en pause ; un autre le reprend', async () => {
  await page.keyboard.press('n');
  await page.locator('#build-list button[data-hall]').first().click();
  const [bx, by] = await page.evaluate(() => window.__commandants.info.base);
  let spot = null;
  for (const [dx, dy] of [[275, -206], [-275, -206], [330, 130], [-330, 130], [230, 260], [-230, 260], [0, 330]]) {
    await aim(bx + dx, by + dy, 640, 300, 0.8);
    await page.mouse.move(630, 300); await page.mouse.move(640, 300);
    await page.waitForTimeout(200);
    if (await page.evaluate(() => { const t = document.getElementById('place-tip'); return !t.hidden && t.className === ''; })) { spot = [bx + dx, by + dy]; break; }
  }
  assert.ok(spot, 'aucun emplacement permis près du château');
  await page.mouse.click(640, 300);
  const site = () => page.evaluate(() => { const c = window.__commandants; return c.buildings.find((b) => b.owner === c.me && b.type === 0); });
  await page.waitForFunction(() => { const c = window.__commandants; return c.buildings.some((b) => b.owner === c.me && b.prog > 3); }, null, { timeout: 20000 });
  await page.keyboard.press('Shift+S');                                 // arrêter = mettre en pause
  await page.waitForFunction(() => { const c = window.__commandants; return c.buildings.some((b) => b.owner === c.me && b.stall === 2); });
  const paused = (await site()).prog;
  await page.waitForTimeout(1200);
  assert.ok(Math.abs((await site()).prog - paused) <= 1, 'un chantier en pause n\'avance pas');
  await clickAt(...spot);
  await page.waitForSelector('#bld-box button[data-act=help]');
  assert.match(await text('#bld-box'), /en pause/);
  await page.evaluate(() => {                                            // tous les ouvriers : plus vite
    const c = window.__commandants;
    c.crew.clear();
    for (const w of c.workers) c.crew.add(w.id);
  });
  await clickAt(...spot, { button: 'right' });
  await page.waitForFunction(() => { const c = window.__commandants; return c.buildings.some((b) => b.owner === c.me && b.done); }, null, { timeout: 40000 });
});

test('5. la caserne finie montre ses troupes à venir, s\'améliore, recrute dans SA file ; clic droit sur la carte = annuler', async () => {
  const b = await page.evaluate(() => { const c = window.__commandants; return c.buildings.find((x) => x.owner === c.me && x.done); });
  await page.keyboard.press('Escape');
  await clickAt(b.x, b.y);
  await page.waitForSelector('#bld-box button[data-act=recruit]');
  const [kind, next] = await page.evaluate((h) => window.__commandants.info.halls[h].tiers, b.hall);
  const card = (k) => page.locator(`#bld-box button[data-act=recruit][data-kind="${k}"]`);
  assert.match(await card(next).innerText(), /T2/);                       // annoncée à l'avance...
  assert.ok(await card(next).isDisabled(), '... mais pas cliquable avant l\'amélioration');
  assert.match(await text('#ctx-title'), /caserne/i);
  // Assez d'or pour deux régiments : les ouvriers en rapportent, mais on n'attend pas si longtemps ici
  const cost = await page.evaluate((k) => window.__commandants.info.costs[k], kind);
  await page.evaluate(() => { const c = window.__commandants; c.net.send({ t: 'work', do: 'mine', id: 0, u: c.workers.map((w) => w.id) }); });
  await page.waitForFunction((n) => window.__commandants.mine.gold >= n, cost, { timeout: 60000 });
  // Le bouton ne doit pas être recréé quand rien ne change : un clic à cheval sur deux boutons serait perdu
  await page.waitForSelector('#bld-box button[data-act=recruit]:not([disabled])');
  // Améliorer puis annuler : remboursé en entier, la file attend pendant ce temps
  const up = () => page.evaluate((id) => window.__commandants.buildings.find((x) => x.id === id).up, b.id);
  const spent = await gold();
  // Double-clic : le 2e clic part dès que l'amélioration est vue en cours. Fait DANS la page : un clic de Playwright peut
  // prendre plus d'une seconde sur une machine lente (GitHub), et ce ne serait plus un double-clic
  const after = await page.evaluate(async (id) => {
    const c = window.__commandants;
    const click = () => document.querySelector('#bld-box button[data-act=upgrade]').click();
    click();
    while (c.buildings.find((x) => x.id === id).up < 0) await new Promise((r) => { setTimeout(r, 5); });
    const left = c.mine.gold;
    click();
    return left;
  }, b.id);
  assert.ok(after < spent);
  await page.waitForTimeout(1100);
  assert.ok(await up() >= 0, 'un double-clic ne doit pas annuler');
  await page.locator('#bld-box button[data-act=upgrade]').click();
  await page.waitForFunction((id) => window.__commandants.buildings.find((x) => x.id === id).up < 0, b.id);
  assert.ok(await up() === -1 && await gold() >= spent);
  await page.evaluate(() => { window.__btn = document.querySelector('#bld-box button[data-act=recruit]'); });
  await page.waitForTimeout(1500);
  assert.ok(await page.evaluate(() => window.__btn.isConnected), 'le panneau recrée ses boutons sans raison');
  await card(kind).click();
  await page.waitForFunction(() => window.__commandants.mine.barracks[0]?.[3] >= 0);       // un régiment sort, homme par homme
  await page.waitForFunction((k) => document.querySelector(`#recruit button[data-kind="${k}"] .q`)?.textContent === '×1', kind);
  await page.locator('#recruit button.worker').click({ button: 'right', force: true });    // rien en formation : sans effet
});

test('6. double-clic sur un régiment : sélectionne ses semblables visibles', async () => {
  const { me, regs } = await game();
  const mine = regs.filter((r) => r.owner === me && r.kind !== 12);
  const twin = mine.find((r) => mine.filter((o) => o.kind === r.kind).length >= 2);
  assert.ok(twin, 'le Royaume démarre avec 2 régiments d\'un même type');
  await aim(twin.cx, twin.cy, 640, 350, 0.3);
  await page.waitForTimeout(300);
  await page.mouse.click(640, 350);
  await page.waitForFunction(() => document.querySelectorAll('#hud .rc').length === 1);
  // Enchaîné exprès : clic puis double-clic = 3 clics rapides, la sélection élargie doit tenir
  await page.mouse.dblclick(640, 350);
  await page.waitForFunction(() => document.querySelectorAll('#hud .rc').length >= 2);
});

test('7. aucune erreur JavaScript pendant tout le parcours', () => {
  assert.deepEqual(errors, []);
});
