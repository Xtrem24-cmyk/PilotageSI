"""Tests du module Projets : création, tâches, jalon, avancement, statut en retard."""


def test_cycle_projet_complet(client, auth_headers):
    r = client.post(
        "/api/v1/projets",
        headers=auth_headers,
        json={
            "nom": "Projet test",
            "date_debut": "2025-01-01",
            "date_fin": "2025-02-01",
            "budget_prevu": 10000,
            "priorite": "haute",
            "statut": "en_cours",
            "avancement": 0,
        },
    )
    assert r.status_code == 201, r.text
    projet = r.json()
    assert projet["code"] and projet["code"].startswith("PRJ-")

    r = client.post(
        f"/api/v1/projets/{projet['id']}/taches",
        headers=auth_headers,
        json={
            "projet_id": projet["id"],
            "libelle": "Tâche passée",
            "date_debut": "2025-01-05",
            "date_fin": "2025-01-20",
            "charge_prevue": 5,
            "avancement": 50,
        },
    )
    assert r.status_code == 201, r.text
    tache = r.json()
    assert tache["est_jalon"] is False

    r = client.get(f"/api/v1/projets/{projet['id']}", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["statut"] == "en_retard"
    assert r.json()["avancement"] == 50

    r = client.patch(
        f"/api/v1/projets/taches/{tache['id']}",
        headers=auth_headers,
        json={"avancement": 100, "charge_reelle": 4},
    )
    assert r.status_code == 200
    assert r.json()["charge_reelle"] == 4

    r = client.get(f"/api/v1/projets/{projet['id']}/taches", headers=auth_headers)
    assert r.status_code == 200
    assert any(t["id"] == tache["id"] for t in r.json())


def test_jalon(client, auth_headers):
    r = client.post(
        "/api/v1/projets",
        headers=auth_headers,
        json={"nom": "Projet jalons", "statut": "en_cours"},
    )
    assert r.status_code == 201
    pid = r.json()["id"]

    r = client.post(
        f"/api/v1/projets/{pid}/taches",
        headers=auth_headers,
        json={"projet_id": pid, "libelle": "Go live", "date_fin": "2026-06-01", "est_jalon": True},
    )
    assert r.status_code == 201
    assert r.json()["est_jalon"] is True


def test_budget_lignes(client, auth_headers):
    r = client.post(
        "/api/v1/projets",
        headers=auth_headers,
        json={"nom": "Projet budget", "statut": "en_cours"},
    )
    assert r.status_code == 201
    pid = r.json()["id"]

    r = client.post(
        f"/api/v1/projets/{pid}/budget",
        headers=auth_headers,
        json={"libelle": "Licences", "annee": 2026, "montant_prevu": 5000, "montant_engage": 1200},
    )
    assert r.status_code == 201, r.text

    r = client.get(f"/api/v1/projets/{pid}/budget", headers=auth_headers)
    assert r.status_code == 200
    lignes = r.json()
    assert len(lignes) == 1
    assert lignes[0]["montant_prevu"] == 5000


def test_filtre_si_actif_documentation(client, auth_headers):
    """Un projet non rattaché à un SI n'apparaît pas dans la liste filtrée par SI (comportement voulu)."""
    r = client.post("/api/v1/projets", headers=auth_headers, json={"nom": "Projet mutualise", "si_ids": []})
    assert r.status_code in (200, 201)

    r = client.post("/api/v1/projets", headers=auth_headers, json={"nom": "Projet Vihiers", "si_ids": [1]})
    assert r.status_code in (200, 201)

    # Sans filtre : les deux projets
    noms = {p["nom"] for p in client.get("/api/v1/projets", headers=auth_headers).json()}
    assert {"Projet mutualise", "Projet Vihiers"} <= noms

    # Avec filtre SI 1 : uniquement le projet rattaché au SI 1
    noms = {p["nom"] for p in client.get("/api/v1/projets?si_id=1", headers=auth_headers).json()}
    assert "Projet Vihiers" in noms
    assert "Projet mutualise" not in noms
