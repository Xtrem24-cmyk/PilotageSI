"""Tests du module Risques : cotation, criticité, heatmap, risques critiques."""


def test_cycle_risque_complet(client, auth_headers):
    r = client.post(
        "/api/v1/risques",
        headers=auth_headers,
        json={
            "nom": "Perte de données",
            "categorie": "Disponibilité",
            "description": "Incendie salle serveur",
            "proprietaire": "DSI",
            "impact": 4,
            "vraisemblance": 3,
        },
    )
    assert r.status_code in (200, 201), r.text
    risque = r.json()

    r = client.post(
        f"/api/v1/risques/{risque['id']}/scenarios",
        headers=auth_headers,
        json={"phase": "brut", "libelle": "Scénario brut", "impact": 4, "vraisemblance": 3},
    )
    assert r.status_code in (200, 201), r.text
    scenario = r.json()
    assert scenario["criticite"] == 12

    r = client.get("/api/v1/risques/registre/critiques", headers=auth_headers)
    assert r.status_code == 200
    assert any(c["risque_id"] == risque["id"] for c in r.json())

    r = client.get("/api/v1/risques/registre/heatmap", headers=auth_headers)
    assert r.status_code == 200
    corps = r.json()
    assert corps["total"] >= 1
    assert "4x3" in corps["matrice"]

    r = client.delete(f"/api/v1/risques/scenarios/{scenario['id']}", headers=auth_headers)
    assert r.status_code == 204

    r = client.get("/api/v1/risques/registre/critiques", headers=auth_headers)
    assert r.status_code == 200
    assert not any(c["scenario_id"] == scenario["id"] for c in r.json())
