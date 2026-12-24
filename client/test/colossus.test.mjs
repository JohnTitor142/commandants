import test from 'node:test';
import assert from 'node:assert/strict';
import { backArc, Colossus, COLOSSUS } from '../src/colossus.js';
import { bossBars, bossNotice, comingBosses, HINTS } from '../src/bosses.js';
import { boulders, makeAoe } from '../src/bossaoe.js';
import { BOSS_KINDS, KIND_NAMES } from '../src/atlas.js';
import { traits } from '../src/bestiary.js';

test('gestes : poings levés pendant l’annonce, poing planté 5 s, puis il remarche', () => {
  const c = new Colossus();
  c.hear({ u: 7, dur: 4.5, stuck: 5 }, 10);
  c.hear({ u: 7, dur: 5, stuck: 0 }, 11);                       // éboulement : aucun geste qui l'immobilise
  assert.equal(c.col(7, false, 12), 5);
  assert.equal(c.stuck(7, 12), 0);
  assert.equal(c.col(7, false, 15), 6);
  assert.ok(Math.abs(c.stuck(7, 15) - 4.5) < 1e-9);
  assert.equal(c.col(7, false, 20), 0);
  assert.ok([1, 2, 3, 4].includes(c.col(7, true, 20)));
  assert.equal(c.col(8, false, 12), 0);
});

test('mort : il s’effondre, le tas s’efface, et son numéro repart de zéro', () => {
  const c = new Colossus();
  c.hear({ u: 7, dur: 4.5, stuck: 5 }, 0);
  c.die(7, 100, 200, 3, 5);
  assert.equal(c.col(7, false, 5.1), 0);
  assert.equal(c.fallen(5.3)[0].col, 7);
  assert.equal(c.fallen(8)[0].col, 8);
  assert.equal(c.fallen(30).length, 0);
});

test('l’arc du dos est du côté opposé à sa direction', () => {
  const pts = backArc(0, 0, 0);                                  // tourné vers l'est
  for (let i = 0; i < pts.length; i += 2) assert.ok(pts[i] < 0);
});

test('annonce : pendant la pause seulement, silhouette tant qu’on ne l’a pas rencontré, conseil', () => {
  const g = { phase: 'pause', wave: 4, waves: 20, incoming: [{ n: [[COLOSSUS, 1], [4, 90]] }, { n: [[4, 20]] }] };
  const opt = { icon: (k) => `i${k}`, names: KIND_NAMES, known: () => false };
  const html = bossNotice(g, opt);
  assert.match(html, /unknown/);
  assert.match(html, /Boss : Colosse de pierre/);
  assert.ok(html.includes(HINTS[COLOSSUS]));
  assert.doesNotMatch(bossNotice(g, { ...opt, known: () => true }), /unknown/);
  assert.equal(bossNotice({ ...g, phase: 'wave' }, opt), '');
  assert.deepEqual(comingBosses([{ n: [[18, 1]] }, { n: [[18, 1], [16, 1]] }]), [[18, 2], [16, 1]]);
  assert.match(bossNotice({ ...g, wave: 19 }, opt), /Boss final/);
});

test('chaque boss annoncé a son conseil ; dernière vague : la barre dit qu’il faut le tuer', () => {
  for (const k of BOSS_KINDS) if (k !== 74) assert.ok(HINTS[k], KIND_NAMES[k]);        // (74 : reine d'un nid, jamais dans une vague)
  assert.match(bossBars([[18, 50]], KIND_NAMES, [18]), /à tuer pour gagner/);
  assert.doesNotMatch(bossBars([[75, 50]], KIND_NAMES, [18]), /à tuer/);                // un boss resté d'une vague d'avant
});

test('éboulement : les rochers touchent le sol au moment des dégâts, un cercle seul n’en a pas', () => {
  const a = makeAoe({ id: 1, name: 'Éboulement', shape: 'circle', x: 0, y: 0, p: [90], dur: 5, n: 3 }, 0);
  assert.equal(boulders(a, 3000).length, 0);
  assert.ok(boulders(a, 4800).some((b) => b.z > 0));
  assert.ok(boulders(a, 5000).every((b) => b.z === 0 && Math.hypot(b.x, b.y) + b.r < 110));
  assert.equal(boulders(makeAoe({ id: 1, shape: 'circle', x: 0, y: 0, p: [120], dur: 5, n: 1 }, 0), 4900).length, 0);
});

test('bestiaire : dos fragile, démolisseur, poing coincé, trois régiments', () => {
  const t = traits({ boss: true, body: { front: 0.5, back: 1.75, siege: 3 }, attacks: [
    { name: 'Poing de pierre', shape: 'cone', warn: 4.5, stuck: 5, count: 1 }, { name: 'Éboulement', shape: 'circle', warn: 5, stuck: 0, count: 3 }] })
    .map((x) => x.text).join('\n');
  for (const w of [/× 1,75 par derrière, × 0,5 de face/, /× 3 dégâts contre les bâtiments/, /coincé 5 s/, /sur 3 régiments différents/]) assert.match(t, w);
});
