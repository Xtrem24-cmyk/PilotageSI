"""Tests de la veille CVE : import flux/fichier, traitement, preuves, actions, scores."""
from __future__ import annotations

import pytest

FLUX_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
<title>CERT-FR</title>
<item>
  <title>Vulnérabilité dans Microsoft Windows (08 décembre 2026)</title>
  <link>https://www.cert.cyber.gouv.fr/avis/CERTFR-2026-AVI-1690/</link>
  <description>Une vulnérabilité a été découverte dans Microsoft Windows. CVE-2026-105519 est activement exploitée.</description>
  <pubDate>Tue, 08 Dec 2026 00:00:00 +0000</pubDate>
</item>
<item>
  <title>Vulnérabilité dans Fortinet FortiManager (09 décembre 2026)</title>
  <link>https://www.cert.cyber.gouv.fr/alerte/CERTFR-2026-ALE-021/</link>
  <description>La vulnérabilité CVE-2026-147577 affecte FortiManager.</description>
  <pubDate>Wed, 09 Dec 2026 00:00:00 +0000</pubDate>
</item>
<item>
  <title>Multiples vulnérabilités dans Chrome (09 décembre 2026)</title>
  <link>https://www.cert.cyber.gouv.fr/avis/CERTFR-2026-AVI-1696/</link>
  <description>De multiples vulnérabilités ont été découvertes dans Google Chrome.</description>
  <pubDate>Wed, 09 Dec 2026 00:00:00 +0000</pubDate>
</item>
</channel></rss>
"""


@pytest.fixture(autouse=True)
def _pas_de_reseau_nvd(monkeypatch):
    """Aucun appel réel à l'API NVD pendant les tests (tâche d'arrière-plan neutralisée)."""
    async def faux_enrichissement(ids, delai=1.5):
        return 0

    monkeypatch.setattr("app.api.v1.endpoints.veille.enrichir_scores_async", faux_enrichissement)


def test_extrait_score_nvd():
    from app.services.veille_service import extrait_score_nvd

    v31 = {"vulnerabilities": [{"cve": {"metrics": {"cvssMetricV31": [{"cvssData": {"baseScore": 9.8, "baseSeverity": "CRITICAL"}}]}}}]} 
    assert extrait_score_nvd(v31) == 9.8
    v30 = {"vulnerabilities": [{"cve": {"metrics": {"cvssMetricV30": [{"cvssData": {"baseScore": 7.1}}]}}}]}
    assert extrait_score_nvd(v30) == 7.1
    v2 = {"vulnerabilities": [{"cve": {"metrics": {"cvssMetricV2": [{"cvssData": {"baseScore": 5.0}}]}}}]}
    assert extrait_score_nvd(v2) == 5.0
    assert extrait_score_nvd({"vulnerabilities": []}) is None
    assert extrait_score_nvd({"vulnerabilities": [{"cve": {"metrics": {}}}]}) is None


def test_completer_scores_cible_les_bulletins_sans_score(client, auth_headers, monkeypatch):
    _creer(client, auth_headers, "CVE-2026-77777", titre="Avec CVE", cve_ids="CVE-2026-77777")
    _creer(client, auth_headers, "CVE-2026-66666", titre="Avec score", cve_ids="CVE-2026-66666", score=4.2)
    _creer(client, auth_headers, "CERTFR-2026-AVI-0001", titre="Sans CVE")

    recus: list[int] = []

    async def espion(ids, delai=1.5):
        recus.extend(ids)
        return 0

    monkeypatch.setattr("app.api.v1.endpoints.veille.enrichir_scores_async", espion)
    reponse = client.post("/api/v1/cves/completer-scores", json={}, headers=auth_headers)
    assert reponse.status_code == 200
    assert reponse.json()["cibles"] == 1

    liste = {c["reference"]: c for c in client.get("/api/v1/cves", headers=auth_headers).json()}
    cible = next(c for r, c in liste.items() if r == "CVE-2026-77777")
    assert recus == [cible["id"]]


def _creer(client, auth_headers, reference, **kwargs):
    corps = {"titre": f"Bulletin {reference}", "reference": reference, **kwargs}
    return client.post("/api/v1/cves", json=corps, headers=auth_headers)


def test_import_fichier_et_idempotence(client, auth_headers):
    reponse = client.post(
        "/api/v1/cves/importer-fichier",
        files={"fichier": ("flux.xml", FLUX_RSS.encode(), "application/xml")},
        headers=auth_headers,
    )
    assert reponse.status_code == 200, reponse.text
    resultat = reponse.json()
    assert resultat["importes"] == 3
    assert resultat["ignores"] == 0

    liste = client.get("/api/v1/cves", headers=auth_headers).json()
    par_reference = {c["reference"]: c for c in liste}
    assert "CERTFR-2026-AVI-1690" in par_reference
    assert "CERTFR-2026-ALE-021" in par_reference

    # Extraction des CVE et typage avis/alerte
    windows = par_reference["CERTFR-2026-AVI-1690"]
    assert windows["cve_ids"] == "CVE-2026-105519"
    assert windows["type_avis"] == "avis"
    assert windows["date_publication"] == "2026-12-08"
    assert windows["statut"] == "nouvelle"
    assert par_reference["CERTFR-2026-ALE-021"]["type_avis"] == "alerte"

    # Ré-import : tout est ignoré (idempotent)
    reponse2 = client.post(
        "/api/v1/cves/importer-fichier",
        files={"fichier": ("flux.xml", FLUX_RSS.encode(), "application/xml")},
        headers=auth_headers,
    )
    assert reponse2.json()["importes"] == 0
    assert reponse2.json()["ignores"] == 3

    # XML invalide → 400
    mauvais = client.post(
        "/api/v1/cves/importer-fichier",
        files={"fichier": ("flux.xml", b"ceci n'est pas du xml", "application/xml")},
        headers=auth_headers,
    )
    assert mauvais.status_code == 400


def test_flux_inaccessible(client, auth_headers):
    reponse = client.post(
        "/api/v1/cves/importer-flux",
        json={"url": "http://127.0.0.1:1/feed"},
        headers=auth_headers,
    )
    assert reponse.status_code == 400
    assert "inaccessible" in reponse.json()["detail"].lower()


def test_traitement_cve(client, auth_headers):
    cree = _creer(client, auth_headers, "CVE-2026-99999", titre="Test Windows", source="manuel")
    assert cree.status_code == 201, cree.text
    cve = cree.json()
    assert cve["statut"] == "nouvelle"

    # Workflow : concerné → en cours → traité
    for statut in ("concerne", "en_cours", "traite"):
        modifie = client.patch(f"/api/v1/cves/{cve['id']}", json={"statut": statut}, headers=auth_headers)
        assert modifie.status_code == 200
        assert modifie.json()["statut"] == statut

    client.patch(
        f"/api/v1/cves/{cve['id']}",
        json={"statut": "traite", "notes": "Patches déployés le 10/12", "date_traitement": "2026-12-10"},
        headers=auth_headers,
    )
    detail = client.get(f"/api/v1/cves/{cve['id']}", headers=auth_headers).json()
    assert detail["notes"] == "Patches déployés le 10/12"
    assert detail["date_traitement"] == "2026-12-10"

    # Filtre par statut
    traites = client.get("/api/v1/cves?statut=traite", headers=auth_headers).json()
    assert any(c["id"] == cve["id"] for c in traites)
    nouvelles = client.get("/api/v1/cves?statut=nouvelle", headers=auth_headers).json()
    assert all(c["id"] != cve["id"] for c in nouvelles)

    # Statut invalide → 400
    assert client.patch(f"/api/v1/cves/{cve['id']}", json={"statut": "nimporte"}, headers=auth_headers).status_code == 400

    # Doublon de référence → 409
    assert _creer(client, auth_headers, "CVE-2026-99999").status_code == 409

    # Suppression puis 404
    assert client.delete(f"/api/v1/cves/{cve['id']}", headers=auth_headers).status_code == 204
    assert client.get(f"/api/v1/cves/{cve['id']}", headers=auth_headers).status_code == 404


def test_cve_sans_rattachement_visibles_dans_tous_les_si(client, auth_headers):
    """Les bulletins de veille sans rattachement SI sont mutualisés : visibles quel que
    soit le SI actif (c'est ce qui rendait les CVE importées invisibles)."""
    si1 = client.post("/api/v1/si", headers=auth_headers, json={"code": "VIL1", "nom": "SI veille 1"}).json()
    si2 = client.post("/api/v1/si", headers=auth_headers, json={"code": "VIL2", "nom": "SI veille 2"}).json()

    client.post(
        "/api/v1/cves/importer-fichier",
        files={"fichier": ("flux.xml", FLUX_RSS.encode(), "application/xml")},
        headers=auth_headers,
    )

    # Sans rattachement : visibles dans les deux SI et sans filtre
    assert client.get("/api/v1/cves", headers=auth_headers).json()
    assert client.get(f"/api/v1/cves?si_id={si1['id']}", headers=auth_headers).json()
    assert client.get(f"/api/v1/cves?si_id={si2['id']}", headers=auth_headers).json()

    # Rattachement explicite au SI 2 : la liste du SI 2 continue de l'afficher…
    bulletin = client.get("/api/v1/cves", headers=auth_headers).json()[0]
    modifie = client.patch(f"/api/v1/cves/{bulletin['id']}", json={"si_ids": [si2["id"]]}, headers=auth_headers)
    assert modifie.status_code == 200
    assert modifie.json()["si_ids"] == [si2["id"]]

    liste_si2 = client.get(f"/api/v1/cves?si_id={si2['id']}", headers=auth_headers).json()
    assert any(c["id"] == bulletin["id"] for c in liste_si2)
    # …mais le SI 1 ne voit plus ce bulletin rattaché ailleurs
    liste_si1 = client.get(f"/api/v1/cves?si_id={si1['id']}", headers=auth_headers).json()
    assert all(c["id"] != bulletin["id"] for c in liste_si1)


def test_preuves_et_actions_cve(client, auth_headers):
    cree = _creer(client, auth_headers, "CVE-2026-88888", titre="Vulnérabilité Exchange")
    cve_id = cree.json()["id"]

    # Preuve rattachée au bulletin (type objet « cve »)
    preuve = client.post(
        "/api/v1/preuves",
        params={"nom": "Capture de la mise à jour", "objet_type": "cve", "objet_id": cve_id},
        headers=auth_headers,
    )
    assert preuve.status_code == 201, preuve.text
    liens = client.get(f"/api/v1/preuves/{preuve.json()['id']}/liens", headers=auth_headers).json()
    assert any(l["objet_type"] == "cve" and l["objet_id"] == cve_id for l in liens)

    liste_preuves = client.get(
        f"/api/v1/preuves?objet_type=cve&objet_id={cve_id}", headers=auth_headers
    ).json()
    assert any(p["id"] == preuve.json()["id"] for p in liste_preuves)

    # Action du plan d'actions d'origine « veille »
    action = client.post(
        "/api/v1/actions",
        json={
            "libelle": "Déployer le correctif",
            "origine": "veille",
            "objet_origine_id": cve_id,
            "priorite": "haute",
        },
        headers=auth_headers,
    )
    assert action.status_code == 201, action.text
    actions = client.get(
        f"/api/v1/actions?origine=veille&objet_origine_id={cve_id}", headers=auth_headers
    ).json()
    assert any(a["id"] == action.json()["id"] for a in actions)

    # Recherche plein texte sur référence et CVE
    resultat = client.get("/api/v1/cves?q=88888", headers=auth_headers).json()
    assert any(c["id"] == cve_id for c in resultat)


def test_cve_sans_auth():
    """Client vierge (sans cookie de session) : l'API doit refuser l'accès."""
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as client_vierge:
        assert client_vierge.get("/api/v1/cves").status_code == 401
