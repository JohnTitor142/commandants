// Tests du décodage des snapshots (format décrit dans src/protocol.js et server/app/sim.py).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { MAX_GONE, MAX_SHOTS, Playback, regPose, WorldState } from '../src/protocol.js';

const CAP = 64;

function header(v, type, nreg, count, tick) {
  v.setUint8(0, type); v.setUint8(1, nreg); v.setUint16(2, count, true);
  v.setUint32(4, tick, true); v.setFloat32(8, 4.5, true); v.setUint32(12, 7, true);
}

function keyframe(tick, units) {
  const buf = new ArrayBuffer(16 + 19 + units.length * 8 + 2);   // + bloc des tirs vide (0)
  const v = new DataView(buf);
  header(v, 1, 1, units.length, tick);
  // régiment id 5 : en déroute (1) + en marche (bit 2) + en tortue (formation 4, bits 3-5), moral 42, 30 vivants, 5 au QG, commandant 2, type 1,
  // orientation 64/256 (= quart de tour), visée 128, largeur 10, visée 20, centre (1000, 1600), objectif (1200, 1500)
  [5, 1 | 4 | (4 << 3), 42, 30, 5, 2, 1, 64, 128, 10, 20].forEach((b, i) => v.setUint8(16 + i, b));
  [1000, 1600, 1200, 1500].forEach((w, i) => v.setUint16(27 + i * 2, w, true));
  units.forEach((u, i) => {
    const o = 35 + i * 8;
    v.setUint16(o, u.id, true); v.setUint16(o + 2, u.x, true); v.setUint16(o + 4, u.y, true);
    v.setUint8(o + 6, u.kind); v.setUint8(o + 7, u.flags);
  });
  return buf;
}

function delta(tick, aliveIds, fresh, moves, shots = []) {
  const buf = new ArrayBuffer(16 + CAP / 8 + fresh.length * 8 + moves.length * 3 + 2 + shots.length * 6);
  const v = new DataView(buf);
  header(v, 2, 0, fresh.length, tick);
  for (const id of aliveIds) v.setUint8(16 + (id >> 3), v.getUint8(16 + (id >> 3)) | (0x80 >> (id & 7)));
  let o = 16 + CAP / 8;
  for (const u of fresh) {
    v.setUint16(o, u.id, true); v.setUint16(o + 2, u.x, true); v.setUint16(o + 4, u.y, true);
    v.setUint8(o + 6, u.kind); v.setUint8(o + 7, u.flags);
    o += 8;
  }
  for (const [dx, dy, fl] of moves) { v.setInt8(o, dx); v.setInt8(o + 1, dy); v.setUint8(o + 2, fl); o += 3; }
  v.setUint16(o, shots.length, true);
  o += 2;
  for (const [id, x, y] of shots) { v.setUint16(o, id, true); v.setUint16(o + 2, x, true); v.setUint16(o + 4, y, true); o += 6; }
  return buf;
}

test('état complet puis différences', () => {
  const s = new WorldState(CAP);
  assert.equal(s.apply(delta(1, [], [], [])), false, 'delta ignoré avant le premier état complet');
  s.apply(keyframe(2, [{ id: 3, x: 800, y: 1600, kind: 5, flags: 9 }, { id: 10, x: 80, y: 80, kind: 0, flags: 0 }]));
  assert.equal(s.count, 2);
  const r0 = s.regs[0];
  assert.deepEqual({ ...r0, face: +r0.face.toFixed(4), tface: +r0.tface.toFixed(4), pface: +r0.pface.toFixed(4) }, {
    id: 5, state: 1, moving: true, form: 4, morale: 42, alive: 30, pool: 5, owner: 2, kind: 1, face: 1.5708, tface: 3.1416,
    files: 10, tfiles: 20, cx: 1000, cy: 1600, tx: 1200, ty: 1500, hero: false,
    pcx: 1000, pcy: 1600, pface: 1.5708 });                      // nouveau régiment : pas d'interpolation depuis ailleurs
  assert.equal(s.regById[5], s.regs[0], 'régiment retrouvé par son id');
  assert.equal(s.simMs, 4.5);
  // id 3 bouge, id 10 meurt, id 20 apparaît
  s.apply(delta(4, [3, 20], [{ id: 20, x: 400, y: 400, kind: 7, flags: 1 }], [[-5, 12, 10]]));
  assert.equal(s.count, 2);
  assert.equal(s.x[3], 795);
  assert.equal(s.y[3], 1612);
  assert.equal(s.flags[3], 10);
  assert.equal(s.px[3], 800, 'position précédente gardée pour interpoler');
  assert.equal(s.alive[10], 0);
  assert.deepEqual(s.gone, [{ id: 10, x: 80, y: 80, kind: 0, flags: 0 }], 'la disparition est signalée avec sa position');
  assert.equal(s.kind[20], 7);
  assert.equal(s.px[20], 400, 'une nouvelle unité ne glisse pas depuis l\'ancienne position de son id');
});

test('un id réutilisé dans le même intervalle est traité comme nouveau', () => {
  const s = new WorldState(CAP);
  s.apply(keyframe(2, [{ id: 5, x: 100, y: 100, kind: 4, flags: 0 }]));
  s.apply(delta(4, [5], [{ id: 5, x: 3000, y: 3000, kind: 6, flags: 0 }], []));
  assert.equal(s.x[5], 3000);
  assert.equal(s.kind[5], 6);
  assert.deepEqual(s.gone, [{ id: 5, x: 100, y: 100, kind: 4, flags: 0 }], 'l\'ancienne unité de cet id a disparu');
});

test('une unité qui a sauté (FLAG_JUMP) est placée d\'un coup sans être comptée morte', () => {
  const s = new WorldState(CAP);
  s.apply(keyframe(2, [{ id: 5, x: 100, y: 100, kind: 12, flags: 0x23 }]));
  s.apply(delta(4, [5], [{ id: 5, x: 3000, y: 2000, kind: 12, flags: 0x80 | 0x23 }], []));
  assert.deepEqual([s.x[5], s.y[5], s.px[5], s.py[5]], [3000, 2000, 3000, 2000], 'pas de glissade depuis le départ');
  assert.equal(s.flags[5], 0x23, 'le bit de saut ne reste pas dans les flags');
  assert.equal(s.gone.length, 0, 'pas de cadavre au point de départ');
  assert.equal(s.alive[5], 1);
});

test('regPose : un régiment glisse entre deux snapshots, par le plus court chemin pour l\'orientation', () => {
  const r = { cx: 200, cy: 100, face: 0.1, pcx: 100, pcy: 100, pface: 2 * Math.PI - 0.1 };
  const p = regPose(r, 0.5);
  assert.equal(p.cx, 150);
  assert.equal(p.cy, 100);
  assert.ok(Math.abs(p.face) < 1e-9, 'passe par 0, pas par pi');
  assert.deepEqual(regPose({ cx: 5, cy: 6, face: 1 }, 0.3), { cx: 5, cy: 6, face: 1 });
});

test('lecture différée : interpolation entre deux snapshots', () => {
  const s = new WorldState(CAP);
  const p = new Playback(s, 20, 0.2);
  p.push(keyframe(100, [{ id: 1, x: 0, y: 0, kind: 0, flags: 0 }]), 10.0);          // t serveur = 5,0 s
  p.push(delta(102, [1], [], [[80, 0, 0]]), 10.1);                                   // t serveur = 5,1 s
  assert.ok(p.update(10.2001) < 0.01, 'à 5,0 s on montre le 1er état');
  assert.equal(s.x[1], 80, 'le suivant est déjà chargé comme cible');
  assert.equal(s.px[1], 0);
  const a = p.update(10.25);                                                         // 5,05 s : à mi-chemin
  assert.ok(a > 0.45 && a < 0.55, `alpha ${a}`);
  assert.equal(p.update(10.4), 1, 'plus de snapshot : on reste sur le dernier état (pas d\'extrapolation)');
});

test('tirs visibles : lus à la fin du delta, accumulés jusqu\'à lecture', () => {
  const s = new WorldState(CAP);
  s.apply(keyframe(2, [{ id: 3, x: 800, y: 1600, kind: 2, flags: 0 }]));
  assert.deepEqual(s.shots, []);
  s.apply(delta(4, [3], [], [[1, 1, 0]], [[3, 900, 210]]));
  s.apply(delta(6, [3], [], [[1, 1, 0]], [[3, 905, 212], [3, 1000, 300]]));
  assert.equal(s.x[3], 802, 'les tirs ne décalent pas la lecture des déplacements');
  assert.deepEqual(s.shots.map((t) => [t.id, t.x, t.y]), [[3, 900, 210], [3, 905, 212], [3, 1000, 300]]);
});

test('affichage à l\'arrêt (onglet en arrière-plan) : les listes à vider restent plafonnées', () => {
  const s = new WorldState(CAP);
  const ids = Array.from({ length: 60 }, (_, i) => i);
  const born = ids.map((id) => ({ id, x: 100 + id, y: 100, kind: 5, flags: 0 }));
  s.apply(keyframe(2, born));
  let tick = 3;
  // 200 aller-retours : les 60 unités meurent puis renaissent, avec 50 tirs à chaque fois, sans que personne ne vide
  for (let i = 0; i < 200; i++) {
    s.apply(delta(tick++, [], [], [], Array.from({ length: 50 }, (_, k) => [k, 900 + i, 210])));
    s.apply(delta(tick++, ids, born, ids.map(() => [0, 0, 0])));
  }
  assert.equal(s.gone.length, MAX_GONE, 'disparitions plafonnées');
  assert.equal(s.shots.length, MAX_SHOTS, 'tirs plafonnés');
  assert.equal(s.shots.at(-1).x, 900 + 199, 'on garde les plus récents');
  assert.equal(s.count, 60, 'le décodage de l\'état, lui, reste exact');
});
