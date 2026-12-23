"""Import du « Plan blanc numérique — Annexe 4 » (cartographie applicative + contacts éditeurs).

Le classeur Excel contient notamment deux feuilles exploitées :
- « CARTOGRAPHIE APPLICATIVE SI » : 53 applications, en-tête ligne 4, données dès la ligne 5 ;
- « Contact des Editeurs » : contacts support, données dès la ligne 2.

L'import est une synchronisation « par dessus » : les applications et prestataires
sont rapprochés par nom (insensible à la casse) puis mis à jour (upsert) ; aucun
élément n'est supprimé et les données non mappées (responsable, rattachements SI,
notes locales…) sont préservées, dans la même philosophie que l'import BlueKango.
"""

from __future__ import annotations

import io
import unicodedata
from datetime import date, datetime
from typing import Any

import openpyxl
from sqlalchemy import select

from app.models.cartographie import Application
from app.models.prestataire import ContratPrestataire, Prestataire
from app.services.si_service import log_audit, set_si_ids

FEUILLE_CARTOGRAPHIE = "CARTOGRAPHIE APPLICATIVE SI"
FEUILLE_CONTACTS = "Contact des Editeurs"

# « Besoin en disponibilité » (cf. feuille NOTE EXPLICATIVE) → criticité PilotageSI
# 1 Faible (≤ 28 j) · 2 Significatif (≤ 24 h) · 3 Important (≤ 4 h) · 4 Critique (≤ 1 h)
CRITICITE_PAR_DISPONIBILITE = {1: "basse", 2: "moyenne", 3: "haute", 4: "vitale"}

# « Externalisation » → hébergement PilotageSI
HEBERGEMENT_PAR_EXTERNALISATION = {
    "local": "local",
    "externalise": "editeur",
    "hybride": "hybride",
}

# Index (base 0) des colonnes de la feuille cartographie (en-tête ligne 4)
COL_CARTO = {
    "numero": 0, "nom": 1, "fonctionnalite": 2, "domaine": 3, "editeur": 4,
    "disponibilite": 5, "externalisation": 6, "type": 7, "authentification": 8,
    "renouvellement_mdp": 9, "referentiel_identite": 10, "habilitation": 11,
    "sso": 12, "tracabilite": 13, "base_de_donnees": 14, "serveur_donnees": 15,
    "os_version": 16, "fin_utilisation": 17, "projet_evolution": 18,
    "virtualise": 19, "acces_exterieur": 20,
}

COL_CONTACT = {"objet": 0, "fournisseur": 1, "type_contrat": 2, "telephone": 3, "mail": 4, "plage": 5}

# Première ligne de données de chaque feuille (en-têtes avant)
LIGNES_CARTO_DEPUIS = 5
LIGNES_CONTACTS_DEPUIS = 2


def _texte(valeur: Any) -> str | None:
    if valeur is None:
        return None
    texte = str(valeur).replace("\xa0", " ").strip()
    return texte or None


def _date_iso(valeur: Any) -> str | None:
    if isinstance(valeur, datetime):
        return valeur.date().isoformat()
    if isinstance(valeur, date):
        return valeur.isoformat()
    return _texte(valeur)


def _cle(nom: str) -> str:
    """Clé de rapprochement : majuscules, accents retirés, espaces réduits."""
    texte = unicodedata.normalize("NFKD", str(nom))
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return " ".join(texte.upper().split())


def _hebergement(externalisation: Any) -> str | None:
    texte = _texte(externalisation)
    if not texte:
        return None
    cle = _cle(texte).lower()
    return HEBERGEMENT_PAR_EXTERNALISATION.get(cle, cle)


def _criticite(disponibilite: Any) -> str | None:
    if isinstance(disponibilite, (int, float)) and int(disponibilite) in CRITICITE_PAR_DISPONIBILITE:
        return CRITICITE_PAR_DISPONIBILITE[int(disponibilite)]
    return None


def _description_application(ligne: list[Any]) -> str:
    """Description structurée « Clé : valeur » à partir des colonnes de l'Annexe 4."""
    c = COL_CARTO
    champs = [
        ("Fonctionnalité", ligne[c["fonctionnalite"]]),
        ("Domaine", ligne[c["domaine"]]),
        ("Type", ligne[c["type"]]),
        ("Dispositif d'authentification", ligne[c["authentification"]]),
        ("Renouvellement du mot de passe", ligne[c["renouvellement_mdp"]]),
        ("Référentiel identité / séjour", ligne[c["referentiel_identite"]]),
        ("Habilitation", ligne[c["habilitation"]]),
        ("SSO", ligne[c["sso"]]),
        ("Traçabilité des connexions", ligne[c["tracabilite"]]),
        ("Base de données", ligne[c["base_de_donnees"]]),
        ("Serveur de données / OS", ligne[c["serveur_donnees"]]),
        ("Version OS", ligne[c["os_version"]]),
        ("Fin d'utilisation prévue", _date_iso(ligne[c["fin_utilisation"]])),
        ("Projet d'évolution", ligne[c["projet_evolution"]]),
        ("Virtualisé", ligne[c["virtualise"]]),
        ("Accès extérieur", ligne[c["acces_exterieur"]]),
    ]
    lignes = [f"{cle} : {texte}" for cle, valeur in champs if (texte := _texte(valeur))]
    return "\n".join(lignes) or None


async def importer_plan_blanc(
    db, utilisateur_id: int | None, contenu: bytes, si_ids: list[int] | None = None
) -> dict[str, int]:
    """Importe le classeur Annexe 4 et retourne les compteurs de création/mise à jour."""
    classeur = openpyxl.load_workbook(io.BytesIO(contenu), data_only=True)

    stats = {
        "applications_creees": 0,
        "applications_maj": 0,
        "prestataires_creees": 0,
        "prestataires_maj": 0,
        "contrats_crees": 0,
    }

    # --- Cartographie applicative -------------------------------------------
    if FEUILLE_CARTOGRAPHIE in classeur.sheetnames:
        feuille = classeur[FEUILLE_CARTOGRAPHIE]
        existantes = {
            _cle(app.nom): app
            for app in (await db.scalars(select(Application))).all()
        }
        for ligne in feuille.iter_rows(min_row=LIGNES_CARTO_DEPUIS, values_only=True):
            ligne = list(ligne) + [None] * (21 - len(ligne))
            nom = _texte(ligne[COL_CARTO["nom"]])
            if not nom:
                continue
            existante = existantes.get(_cle(nom))
            valeurs = {
                "editeur": _texte(ligne[COL_CARTO["editeur"]]),
                "criticite": _criticite(ligne[COL_CARTO["disponibilite"]]),
                "hebergement": _hebergement(ligne[COL_CARTO["externalisation"]]),
                "description": _description_application(ligne),
            }
            if existante is None:
                application = Application(nom=nom, **valeurs)
                db.add(application)
                await db.flush()
                if si_ids:
                    await set_si_ids(db, "application", application.id, si_ids)
                existantes[_cle(nom)] = application
                stats["applications_creees"] += 1
            else:
                for champ, valeur in valeurs.items():
                    if valeur is not None:
                        setattr(existante, champ, valeur)
                if si_ids:
                    await set_si_ids(db, "application", existante.id, si_ids)
                stats["applications_maj"] += 1

    # --- Contacts des éditeurs ----------------------------------------------
    if FEUILLE_CONTACTS in classeur.sheetnames:
        feuille = classeur[FEUILLE_CONTACTS]
        existants = {
            _cle(p.nom): p
            for p in (await db.scalars(select(Prestataire))).all()
        }
        for ligne in feuille.iter_rows(min_row=LIGNES_CONTACTS_DEPUIS, values_only=True):
            ligne = list(ligne) + [None] * (6 - len(ligne))
            fournisseur = _texte(ligne[COL_CONTACT["fournisseur"]])
            if not fournisseur:
                continue
            objet = _texte(ligne[COL_CONTACT["objet"]])
            type_contrat = _texte(ligne[COL_CONTACT["type_contrat"]])
            telephone = _texte(ligne[COL_CONTACT["telephone"]])
            mail = _texte(ligne[COL_CONTACT["mail"]])
            plage = _texte(ligne[COL_CONTACT["plage"]])

            prestataire = existants.get(_cle(fournisseur))
            if prestataire is None:
                prestataire = Prestataire(
                    nom=fournisseur,
                    type="editeur",
                    contact_email=mail,
                    contact_tel=telephone,
                    notes="\n".join(
                        f"{cle} : {valeur}"
                        for cle, valeur in [
                            ("Objet", objet),
                            ("Type de contrat", type_contrat),
                            ("Plage d'intervention", plage),
                        ]
                        if valeur
                    ) or None,
                )
                db.add(prestataire)
                await db.flush()
                if si_ids:
                    await set_si_ids(db, "prestataire", prestataire.id, si_ids)
                existants[_cle(fournisseur)] = prestataire
                stats["prestataires_creees"] += 1
            else:
                if mail:
                    prestataire.contact_email = mail
                if telephone:
                    prestataire.contact_tel = telephone
                stats["prestataires_maj"] += 1

            # Contrat de support/maintenance : créé une seule fois par libellé
            libelle = objet or type_contrat or "Support éditeur"
            contrats_existant = {
                _cle(contrat.libelle)
                for contrat in (
                    await db.scalars(
                        select(ContratPrestataire).where(ContratPrestataire.prestataire_id == prestataire.id)
                    )
                ).all()
            }
            if _cle(libelle) not in contrats_existant:
                db.add(
                    ContratPrestataire(
                        prestataire_id=prestataire.id,
                        libelle=libelle,
                        type="maintenance" if (type_contrat and "maintenance" in type_contrat.lower()) else "support",
                        statut="actif",
                        notes=plage,
                    )
                )
                stats["contrats_crees"] += 1

    await log_audit(db, utilisateur_id, "IMPORT", "plan_blanc", None, stats, None)
    return stats


async def _prestataire_par_editeur(db, editeur: str | None) -> Prestataire | None:
    """Retrouve le prestataire de support correspondant à un éditeur (rapprochement souple)."""
    if not editeur:
        return None
    cle_editeur = _cle(editeur)
    for prestataire in (await db.scalars(select(Prestataire))).all():
        if _cle(prestataire.nom) == cle_editeur or cle_editeur in _cle(prestataire.nom):
            return prestataire
    return None
