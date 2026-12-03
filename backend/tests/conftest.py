"""Configuration des tests : base SQLite et stockage éphémères par session."""

from __future__ import annotations

import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="pilotagesi-test-")
os.environ["PILOTAGESI_DATABASE_URL"] = f"sqlite+aiosqlite:///{_tmp}/test.db"
os.environ["PILOTAGESI_STORAGE_DIR"] = os.path.join(_tmp, "storage")
os.environ["PILOTAGESI_SECRET_FILE"] = os.path.join(_tmp, ".secret_key")

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def auth_headers(client: TestClient) -> dict:
    reponse = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@local", "mot_de_passe": "ChangeMe!2025"},
    )
    assert reponse.status_code == 200, reponse.text
    return {"Authorization": f"Bearer {reponse.json()['access_token']}"}
