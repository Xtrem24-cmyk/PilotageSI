from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, UploadFile, File, status
from sqlalchemy import func, select

from app.core.deps import DbDep, UserDep, get_user_si_ids, require_roles
from app.models.projet import (
    AffectationRessource, BudgetLigne, Projet, Ressource, Tache, TacheDependance,
)
from app.models.si import RattachementSI
from app.schemas.projet import (
    BudgetLigneCreate, BudgetLigneRead, DependanceCreate, ProjetCreate, ProjetRead,
    ProjetUpdate, RessourceCreate, RessourceRead, TacheCreate, TacheRead, TacheUpdate,
)
from app.services.import_service import executer_import
from app.services.si_service import get_si_ids, log_audit, set_si_ids, filtre_si

router = APIRouter(prefix="/projets", tags=["projets"], dependencies=[Depends(require_roles("dsi", "direction", "auditeur", "utilisateur"))])
ressources_router = APIRouter(prefix="/ressources", tags=["ressources"])


async def _projet_read(db, projet: Projet) -> ProjetRead:
    data = ProjetRead.model_validate(projet, from_attributes=True)
    data.si_ids = await get_si_ids(db, "projet", projet.id)
    return data


async def _recalcul_avancement(db, projet_id: int) -> None:
    projet = await db.get(Projet, projet_id)
    if not projet:
        return
    taches = (await db.scalars(select(Tache).where(Tache.projet_id == projet_id))).all()
    if taches:
        projet.avancement = int(round(sum(t.avancement for t in taches) / len(taches)))
    if projet.statut != "termine" and projet.date_fin and projet.avancement < 100:
        from datetime import date as d
        try:
            if d.fromisoformat(projet.date_fin) < d.today():
                projet.statut = "en_retard"
        except ValueError:
            pass


@router.get("", response_model=list[ProjetRead])
async def liste_projets(db: DbDep, user: UserDep, si_id: int | None = None, statut: str | None = None):
    query = select(Projet).order_by(Projet.nom)
    perimetre = await get_user_si_ids(db, user)
    query = filtre_si(query, "projet", perimetre, Projet.id)
    if statut:
        query = query.where(Projet.statut == statut)
    projets = (await db.scalars(query)).all()
    if si_id:
        ids = set((await db.scalars(select(RattachementSI.objet_id).where(RattachementSI.objet_type == "projet", RattachementSI.si_id == si_id))).all())
        projets = [p for p in projets if p.id in ids]
    return [await _projet_read(db, p) for p in projets]


@router.post("", response_model=ProjetRead, status_code=201)
async def creer_projet(payload: ProjetCreate, db: DbDep, user: UserDep):
    donnees = payload.model_dump()
    si_ids = donnees.pop("si_ids", [])
    projet = Projet(**donnees)
    if not projet.code:
        n = await db.scalar(select(func.count(Projet.id)))
        projet.code = f"PRJ-{projet.date_debut[:4] if projet.date_debut else '2025'}-{(n or 0) + 1:04d}"
    db.add(projet)
    await db.flush()
    await set_si_ids(db, "projet", projet.id, si_ids)
    await log_audit(db, user.id, "CREATE", "projet", projet.id, {"code": projet.code}, None)
    return await _projet_read(db, projet)


@router.get("/{projet_id}", response_model=ProjetRead)
async def detail_projet(projet_id: int, db: DbDep):
    projet = await db.get(Projet, projet_id)
    if not projet:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Projet introuvable")
    return await _projet_read(db, projet)


@router.patch("/{projet_id}", response_model=ProjetRead)
async def modifier_projet(projet_id: int, payload: ProjetUpdate, db: DbDep, user: UserDep):
    projet = await db.get(Projet, projet_id)
    if not projet:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Projet introuvable")
    donnees = payload.model_dump(exclude_unset=True)
    si_ids = donnees.pop("si_ids", None)
    for champ, valeur in donnees.items():
        setattr(projet, champ, valeur)
    if si_ids is not None:
        await set_si_ids(db, "projet", projet.id, si_ids)
    await _recalcul_avancement(db, projet.id)
    await log_audit(db, user.id, "UPDATE", "projet", projet.id, None, None)
    return await _projet_read(db, projet)


@router.delete("/{projet_id}", status_code=204)
async def supprimer_projet(projet_id: int, db: DbDep, user: UserDep):
    projet = await db.get(Projet, projet_id)
    if not projet:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Projet introuvable")
    await db.delete(projet)
    await log_audit(db, user.id, "DELETE", "projet", projet_id, {"nom": projet.nom}, None)


@router.get("/{projet_id}/taches", response_model=list[TacheRead])
async def liste_taches(projet_id: int, db: DbDep):
    result = await db.execute(select(Tache).where(Tache.projet_id == projet_id).order_by(Tache.ordre, Tache.id))
    return [TacheRead.model_validate(t, from_attributes=True) for t in result.scalars()]


@router.post("/{projet_id}/taches", response_model=TacheRead, status_code=201)
async def creer_tache(projet_id: int, payload: TacheCreate, db: DbDep, user: UserDep):
    projet = await db.get(Projet, projet_id)
    if not projet:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Projet introuvable")
    tache = Tache(projet_id=projet_id, **payload.model_dump(exclude={"projet_id"}))
    db.add(tache)
    await db.flush()
    await _recalcul_avancement(db, projet_id)
    await log_audit(db, user.id, "CREATE", "tache", tache.id, {"projet_id": projet_id}, None)
    return TacheRead.model_validate(tache, from_attributes=True)


@router.patch("/taches/{tache_id}", response_model=TacheRead)
async def modifier_tache(tache_id: int, payload: TacheUpdate, db: DbDep, user: UserDep):
    tache = await db.get(Tache, tache_id)
    if not tache:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tâche introuvable")
    for champ, valeur in payload.model_dump(exclude_unset=True).items():
        setattr(tache, champ, valeur)
    await _recalcul_avancement(db, tache.projet_id)
    await log_audit(db, user.id, "UPDATE", "tache", tache.id, None, None)
    return TacheRead.model_validate(tache, from_attributes=True)


@router.delete("/taches/{tache_id}", status_code=204)
async def supprimer_tache(tache_id: int, db: DbDep, user: UserDep):
    tache = await db.get(Tache, tache_id)
    if not tache:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tâche introuvable")
    projet_id = tache.projet_id
    await db.delete(tache)
    await _recalcul_avancement(db, projet_id)
    await log_audit(db, user.id, "DELETE", "tache", tache_id, None, None)


@router.post("/dependances", status_code=201)
async def creer_dependance(payload: DependanceCreate, db: DbDep):
    src = await db.get(Tache, payload.tache_source_id)
    cible = await db.get(Tache, payload.tache_cible_id)
    if not src or not cible:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tâche source ou cible introuvable")
    dep = TacheDependance(**payload.model_dump())
    db.add(dep)
    return {"detail": "Dépendance créée"}


@router.delete("/dependances/{tache_source_id}/{tache_cible_id}", status_code=204)
async def supprimer_dependance(tache_source_id: int, tache_cible_id: int, db: DbDep):
    result = await db.execute(
        select(TacheDependance).where(
            TacheDependance.tache_source_id == tache_source_id,
            TacheDependance.tache_cible_id == tache_cible_id,
        )
    )
    dep = result.scalar_one_or_none()
    if dep:
        await db.delete(dep)


@router.post("/{projet_id}/budget", response_model=BudgetLigneRead, status_code=201)
async def ajouter_budget(projet_id: int, payload: BudgetLigneCreate, db: DbDep):
    projet = await db.get(Projet, projet_id)
    if not projet:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Projet introuvable")
    ligne = BudgetLigne(projet_id=projet_id, **payload.model_dump())
    db.add(ligne)
    await db.flush()
    return BudgetLigneRead.model_validate(ligne, from_attributes=True)


@router.get("/{projet_id}/budget", response_model=list[BudgetLigneRead])
async def liste_budget(projet_id: int, db: DbDep):
    result = await db.execute(select(BudgetLigne).where(BudgetLigne.projet_id == projet_id))
    return [BudgetLigneRead.model_validate(l, from_attributes=True) for l in result.scalars()]


@router.post("/import", status_code=200)
async def importer(
    db: DbDep,
    user: UserDep,
    type_import: str = Query(...),
    fichier: UploadFile = File(...),
):
    contenu = await fichier.read()
    nom = fichier.filename or "import.xlsx"
    if not nom.lower().endswith((".xlsx", ".xlsm", ".csv")):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Formats acceptés : XLSX, CSV")
    if len(contenu) > 20 * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Fichier trop volumineux (max 20 Mo)")
    try:
        rapport = await executer_import(db, type_import, contenu, nom)
    except ValueError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e)) from e
    await log_audit(db, user.id, "IMPORT", type_import, None, {"fichier": nom, **{k: (len(v) if isinstance(v, list) else v) for k, v in rapport.items()}}, None)
    return rapport


@ressources_router.get("", response_model=list[RessourceRead])
async def liste_ressources(db: DbDep):
    result = await db.execute(select(Ressource).order_by(Ressource.nom))
    return [RessourceRead.model_validate(r, from_attributes=True) for r in result.scalars()]


@ressources_router.post("", response_model=RessourceRead, status_code=201)
async def creer_ressource(payload: RessourceCreate, db: DbDep):
    ressource = Ressource(**payload.model_dump())
    db.add(ressource)
    await db.flush()
    return RessourceRead.model_validate(ressource, from_attributes=True)


@ressources_router.delete("/{ressource_id}", status_code=204)
async def supprimer_ressource(ressource_id: int, db: DbDep):
    ressource = await db.get(Ressource, ressource_id)
    if ressource:
        await db.delete(ressource)
