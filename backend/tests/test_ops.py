"""Tests de cartographie, exports et sauvegardes."""


def test_cartographie_mutualisation(client, auth_headers):
    r = client.post(
        "/api/v1/cartographie/applications",
        headers=auth_headers,
        json={"nom": "App test", "editeur": "Éditeur", "version": "1.0", "hebergement": "local", "si_ids": [1, 2]},
    )
    assert r.status_code in (200, 201), r.text
    assert r.json()["si_ids"] == [1, 2]

    r = client.post(
        "/api/v1/cartographie/equipements",
        headers=auth_headers,
        json={"nom": "FW-Test", "type_equipement": "firewall", "si_ids": [1]},
    )
    assert r.status_code in (200, 201), r.text
    equipement = r.json()

    r = client.post(
        "/api/v1/cartographie/flux",
        headers=auth_headers,
        json={
            "source_type": "equipement",
            "source_id": equipement["id"],
            "destination_type": "equipement",
            "destination_id": equipement["id"],
            "protocole": "HTTPS",
            "port": "443",
            "si_ids": [1],
        },
    )
    assert r.status_code in (200, 201), r.text

    r = client.get("/api/v1/cartographie/applications", headers=auth_headers)
    assert r.status_code == 200
    assert any(a["nom"] == "App test" for a in r.json())


def test_export_xlsx(client, auth_headers):
    r = client.get("/api/v1/ops/exports/actions", headers=auth_headers, params={"format_export": "xlsx"})
    assert r.status_code == 200
    assert len(r.content) > 100
    assert r.content[:2] == b"PK"


def test_sauvegarde_et_journal(client, auth_headers):
    r = client.post("/api/v1/ops/sauvegardes", headers=auth_headers)
    assert r.status_code in (200, 201), r.text

    r = client.get("/api/v1/ops/sauvegardes", headers=auth_headers)
    assert r.status_code == 200
    assert len(r.json()) >= 1

    r = client.get("/api/v1/ops/journal", headers=auth_headers)
    assert r.status_code == 200
    assert len(r.json()) >= 1
