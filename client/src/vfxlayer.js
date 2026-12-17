// Couche Pixi des animations d'effets : charge les feuilles de public/vfx (index.json), puis dessine les primitives
// `sprite` de vfx.js avec un petit stock de Sprites réutilisés (aucune allocation par image).
import { Assets, Container, Rectangle, Sprite, Texture } from 'pixi.js';
import { setCatalog } from './vfx.js';

export async function loadVfxLayer() {
  const layer = new Container();
  const frames = new Map();                 // "id|x|y" -> Texture
  let catalog = {};
  try {
    catalog = await (await fetch('/vfx/index.json')).json();
    const sources = new Map();
    for (const a of Object.values(catalog)) {
      if (!sources.has(a.image)) {
        const t = await Assets.load(`/vfx/${a.image}`);
        t.source.scaleMode = 'nearest';
        sources.set(a.image, t.source);
      }
    }
    for (const [id, a] of Object.entries(catalog)) {
      for (const [x, y] of a.frames) {
        frames.set(`${id}|${x}|${y}`, new Texture({ source: sources.get(a.image), frame: new Rectangle(x, y, a.w, a.h) }));
      }
    }
    setCatalog(catalog);
  } catch (e) {
    console.warn('animations d\'effets indisponibles', e);   // le jeu marche sans : les effets dessinés restent
  }
  const pool = [];
  let used = 0;
  return {
    layer,
    // À appeler une fois par image avec toutes les primitives 'sprite' du moment.
    begin() { used = 0; },
    sprite(p) {
      const a = catalog[p.id];
      const tex = frames.get(`${p.id}|${p.fx}|${p.fy}`);
      if (!a || !tex) return;
      let s = pool[used];
      if (!s) { s = new Sprite(); pool.push(s); layer.addChild(s); }
      used++;
      s.blendMode = a.blend ?? 'add';      // packs CC0 : lueurs sur fond noir ; pixelfx : vraies couleurs (fumée)
      s.texture = tex;
      s.anchor.set(a.px / a.w, a.py / a.h);
      s.position.set(p.x, p.y);
      s.scale.set(p.scale, p.scale * (p.sy ?? 1));   // sy : étirement vertical (zone de visée posée au sol)
      s.alpha = p.alpha;
      s.visible = true;
    },
    end() { for (let i = used; i < pool.length; i++) pool[i].visible = false; },
  };
}
