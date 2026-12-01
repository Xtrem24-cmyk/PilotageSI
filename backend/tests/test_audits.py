"""Tests des audits : constats et génération automatique des actions correctives."""


def test_audit_et_constats(client, auth_headers):
    r = client.post(
        "/api/v1/audits",
        headers=auth_headers,
        json={"nom": "Audit cyber test", "type_audit": "interne", "date_debut": "2025-05-01", "statut": "en_cours", "si_id": 1},
    )
    assert r.status_code in (200, 201), r.text
    audit = r.json()

    r = client.post(
        f"/api/v1/audits/{audit['id']}/constats",
        headers=auth_headers,
        json={
            "libelle": "Absence de test de restauration",
            "type_constat": "ecart_majeur",
            "description": "Aucune restauration testée",
        },
    )
    assert r.status_code in (200, 201), r.text
    constat = r.json()
    assert constat["action_id"]

    r = client.get("/api/v1/actions", headers=auth_headers, params={"origine": "audit"})
    assert r.status_code == 200
    assert any(a["id"] == constat["action_id"] for a in r.json())

    r = client.get(f"/api/v1/audits/{audit['id']}/constats", headers=auth_headers)
    assert r.status_code == 200
    assert any(c["id"] == constat["id"] for c in r.json())
