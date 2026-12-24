// Souris gardée dans l'écran (24/12/2026) : en plein écran sur plusieurs moniteurs, le navigateur laisse le curseur passer
// sur l'écran d'à côté. Le seul moyen de l'en empêcher est le VERROU de pointeur (Pointer Lock) : le vrai curseur disparaît
// et la page ne reçoit plus que des déplacements. On dessine donc notre curseur, et on rejoue chaque événement de souris à
// l'endroit où il se trouve : le reste du jeu ne voit pas la différence.
//
// Ce que le navigateur ne fait plus tout seul sous verrou, et que ce module refait : survol (:hover -> .vhover),
// infobulles (`title`), défilement à la molette des panneaux, listes déroulantes (un clic = choix suivant).

/** Nouvelle position du curseur, jamais hors de l'écran (w x h). */
export const moveCursor = (p, dx, dy, w, h) => ({ x: Math.min(w - 1, Math.max(0, p.x + dx)), y: Math.min(h - 1, Math.max(0, p.y + dy)) });

/** Plus proche ancêtre commun de deux éléments (un « clic » natif s'adresse à lui), ou null. */
export function commonAncestor(a, b) {
  for (let el = a; el; el = el.parentElement) if (el === b || el.contains(b)) return el;
  return null;
}

/** Sélecteurs des règles « :hover » d'une feuille, recopiés avec la classe .vhover. */
export const hoverSelector = (sel) => (sel.includes(':hover') ? sel.replaceAll(':hover', '.vhover') : null);

/** Curseur à dessiner selon le style CSS de l'élément survolé. */
export const cursorShape = (css) => (css === 'pointer' ? 'hand' : css === 'crosshair' ? 'cross' : 'arrow');

/** Les champs où l'on écrit gardent le menu du clic droit (copier, coller). */
export const keepsMenu = (el) => !!el?.closest?.('input:not([type]), input[type="text"], input[type="password"], input[type="search"], textarea');

const RELAYED = ['pointerdown', 'pointerup', 'pointermove', 'wheel', 'contextmenu', 'click', 'auxclick', 'dblclick', 'mousedown', 'mouseup', 'mousemove'];
const DOUBLE = 400;            // ms entre les deux clics d'un double clic
const TIP_WAIT = 450;          // ms avant l'infobulle

export class MouseLock {
  /** `el` : élément verrouillé (le canvas) ; `wanted()` : faut-il garder la souris en ce moment ? ; `frozen()` : le curseur
   * reste-t-il sur place (caméra en train de glisser) ? */
  constructor(el, { wanted, frozen }) {
    this.el = el;
    this.wanted = wanted;
    this.frozen = frozen;
    this.on = false;                                    // verrou tenu par ce module
    this.asked = false;
    this.pos = { x: innerWidth / 2, y: innerHeight / 2 };
    this.over = null;                                   // élément sous le curseur
    this.chain = [];                                    // … et ses parents (classe .vhover)
    this.held = null;                                   // élément où le bouton a été enfoncé
    this.last = { t: 0, el: null };
    this.overAt = 0;
    this.cursor = Object.assign(document.createElement('div'), { id: 'vcursor', hidden: true });
    this.tip = Object.assign(document.createElement('div'), { id: 'vtip', hidden: true });
    document.body.append(this.cursor, this.tip);
    for (const type of RELAYED) window.addEventListener(type, (e) => this.relay(e), { capture: true, passive: false });
    document.addEventListener('pointerlockchange', () => this.changed());
    document.addEventListener('fullscreenchange', () => {
      // Échap est rendu au jeu (Chrome, Edge) : le MAINTENIR quitte le plein écran
      if (document.fullscreenElement) navigator.keyboard?.lock?.(['Escape']).catch(() => {});
      else navigator.keyboard?.unlock?.();
      this.sync();
    });
  }

  /** À appeler quand quelque chose change (menu ouvert ou fermé, réglage) : prend ou rend la souris. */
  sync() {
    const want = this.wanted();
    if (want && !this.on && !this.asked) {
      this.asked = true;
      try {
        const p = this.el.requestPointerLock();
        p?.catch?.(() => { this.asked = false; });       // refusé (il faut un clic) : on réessaiera au prochain
      } catch { this.asked = false; }
    } else if (!want && this.on) document.exitPointerLock();
  }

  changed() {
    const locked = document.pointerLockElement === this.el;
    if (locked && this.asked) {
      this.on = true;
      this.copyHover();
      this.cursor.hidden = false;
      this.hover(performance.now());
    } else if (!locked) {
      this.on = false;
      this.held = null;
      this.cursor.hidden = this.tip.hidden = true;
      this.setChain([]);
    }
    this.asked = false;
    if (this.on && !this.wanted()) document.exitPointerLock();
  }

  relay(e) {
    if (!e.isTrusted) return;
    if (!this.on) {
      if (e.type === 'pointermove') this.pos = { x: e.clientX, y: e.clientY };
      if (e.type === 'pointerdown') this.sync();         // verrou perdu (Échap, autre fenêtre) : repris au premier clic
      return;
    }
    e.preventDefault();
    e.stopImmediatePropagation();
    if (e.type === 'pointermove') this.move(e);
    else if (e.type === 'pointerdown') this.button(e, true);
    else if (e.type === 'pointerup') this.button(e, false);
    else if (e.type === 'wheel') this.wheel(e);
  }

  init(e, extra) {
    return { bubbles: true, cancelable: true, composed: true, view: window, clientX: this.pos.x, clientY: this.pos.y,
      screenX: this.pos.x, screenY: this.pos.y, movementX: e.movementX, movementY: e.movementY, button: e.button, buttons: e.buttons,
      ctrlKey: e.ctrlKey, shiftKey: e.shiftKey, altKey: e.altKey, metaKey: e.metaKey, pointerId: e.pointerId, pointerType: 'mouse',
      isPrimary: true, ...extra };
  }

  move(e) {
    if (!this.frozen()) this.pos = moveCursor(this.pos, e.movementX, e.movementY, innerWidth, innerHeight);
    this.hover(performance.now());
    // bouton tenu : l'élément de départ garde la souris, comme une capture de pointeur
    const to = this.held?.isConnected ? this.held : this.target();
    to.dispatchEvent(new PointerEvent('pointermove', this.init(e, { button: -1 })));
  }

  /** Élément qui reçoit la souris : sous un bouton grisé, son parent (un bouton grisé ne reçoit rien). */
  target() {
    return this.over?.closest(':disabled')?.parentElement ?? this.over ?? document.body;
  }

  button(e, down) {
    this.hover(performance.now());
    this.overAt = Infinity;                              // cliquer efface l'infobulle
    const el = this.target();
    if (down) {
      this.held = el;
      el.dispatchEvent(new PointerEvent('pointerdown', this.init(e)));
      return;
    }
    const from = this.held;
    if (!e.buttons) this.held = null;
    (from?.isConnected ? from : el).dispatchEvent(new PointerEvent('pointerup', this.init(e)));
    if (e.button === 2) el.dispatchEvent(new MouseEvent('contextmenu', this.init(e)));
    if (e.button !== 0 || !from?.isConnected || this.over?.closest(':disabled')) return;
    const at = commonAncestor(from, el);
    if (!at) return;
    const list = at.closest('select');
    if (list) {                                          // une liste native ne s'ouvre pas : choix suivant
      list.selectedIndex = (list.selectedIndex + 1) % list.options.length;
      list.dispatchEvent(new Event('change', { bubbles: true }));
      return;
    }
    if (at.matches('input, textarea')) at.focus();
    const now = performance.now();
    const twice = now - this.last.t < DOUBLE && this.last.el === at;
    at.dispatchEvent(new MouseEvent('click', this.init(e, { detail: twice ? 2 : 1 })));
    if (twice) at.dispatchEvent(new MouseEvent('dblclick', this.init(e, { detail: 2 })));
    this.last = twice ? { t: 0, el: null } : { t: now, el: at };
  }

  wheel(e) {
    const el = this.target();
    const ev = new WheelEvent('wheel', this.init(e, { deltaX: e.deltaX, deltaY: e.deltaY, deltaMode: e.deltaMode }));
    if (!el.dispatchEvent(ev)) return;
    const k = e.deltaMode === 1 ? 16 : 1;
    for (let p = el; p; p = p.parentElement) {           // premier panneau qui peut encore défiler
      const css = getComputedStyle(p);
      if (/auto|scroll/.test(css.overflowY) && p.scrollHeight > p.clientHeight + 1) { p.scrollTop += e.deltaY * k; return; }
      if (/auto|scroll/.test(css.overflowX) && p.scrollWidth > p.clientWidth + 1) { p.scrollLeft += (e.deltaX || e.deltaY) * k; return; }
    }
  }

  // ---- survol
  hover(now) {
    const el = document.elementFromPoint(this.pos.x, this.pos.y);
    if (el !== this.over) {
      this.over = el;
      const chain = [];
      for (let p = el; p; p = p.parentElement) chain.push(p);
      this.setChain(chain);
      this.overAt = now;
      this.cursor.className = cursorShape(el ? getComputedStyle(el).cursor : '');
    }
    this.cursor.style.transform = `translate(${Math.round(this.pos.x)}px, ${Math.round(this.pos.y)}px)`;
  }

  setChain(chain) {
    for (const p of this.chain) if (!chain.includes(p)) p.classList.remove('vhover');
    for (const p of chain) {
      if (this.chain.includes(p)) continue;
      p.classList.add('vhover');
      p.dispatchEvent(new PointerEvent('pointerenter', { clientX: this.pos.x, clientY: this.pos.y, pointerType: 'mouse' }));
    }
    this.chain = chain;
  }

  /** À chaque image : un panneau réécrit sous le curseur, l'infobulle. */
  tick(now) {
    if (!this.on) return;
    if (this.over && !this.over.isConnected) {
      const since = this.overAt;
      this.hover(now);
      this.overAt = since;
    }
    const text = now - this.overAt > TIP_WAIT && !this.held ? this.over?.closest('[title]')?.title : '';
    this.tip.hidden = !text;
    if (!text) return;
    if (this.tip.textContent !== text) this.tip.textContent = text;
    const w = this.tip.offsetWidth, h = this.tip.offsetHeight;
    const y = this.pos.y + 22 + h > innerHeight ? this.pos.y - h - 8 : this.pos.y + 22;
    this.tip.style.transform = `translate(${Math.round(Math.min(this.pos.x, innerWidth - w - 6))}px, ${Math.round(Math.max(4, y))}px)`;
  }

  /** Une fois : les règles « :hover » du jeu, recopiées pour la classe .vhover. */
  copyHover() {
    if (this.copied) return;
    this.copied = true;
    for (const sheet of document.styleSheets) {
      let rules;
      try { rules = [...sheet.cssRules]; } catch { continue; }
      for (const r of rules) {
        const sel = r.selectorText && hoverSelector(r.selectorText);
        if (sel) sheet.insertRule(`${sel} { ${r.style.cssText} }`, sheet.cssRules.length);
      }
    }
  }
}
