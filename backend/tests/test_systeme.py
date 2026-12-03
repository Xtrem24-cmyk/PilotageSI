"""Tests du socle : health, authentification, multi-SI."""


def test_health(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    corps = r.json()
    assert corps["status"] == "ok"
    assert corps["app"] == "PilotageSI"


def test_login_invalide(client):
    r = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@local", "mot_de_passe": "MauvaisMotDePasse"},
    )
    assert r.status_code in (400, 401)


def test_me(client, auth_headers):
    r = client.get("/api/v1/auth/me", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["email"] == "admin@local"


def test_si_ensemencés(client, auth_headers):
    r = client.get("/api/v1/si", headers=auth_headers)
    assert r.status_code == 200
    noms = {s["nom"] for s in r.json()}
    assert "EHPAD Vihiers" in noms
    assert "EHPAD Lys-Haut-Layon" in noms


def test_creation_si(client, auth_headers):
    r = client.post("/api/v1/si", headers=auth_headers, json={"code": "TST", "nom": "SI Test"})
    assert r.status_code in (200, 201)
    corps = r.json()
    assert corps["code"] == "TST"
    assert corps["type"] == "direction"


def test_acces_sans_jeton_refuse(client):
    from fastapi.testclient import TestClient

    from app.main import app

    navigateur_vierge = TestClient(app)
    r = navigateur_vierge.get("/api/v1/projets")
    assert r.status_code in (401, 403)
    r = navigateur_vierge.get("/api/v1/risques")
    assert r.status_code in (401, 403)
