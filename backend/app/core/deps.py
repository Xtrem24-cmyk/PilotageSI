"""Dépendances FastAPI : session, utilisateur courant, rôles."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import decode_token
from app.models.si import SIUtilisateur, Utilisateur

_bearer = HTTPBearer(auto_error=False)

DbDep = Annotated[AsyncSession, Depends(get_db)]


def _token_from(request: Request, creds: HTTPAuthorizationCredentials | None) -> str:
    if creds and creds.credentials:
        return creds.credentials
    cookie = request.cookies.get("pilotagesi_access")
    if cookie:
        return cookie
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Non authentifié")


async def get_current_user(
    request: Request,
    db: DbDep,
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> Utilisateur:
    token = _token_from(request, creds)
    user_id = decode_token(token, "access")
    user = await db.get(Utilisateur, user_id)
    if not user or not user.actif:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Compte introuvable ou désactivé")
    return user


UserDep = Annotated[Utilisateur, Depends(get_current_user)]


async def get_optional_user(
    request: Request,
    db: DbDep,
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> Utilisateur | None:
    try:
        return await get_current_user(request, db, creds)
    except HTTPException:
        return None


def require_roles(*roles: str):
    """Renvoie un callable utilisable dans Depends(...) : admin toujours autorisé."""

    async def _checker(user: UserDep) -> Utilisateur:
        if user.role != "admin" and roles and user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Droits insuffisants")
        return user

    return _checker


async def get_user_si_ids(db: AsyncSession, user: Utilisateur) -> list[int]:
    """Périmètre SI de l'utilisateur ; vide = tous les SI (admin / direction)."""
    if user.role == "admin":
        return []
    result = await db.execute(select(SIUtilisateur.si_id).where(SIUtilisateur.utilisateur_id == user.id))
    return [row for row in result.scalars().all()]
