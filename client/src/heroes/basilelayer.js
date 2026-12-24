// Dessin Pixi des formes de basilefx.js : `ground` (sous les unités) et `air` (au-dessus). main.js ne fait que placer les
// deux calques et appeler `draw` à chaque image.
import { Graphics } from 'pixi.js';
import { blob } from './basilefx.js';

/** Petit dessin en pixels : `rows` = lignes de caractères, `pal` = couleur de chaque caractère, `s` = taille d'un pixel. */
function drawPixels(g, p) {
  const x0 = p.x - (p.rows[0].length * p.s) / 2, y0 = p.y - (p.rows.length * p.s) / 2;
  for (const [c, color] of Object.entries(p.pal)) {
    let any = false;
    p.rows.forEach((row, j) => {
      for (let i = 0; i < row.length; i++) {
        if (row[i] !== c) continue;
        let n = 1;
        while (row[i + n] === c) n++;
        g.rect(x0 + i * p.s, y0 + j * p.s, n * p.s, p.s);
        i += n;
        any = true;
      }
    });
    if (any) g.fill({ color, alpha: p.a });
  }
}

export function drawShapes(g, list, z) {
  for (const p of list) {
    if (p.k === 'px') { drawPixels(g, p); continue; }
    if (p.k === 'poly') g.poly(p.pts, !p.open);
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
