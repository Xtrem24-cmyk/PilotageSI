from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select

from app.core.deps import DbDep, UserDep, get_user_si_ids, require_roles
from app.core.security import hash_password
from app.models.si import ROLES, SI, SIUtilisateur, Utilisateur
from app.schemas.si import SICreate, SIRead, SIUpdate, UtilisateurCreate, UtilisateurRead, UtilisateurUpdate
from app.services.si_service import log_audit

router = APIRouter(prefix="/si", tags=["systemes-information"], dependencies=[Depends(require_roles("dsi", "rssi", "direction", "auditeur", "utilisateur"))])
admin_router = APIRouter(prefix="/utilisateurs", tags=["utilisateurs"], dependencies=[Depends(require_roles())])


def _si_read(si: SI) -> SIRead:
    return SIRead.model_validate(si, from_attributes=True)


@router.get("", response_model=list[SIRead])
async def liste_si(db: DbDep, user: UserDep):
    result = await db.execute(select(SI).order_by(SI.nom))
    sis = list(result.scalars())
    perimetre = await get_user_si_ids(db, user)
    if perimetre:
        sis = [s for s in sis if s.id in perimetre]
    return [_si_read(s) for s in sis]


@router.post("", response_model=SIRead, status_code=201)
async def creer_si(payload: SICreate, db: DbDep, user: UserDep, request: Request):
    si = SI(**payload.model_dump())
    db.add(si)
    await db.flush()
    await log_audit(db, user.id, "CREATE", "si", si.id, {"code": si.code}, request.client.host if request.client else None)
    return _si_read(si)


@router.patch("/{si_id}", response_model=SIRead)
async def modifier_si(si_id: int, payload: SIUpdate, db: DbDep, user: UserDep):
    si = await db.get(SI, si_id)
    if not si:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "SI introuvable")
    for champ, valeur in payload.model_dump(exclude_unset=True).items():
        setattr(si, champ, valeur)
    await log_audit(db, user.id, "UPDATE", "si", si.id, None, None)
    return _si_read(si)


@router.delete("/{si_id}", status_code=204)
async def supprimer_si(si_id: int, db: DbDep, user: UserDep):
    si = await db.get(SI, si_id)
    if not si:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "SI introuvable")
    await db.delete(si)
    await log_audit(db, user.id, "DELETE", "si", si_id, {"code": si.code}, None)


async def _user_read(db, u: Utilisateur) -> UtilisateurRead:
    si_ids = list(
        (await db.scalars(select(SIUtilisateur.si_id).where(SIUtilisateur.utilisateur_id == u.id))).all()
    )
    return UtilisateurRead(
        id=u.id, email=u.email, nom=u.nom, prenom=u.prenom, role=u.role, actif=u.actif,
        otp_actif=u.otp_actif,
        dernier_login=u.dernier_login, si_ids=si_ids,
    )


@admin_router.get("", response_model=list[UtilisateurRead])
async def liste_utilisateurs(db: DbDep):
    result = await db.execute(select(Utilisateur).order_by(Utilisateur.nom))
    return [await _user_read(db, u) for u in result.scalars()]


@admin_router.post("", response_model=UtilisateurRead, status_code=201)
async def creer_utilisateur(payload: UtilisateurCreate, db: DbDep, user: UserDep):
    if payload.role not in ROLES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Rôle invalide ({', '.join(ROLES)})")
    exists = (await db.execute(select(Utilisateur).where(Utilisateur.email == payload.email.lower()))).scalar_one_or_none()
    if exists:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email déjà utilisé")
    u = Utilisateur(
        email=payload.email.lower(), nom=payload.nom, prenom=payload.prenom,
        mot_de_passe=hash_password(payload.mot_de_passe), role=payload.role,
    )
    db.add(u)
    await db.flush()
    db.add_all(SIUtilisateur(si_id=si_id, utilisateur_id=u.id) for si_id in set(payload.si_ids))
    await db.flush()
    await log_audit(db, user.id, "CREATE", "utilisateur", u.id, {"email": u.email, "role": u.role}, None)
    return await _user_read(db, u)


@admin_router.patch("/{utilisateur_id}", response_model=UtilisateurRead)
async def modifier_utilisateur(utilisateur_id: int, payload: UtilisateurUpdate, db: DbDep, user: UserDep):
    u = await db.get(Utilisateur, utilisateur_id)
    if not u:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Utilisateur introuvable")
    donnees = payload.model_dump(exclude_unset=True)
    if "role" in donnees and donnees["role"] not in ROLES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Rôle invalide")
    mot_de_passe = donnees.pop("mot_de_passe", None)
    si_ids = donnees.pop("si_ids", None)
    for champ, valeur in donnees.items():
        setattr(u, champ, valeur)
    if mot_de_passe:
        u.mot_de_passe = hash_password(mot_de_passe)
    if si_ids is not None:
        existants = (await db.scalars(select(SIUtilisateur).where(SIUtilisateur.utilisateur_id == u.id))).all()
        for e in existants:
            await db.delete(e)
        db.add_all(SIUtilisateur(si_id=si_id, utilisateur_id=u.id) for si_id in set(si_ids))
        await db.flush()
    await log_audit(db, user.id, "UPDATE", "utilisateur", u.id, {"champs": list(donnees)}, None)
    return await _user_read(db, u)


@admin_router.delete("/{utilisateur_id}", status_code=204)
async def supprimer_utilisateur(utilisateur_id: int, db: DbDep, user: UserDep):
    if utilisateur_id == user.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Impossible de supprimer son propre compte")
    u = await db.get(Utilisateur, utilisateur_id)
    if not u:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Utilisateur introuvable")
    await db.delete(u)
    await log_audit(db, user.id, "DELETE", "utilisateur", utilisateur_id, {"email": u.email}, None)
