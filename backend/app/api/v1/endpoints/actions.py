from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select

from app.core.deps import DbDep, UserDep, get_user_si_ids, require_roles
from app.models.action import Action
from app.models.si import RattachementSI
from app.schemas.action import ActionCreate, ActionRead, ActionUpdate
from app.services.si_service import get_si_ids, log_audit, set_si_ids

router = APIRouter(prefix="/actions", tags=["actions"], dependencies=[Depends(require_roles("dsi", "rssi", "direction", "auditeur", "utilisateur"))])


def _filtre_action_si(query, ids_si: list[int], id_colonne):
    """Filtre multi-SI adapté aux actions : une action **sans aucun rattachement SI**
    (cas des actions importées BlueKango tant qu'aucun site n'a été apparié) reste
    visible dans tous les périmètres."""
    if not ids_si:
        return query
    rattachees = (
        select(RattachementSI.objet_id)
        .where(RattachementSI.objet_type == "action", RattachementSI.si_id.in_(ids_si))
        .scalar_subquery()
    )
    toutes_rattachees = (
        select(RattachementSI.objet_id)
        .where(RattachementSI.objet_type == "action")
        .scalar_subquery()
    )
    return query.where(or_(id_colonne.in_(rattachees), ~id_colonne.in_(toutes_rattachees)))


async def _action_read(db, action: Action) -> ActionRead:
    data = ActionRead.model_validate(action, from_attributes=True)
    data.si_ids = await get_si_ids(db, "action", action.id)
    if action.responsable_id:
        from app.models.si import Utilisateur
        responsable = await db.get(Utilisateur, action.responsable_id)
        data.responsable_nom = responsable.nom_complet if responsable else None
    return data


@router.get("", response_model=list[ActionRead])
async def liste_actions(
    db: DbDep,
    user: UserDep,
    etat: str | None = None,
    origine: str | None = None,
    objet_origine_id: int | None = None,
    priorite: str | None = None,
    responsable_id: int | None = None,
    si_id: int | None = None,
    en_retard: bool | None = None,
    limite: int = Query(default=500, le=2000),
):
    from datetime import date as d

    query = select(Action).order_by(Action.date_cible.is_(None), Action.date_cible, Action.id.desc())
    perimetre = await get_user_si_ids(db, user)
    query = _filtre_action_si(query, perimetre, Action.id)
    if etat:
        query = query.where(Action.etat == etat)
    if origine:
        query = query.where(Action.origine == origine)
    if objet_origine_id:
        query = query.where(Action.objet_origine_id == objet_origine_id)
    if priorite:
        query = query.where(Action.priorite == priorite)
    if responsable_id:
        query = query.where(Action.responsable_id == responsable_id)
    if en_retard:
        query = query.where(Action.etat.in_(("a_faire", "en_cours", "bloquee")), Action.date_cible < d.today().isoformat())
    actions = (await db.scalars(query.limit(limite))).all()
    if si_id:
        ids = set((await db.scalars(
            select(RattachementSI.objet_id).where(
                RattachementSI.objet_type == "action", RattachementSI.si_id == si_id
            )
        )).all())
        ayant_rattachement = set((await db.scalars(
            select(RattachementSI.objet_id).where(RattachementSI.objet_type == "action")
        )).all())
        actions = [a for a in actions if a.id in ids or a.id not in ayant_rattachement]
    return [await _action_read(db, a) for a in actions]


@router.post("", response_model=ActionRead, status_code=201)
async def creer_action(payload: ActionCreate, db: DbDep, user: UserDep):
    donnees = payload.model_dump()
    si_ids = donnees.pop("si_ids", [])
    action = Action(**donnees)
    n = await db.scalar(select(func.count(Action.id)))
    action.reference = f"ACT-{action.date_cible[:4] if action.date_cible else '2025'}-{(n or 0) + 1:04d}"
    db.add(action)
    await db.flush()
    await set_si_ids(db, "action", action.id, si_ids)
    await log_audit(db, user.id, "CREATE", "action", action.id, {"reference": action.reference}, None)
    return await _action_read(db, action)


@router.get("/{action_id}", response_model=ActionRead)
async def detail_action(action_id: int, db: DbDep):
    action = await db.get(Action, action_id)
    if not action:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Action introuvable")
    return await _action_read(db, action)


@router.post("/{action_id}/projet-lie", response_model=ActionRead)
async def creer_projet_lie(action_id: int, db: DbDep, user: UserDep):
    """Crée le projet lié d'une action BlueKango importée avant l'évolution
    (tâches / budget / Gantt / documents) — sans nouvel appel à l'API BK."""
    action = await db.get(Action, action_id)
    if not action:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Action introuvable")
    from app.services import bluekango_service

    try:
        await bluekango_service.lier_projet(db, user.id, action)
    except ValueError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))
    await db.commit()
    return await _action_read(db, action)


@router.patch("/{action_id}", response_model=ActionRead)
async def modifier_action(action_id: int, payload: ActionUpdate, db: DbDep, user: UserDep):
    action = await db.get(Action, action_id)
    if not action:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Action introuvable")
    donnees = payload.model_dump(exclude_unset=True)
    si_ids = donnees.pop("si_ids", None)
    for champ, valeur in donnees.items():
        setattr(action, champ, valeur)
    if action.etat == "terminee":
        action.date_cloture = action.date_cible
    if si_ids is not None:
        await set_si_ids(db, "action", action.id, si_ids)
    await log_audit(db, user.id, "UPDATE", "action", action.id, None, None)
    return await _action_read(db, action)


@router.delete("/{action_id}", status_code=204)
async def supprimer_action(action_id: int, db: DbDep, user: UserDep):
    action = await db.get(Action, action_id)
    if not action:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Action introuvable")
    await db.delete(action)
    await log_audit(db, user.id, "DELETE", "action", action_id, {"reference": action.reference}, None)
