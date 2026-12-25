// Compte joueur (étape 3b) : invité par défaut, puis « Créer un compte » / « Se connecter » sans quitter la partie.
// Le jeton de connexion est gardé dans localStorage (il survit à la fermeture du navigateur) ; le serveur n'en garde
// que l'empreinte. Routes HTTP : /api/register, /api/login, /api/me, /api/logout (voir server/app/main.py).

import { recordRows } from './endless.js';

const KEY = 'commandants.auth';

export function authToken() {
  return localStorage.getItem(KEY);
}

async function call(path, { body, token, method } = {}) {
  const headers = { 'Content-Type': 'application/json' };
  if (token) headers.Authorization = `Bearer ${token}`;
  const r = await fetch(path, { method: method || (body || path.endsWith('logout') ? 'POST' : 'GET'), headers,
    body: body ? JSON.stringify(body) : undefined });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Requête refusée');
  return data;
}

/** Enregistre les surcharges de raccourcis sur le compte connecté (étape C1). */
export function saveKeybinds(overrides) {
  const token = authToken();
  return token ? call('/api/keybinds', { method: 'PUT', token, body: { keybinds: overrides } }) : Promise.resolve();
}

/** Un compte neuf adopte les monstres rencontrés en invité ; ensuite, en partie, c'est le serveur qui les note. */
export function saveBestiary(seen) {
  const token = authToken();
  return token ? call('/api/bestiary', { method: 'PUT', token, body: { seen } }) : Promise.resolve();
}

// Monte le bloc « compte » dans `el`. onAuth(token | null) est appelé à chaque connexion / déconnexion ;
// onKeybinds(surcharges | null) quand les raccourcis du compte sont connus (null = déconnecté : ceux de l'invité) ;
// onBestiary(identifiants | null) : de même pour les monstres rencontrés.
export function mountAccount(el, { onAuth, onKeybinds = () => {}, onBestiary = () => {} }) {
  let profile = null;
  let mode = null;            // null, 'login' ou 'register' (formulaire ouvert)
  let error = '';
  let lastName = '';          // pseudo gardé après une erreur (le formulaire est redessiné)

  function esc(s) {
    return String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  }

  const xpPct = (p) => (p.xp_next ? Math.max(0, Math.min(100, ((p.xp - p.xp_level) / (p.xp_next - p.xp_level)) * 100)) : 100);

  function render() {
    if (profile) {
      const p = profile;
      el.innerHTML = `Connecté : <b>${esc(p.name)}</b>
        <div class="level"><b>Niveau ${p.level ?? 1}</b>
          <span class="xpbar"><i style="width:${xpPct(p)}%"></i></span>
          <small>${p.xp_next ? `${p.xp - p.xp_level} / ${p.xp_next - p.xp_level} XP` : 'niveau maximal'}</small></div>
        <div class="stats"><span>Parties</span><b>${p.games}</b><span>Victoires</span><b>${p.wins}</b>
          <span>Meilleure vague</span><b>${p.best_wave}</b><span>Monstres tués</span><b>${p.kills}</b>${
          recordRows(p.records).map(([who, w]) => `<span>Record ${who}</span><b>vague ${w}</b>`).join('')}</div>
        <button data-act="logout">Se déconnecter</button>`;
    } else if (mode) {
      el.innerHTML = `<form>
        <input name="name" placeholder="Pseudo" autocomplete="username" maxlength="16" required value="${esc(lastName)}">
        <input name="password" type="password" placeholder="Mot de passe" maxlength="128" required
          autocomplete="${mode === 'register' ? 'new-password' : 'current-password'}">
        <div class="row"><button type="submit" class="primary">${mode === 'register' ? 'Créer le compte' : 'Se connecter'}</button>
          <button type="button" data-act="cancel">Annuler</button></div>
        ${error ? `<div class="err">${esc(error)}</div>` : ''}
        ${mode === 'register' ? '<div class="small">Vous gardez votre commandant et votre partie en cours.</div>' : ''}
      </form>`;
      el.querySelector(lastName ? 'input[name=password]' : 'input[name=name]').focus();
    } else {
      el.innerHTML = `Vous jouez en <b>invité</b>. Un compte garde vos statistiques et votre bestiaire.
        <div class="row" style="margin-top:8px"><button data-act="register">Créer un compte</button>
        <button data-act="login">Se connecter</button></div>`;
    }
  }

  function signedIn(token, p, keybinds, bestiary) {
    localStorage.setItem(KEY, token);
    profile = p;
    mode = null;
    error = '';
    render();
    onAuth(token);
    onKeybinds(keybinds || {});
    onBestiary(bestiary || []);
  }

  el.addEventListener('click', async (e) => {
    const act = e.target.closest('button')?.dataset.act;
    if (!act) return;
    if (act === 'logout') {
      const token = authToken();
      localStorage.removeItem(KEY);
      profile = null;
      render();
      onAuth(null);
      onKeybinds(null);
      onBestiary(null);
      call('/api/logout', { token }).catch(() => {});
    } else {
      mode = act === 'cancel' ? null : act;
      error = '';
      render();
    }
  });

  el.addEventListener('submit', async (e) => {
    e.preventDefault();
    const form = new FormData(e.target);
    const body = { name: form.get('name'), password: form.get('password') };
    lastName = body.name;
    try {
      const data = await call(mode === 'register' ? '/api/register' : '/api/login', { body });
      signedIn(data.token, data.profile, data.keybinds, data.bestiary);
    } catch (err) {
      error = err.message;
      render();
    }
  });

  // Les touches tapées dans le formulaire ne doivent pas piloter le jeu (raccourcis, Ctrl+A…)
  el.addEventListener('keydown', (e) => e.stopPropagation());

  render();
  const token = authToken();
  if (token) {
    call('/api/me', { token })
      .then((data) => { profile = data.profile; render(); onKeybinds(data.keybinds || {}); onBestiary(data.bestiary || []); })
      .catch(() => { localStorage.removeItem(KEY); });   // jeton expiré ou base remise à zéro : redevient invité
  }

  return {
    // Profil mis à jour par le serveur (fin de partie, étape 3c)
    setProfile(p) { if (profile && p) { profile = p; render(); } },
  };
}
