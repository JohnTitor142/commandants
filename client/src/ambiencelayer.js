// Ambiance, côté Pixi (les calculs sont dans ambience.js) : `mist` = brume (shader, sur le terrain, SOUS les unités),
// `air` = fumées, braises et flammes (un seul lot de particules), `halo` = lueur autour des effets de sorts (réglage).
// Comme les lumières : sans WebGL, ni brume ni halo ; les fumées marchent partout.
import { Container, GlProgram, Graphics, Mesh, Particle, ParticleContainer, Rectangle, RenderTexture, Shader, Sprite, Texture } from 'pixi.js';
import { BOOM_TIME, boomOf, boomPuffs, HAZE_MAX, hurt, MIST_MAX, mistAt, puffs, smokePixels, VENTS } from './ambience.js';
import { FLAMES, INK, LAMP_K, VERT } from './lightlayer.js';
import { HALL_AX, HALL_AY, HALL_SCALE } from './decor.js';
import { rgb } from './lighting.js';

const NEAR = 0.3;                  // zoom : plus loin, une bouffée ferait moins de 5 px d'écran
const SPOTS = 8;                   // nappes de brume maudite à la fois (arrivées de la horde, nids)
const MAX_PARTICLES = 900;

const MIST_FRAG = `precision highp float;
in vec2 vUV;
in vec2 vWorld;
uniform sampler2D uLamps;
uniform sampler2D uClouds;
uniform vec3 uLit;
uniform vec3 uHome;
uniform vec2 uSize;
uniform float uLampOn;
uniform float uMist;
uniform float uTime;
uniform vec4 uSpots[8];
void main() {
  if (vWorld.x < 0.0 || vWorld.y < 0.0 || vWorld.x > uSize.x || vWorld.y > uSize.y) discard;
  vec2 p = floor(vWorld / 4.0) * 4.0;                      // en gros pixels, comme le sol
  float n = texture2D(uClouds, p / 2300.0 + uTime * vec2(0.0042, 0.0012)).r * 0.6
    + texture2D(uClouds, p / 900.0 + uTime * vec2(0.0088, -0.0031)).r * 0.4;
  // Les feux du camp la dissipent : le château reste net
  float m = uMist * smoothstep(0.38, 0.66, n) * smoothstep(uHome.z, uHome.z * 2.4, distance(p, uHome.xy));
  float s = 0.0;
  for (int i = 0; i < 8; i++) {
    vec4 w = uSpots[i];
    if (w.w > 0.0) s = max(s, w.w * (1.0 - smoothstep(0.15, 1.0, distance(p, w.xy) / w.z)));
  }
  s *= smoothstep(0.35, 0.62, n);
  float a = max(m * ${MIST_MAX.toFixed(3)}, s * ${HAZE_MAX.toFixed(3)});
  float dither = mod(p.x / 4.0 + p.y / 4.0, 2.0) * 0.5 + mod(p.y / 4.0, 2.0) * 0.25;
  a = floor(a * 48.0 + dither) / 48.0;
  vec3 color = mix(vec3(0.87, 0.92, 0.95), vec3(0.62, 0.42, 0.78), s / max(m + s, 0.001));
  vec3 light = uLit + texture2D(uLamps, vUV).rgb * uLampOn;
  gl_FragColor = vec4(min(color * light, 1.0) * a, a);
}`;
// Halo : la petite image des effets, floutée par deux couronnes de lectures, ajoutée par-dessus le jeu
const HALO_FRAG = `precision highp float;
in vec2 vUV;
uniform sampler2D uGlow;
uniform vec2 uPx;
uniform float uForce;
vec3 bright(vec2 o) {
  vec3 c = texture2D(uGlow, vUV + o * uPx).rgb;
  return c * smoothstep(0.35, 0.8, max(c.r, max(c.g, c.b)));
}
void main() {
  vec3 sum = bright(vec2(0.0)) * 2.0;
  for (int i = 0; i < 8; i++) {
    float a = float(i) * 0.7854;
    vec2 d = vec2(cos(a), sin(a));
    sum += bright(d * 1.7) * 1.2 + bright(vec2(d.x * 0.924 - d.y * 0.383, d.x * 0.383 + d.y * 0.924) * 4.2) * 0.7 + bright(d * 7.5) * 0.35;
  }
  // Presque rien SUR l'effet lui-même : ses pixels dessinés restent lisibles, seul son pourtour rayonne
  vec3 own = texture2D(uGlow, vUV).rgb;
  float inside = smoothstep(0.12, 0.5, max(own.r, max(own.g, own.b)));
  gl_FragColor = vec4(sum / 20.0 * uForce * (1.0 - 0.85 * inside), 1.0);
}`;

/** Planche des particules : 3 fumées, 3 flammes, 1 braise ; tout sur UNE image, donc un seul lot de dessin. */
function sheet() {
  const c = document.createElement('canvas');
  [c.width, c.height] = [80, 32];
  const ctx = c.getContext('2d');
  const frames = {};
  let x = 0;
  const add = (name, w, h, data) => {
    const t = document.createElement('canvas');
    [t.width, t.height] = [w, h];
    t.getContext('2d').putImageData(new ImageData(data, w, h), 0, 0);
    ctx.drawImage(t, x, 0);
    frames[name] = [x, 0, w, h];
    x += w + 1;
  };
  [7, 11, 16].forEach((n, i) => add(`smoke${i}`, n, n, smokePixels(n, i + 1)));
  FLAMES.forEach((rows, i) => {
    const d = new Uint8ClampedArray(7 * 9 * 4);
    rows.forEach((row, y) => [...row].forEach((k, j) => { if (INK[k]) d.set([...INK[k], 255], (y * 7 + j) * 4); }));
    add(`flame${i}`, 7, 9, d);
  });
  add('ember', 1, 1, new Uint8ClampedArray([255, 255, 255, 255]));
  const base = Texture.from(c);
  base.source.scaleMode = 'nearest';
  return Object.fromEntries(Object.entries(frames).map(([n, f]) => [n, new Texture({ source: base.source, frame: new Rectangle(...f) })]));
}

export class AmbienceLayer {
  constructor(app, lamps) {
    this.app = app;
    this.lamps = lamps;
    this.tex = sheet();
    this.mist = new Container();
    this.halo = new Container();
    this.air = new ParticleContainer({ texture: this.tex.ember,
      dynamicProperties: { position: true, vertex: true, uvs: true, rotation: false, color: true } });
    this.pool = [];
    this.vents = [];
    this.wounds = [];
    this.booms = [];
    this.starts = [];
    this.was = 0;
    if (!lamps.ok) return;
    this.mistShader = new Shader({
      glProgram: GlProgram.from({ vertex: VERT, fragment: MIST_FRAG, name: 'brume' }),
      resources: { uLamps: lamps.lampRT.source, uClouds: lamps.cloudTex.source,
        mist: { uView: { value: new Float32Array(4), type: 'vec4<f32>' }, uLit: { value: new Float32Array(3), type: 'vec3<f32>' },
          uHome: { value: new Float32Array(3), type: 'vec3<f32>' }, uSize: { value: new Float32Array(2), type: 'vec2<f32>' }, uLampOn: { value: 0, type: 'f32' }, uMist: { value: 0, type: 'f32' },
          uTime: { value: 0, type: 'f32' }, uSpots: { value: new Float32Array(4 * SPOTS), type: 'vec4<f32>', size: SPOTS } } },
    });
    this.mistMesh = new Mesh({ geometry: lamps.quad, shader: this.mistShader });
    this.mist.addChild(this.mistMesh);

    this.haloRT = RenderTexture.create({ width: 8, height: 8, dynamic: true });
    this.haloRoot = new Container();
    this.haloCam = new Container();
    this.haloSprites = new Container();
    this.haloCam.addChild(this.haloSprites);
    this.haloRoot.addChild(this.haloCam);
    this.haloShader = new Shader({
      glProgram: GlProgram.from({ vertex: VERT, fragment: HALO_FRAG, name: 'halo' }),
      resources: { uGlow: this.haloRT.source,
        halo: { uView: { value: new Float32Array(4), type: 'vec4<f32>' }, uPx: { value: new Float32Array(2), type: 'vec2<f32>' }, uForce: { value: 1.5, type: 'f32' } } },
    });
    this.haloMesh = new Mesh({ geometry: lamps.quad, shader: this.haloShader });
    this.haloMesh.blendMode = 'add';
    this.halo.addChild(this.haloMesh);
  }

  /** Effets dont le halo rayonne : `sprites` = calque de Sprites, `graphics` = dessins des héros (contexte partagé). */
  haloFrom(sprites, graphics) {
    this.haloSrc = sprites;
    if (this.lamps.ok) for (const g of graphics) this.haloCam.addChild(new Graphics(g.context));
  }

  setMap(h) {
    this.home = h.base;
    this.size = [h.w, h.h];
    this.starts = (h.paths || []).map((p) => ({ x: p.points[0][0], y: p.points[0][1], r: 850, a: 1 }));
    this.booms.length = 0;
  }

  setBuildings(list) {
    this.vents = [];
    this.wounds = [];
    for (const b of list) {
      if (!b.done) continue;
      for (const [kind, cx, cy] of (b.type === 0 && VENTS[`${b.hall}:${Math.max(1, b.tier)}`]) || []) {
        this.vents.push({ kind, x: b.x + (cx - HALL_AX) * HALL_SCALE, y: b.y + (cy - HALL_AY) * HALL_SCALE, seed: b.id * 7 + cx });
      }
      if (![2, 4, 5, 6].includes(b.type))          // (pas les murs)
        this.wound(b.x, b.y, b.hp, b.type === 1 ? 0.45 : 1, b.id);
    }
  }

  wound(x, y, hp, size, seed) {
    const level = hurt(hp);
    if (!level) return;
    this.wounds.push({ kind: 'damage', x, y: y - 40 * size, seed });
    if (level < 2) return;
    this.wounds.push({ kind: 'burning', x, y: y - 14, seed: seed + 3 }, { kind: 'blaze', x, y: y - 8, seed: seed + 5 });
    for (const [dx, dy, k] of [[-44, 6, 3], [30, 14, 4], [4, -34, 3], [-14, 20, 3], [48, -10, 3]]) this.wounds.push({ flame: k, x: x + dx * size, y: y + dy * size, seed: seed + dx });
  }

  /** Lampes de l'ambiance : les incendies éclairent. */
  lights(out) {
    for (const w of this.wounds) if (w.kind === 'blaze') out.push({ x: w.x, y: w.y, r: 260, color: 0xff7a28, a: 0.85 + 0.1 * Math.sin(this.lamps.now * 11 + w.seed), glow: 0.3 });
  }

  /**
   * À chaque image, après `lamps.end`. `cam`, `now` (s), `day`, `night` 0..1 ; `extra` = sources du moment { kind, x, y, seed } ;
   * `nests` = nappes maudites en plus ; `fxs` = effets de vfx.js en cours.
   */
  update(cam, now, view, day, { live, halo, extra, nests, fxs, light }) {
    const { lamps } = this;
    for (const f of fxs) {
      if (f.boomed) continue;
      f.boomed = true;
      const b = boomOf(f);
      if (b) this.booms.push(b);
    }
    this.booms = this.booms.filter((b) => now < b.t0 + BOOM_TIME);
    this.air.visible = live && cam.z >= NEAR;
    if (this.air.visible) this.drawAir(now, view, extra, light);
    this.mist.visible = live && lamps.on;
    if (this.mist.visible) this.drawMist(now, view, day, nests);
    this.halo.visible = halo && lamps.on;
    if (this.halo.visible) this.drawHalo(cam, view);
  }

  drawAir(now, [x0, y0, x1, y1], extra, light) {
    const { lamps } = this;
    const list = this.air.particleChildren;
    const out = [];
    const seen = (s) => s.x > x0 - 130 && s.x < x1 + 90 && s.y > y0 - 60 && s.y < y1 + 170;
    for (const group of [this.vents, this.wounds, extra]) {
      for (const s of group) {
        if (!seen(s)) continue;
        if (s.flame) out.push({ art: `flame${Math.floor(now * 9 + s.seed * 1.3) % 3}`, x: s.x, y: s.y, tint: 0xffffff, a: 1, lit: true, k: s.flame });
        else puffs(s, now, out);
      }
      if (out.length > MAX_PARTICLES) break;
    }
    for (const b of this.booms) if (seen(b)) boomPuffs(b, now, out);
    const n = Math.min(out.length, MAX_PARTICLES);
    for (let i = 0; i < n; i++) {
      const o = out[i];
      const tex = this.tex[o.art];
      const p = this.pool[i] ??= new Particle({ texture: tex, anchorX: 0.5, anchorY: 0.5 });
      p.texture = tex;
      p.anchorY = o.k ? 1 : 0.5;
      p.x = o.x;
      p.y = o.y;
      p.scaleX = p.scaleY = o.k ?? 3;
      p.tint = o.lit ? o.tint : lamps.on ? lamps.tint(o.tint, o.x, o.y) : light(o.tint);
      p.alpha = o.a;
      list[i] = p;
    }
    if (list.length !== n || this.was !== n) { list.length = n; this.was = n; this.air.update(); }
  }

  drawMist(now, [x0, y0, x1, y1], day, nests) {
    const u = this.mistShader.resources.mist.uniforms;
    const spots = [...this.starts, ...nests].filter((s) => s.x + s.r > x0 && s.x - s.r < x1 && s.y + s.r > y0 && s.y - s.r < y1).slice(0, SPOTS);
    u.uMist = mistAt(day);
    this.mistMesh.visible = u.uMist > 0.01 || spots.length > 0;
    if (!this.mistMesh.visible) return;
    u.uSpots.fill(0);
    spots.forEach((s, i) => u.uSpots.set([s.x, s.y, s.r, s.a], i * 4));
    u.uView.set([x0, y0, x1 - x0, y1 - y0]);
    u.uLit.set(rgb(this.lamps.sky.lit));
    u.uLampOn = this.lamps.sky.dark > 0 ? 1 : 0;
    u.uTime = now;
    if (this.size) u.uSize.set(this.size);
    if (this.home) u.uHome.set([this.home[0], this.home[1], this.home[2] * 1.6]);
    this.mistMesh.position.set(x0, y0);
    this.mistMesh.scale.set(x1 - x0, y1 - y0);
  }

  drawHalo(cam, [x0, y0, x1, y1]) {
    const { app, haloRT } = this;
    const [w, h] = [Math.ceil(app.screen.width * LAMP_K), Math.ceil(app.screen.height * LAMP_K)];
    if (haloRT.width !== w || haloRT.height !== h) haloRT.resize(w, h);
    let n = 0;
    for (const s of this.haloSrc.children) {
      if (!s.visible) continue;
      const o = this.haloSprites.children[n] ?? this.haloSprites.addChild(new Sprite());
      n++;
      o.visible = true;
      o.texture = s.texture;
      o.anchor.copyFrom(s.anchor);
      o.position.copyFrom(s.position);
      o.scale.copyFrom(s.scale);
      o.alpha = s.alpha;
      o.tint = s.tint;
      o.blendMode = s.blendMode;
    }
    for (let i = n; i < this.haloSprites.children.length; i++) this.haloSprites.children[i].visible = false;
    this.haloCam.position.set(cam.x * LAMP_K, cam.y * LAMP_K);
    this.haloCam.scale.set(cam.z * LAMP_K);
    app.renderer.render({ container: this.haloRoot, target: haloRT, clear: true, clearColor: [0, 0, 0, 1] });
    const u = this.haloShader.resources.halo.uniforms;
    u.uView.set([x0, y0, x1 - x0, y1 - y0]);
    const spread = Math.min(1.6, Math.max(0.5, cam.z));      // le halo grandit avec l'effet
    u.uPx.set([spread / w, spread / h]);
    this.haloMesh.position.set(x0, y0);
    this.haloMesh.scale.set(x1 - x0, y1 - y0);
  }
}
