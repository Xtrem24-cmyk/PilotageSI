"""Tests : cartographie fournisseurs (prestataires, contrats, licences, maintenances, PAS)."""

from datetime import datetime, timedelta, timezone


def _date_plus(jours: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=jours)).strftime("%Y-%m-%d")


def test_prestataire_crud_complet(client, auth_headers):
    # Création
    r = client.post(
        "/api/v1/cartographie/prestataires",
        headers=auth_headers,
        json={"nom": "Hébergeur Santé", "type": "hebergeur", "pays": "France", "si_ids": [1]},
    )
    assert r.status_code == 201, r.text
    prest = r.json()
    assert prest["nb_contrats"] == 0

    # Modification
    r = client.patch(
        f"/api/v1/cartographie/prestataires/{prest['id']}",
        headers=auth_headers,
        json={"contact_nom": "M. Martin", "pas_statut": "en_cours"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["pas_statut"] == "en_cours"

    # Filtre SI
    r = client.get("/api/v1/cartographie/prestataires?si_id=1", headers=auth_headers)
    assert any(p["nom"] == "Hébergeur Santé" for p in r.json())
    r = client.get("/api/v1/cartographie/prestataires?si_id=2", headers=auth_headers)
    assert all(p["nom"] != "Hébergeur Santé" for p in r.json())

    # Suppression
    r = client.delete(f"/api/v1/cartographie/prestataires/{prest['id']}", headers=auth_headers)
    assert r.status_code == 204
    r = client.get("/api/v1/cartographie/prestataires", headers=auth_headers)
    assert all(p["nom"] != "Hébergeur Santé" for p in r.json())


def test_contrats_licences_maintenances_alertes(client, auth_headers):
    r = client.post(
        "/api/v1/cartographie/prestataires",
        headers=auth_headers,
        json={"nom": "Éditeur Dossier", "type": "editeur", "si_ids": [1]},
    )
    prest = r.json()
    pid = prest["id"]

    # Licence expirant dans 30 jours → alerte
    r = client.post(
        f"/api/v1/cartographie/prestataires/{pid}/contrats",
        headers=auth_headers,
        json={"libelle": "Licence DMP", "type": "licence", "date_fin": _date_plus(30), "montant_annuel": 12000},
    )
    assert r.status_code == 201, r.text
    licence = r.json()
    assert licence["jours_restants"] is not None and 0 <= licence["jours_restants"] <= 30

    # Maintenance expirant dans 400 jours → pas d'alerte
    r = client.post(
        f"/api/v1/cartographie/prestataires/{pid}/contrats",
        headers=auth_headers,
        json={"libelle": "Maintenance applicative", "type": "maintenance", "date_fin": _date_plus(400), "montant_annuel": 3000},
    )
    assert r.status_code == 201, r.text

    # Contrat déjà expiré (échéance passée) → alerte aussi
    r = client.post(
        f"/api/v1/cartographie/prestataires/{pid}/contrats",
        headers=auth_headers,
        json={"libelle": "Contrat support", "type": "support", "date_fin": _date_plus(-5), "renouvellement_auto": True},
    )
    assert r.status_code == 201, r.text

    # Lecture de la fiche prestataire : compteurs et alertes
    r = client.get(f"/api/v1/cartographie/prestataires/{pid}", headers=auth_headers)
    data = r.json()
    assert data["nb_contrats"] == 3
    assert data["nb_licences"] == 1
    assert data["nb_maintenances"] == 1
    assert data["montant_annuel_total"] == 15000
    types_alertes = {a["type"] for a in data["alertes"]}
    assert types_alertes == {"licence", "support"}
    # L'alerte la plus urgente est la première (échéance passée)
    assert data["alertes"][0]["jours_restants"] < 0

    # Modification d'un contrat (passage en "resilie" → plus d'alerte ni de compteur)
    r = client.patch(
        f"/api/v1/cartographie/contrats/{licence['id']}",
        headers=auth_headers,
        json={"statut": "resilie"},
    )
    assert r.status_code == 200, r.text
    r = client.get(f"/api/v1/cartographie/prestataires/{pid}", headers=auth_headers)
    assert r.json()["nb_contrats"] == 2

    # Liste des contrats d'un prestataire
    r = client.get(f"/api/v1/cartographie/prestataires/{pid}/contrats", headers=auth_headers)
    assert len(r.json()) == 3

    # Suppression du prestataire → contrats supprimés en cascade
    r = client.delete(f"/api/v1/cartographie/prestataires/{pid}", headers=auth_headers)
    assert r.status_code == 204
    r = client.get(f"/api/v1/cartographie/prestataires/{pid}/contrats", headers=auth_headers)
    assert r.status_code == 404


def test_contrat_prestataire_inconnu(client, auth_headers):
    r = client.post(
        "/api/v1/cartographie/prestataires/99999/contrats",
        headers=auth_headers,
        json={"libelle": "Contrat fantôme"},
    )
    assert r.status_code == 404
