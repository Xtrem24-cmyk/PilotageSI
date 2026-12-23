from __future__ import annotations

import json
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request, UploadFile, File, status
from fastapi.responses import FileResponse, Response
from sqlalchemy import select

from app.core.config import settings
from app.core.deps import DbDep, UserDep, get_user_si_ids, require_roles
from app.models.action import Action
from app.models.audit import Audit
from app.models.kpi import InstantaneKpi
from app.models.ops import ExportJob, ImportJob, JournalAudit, Sauvegarde
from app.models.projet import Projet, Tache
from app.models.risque import Risque, ScenarioRisque
from app.models.si import SI, SIUtilisateur, Utilisateur
from app.schemas.audit import ConstatRead
from app.services.backup_service import (
    creer_sauvegarde, enregistrer_sauvegarde, liste_sauvegardes_fichiers, restaurer_sauvegarde,
)
from app.services.export_service import construire_export, ecrire_export, export_csv, export_pdf, export_pdf_rapport
from app.services.pilotage_service import collecter_alertes, collecter_kpis, enregistrer_instantane
from app.services.si_service import log_audit

router = APIRouter(prefix="/ops", tags=["operations"])


# ---------------------------------------------------------------- exports

@router.get("/exports/{objet_type}", dependencies=[Depends(require_roles("dsi", "rssi", "direction", "auditeur", "utilisateur"))])
async def exporter(
    objet_type: str,
    db: DbDep,
    user: UserDep,
    format_export: str = "xlsx",
):
    donnees: dict = {"titre": objet_type.replace("_", " ").capitalize(), "entetes": [], "lignes": []}
    if objet_type == "projets":
        projets = (await db.scalars(select(Projet).order_by(Projet.nom))).all()
        donnees["entetes"] = ["Code", "Nom", "Statut", "Priorité", "Avancement %", "Budget prévu", "Date début", "Date fin"]
        donnees["lignes"] = [[p.code, p.nom, p.statut, p.priorite, p.avancement, p.budget_prevu, p.date_debut, p.date_fin] for p in projets]
    elif objet_type == "actions":
        actions = (await db.scalars(select(Action).order_by(Action.id.desc()).limit(2000))).all()
        donnees["entetes"] = ["Référence", "Action", "Origine", "Responsable", "Priorité", "État", "Avancement %", "Date cible"]
        donnees["lignes"] = [[a.reference, a.libelle, a.origine, a.responsable.nom_complet if a.responsable else None, a.priorite, a.etat, a.avancement, a.date_cible] for a in actions]
    elif objet_type == "risques":
        scenarios = (await db.scalars(select(ScenarioRisque).where(ScenarioRisque.phase == "brut"))).all()
        donnees["entetes"] = ["Risque", "Catégorie", "Scénario", "Impact", "Vraisemblance", "Criticité", "Traitement"]
        lignes = []
        for s in scenarios:
            risque = await db.get(Risque, s.risque_id)
            lignes.append([risque.nom if risque else None, risque.categorie if risque else None, s.libelle, s.impact, s.vraisemblance, s.criticite, s.traitement])
        donnees["lignes"] = lignes
    elif objet_type == "audits":
        audits = (await db.scalars(select(Audit).order_by(Audit.id.desc()))).all()
        donnees["entetes"] = ["Nom", "Type", "Statut", "Début", "Fin", "Auditeur"]
        donnees["lignes"] = [[a.nom, a.type, a.statut, a.date_debut, a.date_fin, a.auditeur] for a in audits]
    else:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Objet d'export inconnu : {objet_type}")

    try:
        contenu, ext = construire_export(format_export, donnees["titre"], donnees["entetes"], donnees["lignes"], sous_titre=f"Export du {datetime.now():%d/%m/%Y %H:%M}")
    except ValueError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e)) from e
    nom_fichier = f"{objet_type}_{datetime.now():%Y%m%d_%H%M}.{ext}"
    chemin = ecrire_export(contenu, settings.storage_dir / "exports", nom_fichier)
    db.add(ExportJob(format=ext, objet_type=objet_type, nom_fichier=nom_fichier, cree_par_id=user.id))
    await log_audit(db, user.id, "EXPORT", objet_type, None, {"format": ext, "fichier": nom_fichier}, None)
    return FileResponse(chemin, filename=nom_fichier)


# ---------------------------------------------------------------- imports

@router.get("/imports", dependencies=[Depends(require_roles("dsi", "rssi", "utilisateur"))])
async def historique_imports(db: DbDep, user: UserDep):
    result = await db.execute(select(ImportJob).order_by(ImportJob.id.desc()).limit(50))
    return [
        {"id": i.id, "type": i.type, "nom_fichier": i.nom_fichier, "statut": i.statut, "rapport": i.rapport, "cree_le": i.cree_le}
        for i in result.scalars()
    ]


# ---------------------------------------------------------------- sauvegardes

@router.post("/sauvegardes", status_code=201, dependencies=[Depends(require_roles("dsi", "admin"))])
async def creer_backup(db: DbDep, user: UserDep, request: Request, type_sauvegarde: str = "manuelle"):
    chemin = creer_sauvegarde(type_sauvegarde)
    sauvegarde = await enregistrer_sauvegarde(db, chemin, type_sauvegarde, user.id, request.client.host if request.client else None)
    return {"id": sauvegarde.id, "nom_fichier": sauvegarde.nom_fichier, "taille_octets": sauvegarde.taille_octets, "sha256": sauvegarde.sha256}


@router.get("/sauvegardes", dependencies=[Depends(require_roles("dsi", "admin"))])
async def liste_backups(db: DbDep, user: UserDep):
    result = await db.execute(select(Sauvegarde).order_by(Sauvegarde.id.desc()).limit(100))
    return [
        {"id": s.id, "type": s.type, "nom_fichier": s.nom_fichier, "taille_octets": s.taille_octets, "cree_le": s.cree_le}
        for s in result.scalars()
    ] + liste_sauvegardes_fichiers()


@router.get("/sauvegardes/{nom_fichier}/telecharger", dependencies=[Depends(require_roles("dsi", "admin"))])
async def telecharger_backup(nom_fichier: str, db: DbDep, user: UserDep):
    if "/" in nom_fichier or "\\" in nom_fichier or not nom_fichier.startswith("backup_"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Nom de fichier invalide")
    chemin = settings.storage_dir / "backups" / nom_fichier
    if not chemin.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sauvegarde introuvable")
    return FileResponse(chemin, filename=nom_fichier)


@router.post("/sauvegardes/restaurer", dependencies=[Depends(require_roles("admin"))])
async def restaurer(nom_fichier: str, db: DbDep, user: UserDep):
    if "/" in nom_fichier or "\\" in nom_fichier or not nom_fichier.startswith("backup_"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Nom de fichier invalide")
    chemin = settings.storage_dir / "backups" / nom_fichier
    try:
        resultat = restaurer_sauvegarde(chemin)
    except (FileNotFoundError, ValueError) as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e)) from e
    await log_audit(db, user.id, "RESTORE", "sauvegarde", None, {"fichier": nom_fichier}, None)
    return {"detail": "Restauration effectuée. Redémarrez l'application.", **resultat}


# ---------------------------------------------------------------- journal & paramètres

@router.get("/journal", dependencies=[Depends(require_roles("dsi", "rssi", "admin"))])
async def journal(db: DbDep, user: UserDep, limite: int = 500, action: str | None = None, objet_type: str | None = None):
    from app.models.si import Utilisateur

    query = select(JournalAudit).order_by(JournalAudit.id.desc()).limit(limite)
    if action:
        query = query.where(JournalAudit.action == action.upper())
    if objet_type:
        query = query.where(JournalAudit.objet_type == objet_type)
    entrees = (await db.scalars(query)).all()
    # Noms des auteurs en une seule requête
    auteur_ids = {j.utilisateur_id for j in entrees if j.utilisateur_id}
    noms: dict[int, str] = {}
    if auteur_ids:
        auteurs = (await db.scalars(select(Utilisateur).where(Utilisateur.id.in_(auteur_ids)))).all()
        noms = {a.id: f"{a.prenom or ''} {a.nom}".strip() or a.email for a in auteurs}
    return [
        {
            "id": j.id, "action": j.action, "objet_type": j.objet_type, "objet_id": j.objet_id,
            "details": j.details, "ip": j.ip, "horodatage": j.horodatage,
            "utilisateur_id": j.utilisateur_id, "utilisateur_nom": noms.get(j.utilisateur_id or 0),
        }
        for j in entrees
    ]


@router.get("/parametres", dependencies=[Depends(require_roles("dsi", "rssi", "admin", "direction"))])
async def lire_parametres(db: DbDep, user: UserDep):
    from app.models.ops import Parametre

    result = await db.execute(select(Parametre))
    return {p.cle: p.valeur for p in result.scalars()}


@router.put("/parametres/{cle}", dependencies=[Depends(require_roles("admin", "dsi"))])
async def ecrire_parametre(cle: str, valeur: str, db: DbDep, user: UserDep):
    from app.models.ops import Parametre

    param = await db.get(Parametre, cle)
    if param:
        param.valeur = valeur
    else:
        db.add(Parametre(cle=cle, valeur=valeur))
    await log_audit(db, user.id, "UPDATE", "parametre", None, {"cle": cle}, None)
    return {"cle": cle, "valeur": valeur}


# ------------------------------------------------------------------ pilotage


async def _libelle_perimetre(db, perimetre: list[int]) -> str:
    if not perimetre:
        return "Tous les SI"
    sis = (await db.scalars(select(SI).where(SI.id.in_(perimetre)))).all()
    return ", ".join(s.nom for s in sis) or f"{len(perimetre)} SI"


def _naif(valeur: datetime | None) -> datetime | None:
    """Retire le fuseau éventuel pour comparer des datetimes hétérogènes (SQLite)."""
    if valeur is not None and valeur.tzinfo is not None:
        return valeur.replace(tzinfo=None)
    return valeur


@router.get("/rapport-pilotage", dependencies=[Depends(require_roles("dsi", "rssi", "admin", "direction"))])
async def rapport_pilotage(db: DbDep, user: UserDep):
    """Rapport de pilotage mensuel (PDF) : synthèse, projets/actions en retard,
    risques critiques, conformité, CVE en cours, échéances de contrats."""
    from collections import Counter

    from app.models.conformite import ReferentielConformite
    from app.models.has import EvaluationHas
    from app.models.prestataire import ContratPrestataire, Prestataire
    from app.models.veille import Cve
    from app.services.conformite_service import (
        jointure_evaluations,
        taux_conformite,
        taux_conformite_has,
        taux_maturite,
    )
    from app.services.pilotage_service import CATEGORIES_ALERTES, JOURS_ALERTE_CONTRAT
    from app.services.si_service import filtre_si

    perimetre = await get_user_si_ids(db, user)
    kpis = await collecter_kpis(db, perimetre)
    alertes = await collecter_alertes(db, perimetre)
    aujourdhui = date.today()
    iso_aujourdhui = aujourdhui.isoformat()
    sections: list[dict] = []

    # --- Synthèse -----------------------------------------------------------
    compteurs = Counter(a["categorie"] for a in alertes)
    texte_alertes = (
        " ; ".join(f"{CATEGORIES_ALERTES[c]} : {n}" for c, n in compteurs.items())
        or "Aucune alerte ouverte"
    )
    sections.append({
        "titre": "Synthèse",
        "kpis": [
            ("Projets", kpis.get("projets_total", 0)),
            ("Projets en retard", kpis.get("projets_en_retard", 0)),
            ("Budget engagé", f"{kpis.get('budget_engage', 0):,.0f} €".replace(",", " ")),
            ("Actions en retard", kpis.get("actions_en_retard", 0)),
            ("Risques critiques", kpis.get("risques_critiques", 0)),
            ("Taux HAS", f"{kpis.get('taux_has') or 0:.0f} %"),
            ("Taux NIS2", f"{kpis.get('taux_nis2') or 0:.0f} %"),
            ("CVE ouvertes", kpis.get("cve_ouvertes", 0)),
        ],
        "texte": "Alertes ouvertes — " + texte_alertes,
    })

    # --- Projets en retard ---------------------------------------------------
    q_projets = select(Projet)
    q_projets = filtre_si(q_projets, "projet", perimetre, Projet.id)
    projets = (await db.scalars(q_projets.order_by(Projet.date_fin))).all()
    projets_retard = [
        p for p in projets
        if p.statut not in ("termine", "annule") and p.date_fin
        and p.date_fin < iso_aujourdhui and p.avancement < 100
    ]
    if projets_retard:
        sections.append({
            "titre": f"Projets en retard ({len(projets_retard)})",
            "tableau": (
                ["Projet", "Statut", "Fin prévue", "Avancement", "Budget engagé"],
                [[p.nom, p.statut, p.date_fin, f"{p.avancement} %",
                  f"{p.budget_engage or 0:,.0f} €".replace(",", " ")] for p in projets_retard],
                [180, 70, 70, 60, 80],
            ),
        })

    # --- Actions en retard (top 15) ------------------------------------------
    q_actions = select(Action).where(Action.etat.in_(("a_faire", "en_cours", "bloquee")))
    q_actions = filtre_si(q_actions, "action", perimetre, Action.id)
    actions = (await db.scalars(q_actions.order_by(Action.date_cible))).all()
    actions_retard = [a for a in actions if a.date_cible and a.date_cible < iso_aujourdhui]
    if actions_retard:
        sections.append({
            "titre": f"Actions en retard ({len(actions_retard)}) — 15 premières",
            "tableau": (
                ["Action", "Origine", "Priorité", "Échéance"],
                [[a.libelle[:160], a.origine, a.priorite, a.date_cible] for a in actions_retard[:15]],
                [300, 80, 65, 70],
            ),
        })

    # --- Risques critiques (top 10) -------------------------------------------
    q_risques = select(Risque)
    q_risques = filtre_si(q_risques, "risque", perimetre, Risque.id)
    risque_ids = [r.id for r in (await db.scalars(q_risques)).all()]
    if risque_ids:
        scenarios = (
            await db.scalars(
                select(ScenarioRisque)
                .where(ScenarioRisque.phase == "brut", ScenarioRisque.criticite >= 8)
                .order_by(ScenarioRisque.criticite.desc())
                .limit(10)
            )
        ).all()
        scenarios = [s for s in scenarios if s.risque_id in risque_ids]
        if scenarios:
            noms_risques = {
                r.id: r.nom for r in (await db.scalars(select(Risque).where(Risque.id.in_(
                    [s.risque_id for s in scenarios])))).all()
            }
            sections.append({
                "titre": f"Risques critiques (top {len(scenarios)})",
                "tableau": (
                    ["Risque", "Scénario", "I", "V", "Criticité"],
                    [[noms_risques.get(s.risque_id, "—"), s.libelle[:160],
                      s.impact, s.vraisemblance, s.criticite] for s in scenarios],
                    [140, 280, 30, 30, 55],
                ),
            })

    # --- Conformité -----------------------------------------------------------
    evals_has = (await db.scalars(select(EvaluationHas))).all()
    has_par_si: dict[int, list] = {}
    for e in evals_has:
        has_par_si.setdefault(e.si_id, []).append(e)
    lignes_conf = (
        await db.execute(jointure_evaluations().where(ReferentielConformite.code == "NIS2"))
    ).all()
    nis2_par_si: dict[int, list] = {}
    for ev, _ex, _code in lignes_conf:
        nis2_par_si.setdefault(ev.si_id, []).append(ev)
    noms_si = {s.id: s.nom for s in (await db.scalars(select(SI))).all()}
    ids_conf = sorted(set(has_par_si) | set(nis2_par_si))
    lignes_conformite = [
        [
            noms_si.get(si_id, f"SI {si_id}"),
            f"{taux_conformite_has([e.statut for e in has_par_si.get(si_id, [])]):.0f} %"
            if has_par_si.get(si_id) else "—",
            f"{taux_conformite([ev.statut for ev in nis2_par_si.get(si_id, [])]):.0f} %"
            if nis2_par_si.get(si_id) else "—",
            f"{taux_maturite([ev.maturite for ev in nis2_par_si.get(si_id, [])]):.0f} %"
            if nis2_par_si.get(si_id) else "—",
        ]
        for si_id in ids_conf
    ]
    sections.append({
        "titre": "Conformité",
        "kpis": [
            ("Taux HAS", f"{kpis.get('taux_has') or 0:.0f} %"),
            ("Taux NIS2", f"{kpis.get('taux_nis2') or 0:.0f} %"),
            ("Maturité NIS2", f"{kpis.get('maturite_nis2') or 0:.0f} %"),
        ],
        "tableau": (
            ["SI", "Taux HAS", "Taux NIS2", "Maturité NIS2"],
            lignes_conformite,
            [220, 90, 90, 90],
        ) if lignes_conformite else None,
    })

    # --- CVE en cours ----------------------------------------------------------
    cves = [
        c for c in (await db.scalars(select(Cve).order_by(Cve.score.desc()))).all()
        if c.statut in ("nouvelle", "concerne", "en_cours")
    ]
    if cves:
        sections.append({
            "titre": f"Bulletins de vulnérabilité en cours ({len(cves)})",
            "tableau": (
                ["Référence", "Score", "Statut", "Titre"],
                [[c.reference, c.score, c.statut, c.titre[:160]] for c in cves],
                [130, 45, 70, 290],
            ),
        })

    # --- Contrats et licences à échéance (≤ 90 j) -------------------------------
    q_contrats = select(ContratPrestataire, Prestataire).join(
        Prestataire, ContratPrestataire.prestataire_id == Prestataire.id
    )
    q_contrats = filtre_si(q_contrats, "prestataire", perimetre, Prestataire.id)
    contrats_proches = []
    for contrat, prestataire in (await db.execute(q_contrats)).all():
        if contrat.statut != "actif" or not contrat.date_fin:
            continue
        try:
            jours = (date.fromisoformat(contrat.date_fin) - aujourdhui).days
        except ValueError:
            continue
        if 0 <= jours <= JOURS_ALERTE_CONTRAT:
            contrats_proches.append((prestataire, contrat, jours))
    if contrats_proches:
        sections.append({
            "titre": f"Contrats et licences à échéance ≤ {JOURS_ALERTE_CONTRAT} j ({len(contrats_proches)})",
            "tableau": (
                ["Prestataire", "Contrat", "Type", "Échéance", "Jours restants"],
                [[p.nom, c.libelle, c.type_contrat, c.date_fin, j]
                 for p, c, j in sorted(contrats_proches, key=lambda x: x[2])],
                [130, 180, 70, 70, 65],
            ),
        })

    pdf = export_pdf_rapport(
        "Rapport de pilotage",
        f"Édité le {aujourdhui.strftime('%d/%m/%Y')} par {user.prenom or ''} {user.nom}".strip(),
        sections,
        critere_si=await _libelle_perimetre(db, perimetre),
    )
    await log_audit(db, user.id, "EXPORT", "rapport_pilotage", None, {"format": "pdf"}, None)
    nom_fichier = f"rapport-pilotage-{iso_aujourdhui}.pdf"
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{nom_fichier}"'},
    )


@router.post("/kpi/instantane", dependencies=[Depends(require_roles("dsi", "admin"))])
async def prendre_instantane_kpi(db: DbDep, user: UserDep):
    """Enregistre l'instantané KPI du jour (historisation des indicateurs)."""
    perimetre = await get_user_si_ids(db, user)
    valeurs = await collecter_kpis(db, perimetre)
    instantane = await enregistrer_instantane(db, valeurs)
    await log_audit(db, user.id, "CREATE", "instantane_kpi", instantane.id,
                    {"date": instantane.date}, None)
    return valeurs


@router.get("/kpi/historique", dependencies=[Depends(require_roles(
    "dsi", "rssi", "admin", "direction", "auditeur", "utilisateur"))])
async def historique_kpi(db: DbDep, user: UserDep, limite: int = Query(104, ge=1, le=520)):
    """Historique des instantanés KPI (1 par jour), du plus ancien au plus récent."""
    instantanes = (
        await db.scalars(
            select(InstantaneKpi).order_by(InstantaneKpi.date.desc()).limit(limite)
        )
    ).all()
    import json as _json

    return [
        {"date": i.date, **_json.loads(i.valeurs or "{}")}
        for i in sorted(instantanes, key=lambda x: x.date)
    ]


@router.get("/revue-habilitations", dependencies=[Depends(require_roles("admin", "dsi", "rssi"))])
async def revue_habilitations(db: DbDep, user: UserDep, format_export: str = Query("pdf", alias="format", pattern="^(csv|pdf)$")):
    """Revue des habilitations (exigence NIS2) : comptes, rôles, périmètres SI,
    dernière connexion — export CSV ou PDF."""
    utilisateurs = (await db.scalars(select(Utilisateur).order_by(Utilisateur.email))).all()
    entetes = ["Email", "Nom", "Prénom", "Rôle", "Actif", "Dernière connexion", "Créé le", "Périmètres SI"]
    lignes = []
    for u in utilisateurs:
        dernier = _naif(u.dernier_login)
        perimetres = ", ".join(link.si.nom for link in u.sis if link.si) or "Global (tous les SI)"
        lignes.append([
            u.email,
            u.nom,
            u.prenom,
            u.role,
            "oui" if u.actif else "non",
            dernier.strftime("%d/%m/%Y %H:%M") if dernier else "jamais",
            u.cree_le.strftime("%d/%m/%Y") if u.cree_le else "",
            perimetres,
        ])
    aujourdhui = date.today()
    if format_export == "csv":
        contenu = export_csv(entetes, lignes)
        media = "text/csv; charset=utf-8"
        nom_fichier = f"revue-habilitations-{aujourdhui.isoformat()}.csv"
    else:
        contenu = export_pdf(
            "Revue des habilitations",
            entetes,
            lignes,
            sous_titre=f"Édité le {aujourdhui.strftime('%d/%m/%Y')} — {len(lignes)} comptes",
        )
        media = "application/pdf"
        nom_fichier = f"revue-habilitations-{aujourdhui.isoformat()}.pdf"
    await log_audit(db, user.id, "EXPORT", "habilitations", None,
                    {"format": format_export, "nb_comptes": len(lignes)}, None)
    return Response(content=contenu, media_type=media,
                    headers={"Content-Disposition": f'attachment; filename="{nom_fichier}"'})


@router.post("/desactiver-inactifs", dependencies=[Depends(require_roles("admin"))])
async def desactiver_comptes_inactifs(db: DbDep, user: UserDep, jours: int = Query(90, ge=1, le=3650)):
    """Désactive les comptes actifs sans connexion depuis N jours (exigence NIS2).

    Sont exclus : les comptes admin et l'utilisateur courant. Un compte qui ne
    s'est jamais connecté est concerné si sa date de création dépasse le seuil.
    """
    limite = datetime.now() - timedelta(days=jours)
    desactives: list[str] = []
    utilisateurs = (await db.scalars(select(Utilisateur).where(Utilisateur.actif.is_(True)))).all()
    for u in utilisateurs:
        if u.role == "admin" or u.id == user.id:
            continue
        dernier = _naif(u.dernier_login)
        cree = _naif(u.cree_le)
        inactif = (
            (dernier is None and cree is not None and cree < limite)
            or (dernier is not None and dernier < limite)
        )
        if inactif:
            u.actif = False
            desactives.append(u.email)
    if desactives:
        await log_audit(db, user.id, "UPDATE", "utilisateur", None,
                        {"action": "desactivation_inactifs", "jours": jours, "emails": desactives}, None)
    return {"desactives": desactives, "jours": jours}
