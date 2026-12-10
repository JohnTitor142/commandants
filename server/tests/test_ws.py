"""Tests réseau : /health et flux WebSocket (hello JSON puis snapshots binaires)."""
from __future__ import annotations

import numpy as np
from fastapi.testclient import TestClient

from app.main import app
from app.sim import HEADER


def test_health_reports_commit(monkeypatch):
    monkeypatch.setenv("SOURCE_COMMIT", "abc123")
    with TestClient(app) as client:
        r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["commit"] == "abc123"


def test_ws_sends_hello_then_keyframe_then_deltas():
    with TestClient(app) as client, client.websocket_connect("/ws") as ws:
        hello = ws.receive_json()
        assert hello["t"] == "hello"
        assert hello["w"] > 0 and hello["obstacles"]
        first = ws.receive_bytes()
        assert np.frombuffer(first, HEADER, 1)[0]["type"] == 1          # état complet d'abord
        second = ws.receive_bytes()
        assert np.frombuffer(second, HEADER, 1)[0]["type"] == 2         # puis les différences
