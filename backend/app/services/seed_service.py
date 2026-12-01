"""Seed initial : SI, admin, échelles, catégories GED, référentiels de conformité."""

from __future__ import annotations

import logging

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import hash_password
from app.models.audit import Audit
from app.models.action import Action
from app.models.cartographie import Application, CartographieVue, Equipement, Flux
from app.models.conformite import (
    DomaineConformite,
    EvaluationExigence,
    Exigence,
    ReferentielConformite,
)
from app.models.ged import CategorieGed, Document
from app.models.has import ChapitreHas, CritereHas, ReferentielHas
from app.models.ops import JournalAudit
from app.models.preuve import Preuve
from app.models.projet import Projet
from app.models.risque import EchelleImpact, EchelleVraisemblance, Risque
from app.models.si import SI, Utilisateur

logger = logging.getLogger("pilotagesi.seed")

SIS_DEFAUT = [
    ("DIRECTION", "Direction Commune", "direction"),
    ("EHPAD_VIHIER", "EHPAD Vihiers", "ehpad"),
    ("EHPAD_LYS", "EHPAD Lys-Haut-Layon", "ehpad"),
    ("SSIAD", "SSIAD", "ssiad"),
    ("PLATEFORME_MS", "Plateforme médico-sociale", "plateforme"),
]

ECHUELLE_IMPACT = [
    (1, "Mineur", "Impact négligeable, pas d'interruption de service"),
    (2, "Modéré", "Perturbation limitée, contournement possible"),
    (3, "Important", "Interruption significative ou atteinte aux données"),
    (4, "Majeur", "Arrêt d'activité, atteinte grave aux personnes ou aux données"),
]
ECHUELLE_VRAISEMBLANCE = [
    (1, "Très faible", "Scénario théorique, jamais observé"),
    (2, "Faible", "Possible mais peu probable"),
    (3, "Probable", "Déjà observé dans l'établissement ou le secteur"),
    (4, "Très probable", "Attendu à court terme"),
]

CATEGORIES_GED = [
    ("HAS", "HAS"),
    ("NIS2", "NIS2"),
    ("PROJETS", "Projets"),
    ("CARTOGRAPHIE", "Cartographie"),
    ("PROCEDURES", "Procédures"),
    ("CONTRATS", "Contrats"),
    ("AUDITS", "Audits"),
    ("PREUVES", "Preuves"),
]

NIS2_MESURES = [
    ("M1", "Politique de sécurité des systèmes d'information", "Article 21-2a"),
    ("M2", "Gestion des risques et de la sécurité SI", "Article 21-2b"),
    ("M3", "Gestion des incidents", "Article 21-2c"),
    ("M4", "Continuité d'activité et gestion de crise", "Article 21-2d"),
    ("M5", "Sécurité de la chaîne d'approvisionnement", "Article 21-2e"),
    ("M6", "Sécurité lors de l'acquisition et du développement", "Article 21-2f"),
    ("M7", "Gestion des vulnérabilités et des correctifs", "Article 21-2g"),
    ("M8", "Cryptographie et chiffrement", "Article 21-2h"),
    ("M9", "Sécurité des ressources humaines et contrôle d'accès", "Article 21-2i"),
    ("M10", "Authentification multifacteur et communications sécurisées", "Article 21-2j"),
]

ISO27001_DOMAINES = [
    ("A.5", "Politiques de sécurité de l'information"),
    ("A.6", "Organisation de la sécurité de l'information"),
    ("A.7", "Sécurité des ressources humaines"),
    ("A.8", "Gestion des actifs"),
    ("A.9", "Contrôle d'accès"),
    ("A.10", "Cryptographie"),
    ("A.11", "Sécurité physique et environnementale"),
    ("A.12", "Sécurité des opérations"),
    ("A.13", "Sécurité des communications"),
    ("A.14", "Acquisition et développement de systèmes"),
    ("A.15", "Relations avec les fournisseurs"),
    ("A.16", "Gestion des incidents"),
    ("A.17", "Continuité d'activité"),
    ("A.18", "Conformité"),
]

ANSSI_MESURES = [
    ("H1", "Former le personnel aux enjeux numériques"),
    ("H2", "Protéger le poste de travail et ses données"),
    ("H3", "Authentifier l'utilisateur et chiffrer les échanges"),
    ("H4", "Sécuriser l'administration des systèmes"),
    ("H5", "Maintenir à jour le parc informatique"),
    ("H6", "Contrôler les sauvegardes"),
    ("H7", "Cloisonner le réseau"),
    ("H8", "Surveiller et journaliser"),
    ("H9", "Gérer les accès distants"),
    ("H10", "Maîtriser les équipements nomades"),
]

CIS_CONTROLS = [
    ("CIS-1", "Inventaire et contrôle des actifs d'entreprise"),
    ("CIS-2", "Inventaire et contrôle des actifs logiciels"),
    ("CIS-3", "Protection des données"),
    ("CIS-4", "Configuration sécurisée des actifs et logiciels"),
    ("CIS-5", "Gestion des comptes"),
    ("CIS-6", "Gestion des contrôles d'accès"),
    ("CIS-7", "Gestion continue des vulnérabilités"),
    ("CIS-8", "Gestion des journaux d'audit"),
    ("CIS-9", "Protection e-mail et navigateur web"),
    ("CIS-10", "Défense contre les logiciels malveillants"),
    ("CIS-11", "Récupération des données"),
    ("CIS-12", "Gestion de l'infrastructure réseau"),
    ("CIS-13", "Surveillance et défense du réseau"),
    ("CIS-14", "Sensibilisation et formation à la sécurité"),
    ("CIS-15", "Gestion des fournisseurs"),
    ("CIS-16", "Sécurité des applications"),
    ("CIS-17", "Gestion des incidents"),
    ("CIS-18", "Tests de pénétration"),
]

HDS_EXIGENCES = [
    ("HDS-1", "Infrastructure physique : hébergement sécurisé"),
    ("HDS-2", "Infrastructure logique : exploitation sécurisée"),
    ("HDS-3", "Sauvegarde externalisée des données de santé"),
    ("HDS-4", "Supervision et sécurisation du site d'hébergement"),
    ("HDS-5", "Administration et exploitation de la plateforme"),
    ("HDS-6", "Assistance aux utilisateurs"),
]

HAS_REF = [
    ("3", "Secours et continuité d'activité"),
    ("3.1", "Sécurisation du système d'information"),
    ("3.2", "Maîtrise du risque interne"),
    ("4", "Améliorer continuellement la qualité"),
    ("5", "Être un établissement qui apprend"),
]


async def _existe(db: AsyncSession, model) -> bool:
    return bool(await db.scalar(select(func.count()).select_from(model)))


async def seed(db: AsyncSession) -> None:
    if not await _existe(db, Utilisateur):
        admin = Utilisateur(
            email=settings.first_admin_email,
            nom="Administrateur",
            prenom="Local",
            mot_de_passe=hash_password(settings.first_admin_password),
            role="admin",
        )
        db.add(admin)
        logger.info("Compte administrateur créé : %s", settings.first_admin_email)

    if not await _existe(db, SI):
        for code, nom, type_si in SIS_DEFAUT:
            db.add(SI(code=code, nom=nom, type=type_si))
        logger.info("SI initiaux créés (%d)", len(SIS_DEFAUT))

    if not await _existe(db, EchelleImpact):
        for niveau, libelle, description in ECHUELLE_IMPACT:
            db.add(EchelleImpact(niveau=niveau, libelle=libelle, description=description))
    if not await _existe(db, EchelleVraisemblance):
        for niveau, libelle, description in ECHUELLE_VRAISEMBLANCE:
            db.add(EchelleVraisemblance(niveau=niveau, libelle=libelle, description=description))

    if not await _existe(db, CategorieGed):
        for code, nom in CATEGORIES_GED:
            db.add(CategorieGed(nom=nom, code=code))

    if not await _existe(db, ReferentielConformite):
        ref_nis2 = ReferentielConformite(
            code="NIS2", nom="Directive NIS2 — Article 21", description="Mesures de gestion des risques cyber (secteur santé)"
        )
        db.add(ref_nis2)
        await db.flush()
        for reference, libelle, article in NIS2_MESURES:
            domaine = DomaineConformite(
                referentiel_id=ref_nis2.id, reference=reference, libelle=f"{libelle} ({article})"
            )
            db.add(domaine)
            await db.flush()
            db.add(Exigence(domaine_id=domaine.id, reference=reference, libelle=libelle))

        ref_iso = ReferentielConformite(
            code="ISO27001", nom="ISO/IEC 27001 — Annexe A (2022)", description="Thèmes de contrôles"
        )
        db.add(ref_iso)
        await db.flush()
        for reference, libelle in ISO27001_DOMAINES:
            domaine = DomaineConformite(referentiel_id=ref_iso.id, reference=reference, libelle=libelle)
            db.add(domaine)
            await db.flush()
            db.add(Exigence(domaine_id=domaine.id, reference=f"{reference}.1", libelle=libelle))

        ref_anssi = ReferentielConformite(
            code="ANSSI", nom="ANSSI — Guide d'hygiène informatique", description="Mesures d'hygiène informatique"
        )
        db.add(ref_anssi)
        await db.flush()
        for reference, libelle in ANSSI_MESURES:
            domaine = DomaineConformite(referentiel_id=ref_anssi.id, reference=reference, libelle=libelle)
            db.add(domaine)
            await db.flush()
            db.add(Exigence(domaine_id=domaine.id, reference=reference, libelle=libelle))

        ref_cis = ReferentielConformite(
            code="CIS", nom="CIS Controls v8", description="18 contrôles CIS"
        )
        db.add(ref_cis)
        await db.flush()
        for reference, libelle in CIS_CONTROLS:
            domaine = DomaineConformite(referentiel_id=ref_cis.id, reference=reference, libelle=libelle)
            db.add(domaine)
            await db.flush()
            db.add(Exigence(domaine_id=domaine.id, reference=reference, libelle=libelle))

        ref_hds = ReferentielConformite(
            code="HDS", nom="Hébergement de Données de Santé", description="Activités HDS"
        )
        db.add(ref_hds)
        await db.flush()
        for reference, libelle in HDS_EXIGENCES:
            domaine = DomaineConformite(referentiel_id=ref_hds.id, reference=reference, libelle=libelle)
            db.add(domaine)
            await db.flush()
            db.add(Exigence(domaine_id=domaine.id, reference=reference, libelle=libelle))
        logger.info("Référentiels de conformité créés (NIS2, ISO27001, ANSSI, CIS, HDS)")

    if not await _existe(db, ReferentielHas):
        ref = ReferentielHas(version="Référentiel certification 2024 (cadre initial)")
        db.add(ref)
        await db.flush()
        for reference, libelle in HAS_REF:
            chapitre = ChapitreHas(referentiel_id=ref.id, reference=reference, libelle=libelle)
            db.add(chapitre)
            await db.flush()
            if reference == "3.1":
                db.add(
                    CritereHas(
                        chapitre_id=chapitre.id,
                        reference="3.1.a",
                        libelle="Le personnel est formé à l'usage sécurisé du SI",
                        description="Formation à l'hygiène informatique et à la protection des données",
                    )
                )
                db.add(
                    CritereHas(
                        chapitre_id=chapitre.id,
                        reference="3.1.b",
                        libelle="Les incidents et alertes SI sont gérés de manière coordonnée",
                    )
                )
                db.add(
                    CritereHas(
                        chapitre_id=chapitre.id,
                        reference="3.1.c",
                        libelle="Un plan de secours informatique est documenté et testé",
                    )
                )
        logger.info("Référentiel HAS initial créé")

    await db.flush()
