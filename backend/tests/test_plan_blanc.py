"""Tests de l'import « Plan blanc numérique — Annexe 4 » et du PDF PCA/PCRA."""

from __future__ import annotations

import base64
import io
import re
import zlib
from datetime import datetime

import openpyxl


def _classeur_annexe4() -> bytes:
    """Reproduit un mini-classeur Annexe 4 (2 feuilles utiles)."""
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    carto = wb.create_sheet("CARTOGRAPHIE APPLICATIVE SI")
    carto.append(["CARTOGRAPHIE APPLICATIVE SI"])
    carto.append([])
    carto.append(["Date de dernière mise à jour : ", datetime(2026, 11, 3)])
    carto.append(["N°", "Application", "Fonctionnalité", "Domaine", "Editeur", "Besoin en disponibilité", "Externalisation"])
    carto.append([52, "GLPI", "Suivi du parc", "Support", "GLPI", 2, "Local"])
    carto.append([10, "MétroPole", "Gestion des admissions", "Soins", "NX", 4, "Externalisé"])
    carto.append([None, None, None, None, None, None, None])  # ligne vide ignorée

    contacts = wb.create_sheet("Contact des Editeurs")
    contacts.append(["Objet", "Fournisseur / Support", "Type de contrat", "Contact Support : Téléphone", "Contact Support : Mail", "Plage d'intervention"])
    contacts.append(["Gestion parc", "GLPI", "Maintenance standard", "01.23.45.67.89", "support@glpi.fr", "Support 5 j / 7"])
    contacts.append(["Cartes CPE", "ANS", "Fourniture", None, "contact@ans.fr", "Support HO 5 j / 7"])

    tampon = io.BytesIO()
    wb.save(tampon)
    return tampon.getvalue()


def _texte_pdf(contenu: bytes) -> str:
    """Décompresse les flux du PDF (ASCII85 + Flate) pour vérifier le texte affiché."""
    morceaux = []
    for brut in re.findall(rb"stream\r?\n(.*?)endstream", contenu, re.DOTALL):
        brut = brut.strip(b"\r\n")
        for decode in (zlib.decompress, lambda b: zlib.decompress(base64.a85decode(b, adobe=True))):
            try:
                morceaux.append(decode(brut).decode("latin-1", errors="ignore"))
                break
            except (zlib.error, ValueError):
                continue
    return "".join(morceaux)


def _importer(client, auth_headers, contenu: bytes):
    return client.post(
        "/api/v1/cartographie/importer-plan-blanc",
        headers=auth_headers,
        files={"file": ("annexe4.xlsx", contenu, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )


def test_import_plan_blanc_upsert(client, auth_headers):
    contenu = _classeur_annexe4()

    reponse = _importer(client, auth_headers, contenu)
    assert reponse.status_code == 200, reponse.text
    stats = reponse.json()
    assert stats["applications_creees"] == 2
    assert stats["prestataires_creees"] == 2
    assert stats["contrats_crees"] == 2

    applications = client.get("/api/v1/cartographie/applications", headers=auth_headers).json()
    glpi = next(a for a in applications if a["nom"].upper() == "GLPI")
    metropole = next(a for a in applications if a["nom"].upper() == "MÉTROPOLE")
    assert glpi["criticite"] == "moyenne"  # besoin 2 = Significatif
    assert glpi["hebergement"] == "local"
    assert glpi["editeur"] == "GLPI"
    assert metropole["criticite"] == "vitale"  # besoin 4 = Critique
    assert metropole["hebergement"] == "editeur"  # Externalisé
    assert "Fonctionnalité : Gestion des admissions" in metropole["description"]

    prestataires = client.get("/api/v1/cartographie/prestataires", headers=auth_headers).json()
    ans = next(p for p in prestataires if p["nom"].upper() == "ANS")
    assert ans["type"] == "editeur"
    assert ans["contact_email"] == "contact@ans.fr"
    contrats = client.get(
        f"/api/v1/cartographie/prestataires/{ans['id']}/contrats", headers=auth_headers
    ).json()
    contrat = next(c for c in contrats if c["libelle"] == "Cartes CPE")
    assert contrat["type"] == "support"
    assert contrat["notes"] == "Support HO 5 j / 7"

    # Ré-import : mise à jour (upsert), aucune duplication
    reponse2 = _importer(client, auth_headers, contenu)
    assert reponse2.status_code == 200
    stats2 = reponse2.json()
    assert stats2["applications_creees"] == 0
    assert stats2["applications_maj"] == 2
    assert stats2["prestataires_creees"] == 0
    assert stats2["prestataires_maj"] == 2
    assert stats2["contrats_crees"] == 0

    applications2 = client.get("/api/v1/cartographie/applications", headers=auth_headers).json()
    assert sum(1 for a in applications2 if a["nom"].upper() == "GLPI") == 1


def test_import_fichier_invalide(client, auth_headers):
    reponse = _importer(client, auth_headers, b"ceci n'est pas un xlsx")
    assert reponse.status_code == 400
    assert "Import impossible" in reponse.json()["detail"]


def test_pdf_pca(client, auth_headers):
    # Prépare quelques données via l'import
    reponse = _importer(client, auth_headers, _classeur_annexe4())
    assert reponse.status_code == 200

    reponse_pdf = client.get("/api/v1/cartographie/plan-continuite", headers=auth_headers)
    assert reponse_pdf.status_code == 200, reponse_pdf.text
    assert reponse_pdf.headers["content-type"] == "application/pdf"
    assert reponse_pdf.content.startswith(b"%PDF")
    corps = _texte_pdf(reponse_pdf.content)
    assert "Plan de Continuit" in corps
    assert "GLPI" in corps
    assert "Critique" in corps  # application criticité 4 triée en premier
