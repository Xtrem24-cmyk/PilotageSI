"""Tests du plan d'actions central : référence auto, filtres, cycle de vie."""


def test_creation_avec_reference(client, auth_headers):
    r = client.post(
        "/api/v1/actions",
        headers=auth_headers,
        json={"libelle": "Action test", "origine": "manuel", "priorite": "haute", "date_cible": "2025-06-30"},
    )
    assert r.status_code in (200, 201), r.text
    action = r.json()
    assert action["reference"]
    assert action["reference"].startswith("ACT-")
    assert action["etat"] == "a_faire"


def test_cloture_et_filtres(client, auth_headers):
    r = client.post(
        "/api/v1/actions",
        headers=auth_headers,
        json={"libelle": "Action à filtrer", "origine": "controle_interne", "priorite": "moyenne", "date_cible": "2025-01-15"},
    )
    assert r.status_code in (200, 201)
    action = r.json()

    r = client.get("/api/v1/actions", headers=auth_headers, params={"origine": "controle_interne"})
    assert r.status_code == 200
    assert any(a["id"] == action["id"] for a in r.json())

    r = client.get("/api/v1/actions", headers=auth_headers, params={"en_retard": "true"})
    assert r.status_code == 200
    assert any(a["id"] == action["id"] for a in r.json())

    r = client.patch(
        f"/api/v1/actions/{action['id']}",
        headers=auth_headers,
        json={"etat": "terminee", "avancement": 100},
    )
    assert r.status_code == 200
    corps = r.json()
    assert corps["etat"] == "terminee"
    assert corps["avancement"] == 100

    r = client.get("/api/v1/actions", headers=auth_headers, params={"en_retard": "true"})
    assert r.status_code == 200
    assert not any(a["id"] == action["id"] and a["etat"] == "terminee" for a in r.json())


def test_suppression(client, auth_headers):
    r = client.post("/api/v1/actions", headers=auth_headers, json={"libelle": "À supprimer"})
    assert r.status_code in (200, 201)
    action_id = r.json()["id"]

    r = client.delete(f"/api/v1/actions/{action_id}", headers=auth_headers)
    assert r.status_code == 204

    r = client.get(f"/api/v1/actions/{action_id}", headers=auth_headers)
    assert r.status_code == 404
