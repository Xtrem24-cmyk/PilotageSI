"""Tests de la brique RGPD : AIPD, autorisations (workflow) et chartes."""

from __future__ import annotations

import io


def _upload_fichier(client, chemin: str, contenu: bytes, nom: str = "test.txt", mime: str = "text/plain"):
    return client.post(
        chemin,
        files={"fichier": (nom, io.BytesIO(contenu), mime)},
        data={"libelle": nom},
    )


# --------------------------------------------------------------------------- AIPD


def test_cycle_aipd_avec_risques_et_documents(client, auth_headers):
    h = auth_headers

    # Création
    reponse = client.post(
        "/api/v1/rgpd/aipds",
        json={"titre": "AIPD vidéoprotection", "traitement": "Vidéoprotection entrée EHPAD", "description": "Caméras"},
        headers=h,
    )
    assert reponse.status_code == 201, reponse.text
    aipd = reponse.json()
    aipd_id = aipd["id"]
    assert aipd["statut"] == "brouillon"

    # Ajout d'un risque : criticité = gravité × vraisemblance
    reponse = client.post(
        f"/api/v1/rgpd/aipds/{aipd_id}/risques",
        json={"nom": "Fuite d'images", "gravite": 3, "vraisemblance": 2},
        headers=h,
    )
    assert reponse.status_code == 201, reponse.text
    risque = reponse.json()
    assert risque["criticite"] == 6
    risque_id = risque["id"]

    # Modification du risque avec mesures résiduelles
    reponse = client.patch(
        f"/api/v1/rgpd/aipds/{aipd_id}/risques/{risque_id}",
        json={"gravite_residuelle": 2, "vraisemblance_residuelle": 1, "mesures_appliquees": "Affichage, floutage"},
        headers=h,
    )
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["criticite_residuelle"] == 2

    # PATCH de l'AIPD
    reponse = client.patch(
        f"/api/v1/rgpd/aipds/{aipd_id}",
        json={"statut": "validee", "risque_residuel": "faible"},
        headers=h,
    )
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["statut"] == "validee"
    assert reponse.json()["nb_risques"] == 1

    # Pièce jointe → GED (catégorie RGPD)
    reponse = _upload_fichier(client, f"/api/v1/rgpd/aipds/{aipd_id}/documents", b"analyse d'impact")
    assert reponse.status_code == 201, reponse.text
    doc = reponse.json()
    assert doc["aipd_id"] == aipd_id

    # Les documents sont listés sur l'AIPD…
    reponse = client.get(f"/api/v1/rgpd/aipds/{aipd_id}/documents", headers=h)
    assert reponse.status_code == 200
    assert len(reponse.json()) == 1

    # …et intégrés à la GED
    reponse = client.get("/api/v1/ged", headers=h)
    assert reponse.status_code == 200
    document_ged = next(d for d in reponse.json() if d["id"] == doc["id"])
    assert document_ged["aipd_id"] == aipd_id

    # Suppression de l'AIPD
    reponse = client.delete(f"/api/v1/rgpd/aipds/{aipd_id}", headers=h)
    assert reponse.status_code == 204


# ------------------------------------------------------------------- Autorisations


def test_workflow_autorisation_validee(client, auth_headers):
    h = auth_headers

    # Création avec étapes par défaut (hiérarchie, DPO, RSSI)
    reponse = client.post(
        "/api/v1/rgpd/autorisations",
        json={
            "titre": "Déploiement IA de transcription",
            "type": "ia",
            "beneficiaire": "Direction",
            "etapes": ["Validation hiérarchique", "Avis DPO", "Validation RSSI"],
        },
        headers=h,
    )
    assert reponse.status_code == 201, reponse.text
    aut = reponse.json()
    aut_id = aut["id"]
    assert aut["statut"] == "brouillon"
    assert [e["nom"] for e in aut["etapes"]] == ["Validation hiérarchique", "Avis DPO", "Validation RSSI"]

    # Impossible de soumettre : PATCH ok en brouillon
    reponse = client.patch(
        f"/api/v1/rgpd/autorisations/{aut_id}",
        json={"description": "Outil d'IA pour comptes rendus"},
        headers=h,
    )
    assert reponse.status_code == 200

    # Soumission
    reponse = client.post(f"/api/v1/rgpd/autorisations/{aut_id}/soumettre", headers=h)
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["statut"] == "soumise"

    # Une seconde soumission est refusée
    reponse = client.post(f"/api/v1/rgpd/autorisations/{aut_id}/soumettre", headers=h)
    assert reponse.status_code == 400

    # PATCH interdit hors brouillon
    reponse = client.patch(f"/api/v1/rgpd/autorisations/{aut_id}", json={"description": "x"}, headers=h)
    assert reponse.status_code == 400

    # Traitement séquentiel des étapes
    reponse = client.get(f"/api/v1/rgpd/autorisations/{aut_id}", headers=h)
    etapes = sorted(reponse.json()["etapes"], key=lambda e: e["ordre"])

    reponse = client.post(
        f"/api/v1/rgpd/autorisations/etapes/{etapes[0]['id']}/traiter",
        json={"decision": "valide", "commentaire": "OK direction"},
        headers=h,
    )
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["statut"] == "soumise"  # il reste des étapes

    reponse = client.post(
        f"/api/v1/rgpd/autorisations/etapes/{etapes[1]['id']}/traiter",
        json={"decision": "valide"},
        headers=h,
    )
    assert reponse.status_code == 200

    reponse = client.post(
        f"/api/v1/rgpd/autorisations/etapes/{etapes[2]['id']}/traiter",
        json={"decision": "valide"},
        headers=h,
    )
    assert reponse.status_code == 200, reponse.text
    final = reponse.json()
    assert final["statut"] == "validee"
    assert final["date_decision"] is not None
    assert all(e["statut"] == "valide" for e in final["etapes"])

    # Révocation d'une autorisation validée
    reponse = client.post(
        f"/api/v1/rgpd/autorisations/{aut_id}/revoquer",
        json={"commentaire": "Outil retiré du service"},
        headers=h,
    )
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["statut"] == "revoquee"


def test_workflow_autorisation_refusee(client, auth_headers):
    h = auth_headers

    reponse = client.post(
        "/api/v1/rgpd/autorisations",
        json={"titre": "Accès répertoire AD", "type": "acces_repertoire", "etapes": ["Avis DPO"]},
        headers=h,
    )
    aut_id = reponse.json()["id"]
    client.post(f"/api/v1/rgpd/autorisations/{aut_id}/soumettre", headers=h)

    reponse = client.get(f"/api/v1/rgpd/autorisations/{aut_id}", headers=h)
    etape_id = reponse.json()["etapes"][0]["id"]

    reponse = client.post(
        f"/api/v1/rgpd/autorisations/etapes/{etape_id}/traiter",
        json={"decision": "refuse", "commentaire": "Périmètre excessif"},
        headers=h,
    )
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["statut"] == "refusee"
    assert reponse.json()["etapes"][0]["statut"] == "refuse"

    # Une autorisation refusée peut être supprimée
    reponse = client.delete(f"/api/v1/rgpd/autorisations/{aut_id}", headers=h)
    assert reponse.status_code == 204


def test_suppression_autorisation_brouillon_only(client, auth_headers):
    h = auth_headers

    reponse = client.post(
        "/api/v1/rgpd/autorisations",
        json={"titre": "Accès serveur de fichiers", "type": "acces_serveur"},
        headers=h,
    )
    aut_id = reponse.json()["id"]

    # Brouillon : suppression possible
    reponse = client.delete(f"/api/v1/rgpd/autorisations/{aut_id}", headers=h)
    assert reponse.status_code == 204

    # Soumise : suppression impossible
    reponse = client.post(
        "/api/v1/rgpd/autorisations",
        json={"titre": "Accès serveur hds", "type": "acces_serveur", "etapes": ["Avis DPO"]},
        headers=h,
    )
    aut_id = reponse.json()["id"]
    client.post(f"/api/v1/rgpd/autorisations/{aut_id}/soumettre", headers=h)
    reponse = client.delete(f"/api/v1/rgpd/autorisations/{aut_id}", headers=h)
    assert reponse.status_code == 400


# ------------------------------------------------------------------------- Chartes


def test_cycle_charte_avec_document_et_acceptations(client, auth_headers):
    h = auth_headers

    # Création
    reponse = client.post(
        "/api/v1/rgpd/chartes",
        json={"titre": "Charte informatique", "version": "1.0", "obligatoire": True,
              "description": "Usage des ressources informatiques"},
        headers=h,
    )
    assert reponse.status_code == 201, reponse.text
    charte = reponse.json()
    charte_id = charte["id"]

    # Dépôt du fichier → GED (catégorie CHARTES)
    reponse = _upload_fichier(client, f"/api/v1/rgpd/chartes/{charte_id}/document", b"charte v1.0",
                              nom="charte-informatique.pdf", mime="application/pdf")
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["document_id"] is not None
    document_id = reponse.json()["document_id"]

    reponse = client.get("/api/v1/ged", headers=h)
    document_ged = next(d for d in reponse.json() if d["id"] == document_id)
    reponse = client.get("/api/v1/ged/categories", headers=h)
    code_charte = next(c["code"] for c in reponse.json() if c["id"] == document_ged["categorie_id"])
    assert code_charte == "CHARTES"

    # Acceptation par l'admin
    reponse = client.post(f"/api/v1/rgpd/chartes/{charte_id}/accepter", headers=h)
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["nb_acceptations"] == 1

    # Idempotent : accepter deux fois ne crée pas de doublon
    reponse = client.post(f"/api/v1/rgpd/chartes/{charte_id}/accepter", headers=h)
    assert reponse.status_code == 200
    assert reponse.json()["nb_acceptations"] == 1

    # Liste des acceptations
    reponse = client.get(f"/api/v1/rgpd/chartes/{charte_id}/acceptations", headers=h)
    assert reponse.status_code == 200
    acceptations = reponse.json()
    assert len(acceptations) == 1
    assert acceptations[0]["utilisateur_nom"] is not None

    # Utilisateurs n'ayant pas accepté : l'admin a accepté, il n'y figure pas
    # (d'autres utilisateurs actifs créés par d'autres tests peuvent y figurer)
    reponse = client.get(f"/api/v1/rgpd/chartes/{charte_id}/manquantes", headers=h)
    assert reponse.status_code == 200
    assert all(u["email"] != "admin@local" for u in reponse.json())

    # Suppression de la charte
    reponse = client.delete(f"/api/v1/rgpd/chartes/{charte_id}", headers=h)
    assert reponse.status_code == 204


def test_categories_ged_rgpd_et_chartes_seedees(client, auth_headers):
    """Les catégories RGPD et CHARTES sont créées au démarrage (base existante)."""
    reponse = client.get("/api/v1/ged/categories", headers=auth_headers)
    assert reponse.status_code == 200
    codes = {c["code"] for c in reponse.json()}
    assert "RGPD" in codes
    assert "CHARTES" in codes


def test_aipd_risques_liste_et_mesures(client, auth_headers):
    # Création d'une AIPD
    r = client.post("/api/v1/rgpd/aipds", headers=auth_headers, json={"titre": "AIPD mesures"})
    assert r.status_code == 201, r.text
    aipd_id = r.json()["id"]

    # GET risques : liste (avant ce fix, le catch-all SPA renvoyait index.html)
    r = client.get(f"/api/v1/rgpd/aipds/{aipd_id}/risques", headers=auth_headers)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/json")
    assert r.json() == []

    # Ajout d'un risque → visible dans la liste
    r = client.post(
        f"/api/v1/rgpd/aipds/{aipd_id}/risques",
        headers=auth_headers,
        json={"nom": "Fuite de données", "gravite": 3, "vraisemblance": 2},
    )
    assert r.status_code == 201, r.text
    r = client.get(f"/api/v1/rgpd/aipds/{aipd_id}/risques", headers=auth_headers)
    assert len(r.json()) == 1

    # Catalogue de mesures
    r = client.get("/api/v1/rgpd/mesures/catalogue", headers=auth_headers)
    assert r.status_code == 200, r.text
    catalogue = r.json()["mesures"]
    assert len(catalogue) >= 15

    # Ajout d'une mesure depuis le catalogue + une libre
    r = client.post(
        f"/api/v1/rgpd/aipds/{aipd_id}/mesures",
        headers=auth_headers,
        json={"libelle": catalogue[0], "type": "organisationnelle", "statut": "prevue", "responsable": "RSSI"},
    )
    assert r.status_code == 201, r.text
    mesure_catalogue = r.json()
    r = client.post(
        f"/api/v1/rgpd/aipds/{aipd_id}/mesures",
        headers=auth_headers,
        json={"libelle": "Mesure spécifique local", "type": "technique"},
    )
    assert r.status_code == 201, r.text
    mesure_libre = r.json()

    # Liste des mesures de l'AIPD
    r = client.get(f"/api/v1/rgpd/aipds/{aipd_id}/mesures", headers=auth_headers)
    assert r.status_code == 200
    libelles = {m["libelle"] for m in r.json()}
    assert catalogue[0] in libelles and "Mesure spécifique local" in libelles

    # Changement de statut
    r = client.patch(
        f"/api/v1/rgpd/mesures/{mesure_catalogue['id']}",
        headers=auth_headers,
        json={"statut": "mise_en_oeuvre"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["statut"] == "mise_en_oeuvre"

    # Suppression
    r = client.delete(f"/api/v1/rgpd/mesures/{mesure_libre['id']}", headers=auth_headers)
    assert r.status_code == 204
    r = client.get(f"/api/v1/rgpd/aipds/{aipd_id}/mesures", headers=auth_headers)
    assert len(r.json()) == 1

    # 404 sur une AIPD inconnue
    r = client.get("/api/v1/rgpd/aipds/999999/risques", headers=auth_headers)
    assert r.status_code == 404
    r = client.get("/api/v1/rgpd/aipds/999999/mesures", headers=auth_headers)
    assert r.status_code == 404
