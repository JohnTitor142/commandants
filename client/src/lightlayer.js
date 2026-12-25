// Lumière du champ de bataille, côté Pixi (les calculs sont dans lighting.js). Deux petites images hors écran, refaites à
// chaque image : `mask` (canal alpha = où il y a de l'ombre) et `lamps` (couleur des lampes, sorts, explosions), puis un
// SHADER plein écran posé entre le terrain et les unités : terrain x (ciel, ombre, nuages + lampes). Le tout coûte deux
// passes de rendu et un quadrilatère, quel que soit le nombre de lampes. main.js place `veil`, `lit` et `glow` dans la scène.
import { Container, Filter, GlProgram, Geometry, Matrix, Mesh, Particle, ParticleContainer, Rectangle, RendererType, RenderTexture, Shader, Sprite,
  Texture } from 'pixi.js';
import { cloudPixels, flicker, glowPixels, keepEmissive, keepLights, LightGrid, rgb, skyAt } from './lighting.js';
import { HALL_CELL } from './decor.js';

const MASK_K = 0.75;               // finesse de l'image des ombres (1 = un pixel par pixel d'écran)
export const LAMP_K = 0.25;               // … de celle des lampes : tout y est flou, elle peut être petite
const MAX_LIGHTS = 96;
const FEET = 0.73;                 // pieds d'un soldat dans sa case de 32 px (part de la hauteur)
const UNIT_ZOOM = 0.22;            // plus loin, un soldat fait 5 px : son ombre ne se verrait pas
const MIN_CAST = 24;               // px de carte : un brin d'herbe ou un caillou ne projette pas d'ombre
const CLOUD = 0.09;                // assombrissement au cœur d'un nuage

export const VERT = `in vec2 aPosition;
in vec2 aUV;
out vec2 vUV;
out vec2 vWorld;
uniform mat3 uProjectionMatrix;
uniform mat3 uWorldTransformMatrix;
uniform mat3 uTransformMatrix;
uniform vec4 uView;
void main() {
  gl_Position = vec4((uProjectionMatrix * uWorldTransformMatrix * uTransformMatrix * vec3(aPosition, 1.0)).xy, 0.0, 1.0);
  vUV = aUV;
  vWorld = uView.xy + aUV * uView.zw;
}`;
const FRAG = `precision highp float;
in vec2 vUV;
in vec2 vWorld;
uniform sampler2D uMask;
uniform sampler2D uLamps;
uniform sampler2D uClouds;
uniform vec3 uLit;
uniform vec3 uShade;
uniform float uLampOn;
uniform float uCloud;
uniform float uTime;
void main() {
  float shadow = texture2D(uMask, vUV).a;
  // Deux couches de nuages qui glissent à des vitesses différentes : la forme change sans cesse, sans jamais se répéter
  float a = texture2D(uClouds, vWorld / 2900.0 + uTime * vec2(0.0062, 0.0021)).r;
  float b = texture2D(uClouds, vWorld / 1700.0 + uTime * vec2(0.0094, -0.0013)).r;
  float cloud = smoothstep(0.48, 0.68, a * 0.62 + b * 0.38) * uCloud;
  vec3 sky = mix(uLit, uShade, shadow) * (1.0 - cloud * vec3(1.0, 0.92, 0.7));
  gl_FragColor = vec4(min(sky + texture2D(uLamps, vUV).rgb * uLampOn, 1.0), 1.0);
}`;

const FILTER_VERT = `in vec2 aPosition;
out vec2 vTextureCoord;
uniform vec4 uInputSize;
uniform vec4 uOutputFrame;
uniform vec4 uOutputTexture;
void main() {
  vec2 p = aPosition * uOutputFrame.zw + uOutputFrame.xy;
  p.x = p.x * (2.0 / uOutputTexture.x) - 1.0;
  p.y = p.y * (2.0 * uOutputTexture.z / uOutputTexture.y) - uOutputTexture.z;
  gl_Position = vec4(p, 0.0, 1.0);
  vTextureCoord = aPosition * (uOutputFrame.zw * uInputSize.zw);
}`;
// Onde de choc : dans une couronne qui s'élargit, chaque pixel va chercher sa couleur un peu plus près du centre
const WAVE_FRAG = `precision highp float;
in vec2 vTextureCoord;
uniform sampler2D uTexture;
uniform vec4 uInputSize;
uniform vec4 uInputClamp;
uniform vec4 uWaves[3];
void main() {
  vec2 px = vTextureCoord * uInputSize.xy;
  vec2 shift = vec2(0.0);
  float crest = 0.0;
  for (int i = 0; i < 3; i++) {
    vec4 w = uWaves[i];
    if (w.w <= 0.0) continue;
    vec2 d = px - w.xy;
    float dist = max(length(d), 1.0);
    float band = 1.0 - smoothstep(0.0, max(18.0, w.z * 0.3), abs(dist - w.z));
    shift -= d / dist * band * band * w.w * min(26.0, 6.0 + w.z * 0.1);
    crest += band * band * w.w;
  }
  vec2 uv = clamp(vTextureCoord + shift * uInputSize.zw, uInputClamp.xy, uInputClamp.zw);
  gl_FragColor = texture2D(uTexture, uv) * (1.0 + 0.16 * crest);
}`;

export function canvasTexture(w, h, data) {
  const c = document.createElement('canvas');
  [c.width, c.height] = [w, h];
  c.getContext('2d').putImageData(new ImageData(data, w, h), 0, 0);
  return Texture.from(c);
}

// Flamme de torche en pixels (3 images de 7 x 9) : r rouge sombre, o orange, j jaune, b blanc chaud
export const FLAMES = [
  ['...o...', '...o...', '..oj...', '..ojo..', '.ojjo..', '.ojbjo.', '.ojbjo.', '..obo..', '..rrr..'],
  ['..o....', '...o...', '...oo..', '..ojo..', '..ojjo.', '.ojbjo.', '.ojbjo.', '..obo..', '..rrr..'],
  ['.......', '....o..', '...o...', '..ojo..', '.ojjo..', '.ojbjo.', '..jbjo.', '..obo..', '..rrr..'],
];
export const INK = { r: [120, 40, 16], o: [240, 124, 28], j: [255, 192, 64], b: [255, 246, 176] };
function flameTextures() {
  return FLAMES.map((rows) => {
    const d = new Uint8ClampedArray(7 * 9 * 4);
    rows.forEach((row, y) => [...row].forEach((c, x) => { if (INK[c]) d.set([...INK[c], 255], (y * 7 + x) * 4); }));
    const t = canvasTexture(7, 9, d);
    t.source.scaleMode = 'nearest';
    return t;
  });
}

/** Dernière ligne dessinée d'une image (part de sa hauteur) : le pied de l'objet, d'où part son ombre. */
const footCache = new Map();
function footOf(tex) {
  if (footCache.has(tex.uid)) return footCache.get(tex.uid);
  const { x, y, width: w, height: h } = tex.frame;
  let foot = 1;
  try {
    const c = document.createElement('canvas');
    [c.width, c.height] = [w, h];
    const ctx = c.getContext('2d', { willReadFrequently: true });
    ctx.drawImage(tex.source.resource, x, y, w, h, 0, 0, w, h);
    const d = ctx.getImageData(0, 0, w, h).data;
    let last = d.length - 1;
    while (last > 3 && d[last] < 128) last -= 4;
    foot = (Math.floor(last / 4 / w) + 1) / h;
  } catch { /* image illisible : tout en bas */ }
  footCache.set(tex.uid, foot);
  return foot;
}

/** Ombres couchées d'un groupe d'objets fixes : `add(sprite, x, y)` ; la direction change avec l'heure (`lean`). */
class CastGroup {
  constructor() {
    this.shadows = new Container({ isRenderGroup: true });
    this.fronts = new Container({ isRenderGroup: true });   // les objets eux-mêmes : ils effacent l'ombre tombée sur eux
    this.at = [];
    this.fades = [];                                         // arbres translucides quand une troupe passe dessous : leur ombre aussi
    this.key = null;
  }

  clear() {
    for (const c of [this.shadows, this.fronts]) for (const s of c.removeChildren()) s.destroy();
    this.at.length = this.fades.length = 0;
    this.key = null;
  }

  add(src, x, y, sx, sy) {
    if (src.texture.height * Math.abs(sy) < MIN_CAST) return;
    const foot = footOf(src.texture);
    const front = new Sprite(src.texture);
    front.anchor.copyFrom(src.anchor);
    front.position.set(x, y);
    front.scale.set(sx, sy);
    front.rotation = src.rotation;
    front.blendMode = 'erase';                              // (sur chaque image : le calque ne le transmet pas)
    this.fronts.addChild(front);
    front.alpha = src.alpha;
    const s = new Sprite(src.texture);
    s.anchor.set(src.anchor.x, foot);
    s.scale.set(sx, sy);
    this.shadows.addChild(s);
    s.alpha = src.alpha;
    if (src.fades) this.fades.push({ src, front, s });
    this.at.push(x, y + (foot - src.anchor.y) * src.texture.height * sy);
  }

  lean(m, inv, key) {
    for (const f of this.fades) if (f.front.alpha !== f.src.alpha) f.front.alpha = f.s.alpha = f.src.alpha;
    if (this.key === key) return;
    this.key = key;
    this.shadows.setFromMatrix(m);
    this.shadows.children.forEach((s, i) => {
      const [x, y] = [this.at[2 * i], this.at[2 * i + 1]];
      s.position.set(inv.a * x + inv.c * y, inv.b * x + inv.d * y);
    });
  }
}

export class LightLayer {
  /** `halls` : une planche de casernes (toile), pour y trouver les fenêtres éclairées. */
  constructor(app, atlasSource, halls) {
    this.app = app;
    this.ok = app.renderer.type === RendererType.WEBGL;       // shaders écrits en GLSL : sans WebGL, l'ancien voile de nuit
    this.atlasSource = atlasSource;
    this.grid = new LightGrid();
    this.sky = skyAt(0.25);
    this.veil = new Container();
    this.lit = new Container();                               // fenêtres et torches : au sol, sous les unités
    this.glow = new Container();                              // halos des lampes : au-dessus des unités
    this.windows = new Container();
    this.torches = new Container();
    this.lit.addChild(this.torches, this.windows);
    this.lights = [];
    this.torchAt = [];
    this.lampAt = [];
    this.bldSig = '';
    if (!this.ok) return;

    this.glowTex = canvasTexture(64, 64, glowPixels(64));
    this.flameTex = flameTextures();
    const n = 256;
    const cloud = new Uint8ClampedArray(n * n * 4);
    cloudPixels(n).forEach((v, i) => cloud.set([v, v, v, 255], i * 4));
    const cloudTex = canvasTexture(n, n, cloud);
    cloudTex.source.addressMode = 'repeat';
    this.cloudTex = cloudTex;

    // --- ombres
    this.maskRT = RenderTexture.create({ width: 8, height: 8, dynamic: true });
    this.maskRoot = new Container();
    this.maskCam = new Container();
    this.maskRoot.addChild(this.maskCam);
    this.units = new ParticleContainer({ dynamicProperties: { position: true, vertex: true, uvs: true, rotation: false, color: false } });
    this.unitCam = new Container();
    this.unitCam.addChild(this.units);
    this.extras = new Container();                            // boss : leur image est sur une planche à part
    this.still = new CastGroup();                             // décor fixe
    this.blds = new CastGroup();                              // bâtiments
    this.woodShadows = new Container();                       // forêts et bosquets (nature.js), par carré de carte
    this.woodFronts = new Container();
    this.woods = [];
    this.maskCam.addChild(this.unitCam, this.extras, this.woodShadows, this.still.shadows, this.blds.shadows,
      this.woodFronts, this.still.fronts, this.blds.fronts);
    this.pool = [];

    // --- lampes
    this.lampRT = RenderTexture.create({ width: 8, height: 8, dynamic: true });
    this.lampRoot = new Container();
    this.lampCam = new Container();
    this.lampRoot.addChild(this.lampCam);

    // --- halls : ce qui brille, découpé une fois pour toutes
    this.hallCells = new Map();
    const c = document.createElement('canvas');
    [c.width, c.height] = [halls.width, halls.height];
    const ctx = c.getContext('2d', { willReadFrequently: true });
    ctx.drawImage(halls, 0, 0);
    for (let hall = 0; hall * HALL_CELL < halls.height; hall++) {
      for (let tier = 0; tier * HALL_CELL < halls.width; tier++) {
        const img = ctx.getImageData(tier * HALL_CELL, hall * HALL_CELL, HALL_CELL, HALL_CELL);
        const { n: px, color } = keepEmissive(img.data);
        ctx.putImageData(img, tier * HALL_CELL, hall * HALL_CELL);
        this.hallCells.set(`${hall}:${tier + 1}`, { px, color });
      }
    }
    this.hallTex = Texture.from(c);
    this.hallTex.source.scaleMode = 'nearest';

    // --- composition
    this.shader = new Shader({
      glProgram: GlProgram.from({ vertex: VERT, fragment: FRAG, name: 'lumiere' }),
      resources: {
        uMask: this.maskRT.source, uLamps: this.lampRT.source, uClouds: cloudTex.source,
        light: { uView: { value: new Float32Array(4), type: 'vec4<f32>' }, uLit: { value: new Float32Array(3), type: 'vec3<f32>' },
          uShade: { value: new Float32Array(3), type: 'vec3<f32>' }, uLampOn: { value: 0, type: 'f32' }, uCloud: { value: 0, type: 'f32' },
          uTime: { value: 0, type: 'f32' } },
      },
    });
    const geometry = new Geometry({ attributes: { aPosition: [0, 0, 1, 0, 1, 1, 0, 1], aUV: [0, 0, 1, 0, 1, 1, 0, 1] }, indexBuffer: [0, 1, 2, 0, 2, 3] });
    this.quad = geometry;                                    // (servi aussi à la brume et au halo : ambiencelayer.js)
    this.mesh = new Mesh({ geometry, shader: this.shader });
    this.mesh.blendMode = 'multiply';
    this.veil.addChild(this.mesh);

    this.waves = new Filter({
      glProgram: GlProgram.from({ vertex: FILTER_VERT, fragment: WAVE_FRAG, name: 'onde' }),
      resources: { shock: { uWaves: { value: new Float32Array(12), type: 'vec4<f32>', size: 3 } } },
      resolution: 'inherit', antialias: 'inherit',
    });
    this.waveArea = new Rectangle();
  }

  show(on) {
    this.on = on && this.ok;
    this.veil.visible = this.lit.visible = this.glow.visible = this.on;
  }

  /** Nouvelle carte : ombres du décor fixe, torches autour de la place du QG. `base` = [x, y, rayon]. */
  setDecor(children, base) {
    if (!this.ok) return;
    this.still.clear();
    for (const c of children) {
      if (c instanceof Sprite) this.still.add(c, c.x, c.y, c.scale.x, c.scale.y);
      else for (const s of c.children) if (s instanceof Sprite) this.still.add(s, c.x + s.x, c.y + s.y, s.scale.x, s.scale.y);
    }
    for (const s of this.torches.removeChildren()) s.destroy();
    this.torchAt = [];
    const [bx, by, r] = base;
    for (let i = 0; i < 8; i++) {
      const a = (i + 0.5) * Math.PI / 4;
      this.torch(bx + Math.cos(a) * r * 0.92, by + Math.sin(a) * r * 0.92, true);
    }
    this.hq = { x: bx, y: by, r: r * 2.4 };
    this.bldSig = '';
  }

  /** Forêts, bosquets, ruines (nature.js) : un groupe d'ombres par carré de carte, créé la première fois qu'on le voit. */
  setNature(nature) {
    this.nature = nature;
    if (!this.ok || this.woodKey === nature.key) return;
    this.woodKey = nature.key;
    for (const w of this.woods) w?.clear();
    for (const l of [this.woodShadows, this.woodFronts]) for (const c of l.removeChildren()) c.destroy();
    this.woods = nature.chunks.map(() => null);
  }

  leanWoods(m, inv, key) {
    this.nature?.chunks.forEach(({ tall, fade }, i) => {
      let w = this.woods[i];
      if (tall.visible && !w) {
        w = this.woods[i] = new CastGroup();
        this.woodShadows.addChild(w.shadows);
        this.woodFronts.addChild(w.fronts);
        for (const s of fade) s.fades = true;
        for (const s of tall.children) if (s.blendMode !== 'add') w.add(s, s.x, s.y, s.scale.x, s.scale.y);
      }
      if (!w) return;
      w.shadows.visible = w.fronts.visible = tall.visible;
      if (tall.visible) w.lean(m, inv, key);
    });
  }

  torch(x, y, post) {
    if (post) {
      const p = new Sprite(Texture.WHITE);
      p.anchor.set(0.5, 1);
      p.width = 4; p.height = 20;
      p.tint = 0x3b2a1a;
      p.position.set(x, y);
      this.torches.addChild(p);
    }
    const f = new Sprite(this.flameTex[0]);
    f.anchor.set(0.5, 1);
    f.scale.set(2);
    f.position.set(x, y - (post ? 18 : 0));
    f.flame = this.torchAt.length;
    this.torches.addChild(f);
    this.torchAt.push({ x, y: post ? y - 8 : y + 40, r: post ? 150 : 210, color: 0xffa850, a: 0.85, glow: 0.3, gy: f.y - 8, f, own: post });
  }

  /** Bâtiments terminés : ombres, fenêtres éclairées, braseros des tours. `list` = [{ b, c (son Container) }]. */
  setBuildings(list) {
    if (!this.ok) return;
    const sig = list.map(({ b }) => `${b.id}:${b.type}:${b.hall}:${b.tier}:${b.x}:${b.y}`).join('|');
    if (sig === this.bldSig) return;
    this.bldSig = sig;
    this.blds.clear();
    for (const s of this.windows.removeChildren()) s.destroy();
    for (const t of this.torchAt.filter((e) => !e.own)) t.f.destroy();
    this.torchAt = this.torchAt.filter((e) => e.own);
    this.lampAt = [];
    for (const { b, c } of list) {
      for (const s of c.children) if (s instanceof Sprite) this.blds.add(s, c.x + s.x, c.y + s.y, s.scale.x, s.scale.y);
      if (b.type === 1) this.torch(b.x - 11, b.y - 64, false);
      const cell = b.hall >= 0 && this.hallCells.get(`${b.hall}:${Math.max(1, b.tier)}`);
      if (cell) {
        const src = c.children[0];
        const w = new Sprite(new Texture({ source: this.hallTex.source,
          frame: new Rectangle((Math.max(1, b.tier) - 1) * HALL_CELL, b.hall * HALL_CELL, HALL_CELL, HALL_CELL) }));
        w.anchor.copyFrom(src.anchor);
        w.scale.copyFrom(src.scale);
        w.position.set(b.x, b.y);
        w.seed = b.id;
        this.windows.addChild(w);
        this.lampAt.push({ x: b.x, y: b.y + 12, r: 210, color: cell.px > 6 ? cell.color : 0xffb060, a: 0.75, glow: 0.12, seed: b.id });
      } else if (b.type === 3) this.lampAt.push({ x: b.x, y: b.y + 10, r: 170, color: 0xffa850, a: 0.7, glow: 0.12, seed: b.id });
    }
  }

  /** Début d'image, AVANT les unités : heure, lampes, et la grille où elles liront leur teinte. `view` = [x0, y0, x1, y1]. */
  begin(day, now, view, extra) {
    this.sky = skyAt(day);
    this.now = now;
    this.view = view;
    const all = extra;
    if (this.sky.dark > 0) {
      for (const l of this.torchAt) all.push({ ...l, a: l.a * flicker(l.x, now) });
      for (const l of this.lampAt) all.push({ ...l, a: l.a * flicker(l.seed, now) });
      if (this.hq) all.push({ ...this.hq, color: 0xffc070, a: 0.6 });
      for (const { tall, glow } of this.nature?.chunks ?? []) {               // cristaux, champignons, arbres lumineux
        if (!tall.visible) continue;
        for (const { s } of glow) if (s.width > 60 && s.tint !== 0xffffff) all.push({ x: s.x, y: s.y + 10, r: s.width * 0.9, color: s.tint, a: 0.9 * s.alpha });
      }
    }
    this.lights = keepLights(all, view, MAX_LIGHTS);
    this.grid.begin(view, this.sky.unit);
    for (const l of this.lights) this.grid.add(l);
  }

  tint(base, x, y) { return this.grid.tint(base, x, y); }

  /** Fin d'image, APRÈS les unités : dessine ombres et lampes hors écran, puis règle le shader. */
  end(cam, sprites, skip) {
    const { app, sky, now, view: [x0, y0, x1, y1] } = this;
    const { width: W, height: H } = app.screen;
    const mk = MASK_K * Math.min(1.5, app.renderer.resolution);
    for (const [rt, k] of [[this.maskRT, mk], [this.lampRT, LAMP_K]]) {
      const [w, h] = [Math.ceil(W * k), Math.ceil(H * k)];
      if (rt.width !== w || rt.height !== h) rt.resize(w, h);
    }
    const m = new Matrix(1, 0, -sky.dx, -sky.dy, 0, 0);
    const inv = m.clone().invert();
    const key = Math.round(sky.dx * 150) + 1000 * Math.round(sky.dy * 150);
    this.still.lean(m, inv, key);
    this.blds.lean(m, inv, key);
    this.leanWoods(m, inv, key);
    this.maskCam.position.set(cam.x * mk, cam.y * mk);
    this.maskCam.scale.set(cam.z * mk);
    this.units.setFromMatrix(m);
    let n = 0, e = 0;
    const list = this.units.particleChildren;
    if (cam.z > UNIT_ZOOM && sky.strength > 0) {
      for (let id = 0; id < sprites.length; id++) {
        const s = sprites[id];
        if (!s.visible || s.x < x0 - 60 || s.x > x1 + 60 || s.y < y0 - 60 || s.y > y1 + 60 || skip(id)) continue;
        const tex = s.texture;
        if (tex.source !== this.atlasSource) { this.extra(e++, s, m); continue; }
        const p = this.pool[n] ??= new Particle({ texture: tex, anchorX: 0.5, anchorY: FEET });
        const fy = s.y + (FEET - s.anchor.y) * 32 * s.scale.y;
        p.texture = tex;
        p.x = s.x + inv.c * fy;
        p.y = inv.d * fy;
        p.scaleX = s.scale.x;
        p.scaleY = s.scale.y;
        list[n++] = p;
      }
    }
    if (list.length !== n || this.was !== n) { list.length = n; this.was = n; this.units.update(); }
    for (let i = e; i < this.extras.children.length; i++) this.extras.children[i].visible = false;
    app.renderer.render({ container: this.maskRoot, target: this.maskRT, clear: true, clearColor: [0, 0, 0, 0] });

    const night = sky.dark > 0;
    if (night) {
      this.lampCam.position.set(cam.x * LAMP_K, cam.y * LAMP_K);
      this.lampCam.scale.set(cam.z * LAMP_K);
      this.discs(this.lampCam, this.lights, (s, l) => { s.position.set(l.x, l.y); s.width = s.height = 2 * l.r; s.alpha = l.a * sky.dark; });
      app.renderer.render({ container: this.lampRoot, target: this.lampRT, clear: true, clearColor: [0, 0, 0, 1] });
    }
    // Halos : pleins la nuit ; le jour, seuls les éclairs (sorts, explosions) se devinent
    const halo = 0.3 + 0.7 * sky.dark;
    this.discs(this.glow, this.lights.filter((l) => l.glow), (s, l) => {
      s.position.set(l.x, l.gy ?? l.y);
      s.width = s.height = l.r;
      s.alpha = l.a * l.glow * halo;
    });
    for (const w of this.windows.children) w.alpha = 0.55 * sky.dark * flicker(w.seed, now);
    this.windows.visible = night;
    for (const s of this.torches.children) if (s.flame !== undefined) s.texture = this.flameTex[Math.floor(now * 9 + s.flame * 1.3) % 3];

    const u = this.shader.resources.light.uniforms;
    u.uView.set([x0, y0, x1 - x0, y1 - y0]);
    u.uLit.set(rgb(sky.lit));
    u.uShade.set(rgb(sky.shade));
    u.uLampOn = night ? 1 : 0;
    u.uCloud = this.nature?.animated === false ? 0 : CLOUD * (1 - 0.6 * sky.dark);
    u.uTime = now;
    this.mesh.position.set(x0, y0);
    this.mesh.scale.set(x1 - x0, y1 - y0);
  }

  extra(i, s, m) {
    const o = this.extras.children[i] ?? this.extras.addChild(new Sprite());
    o.visible = true;
    o.texture = s.texture;
    const foot = footOf(s.texture);
    o.anchor.set(s.anchor.x, foot);
    const k = s.scale.x;
    o.setFromMatrix(new Matrix(k, 0, m.c * k, m.d * k, s.x, s.y + (foot - s.anchor.y) * s.texture.height * k));
  }

  /** Une image de lampe par lumière, réutilisées d'une image à l'autre. */
  discs(layer, lights, place) {
    lights.forEach((l, i) => {
      let s = layer.children[i];
      if (!s) {
        s = layer.addChild(new Sprite(this.glowTex));
        s.anchor.set(0.5);
        s.blendMode = 'add';
      }
      s.visible = true;
      s.tint = l.color;
      place(s, l);
    });
    for (let i = lights.length; i < layer.children.length; i++) layer.children[i].visible = false;
  }

  /** Ondes de choc en cours (lighting.fxWave) : le filtre n'est posé sur le monde que pendant qu'il y en a. */
  shock(world, list, cam) {
    const on = this.ok && list.length > 0;
    if (on) {
      const w = this.waves.resources.shock.uniforms.uWaves;
      w.fill(0);
      list.slice(-3).forEach((e, i) => w.set([cam.x + e.x * cam.z, cam.y + e.y * cam.z, e.r * cam.z, e.a], i * 4));
      const { width: W, height: H } = this.app.screen;
      Object.assign(this.waveArea, { x: -cam.x / cam.z, y: -cam.y / cam.z, width: W / cam.z, height: H / cam.z });
      world.filterArea = this.waveArea;
    }
    if (on !== !!world.filters?.length) world.filters = on ? [this.waves] : null;
  }
}
