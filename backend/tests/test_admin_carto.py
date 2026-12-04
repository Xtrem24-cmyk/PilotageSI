"""Tests : filtre SI de la cartographie, journal d'audit enrichi."""


def test_cartographie_filtre_si(client, auth_headers):
    r = client.post(
        "/api/v1/cartographie/applications",
        headers=auth_headers,
        json={"nom": "App Vihiers", "si_ids": [1]},
    )
    assert r.status_code == 201, r.text
    app_vihiers = r.json()

    r = client.post(
        "/api/v1/cartographie/applications",
        headers=auth_headers,
        json={"nom": "App mutualisee", "si_ids": []},
    )
    assert r.status_code == 201, r.text
    app_mutuelle = r.json()

    # Sans filtre : les deux
    r = client.get("/api/v1/cartographie/applications", headers=auth_headers)
    noms = {a["nom"] for a in r.json()}
    assert {"App Vihiers", "App mutualisee"} <= noms

    # Avec filtre SI 1 : uniquement celle rattachée
    r = client.get("/api/v1/cartographie/applications?si_id=1", headers=auth_headers)
    noms = {a["nom"] for a in r.json()}
    assert "App Vihiers" in noms
    assert "App mutualisee" not in noms

    # Idem pour les équipements
    r = client.post(
        "/api/v1/cartographie/equipements",
        headers=auth_headers,
        json={"nom": "Serveur Vihiers", "type": "serveur", "si_ids": [1]},
    )
    assert r.status_code == 201, r.text
    r = client.get("/api/v1/cartographie/equipements?si_id=1", headers=auth_headers)
    assert any(e["nom"] == "Serveur Vihiers" for e in r.json())
    r = client.get("/api/v1/cartographie/equipements?si_id=2", headers=auth_headers)
    assert all(e["nom"] != "Serveur Vihiers" for e in r.json())


def test_journal_audit_enrichi(client, auth_headers):
    """Le journal renvoie le nom de l'utilisateur (et pas seulement son id)."""
    r = client.post("/api/v1/si", headers=auth_headers, json={"code": "TEST-J", "nom": "SI journal", "type": "autre"})
    assert r.status_code == 201

    r = client.get("/api/v1/ops/journal", headers=auth_headers)
    assert r.status_code == 200, r.text
    entrees = r.json()
    assert len(entrees) >= 1
    cree = next(j for j in entrees if j["action"] == "CREATE" and j["objet_type"] == "si")
    assert cree["utilisateur_nom"], "le journal doit contenir le nom de l'auteur"
    assert cree["horodatage"]
    assert "utilisateur_id" in cree
