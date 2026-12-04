from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.core.deps import DbDep, UserDep, get_user_si_ids, require_roles
from app.models.cartographie import Application, CartographieVue, Equipement, Flux
from app.models.si import RattachementSI
from app.schemas.cartographie import (
    ApplicationCreate, ApplicationRead, ApplicationUpdate,
    EquipementCreate, EquipementRead, EquipementUpdate,
    FluxCreate, FluxRead, FluxUpdate,
    VueCreate, VueRead, VueUpdate,
)
from app.services.si_service import filtre_si, get_si_ids, log_audit, set_si_ids

router = APIRouter(prefix="/cartographie", tags=["cartographie"], dependencies=[Depends(require_roles("dsi", "rssi", "direction", "auditeur", "utilisateur"))])


async def _with_si(db, data, objet_type: str, objet_id: int):
    data.si_ids = await get_si_ids(db, objet_type, objet_id)
    return data


@router.get("/applications", response_model=list[ApplicationRead])
async def liste_applications(db: DbDep, user: UserDep, si_id: int | None = None):
    query = select(Application).order_by(Application.nom)
    perimetre = await get_user_si_ids(db, user)
    query = filtre_si(query, "application", perimetre, Application.id)
    elements = (await db.scalars(query)).all()
    if si_id:
        ids = set((await db.scalars(
            select(RattachementSI.objet_id).where(RattachementSI.objet_type == "application", RattachementSI.si_id == si_id)
        )).all())
        elements = [a for a in elements if a.id in ids]
    return [await _with_si(db, ApplicationRead.model_validate(a, from_attributes=True), "application", a.id) for a in elements]


@router.post("/applications", response_model=ApplicationRead, status_code=201)
async def creer_application(payload: ApplicationCreate, db: DbDep, user: UserDep):
    donnees = payload.model_dump()
    si_ids = donnees.pop("si_ids", [])
    application = Application(**donnees)
    db.add(application)
    await db.flush()
    await set_si_ids(db, "application", application.id, si_ids)
    await log_audit(db, user.id, "CREATE", "application", application.id, {"nom": application.nom}, None)
    return await _with_si(db, ApplicationRead.model_validate(application, from_attributes=True), "application", application.id)


@router.patch("/applications/{application_id}", response_model=ApplicationRead)
async def modifier_application(application_id: int, payload: ApplicationUpdate, db: DbDep, user: UserDep):
    application = await db.get(Application, application_id)
    if not application:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application introuvable")
    donnees = payload.model_dump(exclude_unset=True)
    si_ids = donnees.pop("si_ids", None)
    for champ, valeur in donnees.items():
        setattr(application, champ, valeur)
    if si_ids is not None:
        await set_si_ids(db, "application", application_id, si_ids)
    return await _with_si(db, ApplicationRead.model_validate(application, from_attributes=True), "application", application_id)


@router.delete("/applications/{application_id}", status_code=204)
async def supprimer_application(application_id: int, db: DbDep, user: UserDep):
    application = await db.get(Application, application_id)
    if application:
        await db.delete(application)
        await log_audit(db, user.id, "DELETE", "application", application_id, {"nom": application.nom}, None)


@router.get("/equipements", response_model=list[EquipementRead])
async def liste_equipements(db: DbDep, user: UserDep, type_equipement: str | None = None, si_id: int | None = None):
    query = select(Equipement).order_by(Equipement.nom)
    perimetre = await get_user_si_ids(db, user)
    query = filtre_si(query, "equipement", perimetre, Equipement.id)
    if type_equipement:
        query = query.where(Equipement.type == type_equipement)
    elements = (await db.scalars(query)).all()
    if si_id:
        ids = set((await db.scalars(
            select(RattachementSI.objet_id).where(RattachementSI.objet_type == "equipement", RattachementSI.si_id == si_id)
        )).all())
        elements = [e for e in elements if e.id in ids]
    return [await _with_si(db, EquipementRead.model_validate(e, from_attributes=True), "equipement", e.id) for e in elements]


@router.post("/equipements", response_model=EquipementRead, status_code=201)
async def creer_equipement(payload: EquipementCreate, db: DbDep, user: UserDep):
    donnees = payload.model_dump()
    si_ids = donnees.pop("si_ids", [])
    equipement = Equipement(**donnees)
    db.add(equipement)
    await db.flush()
    await set_si_ids(db, "equipement", equipement.id, si_ids)
    await log_audit(db, user.id, "CREATE", "equipement", equipement.id, {"nom": equipement.nom}, None)
    return await _with_si(db, EquipementRead.model_validate(equipement, from_attributes=True), "equipement", equipement.id)


@router.patch("/equipements/{equipement_id}", response_model=EquipementRead)
async def modifier_equipement(equipement_id: int, payload: EquipementUpdate, db: DbDep, user: UserDep):
    equipement = await db.get(Equipement, equipement_id)
    if not equipement:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Équipement introuvable")
    donnees = payload.model_dump(exclude_unset=True)
    si_ids = donnees.pop("si_ids", None)
    for champ, valeur in donnees.items():
        setattr(equipement, champ, valeur)
    if si_ids is not None:
        await set_si_ids(db, "equipement", equipement_id, si_ids)
    return await _with_si(db, EquipementRead.model_validate(equipement, from_attributes=True), "equipement", equipement_id)


@router.delete("/equipements/{equipement_id}", status_code=204)
async def supprimer_equipement(equipement_id: int, db: DbDep, user: UserDep):
    equipement = await db.get(Equipement, equipement_id)
    if equipement:
        await db.delete(equipement)
        await log_audit(db, user.id, "DELETE", "equipement", equipement_id, {"nom": equipement.nom}, None)


@router.get("/flux", response_model=list[FluxRead])
async def liste_flux(db: DbDep, user: UserDep, si_id: int | None = None):
    query = select(Flux).order_by(Flux.id)
    perimetre = await get_user_si_ids(db, user)
    query = filtre_si(query, "flux", perimetre, Flux.id)
    elements = (await db.scalars(query)).all()
    if si_id:
        ids = set((await db.scalars(
            select(RattachementSI.objet_id).where(RattachementSI.objet_type == "flux", RattachementSI.si_id == si_id)
        )).all())
        elements = [f for f in elements if f.id in ids]
    return [await _with_si(db, FluxRead.model_validate(f, from_attributes=True), "flux", f.id) for f in elements]


@router.post("/flux", response_model=FluxRead, status_code=201)
async def creer_flux(payload: FluxCreate, db: DbDep, user: UserDep):
    donnees = payload.model_dump()
    si_ids = donnees.pop("si_ids", [])
    flux = Flux(**donnees)
    db.add(flux)
    await db.flush()
    await set_si_ids(db, "flux", flux.id, si_ids)
    return await _with_si(db, FluxRead.model_validate(flux, from_attributes=True), "flux", flux.id)


@router.patch("/flux/{flux_id}", response_model=FluxRead)
async def modifier_flux(flux_id: int, payload: FluxUpdate, db: DbDep, user: UserDep):
    flux = await db.get(Flux, flux_id)
    if not flux:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Flux introuvable")
    donnees = payload.model_dump(exclude_unset=True)
    si_ids = donnees.pop("si_ids", None)
    for champ, valeur in donnees.items():
        setattr(flux, champ, valeur)
    if si_ids is not None:
        await set_si_ids(db, "flux", flux_id, si_ids)
    return await _with_si(db, FluxRead.model_validate(flux, from_attributes=True), "flux", flux_id)


@router.delete("/flux/{flux_id}", status_code=204)
async def supprimer_flux(flux_id: int, db: DbDep, user: UserDep):
    flux = await db.get(Flux, flux_id)
    if flux:
        await db.delete(flux)


@router.get("/vues/{si_id}", response_model=list[VueRead])
async def liste_vues(si_id: int, db: DbDep):
    result = await db.execute(select(CartographieVue).where(CartographieVue.si_id == si_id))
    return [VueRead.model_validate(v, from_attributes=True) for v in result.scalars()]


@router.post("/vues", response_model=VueRead, status_code=201)
async def creer_vue(payload: VueCreate, db: DbDep, user: UserDep):
    vue = CartographieVue(**payload.model_dump())
    db.add(vue)
    await db.flush()
    return VueRead.model_validate(vue, from_attributes=True)


@router.patch("/vues/{vue_id}", response_model=VueRead)
async def modifier_vue(vue_id: int, payload: VueUpdate, db: DbDep, user: UserDep):
    vue = await db.get(CartographieVue, vue_id)
    if not vue:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Vue introuvable")
    for champ, valeur in payload.model_dump(exclude_unset=True).items():
        setattr(vue, champ, valeur)
    return VueRead.model_validate(vue, from_attributes=True)


@router.delete("/vues/{vue_id}", status_code=204)
async def supprimer_vue(vue_id: int, db: DbDep, user: UserDep):
    vue = await db.get(CartographieVue, vue_id)
    if vue:
        await db.delete(vue)
