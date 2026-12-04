from __future__ import annotations

import threading
import time
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File, status
from fastapi.responses import FileResponse
from sqlalchemy import select

from app.core.config import settings
from app.core.deps import DbDep, UserDep, require_roles
from app.models.action import Action
from app.models.audit import Audit
from app.models.ops import ExportJob, ImportJob, JournalAudit, Sauvegarde
from app.models.projet import Projet, Tache
from app.models.risque import Risque, ScenarioRisque
from app.schemas.audit import ConstatRead
from app.services.backup_service import (
    creer_sauvegarde, enregistrer_sauvegarde, liste_sauvegardes_fichiers, restaurer_sauvegarde,
)
from app.services.export_service import construire_export, ecrire_export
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
