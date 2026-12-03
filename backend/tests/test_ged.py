"""Tests de la GED : catégories, document, versionning, téléchargement, recherche FTS."""


def test_categories_ensemencées(client, auth_headers):
    r = client.get("/api/v1/ged/categories", headers=auth_headers)
    assert r.status_code == 200
    noms = {c["nom"] for c in r.json()}
    assert len(noms) >= 8


def test_document_versionnement(client, auth_headers):
    r = client.post(
        "/api/v1/ged",
        headers=auth_headers,
        json={"titre": "Politique de sécurité", "categorie_id": 1, "si_principal_id": 1},
    )
    assert r.status_code in (200, 201), r.text
    document = r.json()

    r = client.post(
        f"/api/v1/ged/{document['id']}/versions",
        headers=auth_headers,
        files={"fichier": ("pssi.txt", b"Politique de securite v1", "text/plain")},
        data={"commentaire": "V1 initiale"},
    )
    assert r.status_code == 201, r.text
    v1 = r.json()
    assert v1["numero"] == 1

    r = client.post(
        f"/api/v1/ged/{document['id']}/versions",
        headers=auth_headers,
        files={"fichier": ("pssi.txt", b"Politique de securite v2", "text/plain")},
        data={"commentaire": "V2 après relecture"},
    )
    assert r.status_code == 201
    assert r.json()["numero"] == 2

    r = client.get(f"/api/v1/ged/{document['id']}/versions", headers=auth_headers)
    assert r.status_code == 200
    assert len(r.json()) == 2

    r = client.get(f"/api/v1/ged/versions/{v1['id']}/telecharger", headers=auth_headers)
    assert r.status_code == 200
    assert b"v1" in r.content

    r = client.get("/api/v1/ged/recherche", headers=auth_headers, params={"q": "Politique"})
    assert r.status_code == 200
    assert any(d["id"] == document["id"] for d in r.json())

    r = client.patch(f"/api/v1/ged/{document['id']}", headers=auth_headers, json={"statut": "archive"})
    assert r.status_code == 200
    assert r.json()["statut"] == "archive"
