import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { CUES, EVENTS, SPELL_CUES, abilityFamily, abilityFx, abilityShape, deathEvent, heroEvents, regenStarts, spellCue }
  from '../src/gamefx.js';
import { CUE_RECIPES } from '../src/audio.js';
import { SPELL_ANIMS } from '../src/vfx.js';

const index = JSON.parse(readFileSync(new URL('../public/vfx/index.json', import.meta.url), 'utf8'));

test('chaque son d\'événement a sa recette, et chaque recette sert', () => {
  assert.deepEqual([...CUES].sort(), Object.keys(CUE_RECIPES).sort());
  for (const c of Object.values(SPELL_CUES)) assert.ok(CUES.includes(c), c);
  for (const e of Object.values(EVENTS)) assert.ok(CUES.includes(e.cue), e.cue);
});

test('chaque animation d\'événement, de compétence et de sort existe dans le catalogue', () => {
  for (const e of Object.values(EVENTS)) assert.ok(index[e.anim], e.anim);
  for (const a of Object.values(SPELL_ANIMS)) assert.ok(index[a], a);
  for (const a of [{ atk: 2.5 }, { atk: 1.6 }, { taken: 0.5 }, { speed: 1.6 }, { morale: 30 }]) {
    const fx = abilityFx(a, 120);
    assert.ok(index[fx.anim], fx.anim);
    assert.ok(CUES.includes(fx.cue));
  }
});

test('familles de compétences : arcanes, attaque, défense, vitesse, moral', () => {
  assert.equal(abilityFamily({ atk: 2.5, taken: 1, speed: 1 }), 'arcane');
  assert.equal(abilityFamily({ atk: 1.6, taken: 1.3, speed: 1 }), 'power');
  assert.equal(abilityFamily({ atk: 1, taken: 0.5, speed: 1 }), 'shield');
  assert.equal(abilityFamily({ atk: 1, taken: 1, speed: 1.6 }), 'gallop');
  assert.equal(abilityFamily({ atk: 1, taken: 1, speed: 1, morale: 30 }), 'horn');
  assert.ok(abilityFx({ taken: 0.5 }, 200).size > 200, 'la bulle couvre le régiment');
});

test('sons des sorts : dé, cartes, duel', () => {
  for (const stage of ['roll', 'ready', 'again', 'save', 'miss', 'bust', 'boom']) {
    assert.ok(CUES.includes(spellCue({ spell: 'gambler_die', stage, face: 4, n: 0 })), stage);
  }
  assert.equal(spellCue({ spell: 'gambler_roll', foe: 2, faces: 6 }), 'coins');
  assert.equal(spellCue({ spell: 'gambler_roll', foe: 2, faces: 12, good: true }), 'thunder');
  assert.equal(spellCue({ spell: 'gambler_hand', cards: ['Coupe'] }), 'card');
  assert.equal(spellCue({ spell: 'paladin_shove' }), 'slam');
  assert.equal(spellCue({ spell: 'inconnu' }), null);
});

test('événements : héros (niveau, mort, retour), mines, régénération, grosses morts', () => {
  const a = [{ owner: 0, level: 3, dead: false }, { owner: 1, level: 2, dead: true }, { owner: 2, level: 1, dead: false }];
  const b = [{ owner: 0, level: 4, dead: false }, { owner: 1, level: 2, dead: false }, { owner: 2, level: 1, dead: true }];
  assert.deepEqual(heroEvents(a, b), [{ owner: 0, ev: 'levelUp' }, { owner: 1, ev: 'heroBack' }, { owner: 2, ev: 'heroDeath' }]);
  assert.deepEqual(heroEvents(null, b), []);
  assert.deepEqual(regenStarts({ 3: [1, 1, 1, 7.9], 4: [1, 0.5, 1, 0] }, { 3: [1, 1, 1, 7.5], 4: [1, 0.5, 1, 8], 5: [1, 1, 1, 8] }), [4, 5]);
  assert.equal(deathEvent(16), 'bossDeath');
  assert.equal(deathEvent(14), 'bigDeath');
  assert.equal(deathEvent(5), null);
});

test('chaque son d\'événement finit avant d\'être débranché (VOICE_LIFE 1,8 s), et le feu crépite sans rythme régulier', () => {
  const record = (recipe) => {
    const bursts = [];
    let end = 0;
    const s = {
      lowpass: (d) => d,
      noiseBurst: (d, t, len) => { bursts.push(t); end = Math.max(end, t + len); return { frequency: { exponentialRampToValueAtTime() {} } }; },
      tone: (d, t, f0, f1, len) => { end = Math.max(end, t + len); },
    };
    recipe(s, null, 0);
    return { bursts, end };
  };
  for (const [name, recipe] of Object.entries(CUE_RECIPES)) assert.ok(record(recipe).end <= 1.8, name);
  for (const name of ['meteor', 'fireball']) {
    const pops = record(CUE_RECIPES[name]).bursts.filter((t) => t > 0.35);
    assert.ok(pops.length >= 8, `${name} : ${pops.length} braises`);
    const gaps = pops.slice(1).map((t, i) => t - pops[i]);
    assert.ok(Math.max(...gaps) > 2 * Math.min(...gaps), name);
  }
});

test('compétences des nains : image, son, et contour de la zone touchée', () => {
  for (const ability of ['thunderclap', 'salvo', 'shockwave', 'barricade', 'grapeshot', 'designate', 'precision', 'detonation', 'sap']) {
    const fx = abilityFx({ ability, atk: 1 }, 100);
    assert.ok(index[fx.anim] && CUES.includes(fx.cue) && fx.size >= 60, ability);
  }
  const line = abilityShape({ line: [0, -50, 0, 50], zone: 90, ang: 0 });      // front vertical, face à droite
  const xs = line.map((p) => p[0]);
  const ys = line.map((p) => p[1]);
  assert.ok(Math.abs(Math.max(...xs) - 90) < 1 && Math.abs(Math.min(...xs) + 90) < 1);
  assert.ok(Math.abs(Math.max(...ys) - 140) < 1 && Math.abs(Math.min(...ys) + 140) < 1);
  for (const [l, ang] of [[[0, -50, 0, 50], 0], [[0, 50, 0, -50], 0], [[-50, 0, 50, 0], Math.PI / 2]]) {   // pilums : rien derrière
    const f = abilityShape({ line: l, zone: 90, ang, ahead: true });
    const on = f.map(([x, y]) => x * Math.cos(ang) + y * Math.sin(ang));
    const side = f.map(([x, y]) => Math.abs(-x * Math.sin(ang) + y * Math.cos(ang)));
    assert.ok(Math.min(...on) > -1e-6 && Math.abs(Math.max(...on) - 90) < 1e-6 && Math.abs(Math.max(...side) - 140) < 1e-6);
  }
  const cone = abilityShape({ x: 0, y: 0, ang: 0, cone: 230, back: 60, half: 0.61 });
  assert.ok(Math.abs(Math.max(...cone.map((p) => p[0])) - 230) < 1);
  assert.ok(Math.min(...cone.map((p) => p[0])) > -1, "rien derrière les pièces");
  assert.equal(abilityShape({ wall: [1, 2], ang: 0 }), null);
});
