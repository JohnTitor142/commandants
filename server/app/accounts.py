"""Comptes joueurs et profils, dans une petite base SQLite (fichier dans DATA_DIR, un volume Docker en ligne).

- Mot de passe haché avec argon2 (lent exprès : ~50 ms, pour décourager les essais en masse). Appelé depuis des
  routes HTTP synchrones, que FastAPI exécute dans un fil à part : la boucle de jeu ne se fige pas.
- Connexion = jeton aléatoire remis au navigateur (localStorage) ; la base n'en garde que l'empreinte SHA-256.
- Limitation des essais (`Limiter`) : pur, horloge passée en paramètre, testé à part.
- Profil (étape 3c) : parties jouées, victoires, meilleure vague, monstres tués, race préférée.
- Raccourcis clavier (étape C1) : surcharges du joueur, JSON opaque (le client connaît les actions ; la forme est
  validée par models.Keybinds).
- Bestiaire (22/12/2026) : identifiants des monstres déjà rencontrés, liste JSON (content/bestiary.py).
"""
from __future__ import annotations

import hashlib
import json
import re
import secrets
import sqlite3
import time
from collections import defaultdict, deque
from contextlib import closing
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from .progression import game_xp, level_info, wave_xp, waves_held

NAME_RE = re.compile(r"^[\w\- ]{3,16}$")       # lettres (accents compris), chiffres, _ - et espaces
PASSWORD_MIN, PASSWORD_MAX = 6, 128
SESSION_DAYS = 60                               # un jeton inutilisé pendant 60 jours expire

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    pw_hash TEXT NOT NULL,
    created REAL NOT NULL,
    games INTEGER NOT NULL DEFAULT 0,
    wins INTEGER NOT NULL DEFAULT 0,
    best_wave INTEGER NOT NULL DEFAULT 0,
    kills INTEGER NOT NULL DEFAULT 0,
    race TEXT NOT NULL DEFAULT 'humains',
    xp INTEGER NOT NULL DEFAULT 0,
    keybinds TEXT NOT NULL DEFAULT '{}',
    bestiary TEXT NOT NULL DEFAULT '[]',
    records TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    last_used REAL NOT NULL
);
"""
PROFILE_FIELDS = ("name", "games", "wins", "best_wave", "kills", "race", "xp", "records")
# Colonnes ajoutées après la création de la base en ligne : ajoutées au démarrage si elles manquent (migration)
ADDED_COLUMNS = {"keybinds": "TEXT NOT NULL DEFAULT '{}'", "xp": "INTEGER NOT NULL DEFAULT 0",
                 "bestiary": "TEXT NOT NULL DEFAULT '[]'", "records": "TEXT NOT NULL DEFAULT '{}'"}


class AccountError(ValueError):
    """Erreur montrable au joueur (pseudo pris, mot de passe trop court, identifiants faux…)."""


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class Accounts:
    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._memory = sqlite3.connect(":memory:", check_same_thread=False) if self.path == ":memory:" else None
        self.hasher = PasswordHasher()
        with closing(self._db()) as db, db:
            db.executescript(SCHEMA)
            have = {row[1] for row in db.execute("PRAGMA table_info(accounts)")}
            for col, decl in ADDED_COLUMNS.items():
                if col not in have:
                    db.execute(f"ALTER TABLE accounts ADD COLUMN {col} {decl}")

    def _db(self) -> sqlite3.Connection:
        if self._memory is not None:            # base en mémoire (tests) : une seule connexion partagée
            return _NoClose(self._memory)
        db = sqlite3.connect(self.path, timeout=5)
        db.execute("PRAGMA foreign_keys = ON")
        return db

    # ------------------------------------------------------------------ inscription, connexion
    def register(self, name: str, password: str) -> tuple[str, dict]:
        name = " ".join(name.split())
        if not NAME_RE.match(name):
            raise AccountError("Pseudo : 3 à 16 lettres, chiffres, espaces, _ ou -")
        if not PASSWORD_MIN <= len(password) <= PASSWORD_MAX:
            raise AccountError(f"Mot de passe : au moins {PASSWORD_MIN} caractères")
        pw_hash = self.hasher.hash(password)
        try:
            with closing(self._db()) as db, db:
                cur = db.execute("INSERT INTO accounts (name, pw_hash, created) VALUES (?, ?, ?)",
                                 (name, pw_hash, time.time()))
                account_id = cur.lastrowid
        except sqlite3.IntegrityError:
            raise AccountError("Ce pseudo est déjà pris") from None
        return self._new_session(account_id), self.profile(account_id)

    def login(self, name: str, password: str) -> tuple[str, dict]:
        with closing(self._db()) as db:
            row = db.execute("SELECT id, pw_hash FROM accounts WHERE name = ?", (" ".join(name.split()),)).fetchone()
        if row is None:
            self.hasher.hash(password)          # même durée que pour un vrai compte : on ne révèle pas qui existe
            raise AccountError("Pseudo ou mot de passe incorrect")
        account_id, pw_hash = row
        try:
            self.hasher.verify(pw_hash, password)
        except (VerificationError, InvalidHashError):
            raise AccountError("Pseudo ou mot de passe incorrect") from None
        if self.hasher.check_needs_rehash(pw_hash):
            with closing(self._db()) as db, db:
                db.execute("UPDATE accounts SET pw_hash = ? WHERE id = ?", (self.hasher.hash(password), account_id))
        return self._new_session(account_id), self.profile(account_id)

    def _new_session(self, account_id: int) -> str:
        token = secrets.token_urlsafe(32)
        with closing(self._db()) as db, db:
            db.execute("INSERT INTO sessions VALUES (?, ?, ?)", (_digest(token), account_id, time.time()))
        return token

    def account_for(self, token: str | None, now: float | None = None) -> int | None:
        """Le compte d'un jeton de connexion (None si inconnu ou expiré) ; prolonge la session."""
        if not token:
            return None
        now = time.time() if now is None else now
        with closing(self._db()) as db, db:
            row = db.execute("SELECT account_id, last_used FROM sessions WHERE token_hash = ?",
                             (_digest(token),)).fetchone()
            if row is None:
                return None
            if now - row[1] > SESSION_DAYS * 86400:
                db.execute("DELETE FROM sessions WHERE token_hash = ?", (_digest(token),))
                return None
            db.execute("UPDATE sessions SET last_used = ? WHERE token_hash = ?", (now, _digest(token)))
            return row[0]

    def logout(self, token: str) -> None:
        with closing(self._db()) as db, db:
            db.execute("DELETE FROM sessions WHERE token_hash = ?", (_digest(token),))

    # ------------------------------------------------------------------ profil
    def profile(self, account_id: int) -> dict:
        with closing(self._db()) as db:
            row = db.execute(f"SELECT {', '.join(PROFILE_FIELDS)} FROM accounts WHERE id = ?",
                             (account_id,)).fetchone()
        if not row:
            return {}
        p = dict(zip(PROFILE_FIELDS, row, strict=True))
        p.update(level_info(p["xp"]))
        p["records"] = json.loads(p["records"])                # meilleure vague par nombre de joueurs : {"2": 27}
        return p


    def keybinds(self, account_id: int) -> dict:
        with closing(self._db()) as db:
            row = db.execute("SELECT keybinds FROM accounts WHERE id = ?", (account_id,)).fetchone()
        return json.loads(row[0]) if row else {}

    def set_keybinds(self, account_id: int, binds: dict) -> None:
        with closing(self._db()) as db, db:
            db.execute("UPDATE accounts SET keybinds = ? WHERE id = ?",
                       (json.dumps(binds, separators=(",", ":")), account_id))

    def bestiary(self, account_id: int) -> list[str]:
        """Identifiants des monstres déjà rencontrés par ce compte."""
        with closing(self._db()) as db:
            row = db.execute("SELECT bestiary FROM accounts WHERE id = ?", (account_id,)).fetchone()
        return json.loads(row[0]) if row else []

    def add_bestiary(self, account_id: int, ids: set[str]) -> list[str]:
        """Ajoute des monstres rencontrés (jamais de retrait) ; renvoie la liste complète. Lecture et écriture dans
        la même transaction : la boucle de jeu et la route HTTP peuvent écrire en même temps."""
        with closing(self._db()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT bestiary FROM accounts WHERE id = ?", (account_id,)).fetchone()
            seen = sorted(set(json.loads(row[0]) if row else []) | ids)
            db.execute("UPDATE accounts SET bestiary = ? WHERE id = ?", (json.dumps(seen), account_id))
        return seen

    def record_game(self, account_id: int, won: bool, wave: int, kills: int, players: int = 1, ranked: bool = False,
                    extra: bool = False, held: bool = False) -> dict:
        """Ajoute une partie finie au profil (dont l'XP de compte, voir progression.py) ; renvoie le profil à jour,
        avec `gain` = {xp gagnée, niveaux montés, record battu ou None}. `extra` : suite d'une partie déjà gagnée, qui
        ne compte pas comme une partie de plus et rapporte l'XP de la vague si elle est tenue (`held`). `ranked` : les
        réglages permettent le record de `players` joueurs."""
        old = self.profile(account_id)
        gain = (wave_xp(wave) if held else 0) if extra else game_xp(waves_held(wave, won), won)
        best = old.get("records", {})
        record = ranked and wave > best.get(str(players), 0)
        if record:
            best = {**best, str(players): wave}
        with closing(self._db()) as db, db:
            db.execute("""UPDATE accounts SET games = games + ?, wins = wins + ?, best_wave = MAX(best_wave, ?),
                          kills = kills + ?, xp = xp + ?, records = ? WHERE id = ?""",
                       (int(not extra), int(won), wave, kills, gain, json.dumps(best), account_id))
        p = self.profile(account_id)
        p["gain"] = {"xp": gain, "levels": p["level"] - old.get("level", 1),
                     "record": {"players": players, "wave": wave} if record else None}
        return p


class _NoClose:
    """Enveloppe d'une connexion partagée (base en mémoire) : `closing()` ne doit pas la fermer."""

    def __init__(self, db: sqlite3.Connection) -> None:
        self._db = db

    def __getattr__(self, name):
        return getattr(self._db, name)

    def __enter__(self):
        return self._db.__enter__()

    def __exit__(self, *exc):
        return self._db.__exit__(*exc)

    def close(self) -> None:
        pass


class Limiter:
    """Au plus `limit` événements par clé sur une fenêtre glissante de `window` secondes."""

    def __init__(self, limit: int, window: float) -> None:
        self.limit, self.window = limit, window
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def blocked(self, key: str, now: float) -> bool:
        q = self.hits.get(key)
        if not q:
            return False
        while q and now - q[0] >= self.window:
            q.popleft()
        if not q:
            del self.hits[key]
        return len(q) >= self.limit

    def hit(self, key: str, now: float) -> None:
        self.hits[key].append(now)
