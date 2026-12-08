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
from app.models.has import ChapitreHas, CritereHas, ReferentielHas, SousCritereHas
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
    ("RGPD", "RGPD"),
    ("CHARTES", "Chartes"),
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

# Référentiel HAS de certification (structure i-Path) : chapitre -> critères -> sous-critères.
# Les références des chapitres existants (3, 3.1, 3.2, 4, 5) sont conservées pour
# l'enrichissement idempotent des bases déjà créées.
HAS_CHAPITRES: list[tuple[str, str, list[tuple[str, str, list[str]]]]] = [
    ("3", "Secours et continuité d'activité", []),
    ("3.1", "Sécurisation du système d'information", [
        ("3.1.a", "Le personnel est formé à l'usage sécurisé du SI", [
            "Formation à l'hygiène informatique dispensée à l'arrivée puis régulièrement",
            "Charte informatique signée par tous les professionnels",
        ]),
        ("3.1.b", "Les incidents et alertes SI sont gérés de manière coordonnée", [
            "Un registre des incidents SI est tenu et analysé",
            "Les incidents majeurs sont remontés à la direction",
        ]),
        ("3.1.c", "Un plan de secours informatique est documenté et testé", [
            "Le plan de secours informatique est documenté et accessible",
            "Des tests de restauration de sauvegardes sont réalisés",
        ]),
        ("3.1.d", "Les données de santé sont hébergées de manière conforme", [
            "Les hébergements de données de santé sont conformes HDS ou sur site maîtrisé",
            "Les accès distants sont sécurisés (VPN, authentification renforcée)",
        ]),
    ]),
    ("3.2", "Maîtrise du risque interne", [
        ("3.2.a", "Un registre des risques SI est tenu à jour", [
            "Le registre des risques est revu au moins annuellement",
            "La criticité des risques est évaluée (impact × vraisemblance)",
        ]),
        ("3.2.b", "Les risques critiques ont un plan de traitement suivi", [
            "Chaque risque critique dispose d'un porteur et d'un échéancier",
            "L'avancement des traitements est suivi en comité",
        ]),
    ]),
    ("4", "Améliorer continuellement la qualité", [
        ("4.a", "Des indicateurs SI sont suivis", [
            "Indicateurs de disponibilité, incidents et délais suivis",
            "Un tableau de bord SI est présenté à la direction",
        ]),
        ("4.b", "Les demandes et incidents sont tracés", [
            "Un outil de ticketing recense demandes et incidents",
            "Les incidents majeurs font l'objet d'une analyse de causes",
        ]),
    ]),
    ("5", "Être un établissement qui apprend", [
        ("5.a", "Les retours d'expérience sont exploités", [
            "Les retours d'expérience (incidents, audits, tests) sont analysés",
            "Des actions d'amélioration sont tracées et suivies",
        ]),
        ("5.b", "Les compétences et la veille sont entretenues", [
            "Les compétences SI des équipes sont entretenues (formations)",
            "Une veille réglementaire et technique est organisée",
        ]),
    ]),
    ("1", "Constituer le dispositif de pilotage", [
        ("1.a", "La gouvernance SI et certification est organisée", [
            "Un comité de pilotage SI se réunit au moins trimestriellement",
            "Les responsabilités (cordinuteur HAS, DSI/RSSI) sont formalisées",
        ]),
        ("1.b", "La politique et le budget SI sont validés", [
            "Une politique SI validée par la direction est documentée et diffusée",
            "Un budget SI pluriannuel est voté et suivi",
        ]),
        ("1.c", "Le SI est connu et inventorié", [
            "La cartographie applicative et technique est à jour",
            "Les contrats, licences et maintenances sont recensés",
        ]),
    ]),
    ("2", "Sécuriser le système d'information", [
        ("2.a", "La sécurité est organisée et pilotée", [
            "Une politique de sécurité des SI (PSSI) est diffusée à tous",
            "Les habilitations d'accès sont gérées (arrivées, départs, mobilités)",
        ]),
        ("2.b", "Les mesures techniques de protection sont en place", [
            "Les postes et serveurs sont maintenus à jour (correctifs)",
            "Une protection réseau (pare-feu) et une protection antivirale sont actives",
            "Le réseau est cloisonné (VLAN, restriction des flux)",
        ]),
        ("2.c", "Les sauvegardes sont maîtrisées", [
            "Les sauvegardes sont réalisées régulièrement et restaurées à l'essai",
            "Une copie externalisée ou déconnectée est conservée",
        ]),
    ]),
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

    # Seed idempotent par catégorie : ajoute seulement les codes manquants
    # (une base existante ne possède pas encore RGPD / CHARTES).
    result_cat = await db.execute(select(CategorieGed.code))
    codes_existants = {row[0] for row in result_cat.all()}
    for code, nom in CATEGORIES_GED:
        if code not in codes_existants:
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

    # Référentiel HAS : création puis enrichissement idempotent (les bases existantes
    # reçoivent automatiquement les chapitres/critères/sous-critères manquants au démarrage).
    if not await _existe(db, ReferentielHas):
        db.add(ReferentielHas(version="Référentiel certification HAS — i-Path (2024)"))
        await db.flush()
    ref_has = (await db.scalars(select(ReferentielHas).where(ReferentielHas.actif.is_(True)))).first()
    if ref_has:
        chapitres_existants = {
            c.reference: c
            for c in (await db.scalars(select(ChapitreHas).where(ChapitreHas.referentiel_id == ref_has.id))).all()
        }
        n_ajouts = 0
        for ch_ref, ch_libelle, criteres in HAS_CHAPITRES:
            chapitre = chapitres_existants.get(ch_ref)
            if not chapitre:
                chapitre = ChapitreHas(referentiel_id=ref_has.id, reference=ch_ref, libelle=ch_libelle)
                db.add(chapitre)
                await db.flush()
                n_ajouts += 1
            criteres_existants = {
                cr.reference: cr
                for cr in (await db.scalars(select(CritereHas).where(CritereHas.chapitre_id == chapitre.id))).all()
            }
            for cr_ref, cr_libelle, sous_criteres in criteres:
                critere = criteres_existants.get(cr_ref)
                if not critere:
                    critere = CritereHas(chapitre_id=chapitre.id, reference=cr_ref, libelle=cr_libelle)
                    db.add(critere)
                    await db.flush()
                    n_ajouts += 1
                nb_sous = await db.scalar(
                    select(func.count()).select_from(SousCritereHas).where(SousCritereHas.critere_id == critere.id)
                )
                if not nb_sous:
                    for i, sc_libelle in enumerate(sous_criteres, start=1):
                        db.add(SousCritereHas(
                            critere_id=critere.id, reference=f"{cr_ref}.{chr(96 + i)}", libelle=sc_libelle,
                        ))
                    n_ajouts += 1
        if n_ajouts:
            logger.info("Référentiel HAS enrichi (%d éléments ajoutés)", n_ajouts)

    await db.flush()
