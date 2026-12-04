"""Tests : enrichissement HAS, preuves intégrées à la GED, actions rattachées, cartographie CRUD."""


def test_referentiel_has_enrichi(client, auth_headers):
    """Le référentiel HAS contient les chapitres, critères et sous-critères de la structure i-Path."""
    r = client.get("/api/v1/has/referentiel", headers=auth_headers)
    assert r.status_code == 200
    refs = r.json()
    assert len(refs) >= 1
    chapitres = refs[0]["chapitres"]
    refs_chapitres = {c["reference"] for c in chapitres}
    assert {"3", "3.1", "3.2", "4", "5", "1", "2"} <= refs_chapitres
    criteres = [cr for c in chapitres for cr in c["criteres"]]
    assert len(criteres) >= 10
    with_sous = [cr for cr in criteres if cr["sous_criteres"]]
    assert len(with_sous) >= 8


def test_preuve_avec_fichier_integree_ged(client, auth_headers):
    """Une preuve avec fichier est automatiquement intégrée à la GED (catégorie PREUVES)."""
    contenu = b"Attestation de formation hygiene informatique"
    r = client.post(
        "/api/v1/preuves?nom=Attestation%20formation&description=Preuve%20crit%C3%A8re%203.1.a&objet_type=exigence&objet_id=1",
        headers=auth_headers,
        files={"fichier": ("attestation.txt", contenu, "text/plain")},
    )
    assert r.status_code == 201, r.text
    preuve = r.json()
    assert preuve["document_id"], "la preuve doit être liée à un document GED"

    # Le document existe dans la GED
    r = client.get("/api/v1/ged", headers=auth_headers)
    assert r.status_code == 200
    doc = next(d for d in r.json() if d["id"] == preuve["document_id"])
    assert doc["titre"] == "Attestation formation"

    # Téléchargement déchiffré
    r = client.get(f"/api/v1/ged/{doc['id']}/versions", headers=auth_headers)
    assert r.status_code == 200
    version_id = r.json()[0]["id"]
    r = client.get(f"/api/v1/ged/versions/{version_id}/telecharger", headers=auth_headers)
    assert r.status_code == 200
    assert r.content == contenu

    # Le rattachement SI de la preuve se propage au document GED
    r = client.patch(f"/api/v1/preuves/{preuve['id']}", headers=auth_headers, json={"si_ids": [1]})
    assert r.status_code == 200
    assert r.json()["si_ids"] == [1]
    r = client.get(f"/api/v1/ged/{doc['id']}", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["si_ids"] == [1]


def test_preuves_filtrees_par_objet(client, auth_headers):
    r = client.post(
        "/api/v1/preuves?nom=Preuve%20NIS2&objet_type=critere_has&objet_id=77",
        headers=auth_headers,
    )
    assert r.status_code == 201, r.text
    r = client.get("/api/v1/preuves?objet_type=critere_has&objet_id=77", headers=auth_headers)
    assert r.status_code == 200
    assert any(p["nom"] == "Preuve NIS2" for p in r.json())


def test_actions_filtrees_par_objet_origine(client, auth_headers):
    r = client.post(
        "/api/v1/actions",
        headers=auth_headers,
        json={"libelle": "Mettre à jour le PCA", "origine": "has", "objet_origine_id": 314},
    )
    assert r.status_code == 201, r.text
    action = r.json()

    r = client.get("/api/v1/actions?origine=has&objet_origine_id=314", headers=auth_headers)
    assert r.status_code == 200
    ids = [a["id"] for a in r.json()]
    assert action["id"] in ids

    r = client.get("/api/v1/actions?origine=has&objet_origine_id=999", headers=auth_headers)
    assert all(a["id"] != action["id"] for a in r.json())


def test_cartographie_modification_suppression(client, auth_headers):
    r = client.post(
        "/api/v1/cartographie/applications",
        headers=auth_headers,
        json={"nom": "GPAO test", "editeur": "EditeurX", "si_ids": [1]},
    )
    assert r.status_code == 201, r.text
    app = r.json()

    r = client.patch(f"/api/v1/cartographie/applications/{app['id']}", headers=auth_headers, json={"version": "2.0"})
    assert r.status_code == 200
    assert r.json()["version"] == "2.0"

    r = client.delete(f"/api/v1/cartographie/applications/{app['id']}", headers=auth_headers)
    assert r.status_code == 204

    r = client.get("/api/v1/cartographie/applications", headers=auth_headers)
    assert all(a["id"] != app["id"] for a in r.json())
