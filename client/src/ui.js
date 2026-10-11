// Petits utilitaires d'interface (DOM) partagés par main.js et la scène.

const $ = (id) => document.getElementById(id);

/** Message éphémère dans le fil en haut à droite. kind : 'err' | 'info'. */
export function toast(text, kind = 'info') {
  const feed = $('feed');
  const el = document.createElement('div');
  el.textContent = text;
  el.className = kind;
  feed.append(el);
  while (feed.children.length > 5) feed.firstChild.remove();
  setTimeout(() => el.remove(), 5000);
}

/** Remplace le contenu HTML seulement s'il a changé (sinon les boutons seraient recréés 10 fois par seconde et
 *  un clic pourrait se perdre). */
export function setHtml(el, html) {
  if (el.dataset.html !== html) {
    el.dataset.html = html;
    el.innerHTML = html;
  }
}

export function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
}
