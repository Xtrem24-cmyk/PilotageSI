"""Tests des preuves : création, liens N:N, recherche par objet."""


def test_preuve_et_liens(client, auth_headers):
    r = client.post(
        "/api/v1/projets",
        headers=auth_headers,
        json={"nom": "Projet preuve", "statut": "en_cours"},
    )
    assert r.status_code == 201
    projet_id = r.json()["id"]

    r = client.post(
        "/api/v1/risques",
        headers=auth_headers,
        json={"nom": "Risque preuve", "categorie": "Autre", "impact": 3, "vraisemblance": 2},
    )
    assert r.status_code in (200, 201), r.text
    risque_id = r.json()["id"]

    r = client.post(
        "/api/v1/preuves",
        headers=auth_headers,
        files={"fichier": ("preuve.txt", b"Preuve de sauvegarde testee", "text/plain")},
        params={"nom": "Preuve sauvegarde", "objet_type": "projet", "objet_id": projet_id},
    )
    assert r.status_code in (200, 201), r.text
    preuve = r.json()

    r = client.post(
        f"/api/v1/preuves/{preuve['id']}/liens",
        headers=auth_headers,
        json={"objet_type": "risque", "objet_id": risque_id},
    )
    assert r.status_code in (200, 201), r.text

    r = client.get("/api/v1/preuves", headers=auth_headers, params={"objet_type": "projet", "objet_id": projet_id})
    assert r.status_code == 200
    assert any(p["id"] == preuve["id"] for p in r.json())

    r = client.get("/api/v1/preuves", headers=auth_headers, params={"objet_type": "risque", "objet_id": risque_id})
    assert r.status_code == 200
    assert any(p["id"] == preuve["id"] for p in r.json())
