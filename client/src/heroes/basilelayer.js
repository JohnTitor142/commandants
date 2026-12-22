// Dessin Pixi des formes de basilefx.js : `ground` (sous les unités) et `air` (au-dessus). main.js ne fait que placer les
// deux calques et appeler `draw` à chaque image.
import { Graphics } from 'pixi.js';
import { blob } from './basilefx.js';

export function drawShapes(g, list, z) {
  for (const p of list) {
    if (p.k === 'poly') g.poly(p.pts);
    else if (p.k === 'blob') g.poly(blob(p.x, p.y, p.r));
    else g.circle(p.x, p.y, p.r);
    const fill = p.k === 'disc' || p.k === 'blob' ? 1 : p.fill;
    if (fill) g.fill({ color: p.color, alpha: fill * p.a });
    if (p.w) g.stroke({ width: p.w / z, color: p.color, alpha: p.a });
  }
}

export class BasileLayer {
  constructor(fx) {
    this.fx = fx;
    this.ground = new Graphics();
    this.air = new Graphics();
  }

  draw(now, heroAt, z) {
    this.ground.clear();
    this.air.clear();
    drawShapes(this.ground, this.fx.ground(now, heroAt), z);
    drawShapes(this.air, this.fx.air(now, heroAt), z);
  }
}
