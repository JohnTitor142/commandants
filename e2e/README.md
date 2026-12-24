# Test de bout en bout

Lance le **vrai serveur** (uvicorn) et le **vrai client** (Vite) puis pilote Chromium comme un joueur :
rejoindre, choisir un ouvrier et bâtir (clic, raccourcis, pause, reprise), file d'une caserne, double-clic, bestiaire et annonce de vague.
Échoue s'il y a une erreur JavaScript dans la page.

```bash
cd server && python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt   # une fois
cd client && npm ci                                                                    # une fois
cd e2e && npm ci && npx playwright install chromium                                    # une fois
npm test
```

Variables : `PYTHON` (interpréteur du serveur, défaut `server/.venv/bin/python`, sinon `python3`), `CHROMIUM_PATH`
(navigateur déjà installé), `E2E_HEADED=1` (voir la fenêtre). Ports 18100 (serveur) / 15174 (client).
