import test from 'node:test';
import assert from 'node:assert/strict';
import { ATTACK_VOICE, GAP_MIN, KIND_COOLDOWN, pickAttack, RECIPE_GAIN, RECIPES } from '../src/attackvoices.js';
import { KIND_NAMES } from '../src/atlas.js';
import { MONSTER_KINDS } from '../src/impacts.js';

test('chaque type serveur a une entrée ; chaque troupe (et le héros) a sa signature', () => {
  assert.equal(ATTACK_VOICE.length, KIND_NAMES.length);
  for (let k = 0; k < KIND_NAMES.length; k++) {
    const v = ATTACK_VOICE[k];
    if (k >= 51 && k <= 58) { assert.equal(v, null, `${k} : un ouvrier ne se bat pas`); continue; }
    if (MONSTER_KINDS.has(k)) {
      if (k !== 15) assert.equal(v, null, `${k} ${KIND_NAMES[k]} : monstre de mêlée, pas de signature`);
      continue;
    }
    assert.ok(v, `${k} ${KIND_NAMES[k]} n'a pas de son d'attaque`);
    assert.ok(RECIPES.includes(v[0]), `${k} : recette inconnue ${v[0]}`);
    assert.ok(RECIPE_GAIN[v[0]] > 0, `${k} : recette sans gain mesuré`);
    assert.ok(v[1] > 0.5 && v[1] < 1.6, `${k} : hauteur ${v[1]}`);
    assert.ok(v[2] > 0 && v[2] <= 1.2, `${k} : volume ${v[2]}`);
  }
});

test('rien avant l\'heure, puis un son, puis un écart d\'au moins GAP_MIN', () => {
  const counts = new Array(KIND_NAMES.length).fill(0);
  counts[0] = 10;
  counts[2] = 30;
  const st = { next: 5, last: {} };
  assert.equal(pickAttack(counts, null, st, 4), null);
  const a = pickAttack(counts, null, st, 5, () => 0);
  assert.ok(a);
  assert.ok(st.next >= 5 + GAP_MIN);
  assert.equal(pickAttack(counts, null, st, 5.1), null);
});

test('un même type ne se répète pas avant KIND_COOLDOWN : l\'autre type passe', () => {
  const counts = new Array(KIND_NAMES.length).fill(0);
  counts[0] = 40;
  counts[3] = 1;
  const st = { next: 0, last: {} };
  const first = pickAttack(counts, null, st, 0, () => 0);    // tirage bas : le premier type (épéistes)
  assert.equal(first.kind, 0);
  const second = pickAttack(counts, null, st, st.next, () => 0);
  assert.equal(second.kind, 3);                              // épéistes en recharge : les mages se font entendre
  assert.equal(pickAttack(counts, null, st, st.next), null); // les deux en recharge
  assert.ok(pickAttack(counts, null, st, KIND_COOLDOWN + 0.5));
});

test('les monstres et les types absents ne jouent rien ; mes troupes passent en priorité', () => {
  const counts = new Array(KIND_NAMES.length).fill(0);
  counts[5] = 100;                                           // gobelins : pas de signature
  assert.equal(pickAttack(counts, null, { next: 0, last: {} }, 0), null);
  counts[0] = 1;
  counts[1] = 1;
  let mineFirst = 0;
  const mine = new Set([1]);
  for (let i = 0; i < 400; i++) {
    const r = ((i * 0.6180339) % 1);
    if (pickAttack(counts, mine, { next: 0, last: {} }, 0, () => r).kind === 1) mineFirst++;
  }
  assert.ok(mineFirst > 260, `mes lanciers choisis ${mineFirst} fois sur 400`);
});
