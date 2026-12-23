"""Tests du pilotage consolidé : alertes, verrouillage login, rapport PDF,
historisation KPI, revue des habilitations et désactivation des inactifs."""
from __future__ import annotations

import os
import sqlite3
from datetime import date, timedelta

AUJOURDHUI = date.today()
HIER = (AUJOURDHUI - timedelta(days=1)).isoformat()
DANS_30J = (AUJOURDHUI + timedelta(days=30)).isoformat()


def test_alertes_consolidees(client, auth_headers):
    h = auth_headers

    # Projet en retard (échéance passée, avancement incomplet)
    r = client.post(
        "/api/v1/projets",
        headers=h,
        json={"nom": "Projet alerte retard", "date_fin": HIER, "avancement": 40, "statut": "en_cours"},
    )
    assert r.status_code == 201, r.text

    # CVE concernée à traiter
    r = client.post(
        "/api/v1/cves",
        headers=h,
        json={"reference": "CVE-2026-ALERT1", "titre": "Bulletin alerte", "statut": "concerne", "score": 8.1},
    )
    assert r.status_code == 201, r.text

    # Autorisation RGPD en attente de validation
    r = client.post(
        "/api/v1/rgpd/autorisations",
        headers=h,
        json={"titre": "Autorisation alerte", "type": "ia", "etapes": ["Avis DPO"]},
    )
    assert r.status_code == 201, r.text
    aut_id = r.json()["id"]
    r = client.post(f"/api/v1/rgpd/autorisations/{aut_id}/soumettre", headers=h)
    assert r.status_code == 200, r.text

    r = client.get("/api/v1/alertes", headers=h)
    assert r.status_code == 200, r.text
    corps = r.json()
    assert corps["total"] >= 3
    categories = {a["categorie"] for a in corps["alertes"]}
    assert {"projets", "cve", "autorisations"} <= categories

    projet = next(a for a in corps["alertes"] if a["categorie"] == "projets" and "Projet alerte retard" in a["titre"])
    assert "Échéance dépassée" in projet["detail"]
    assert projet["lien"] == "/suivi-projets"
    assert projet["urgence"] in ("haute", "moyenne")

    autorisation = next(a for a in corps["alertes"] if a["categorie"] == "autorisations")
    assert "Autorisation alerte" in autorisation["titre"]
    assert "Avis DPO" in autorisation["detail"]

    # Les catégories vides sont quand même présentes dans la réponse
    assert set(corps["categories"]) >= {"projets", "actions", "contrats", "pas", "cve", "autorisations", "sauvegarde"}


def test_verrouillage_login_apres_5_echecs(client):
    """Anti brute-force : 5 échecs puis HTTP 429 (store in-memory, e-mail dédié)."""
    from app.core.security import _login_attempts

    email = "verrou-test@local"
    _login_attempts.pop(email, None)
    try:
        for _ in range(5):
            r = client.post("/api/v1/auth/login", json={"email": email, "mot_de_passe": "Mauvais-Mdp-123"})
            assert r.status_code == 401, r.text
        r = client.post("/api/v1/auth/login", json={"email": email, "mot_de_passe": "Mauvais-Mdp-123"})
        assert r.status_code == 429, r.text
        assert "Trop de tentatives" in r.json()["detail"]
    finally:
        _login_attempts.pop(email, None)


def test_rapport_pilotage_pdf(client, auth_headers):
    r = client.get("/api/v1/ops/rapport-pilotage", headers=auth_headers)
    assert r.status_code == 200, r.text
    assert r.content.startswith(b"%PDF")
    assert "attachment" in r.headers.get("content-disposition", "")
    assert r.headers["content-type"] == "application/pdf"


def test_kpi_instantane_et_historique(client, auth_headers):
    h = auth_headers

    r = client.post("/api/v1/ops/kpi/instantane", headers=h)
    assert r.status_code == 200, r.text
    valeurs = r.json()
    assert "projets_total" in valeurs and "taux_has" in valeurs and "budget_engage" in valeurs

    r = client.get("/api/v1/ops/kpi/historique?limite=10", headers=h)
    assert r.status_code == 200, r.text
    historique = r.json()
    assert len(historique) >= 1
    assert historique[-1]["date"] == AUJOURDHUI.isoformat()
    assert "projets_total" in historique[-1]

    # L'auto-capture à l'ouverture du tableau de bord met à jour l'instantané du jour
    r = client.get("/api/v1/dashboard/global", headers=h)
    assert r.status_code == 200, r.text
    r = client.get("/api/v1/ops/kpi/historique?limite=10", headers=h)
    dates = [e["date"] for e in r.json()]
    assert dates.count(AUJOURDHUI.isoformat()) == 1


def test_revue_habilitations_csv_et_pdf(client, auth_headers):
    h = auth_headers

    r = client.get("/api/v1/ops/revue-habilitations?format=csv", headers=h)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("text/csv")
    texte = r.content.decode("utf-8-sig")
    assert "admin@local" in texte
    assert "Rôle" in texte and "Périmètres SI" in texte

    r = client.get("/api/v1/ops/revue-habilitations?format=pdf", headers=h)
    assert r.status_code == 200, r.text
    assert r.content.startswith(b"%PDF")


def test_desactiver_comptes_inactifs(client, auth_headers):
    h = auth_headers

    r = client.post(
        "/api/v1/utilisateurs",
        headers=h,
        json={"email": "vieux-inactif@local", "nom": "Ancien", "prenom": "Compte", "mot_de_passe": "MotDePasse!2026"},
    )
    assert r.status_code == 201, r.text

    # Simulation d'un compte ancien : dernière connexion lointaine en base directe
    chemin = os.environ["PILOTAGESI_DATABASE_URL"].split("///", 1)[1]
    with sqlite3.connect(chemin) as conn:
        conn.execute(
            "UPDATE utilisateur SET dernier_login = ? WHERE email = ?",
            (f"{AUJOURDHUI - timedelta(days=200)} 10:00:00", "vieux-inactif@local"),
        )
        conn.commit()

    r = client.post("/api/v1/ops/desactiver-inactifs?jours=90", headers=h)
    assert r.status_code == 200, r.text
    corps = r.json()
    assert corps["jours"] == 90
    assert "vieux-inactif@local" in corps["desactives"]
    # Le compte admin courant n'est jamais désactivé
    assert "admin@local" not in corps["desactives"]

    r = client.get("/api/v1/utilisateurs", headers=h)
    utilisateur = next(u for u in r.json() if u["email"] == "vieux-inactif@local")
    assert utilisateur["actif"] is False

    # Relance idempotente : plus rien à désactiver
    r = client.post("/api/v1/ops/desactiver-inactifs?jours=90", headers=h)
    assert r.status_code == 200
    assert corps["desactives"]  # première passe a bien travaillé
    assert "vieux-inactif@local" not in r.json()["desactives"]
