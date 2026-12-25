"""Comptes (accounts.py) : inscription, connexion, jetons, limitation des essais ; routes HTTP /api/*."""
from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from app import main
from app.accounts import SESSION_DAYS, AccountError, Accounts, Limiter


@pytest.fixture
def db():
    return Accounts(":memory:")


def test_register_then_login(db):
    token, profile = db.register("  Jeanne   d'Arc ".replace("'", ""), "orléans1429")
    assert profile == {"name": "Jeanne dArc", "games": 0, "wins": 0, "best_wave": 0, "kills": 0, "race": "humains",
                       "xp": 0, "level": 1, "xp_level": 0, "xp_next": 80, "records": {}}
    assert db.account_for(token) is not None
    token2, _ = db.login("jeanne darc", "orléans1429")               # pseudo insensible à la casse
    assert token2 != token and db.account_for(token2) == db.account_for(token)


def test_password_is_not_stored_in_clear(db):
    db.register("Roland", "durandal!")
    with db._db() as conn:
        (pw_hash,) = conn.execute("SELECT pw_hash FROM accounts").fetchone()
        (tok_hash,) = conn.execute("SELECT token_hash FROM sessions").fetchone()
    assert "durandal" not in pw_hash and pw_hash.startswith("$argon2")
    assert len(tok_hash) == 64                                        # empreinte SHA-256, pas le jeton


@pytest.mark.parametrize(("name", "password", "why"), [
    ("ab", "secret1", "Pseudo"), ("<script>", "secret1", "Pseudo"), ("x" * 17, "secret1", "Pseudo"),
    ("Valide", "court", "Mot de passe"),
])
def test_register_rejects_bad_input(db, name, password, why):
    with pytest.raises(AccountError, match=why):
        db.register(name, password)


def test_name_taken_case_insensitive(db):
    db.register("Bayard", "sanspeur")
    with pytest.raises(AccountError, match="déjà pris"):
        db.register("BAYARD", "autrechose")


def test_wrong_password_and_unknown_name_say_the_same(db):
    db.register("Du Guesclin", "bertrand")
    with pytest.raises(AccountError) as wrong:
        db.login("Du Guesclin", "mauvais")
    with pytest.raises(AccountError) as unknown:
        db.login("Personne", "bertrand")
    assert str(wrong.value) == str(unknown.value)                     # on ne révèle pas quels pseudos existent


def test_session_expires_and_logout(db):
    token, _ = db.register("Vercingétorix", "alesia-52")
    token2, _ = db.login("Vercingétorix", "alesia-52")
    assert db.account_for("faux") is None and db.account_for(None) is None
    db.logout(token2)
    assert db.account_for(token2) is None
    assert db.account_for(token) is not None                          # l'autre session reste valide
    late = time.time() + SESSION_DAYS * 86400 + 10
    assert db.account_for(token, now=late) is None                    # inutilisé trop longtemps : expiré
    assert db.account_for(token) is None                              # et effacé


def test_record_game_updates_the_profile(db):
    _, p = db.register("Jeanne", "orleans1429")
    account = db.account_for(db.login("Jeanne", "orleans1429")[0])
    p = db.record_game(account, won=False, wave=7, kills=120)
    p = db.record_game(account, won=True, wave=20, kills=300)
    p = db.record_game(account, won=False, wave=4, kills=10)
    assert (p["games"], p["wins"], p["best_wave"], p["kills"]) == (3, 1, 20, 430)


def test_end_of_game_updates_connected_players_only(monkeypatch):
    """main.record_result : seuls les commandants rattachés à un compte voient leur profil mis à jour."""
    import asyncio
    db = Accounts(":memory:")
    token, _ = db.register("Clovis", "soissons")
    monkeypatch.setattr(main, "accounts", db)
    monkeypatch.setattr(main.home, "account_of", {2: db.account_for(token)})
    asyncio.run(main.record_result(main.home, {"won": True, "wave": 20, "kills": {2: 55, 3: 99}}))
    assert db.profile(db.account_for(token))["kills"] == 55


def test_limiter_sliding_window():
    lim = Limiter(3, 60)
    for t in (0, 1, 2):
        assert not lim.blocked("k", t)
        lim.hit("k", t)
    assert lim.blocked("k", 30)
    assert not lim.blocked("autre", 30)
    assert not lim.blocked("k", 60.5)                                 # le premier essai est sorti de la fenêtre


# ---------------------------------------------------------------------- routes HTTP
@pytest.fixture
def api(monkeypatch):
    monkeypatch.setattr(main, "accounts", Accounts(":memory:"))
    monkeypatch.setattr(main, "fails_by_name", Limiter(5, 600))
    monkeypatch.setattr(main, "tries_by_ip", Limiter(30, 600))
    with TestClient(main.app) as client:
        yield client


def test_api_register_login_me_logout(api):
    r = api.post("/api/register", json={"name": "Godefroy", "password": "bouillon"})
    assert r.status_code == 200
    token = r.json()["token"]
    assert api.post("/api/register", json={"name": "godefroy", "password": "bouillon"}).status_code == 400
    me = api.get("/api/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["profile"]["name"] == "Godefroy"
    r = api.post("/api/login", json={"name": "Godefroy", "password": "bouillon"})
    assert r.status_code == 200 and r.json()["token"] != token
    api.post("/api/logout", headers={"Authorization": f"Bearer {token}"})
    assert api.get("/api/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    assert api.get("/api/me").status_code == 401
    assert api.post("/api/login", json={"name": "Godefroy"}).status_code == 422          # corps invalide


def test_api_wrong_passwords_are_limited_per_name(api):
    api.post("/api/register", json={"name": "Tancrède", "password": "antioche"})
    codes = [api.post("/api/login", json={"name": "Tancrède", "password": f"faux{i}"}).status_code
             for i in range(6)]
    assert codes == [401] * 5 + [429]
    # même le BON mot de passe est refusé tant que la limite tient (sinon on pourrait deviner en continu)
    assert api.post("/api/login", json={"name": "tancrède", "password": "antioche"}).status_code == 429
    assert api.post("/api/login", json={"name": "Autre", "password": "x"}).status_code == 401   # autre pseudo : libre


def test_api_tries_are_limited_per_address(api):
    codes = [api.post("/api/login", json={"name": f"N{i:03}", "password": "x"},
                      headers={"X-Real-Ip": "203.0.113.7"}).status_code for i in range(31)]
    assert codes[:30] == [401] * 30 and codes[30] == 429
    assert api.post("/api/login", json={"name": "N999", "password": "x"},
                    headers={"X-Real-Ip": "198.51.100.1"}).status_code == 401              # autre adresse : libre


# ---------------------------------------------------------------------- raccourcis (étape C1)
def test_api_keybinds_are_saved_with_the_account(api):
    token = api.post("/api/register", json={"name": "Baudouin", "password": "jerusalem"}).json()["token"]
    auth = {"Authorization": f"Bearer {token}"}
    assert api.get("/api/me", headers=auth).json()["keybinds"] == {}
    binds = {"camUp": ["KeyW", "ArrowUp"], "selectAll": ["Ctrl+Shift+KeyA"], "sound": []}
    assert api.put("/api/keybinds", json={"keybinds": binds}, headers=auth).status_code == 200
    assert api.get("/api/me", headers=auth).json()["keybinds"] == binds
    # ... et rendus à la connexion depuis un autre navigateur
    assert api.post("/api/login", json={"name": "Baudouin", "password": "jerusalem"}).json()["keybinds"] == binds
    assert api.put("/api/keybinds", json={"keybinds": {}}).status_code == 401        # invité : pas de compte


@pytest.mark.parametrize("binds", [
    {"camUp": ["KeyW", "KeyZ", "ArrowUp"]},          # 3 touches pour une action
    {"camUp": ["Key W"]},                             # caractère interdit
    {"camUp": ["Hyper+KeyW"]},                        # modificateur inconnu
    {"<script>": ["KeyW"]},                           # nom d'action invalide
    {f"a{i}": [] for i in range(65)},                 # trop d'actions
    {"camUp": "KeyW"},                                # pas une liste
])
def test_api_keybinds_rejects_bad_shapes(api, binds):
    token = api.post("/api/register", json={"name": "Raymond", "password": "toulouse"}).json()["token"]
    r = api.put("/api/keybinds", json={"keybinds": binds}, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 422


def test_old_database_gets_the_keybinds_column(tmp_path):
    """La base en ligne date d'avant C1 : la colonne est ajoutée au démarrage, les comptes sont conservés."""
    import sqlite3
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as db:
        db.executescript("""CREATE TABLE accounts (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
            pw_hash TEXT NOT NULL, created REAL NOT NULL, games INTEGER NOT NULL DEFAULT 0,
            wins INTEGER NOT NULL DEFAULT 0, best_wave INTEGER NOT NULL DEFAULT 0, kills INTEGER NOT NULL DEFAULT 0,
            race TEXT NOT NULL DEFAULT 'humains');
            INSERT INTO accounts (name, pw_hash, created, games) VALUES ('Ancien', 'x', 0, 7);""")
    db = Accounts(path)
    assert db.profile(1)["games"] == 7
    assert db.keybinds(1) == {}
    db.set_keybinds(1, {"sound": ["KeyK"]})
    assert Accounts(path).keybinds(1) == {"sound": ["KeyK"]}          # redémarrage : pas de seconde migration
