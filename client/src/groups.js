// Groupes de contrôle (étape C3) : comme dans tous les RTS, on range une sélection sous un chiffre pour la rappeler
// d'une touche. Module pur (aucun DOM), testé sous Node. La sélection reste côté client : le serveur ne reçoit que
// les ordres, avec la liste des régiments. Un ouvrier y est rangé à WID + numéro d'unité (workers.js).
//
//   Ctrl + chiffre        : le groupe devient la sélection
//   Ctrl + Maj + chiffre  : ajouter la sélection au groupe
//   chiffre               : rappeler le groupe (double appui rapide : centrer la caméra dessus)
//   Maj + chiffre         : ajouter le groupe à la sélection

export const GROUPS = 10;              // touches 1 à 9 puis 0
export const DOUBLE_TAP = 350;         // ms : deux appuis plus rapprochés = double appui

/** Que faire pour cet appui sur la touche d'un groupe ? 'set' | 'add' | 'recall' | 'merge' (Alt : rien). */
export function groupMode(e) {
  if (e.altKey || e.metaKey) return null;
  if (e.ctrlKey) return e.shiftKey ? 'add' : 'set';
  return e.shiftKey ? 'merge' : 'recall';
}

export class ControlGroups {
  constructor() {
    this.groups = Array.from({ length: GROUPS }, () => []);
    this.lastTap = { n: -1, t: -Infinity };
  }

  set(n, ids) { this.groups[n] = [...new Set(ids)].sort((a, b) => a - b); }

  add(n, ids) { this.set(n, [...this.groups[n], ...ids]); }

  get(n) { return this.groups[n]; }

  /** Groupes (numéros) qui contiennent ce régiment. */
  of(id) { return this.groups.flatMap((g, n) => (g.includes(id) ? [n] : [])); }

  /** Retire les régiments qui n'existent plus (ou ne sont plus à moi). keep(id) -> bool. Renvoie true si changé. */
  prune(keep) {
    let changed = false;
    for (let n = 0; n < GROUPS; n++) {
      const g = this.groups[n].filter(keep);
      if (g.length !== this.groups[n].length) { this.groups[n] = g; changed = true; }
    }
    return changed;
  }

  clear() { this.groups = this.groups.map(() => []); }

  /** Appui sur le rappel du groupe n à l'instant t (ms) : true si c'est un double appui. */
  tap(n, t) {
    const double = this.lastTap.n === n && t - this.lastTap.t <= DOUBLE_TAP;
    this.lastTap = double ? { n: -1, t: -Infinity } : { n, t };   // un triple appui ne compte pas deux fois
    return double;
  }

  toJSON() { return this.groups; }

  static from(data) {
    const g = new ControlGroups();
    if (Array.isArray(data)) {
      data.slice(0, GROUPS).forEach((ids, n) => {
        if (Array.isArray(ids)) g.set(n, ids.filter((i) => Number.isInteger(i) && i >= 0 && (i < 256 || (i >= 1000 && i < 20000))));
      });
    }
    return g;
  }
}

/** Numéro affiché d'un groupe : 1..9 puis 0. */
export const groupLabel = (n) => String((n + 1) % 10);
