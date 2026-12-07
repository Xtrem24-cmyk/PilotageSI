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


def test_budget_cycle_complet(client, auth_headers):
    """Ajout, listing puis suppression d'une ligne budgétaire."""
    r = client.post("/api/v1/projets", headers=auth_headers, json={"nom": "Projet budget cycle", "statut": "en_cours"})
    assert r.status_code == 201
    pid = r.json()["id"]

    r = client.post(
        f"/api/v1/projets/{pid}/budget",
        headers=auth_headers,
        json={"libelle": "Matériel serveur", "annee": 2026, "montant_prevu": 8000, "montant_engage": 2000, "montant_realise": 1500},
    )
    assert r.status_code == 201, r.text
    ligne = r.json()
    assert ligne["libelle"] == "Matériel serveur"
    assert ligne["montant_prevu"] == 8000

    r = client.get(f"/api/v1/projets/{pid}/budget", headers=auth_headers)
    assert r.status_code == 200
    assert [l["id"] for l in r.json()] == [ligne["id"]]

    r = client.delete(f"/api/v1/projets/{pid}/budget/{ligne['id']}", headers=auth_headers)
    assert r.status_code == 204

    r = client.get(f"/api/v1/projets/{pid}/budget", headers=auth_headers)
    assert r.json() == []


def test_document_projet_integre_ged(client, auth_headers):
    """Une pièce jointe ajoutée depuis la fiche projet (avec ligne budgétaire) est intégrée à la GED."""
    r = client.post("/api/v1/projets", headers=auth_headers, json={"nom": "Projet documents", "statut": "en_cours"})
    assert r.status_code == 201
    pid = r.json()["id"]

    r = client.post(
        f"/api/v1/projets/{pid}/budget", headers=auth_headers, json={"libelle": "Développement", "annee": 2026, "montant_prevu": 12000}
    )
    assert r.status_code == 201
    ligne_id = r.json()["id"]

    contenu = b"Cahier des charges du projet"
    r = client.post(
        f"/api/v1/projets/{pid}/documents?budget_ligne_id={ligne_id}&libelle=Cahier%20des%20charges",
        headers=auth_headers,
        files={"fichier": ("cdc.txt", contenu, "text/plain")},
    )
    assert r.status_code == 201, r.text
    doc = r.json()
    assert doc["titre"] == "Cahier des charges"
    assert doc["projet_id"] == pid
    assert doc["projet_titre"] == "Projet documents"

    # Visible dans la liste des documents du projet
    r = client.get(f"/api/v1/projets/{pid}/documents", headers=auth_headers)
    assert r.status_code == 200
    assert any(d["id"] == doc["id"] for d in r.json())

    # Intégré à la GED (catégorie PROJETS, description de la ligne budgétaire)
    r = client.get("/api/v1/ged", headers=auth_headers)
    assert r.status_code == 200
    ged = next(d for d in r.json() if d["id"] == doc["id"])
    assert ged["projet_id"] == pid
    assert "Pièce jointe de la ligne budgétaire" in (ged.get("description") or "")

    # Le fichier est récupérable (déchiffré) via la GED
    r = client.get(f"/api/v1/ged/{doc['id']}/versions", headers=auth_headers)
    assert r.status_code == 200, r.text
    version_id = r.json()[0]["id"]
    r = client.get(f"/api/v1/ged/versions/{version_id}/telecharger", headers=auth_headers)
    assert r.status_code == 200, r.text
    assert r.content == contenu

    # Suppression du document via la GED
    r = client.delete(f"/api/v1/ged/{doc['id']}", headers=auth_headers)
    assert r.status_code == 204


def test_commentaires_tache(client, auth_headers):
    r = client.post("/api/v1/projets", headers=auth_headers, json={"nom": "Projet commentaires", "statut": "en_cours"})
    assert r.status_code == 201
    pid = r.json()["id"]
    r = client.post(f"/api/v1/projets/{pid}/taches", headers=auth_headers, json={"projet_id": pid, "libelle": "Étape A"})
    assert r.status_code == 201
    tid = r.json()["id"]

    r = client.post(f"/api/v1/projets/taches/{tid}/commentaires", headers=auth_headers, json={"contenu": "Premier point d'avancement"})
    assert r.status_code == 201, r.text
    com = r.json()
    assert com["contenu"] == "Premier point d'avancement"
    assert com["tache_id"] == tid

    r = client.get(f"/api/v1/projets/taches/{tid}/commentaires", headers=auth_headers)
    assert r.status_code == 200
    assert [c["id"] for c in r.json()] == [com["id"]]

    r = client.delete(f"/api/v1/projets/taches/{tid}/commentaires/{com['id']}", headers=auth_headers)
    assert r.status_code == 204
    r = client.get(f"/api/v1/projets/taches/{tid}/commentaires", headers=auth_headers)
    assert r.json() == []


def test_sous_etapes_et_avancement_parent(client, auth_headers):
    """L'avancement d'une tâche parente est la moyenne de ses sous-étapes ; celle du projet, la moyenne des racines."""
    r = client.post("/api/v1/projets", headers=auth_headers, json={"nom": "Projet sous-étapes", "statut": "en_cours"})
    assert r.status_code == 201
    pid = r.json()["id"]

    r = client.post(f"/api/v1/projets/{pid}/taches", headers=auth_headers, json={"projet_id": pid, "libelle": "Phase 1"})
    assert r.status_code == 201
    parent = r.json()
    assert parent["avancement"] == 0

    for libelle, av in (("Étude", 50), ("Réalisation", 100)):
        r = client.post(
            f"/api/v1/projets/{pid}/taches",
            headers=auth_headers,
            json={"projet_id": pid, "libelle": libelle, "parent_id": parent["id"], "avancement": av},
        )
        assert r.status_code == 201, r.text

    r = client.get(f"/api/v1/projets/{pid}/taches", headers=auth_headers)
    taches = {t["libelle"]: t for t in r.json()}
    assert "parent_id" not in taches["Étude"] or taches["Étude"]["parent_id"] == parent["id"]
    assert taches["Phase 1"]["avancement"] == 75

    r = client.get(f"/api/v1/projets/{pid}", headers=auth_headers)
    assert r.json()["avancement"] == 75

    # Un parent d'un autre projet est refusé
    r = client.post("/api/v1/projets", headers=auth_headers, json={"nom": "Autre projet", "statut": "en_cours"})
    autre_pid = r.json()["id"]
    r = client.post(
        f"/api/v1/projets/{autre_pid}/taches",
        headers=auth_headers,
        json={"projet_id": autre_pid, "libelle": "Orpheline", "parent_id": parent["id"]},
    )
    assert r.status_code == 400


def test_affectation_tache(client, auth_headers):
    r = client.post("/api/v1/projets", headers=auth_headers, json={"nom": "Projet affectation", "statut": "en_cours"})
    assert r.status_code == 201
    pid = r.json()["id"]

    r = client.get("/api/v1/projets/utilisateurs-affectables", headers=auth_headers)
    assert r.status_code == 200, r.text
    affectables = r.json()
    assert len(affectables) >= 1
    assert {"id", "nom_complet", "email"} <= set(affectables[0].keys())
    uid = affectables[0]["id"]

    r = client.post(
        f"/api/v1/projets/{pid}/taches",
        headers=auth_headers,
        json={"projet_id": pid, "libelle": "Audit de sécurité", "affecte_a_id": uid},
    )
    assert r.status_code == 201, r.text
    tache = r.json()
    assert tache["affecte_a_id"] == uid
    assert tache["affecte_a_nom"]

    # Réaffectation via PATCH
    r = client.patch(f"/api/v1/projets/taches/{tache['id']}", headers=auth_headers, json={"affecte_a_id": None})
    assert r.status_code == 200
    assert r.json()["affecte_a_id"] is None

    # Utilisateur inconnu refusé
    r = client.post(
        f"/api/v1/projets/{pid}/taches",
        headers=auth_headers,
        json={"projet_id": pid, "libelle": "Inconnue", "affecte_a_id": 999999},
    )
    assert r.status_code == 400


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


def test_budget_nature_et_pas_de_suppression_projet(client, auth_headers):
    """Nature exploitation/investissement sur les lignes budgétaires (exercice = année) ;
    les projets ne sont pas supprimables, ils passent en statut « annulé »."""
    r = client.post("/api/v1/projets", headers=auth_headers, json={"nom": "Projet budget nature"})
    assert r.status_code == 201, r.text
    pid = r.json()["id"]

    r = client.post(
        f"/api/v1/projets/{pid}/budget",
        headers=auth_headers,
        json={"libelle": "Serveurs", "annee": 2026, "nature": "investissement", "montant_prevu": 30000},
    )
    assert r.status_code == 201, r.text
    assert r.json()["nature"] == "investissement"

    r = client.post(
        f"/api/v1/projets/{pid}/budget",
        headers=auth_headers,
        json={"libelle": "Licences", "annee": 2026, "nature": "exploitation", "montant_prevu": 5000},
    )
    assert r.status_code == 201
    assert r.json()["nature"] == "exploitation"

    # Nature invalide refusée
    r = client.post(f"/api/v1/projets/{pid}/budget", headers=auth_headers, json={"libelle": "X", "nature": "autre"})
    assert r.status_code == 422

    # Un projet n'est pas supprimable : DELETE refusé
    r = client.delete(f"/api/v1/projets/{pid}", headers=auth_headers)
    assert r.status_code == 405

    # Un projet abandonné passe en « annulé »
    r = client.patch(f"/api/v1/projets/{pid}", headers=auth_headers, json={"statut": "annule"})
    assert r.status_code == 200
    assert r.json()["statut"] == "annule"


def test_changement_parent_tache(client, auth_headers):
    """La tâche « père » d'une étape peut être changée (même projet, sans boucle, retour à la racine)."""
    r = client.post("/api/v1/projets", headers=auth_headers, json={"nom": "Projet deplacement"})
    assert r.status_code == 201, r.text
    pid = r.json()["id"]

    ids = {}
    for libelle, parent in (("A", None), ("B", None), ("C", "B")):
        r = client.post(
            f"/api/v1/projets/{pid}/taches",
            headers=auth_headers,
            json={"projet_id": pid, "libelle": libelle, **({"parent_id": ids[parent]} if parent else {})},
        )
        assert r.status_code == 201, r.text
        ids[libelle] = r.json()["id"]

    # B devient enfant de A
    r = client.patch(f"/api/v1/projets/taches/{ids['B']}", headers=auth_headers, json={"parent_id": ids["A"]})
    assert r.status_code == 200, r.text
    assert r.json()["parent_id"] == ids["A"]

    # Boucle refusée : déplacer A sous C (descendante de A)
    r = client.patch(f"/api/v1/projets/taches/{ids['A']}", headers=auth_headers, json={"parent_id": ids["C"]})
    assert r.status_code == 400

    # Repasser B à la racine
    r = client.patch(f"/api/v1/projets/taches/{ids['B']}", headers=auth_headers, json={"parent_id": None})
    assert r.status_code == 200
    assert r.json()["parent_id"] is None
