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

test('1. rejoindre la partie : le HUD apparaît avec 300 or et le panneau Bâtir', async () => {
  await page.waitForFunction(() => window.__commandants, null, { timeout: 60000 });   // PixiJS initialisé
  await page.getByRole('button', { name: /Rejoindre la partie/ }).click();
  await page.waitForFunction(() => window.__commandants && window.__commandants.me !== null);
  await page.keyboard.press('Escape');                                  // ferme le menu : le salon reste ouvert
  await page.waitForSelector('#build-list button');
  assert.equal(await gold(), 300);
  assert.match(await text('#build-list'), /Tour/);
  assert.match(await text('#build-list'), /Palissade/);
});

test('2. recruter par la carte, puis annuler par clic droit : file et or reviennent', async () => {
  const enabled = '#recruit button[data-kind]:not([disabled])';
  await page.waitForSelector(enabled);
  const kind = await page.locator(enabled).first().getAttribute('data-kind');
  const card = page.locator(`#recruit button[data-kind="${kind}"]`);
  const before = await gold();
  await card.click();
  await page.waitForFunction((k) => document.querySelector(`#recruit button[data-kind="${k}"] .q`)?.textContent === '×1', kind);
  assert.ok(await gold() < before, 'le régiment est payé tout de suite');
  await card.click({ button: 'right', force: true });   // la carte est grisée (plus assez d'or) : le clic droit marche quand même
  await page.waitForFunction((k) => document.querySelector(`#recruit button[data-kind="${k}"] .q`)?.textContent === '', kind);
  await page.waitForFunction((g) => Number(document.getElementById('gold').innerText.replace(/\D/g, '')) === g, before);
});

test('3. raccourcis de construction : B lance le placement de la tour, Échap l\'annule', async () => {
  await page.mouse.move(640, 300);
  await page.keyboard.press('b');
  await page.mouse.move(600, 280); await page.mouse.move(640, 300, { steps: 3 });
  await page.waitForFunction(() => !document.getElementById('place-tip').hidden);
  await page.keyboard.press('Escape');
  await page.waitForFunction(() => document.getElementById('place-tip').hidden);
  await page.keyboard.press('y');                                       // l'atelier coûte 400 : refusé avec 300 or
  await page.mouse.move(600, 280); await page.mouse.move(640, 300, { steps: 3 });
  assert.equal(await page.evaluate(() => document.getElementById('place-tip').hidden), true);
});

test('4. clic sur ma caserne : son panneau permet de recruter et d\'annuler', async () => {
  const { me, buildings } = await game();
  const br = buildings.find((b) => b.owner === me && b.type === 0);
  await aim(br.x, br.y, 640, 350, 0.8);
  await page.waitForTimeout(300);
  await page.mouse.click(640, 350);
  await page.waitForSelector('#bld-box button[data-act=recruit]:not([hidden])');
  assert.match(await text('#ctx-title'), /caserne/i);
  // Le bouton ne doit pas être recréé quand rien ne change : un clic à cheval sur deux boutons serait perdu
  await page.evaluate(() => { window.__btn = document.querySelector('#bld-box button[data-act=recruit]'); });
  await page.waitForTimeout(1500);
  assert.ok(await page.evaluate(() => window.__btn.isConnected), 'le panneau recrée ses boutons sans raison');
  await page.locator('#bld-box button[data-act=recruit]').click();
  await page.waitForFunction(() => /En file : 1/.test(document.getElementById('bld-box').innerText));
  await page.locator('#bld-box button[data-act=cancel]').click();
  await page.waitForFunction(() => /En file : 0/.test(document.getElementById('bld-box').innerText));
  assert.equal(await gold(), 300);
});

test('5. double-clic sur un régiment : sélectionne ses semblables visibles', async () => {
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

test('6. bestiaire (I) puis vague annoncée : les vignettes totalisent les ennemis attendus', async () => {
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
});

test('7. aucune erreur JavaScript pendant tout le parcours', () => {
  assert.deepEqual(errors, []);
});
