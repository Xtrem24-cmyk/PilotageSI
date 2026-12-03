from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.core.deps import DbDep, UserDep, require_roles
from app.models.audit import Audit, ConstatAudit
from app.models.action import Action
from app.schemas.audit import AuditCreate, AuditRead, AuditUpdate, ConstatCreate, ConstatRead
from app.services.si_service import log_audit

router = APIRouter(prefix="/audits", tags=["audits"], dependencies=[Depends(require_roles("dsi", "rssi", "direction", "auditeur", "utilisateur"))])

ORIGINE_CONSTAT = {
    "ecart_majeur": ("audit", "critique"),
    "ecart_mineur": ("audit", "haute"),
    "point_fort": None,
    "recommandation": ("audit", "moyenne"),
    "opportunite_amelioration": ("audit", "moyenne"),
}


@router.get("", response_model=list[AuditRead])
async def liste_audits(db: DbDep, si_id: int | None = None, statut: str | None = None):
    query = select(Audit).order_by(Audit.date_debut.is_(None), Audit.date_debut.desc())
    if si_id:
        query = query.where(Audit.si_id == si_id)
    if statut:
        query = query.where(Audit.statut == statut)
    return [AuditRead.model_validate(a, from_attributes=True) for a in (await db.scalars(query)).all()]


@router.post("", response_model=AuditRead, status_code=201)
async def creer_audit(payload: AuditCreate, db: DbDep, user: UserDep):
    audit = Audit(**payload.model_dump())
    db.add(audit)
    await db.flush()
    await log_audit(db, user.id, "CREATE", "audit", audit.id, {"nom": audit.nom}, None)
    return AuditRead.model_validate(audit, from_attributes=True)


@router.get("/{audit_id}", response_model=AuditRead)
async def detail_audit(audit_id: int, db: DbDep):
    audit = await db.get(Audit, audit_id)
    if not audit:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Audit introuvable")
    return AuditRead.model_validate(audit, from_attributes=True)


@router.patch("/{audit_id}", response_model=AuditRead)
async def modifier_audit(audit_id: int, payload: AuditUpdate, db: DbDep, user: UserDep):
    audit = await db.get(Audit, audit_id)
    if not audit:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Audit introuvable")
    for champ, valeur in payload.model_dump(exclude_unset=True).items():
        setattr(audit, champ, valeur)
    await log_audit(db, user.id, "UPDATE", "audit", audit.id, None, None)
    return AuditRead.model_validate(audit, from_attributes=True)


@router.delete("/{audit_id}", status_code=204)
async def supprimer_audit(audit_id: int, db: DbDep, user: UserDep):
    audit = await db.get(Audit, audit_id)
    if not audit:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Audit introuvable")
    await db.delete(audit)
    await log_audit(db, user.id, "DELETE", "audit", audit_id, {"nom": audit.nom}, None)


@router.get("/{audit_id}/constats", response_model=list[ConstatRead])
async def liste_constats(audit_id: int, db: DbDep):
    result = await db.execute(select(ConstatAudit).where(ConstatAudit.audit_id == audit_id))
    return [ConstatRead.model_validate(c, from_attributes=True) for c in result.scalars()]


@router.post("/{audit_id}/constats", response_model=ConstatRead, status_code=201)
async def creer_constat(audit_id: int, payload: ConstatCreate, db: DbDep, user: UserDep):
    audit = await db.get(Audit, audit_id)
    if not audit:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Audit introuvable")
    action_id = None
    origine = ORIGINE_CONSTAT.get(payload.type)
    if origine:
        action = Action(
            libelle=f"[{audit.nom}] {payload.libelle}",
            description=payload.description,
            origine=origine[0],
            objet_origine_id=audit_id,
            priorite=origine[1],
            etat="a_faire",
        )
        db.add(action)
        await db.flush()
        action_id = action.id
    constat = ConstatAudit(
        audit_id=audit_id, type=payload.type, libelle=payload.libelle,
        description=payload.description, objet_type=payload.objet_type,
        objet_id=payload.objet_id, action_id=action_id, si_id=audit.si_id,
    )
    db.add(constat)
    await db.flush()
    await log_audit(db, user.id, "CREATE", "constat_audit", constat.id, {"audit_id": audit_id, "type": constat.type}, None)
    return ConstatRead.model_validate(constat, from_attributes=True)
