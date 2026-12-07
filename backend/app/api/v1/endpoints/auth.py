from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import DbDep, UserDep
from app.core.security import (
    check_login_allowed,
    create_access_token,
    create_mfa_token,
    create_refresh_token,
    decode_token,
    hash_password,
    register_login_failure,
    register_login_success,
    verify_password,
)
from app.models.si import Utilisateur
from app.schemas.si import (
    ChangePasswordIn, LoginIn, MfaCodeIn, MfaVerifIn, TokenOut, UtilisateurRead,
)
from app.services.otp import generer_secret, uri_otpauth, verifier_code
from app.services.si_service import log_audit

router = APIRouter(prefix="/auth", tags=["auth"])

COOKIE_ACCESS = "pilotagesi_access"
COOKIE_REFRESH = "pilotagesi_refresh"


def _set_cookies(response: Response, user_id: int) -> None:
    secure = settings.env == "serveur"
    response.set_cookie(
        COOKIE_ACCESS, create_access_token(user_id),
        httponly=True, samesite="strict", secure=secure,
        max_age=settings.access_token_minutes * 60, path="/",
    )
    response.set_cookie(
        COOKIE_REFRESH, create_refresh_token(user_id),
        httponly=True, samesite="strict", secure=secure,
        max_age=settings.refresh_token_days * 86400, path="/api/v1/auth",
    )


@router.post("/login", response_model=TokenOut)
async def login(payload: LoginIn, request: Request, response: Response, db: DbDep):
    cle = payload.email.lower()
    check_login_allowed(cle)
    result = await db.execute(select(Utilisateur).where(Utilisateur.email == cle))
    user = result.scalar_one_or_none()
    if not user or not verify_password(payload.mot_de_passe, user.mot_de_passe):
        register_login_failure(cle)
        await log_audit(db, user.id if user else None, "LOGIN_ECHEC", "utilisateur", None, {"email": cle}, request.client.host if request.client else None)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Identifiants invalides")
    if not user.actif:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Compte désactivé")
    register_login_success(cle)
    user.dernier_login = datetime.now(UTC)
    ip = request.client.host if request.client else None
    await log_audit(db, user.id, "LOGIN", "utilisateur", user.id, None, ip)
    if user.otp_actif and user.otp_secret:
        # Mot de passe correct mais MFA requis : jeton provisoire (5 min) en attente du code OTP.
        return TokenOut(access_token=create_mfa_token(user.id), role=user.role, nom=user.nom_complet, mfa_requis=True)
    _set_cookies(response, user.id)
    return TokenOut(access_token=create_access_token(user.id), role=user.role, nom=user.nom_complet)


@router.post("/mfa/verifier", response_model=TokenOut)
async def mfa_verifier(payload: MfaVerifIn, request: Request, response: Response, db: DbDep):
    """Deuxième étape de connexion : vérification du code OTP."""
    user_id = decode_token(payload.pre_auth, "mfa")
    user = await db.get(Utilisateur, user_id)
    if not user or not user.actif or not user.otp_actif or not user.otp_secret:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session de vérification invalide")
    if not verifier_code(user.otp_secret, payload.code):
        await log_audit(db, user.id, "LOGIN_MFA_ECHEC", "utilisateur", user.id, None, request.client.host if request.client else None)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Code OTP invalide ou expiré")
    ip = request.client.host if request.client else None
    await log_audit(db, user.id, "LOGIN_MFA", "utilisateur", user.id, None, ip)
    _set_cookies(response, user.id)
    return TokenOut(access_token=create_access_token(user.id), role=user.role, nom=user.nom_complet)


async def _cible_mfa(utilisateur_id: int | None, user, db):
    """Résout l'utilisateur cible d'une opération MFA : soi-même, ou autrui avec rôle dsi/rssi."""
    if utilisateur_id is None or utilisateur_id == user.id:
        return user
    if user.role not in ("admin", "dsi", "rssi"):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Droits insuffisants pour gérer le MFA d'un autre utilisateur")
    cible = await db.get(Utilisateur, utilisateur_id)
    if not cible:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Utilisateur introuvable")
    return cible


@router.post("/mfa/activer")
@router.post("/mfa/activer/{utilisateur_id}")
async def mfa_activer(utilisateur_id: int | None = None, *, user: UserDep, db: DbDep):
    """Génère (ou régénère) le secret TOTP. Le MFA ne devient actif qu'après confirmation par un code valide."""
    cible = await _cible_mfa(utilisateur_id, user, db)
    cible.otp_secret = generer_secret()
    cible.otp_actif = False
    await log_audit(db, user.id, "MFA_ACTIVER", "utilisateur", cible.id, None, None)
    return {"secret": cible.otp_secret, "otpauth_uri": uri_otpauth(cible.otp_secret, cible.email)}


@router.post("/mfa/confirmer")
@router.post("/mfa/confirmer/{utilisateur_id}")
async def mfa_confirmer(utilisateur_id: int | None = None, payload: MfaCodeIn = None, *, user: UserDep, db: DbDep):
    """Confirme l'activation du MFA avec un code valide (évite tout verrouillage accidentel)."""
    cible = await _cible_mfa(utilisateur_id, user, db)
    if not cible.otp_secret or not verifier_code(cible.otp_secret, payload.code):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Code OTP invalide — MFA non activé")
    cible.otp_actif = True
    await log_audit(db, user.id, "MFA_CONFIRME", "utilisateur", cible.id, None, None)
    return {"detail": "MFA activé"}


@router.post("/mfa/desactiver")
@router.post("/mfa/desactiver/{utilisateur_id}")
async def mfa_desactiver(utilisateur_id: int | None = None, *, user: UserDep, db: DbDep):
    cible = await _cible_mfa(utilisateur_id, user, db)
    cible.otp_secret = None
    cible.otp_actif = False
    await log_audit(db, user.id, "MFA_DESACTIVER", "utilisateur", cible.id, None, None)
    return {"detail": "MFA désactivé"}


@router.post("/logout")
async def logout(response: Response, user: UserDep):
    response.delete_cookie(COOKIE_ACCESS, path="/")
    response.delete_cookie(COOKIE_REFRESH, path="/api/v1/auth")
    return {"detail": "Déconnecté"}


@router.post("/refresh", response_model=TokenOut)
async def refresh(request: Request, response: Response, db: DbDep):
    token = request.cookies.get(COOKIE_REFRESH)
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Aucun jeton de rafraîchissement")
    user_id = decode_token(token, "refresh")
    user = await db.get(Utilisateur, user_id)
    if not user or not user.actif:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Compte introuvable ou désactivé")
    _set_cookies(response, user.id)
    return TokenOut(access_token=create_access_token(user.id), role=user.role, nom=user.nom_complet)


@router.get("/me", response_model=UtilisateurRead)
async def me(user: UserDep, db: DbDep):
    result = await db.execute(select(Utilisateur).where(Utilisateur.id == user.id))
    utilisateur = result.scalar_one()
    return UtilisateurRead(
        id=utilisateur.id, email=utilisateur.email, nom=utilisateur.nom,
        prenom=utilisateur.prenom, role=utilisateur.role, actif=utilisateur.actif,
        otp_actif=utilisateur.otp_actif,
        dernier_login=utilisateur.dernier_login,
        si_ids=[s.si_id for s in utilisateur.sis],
    )


@router.post("/change-password")
async def change_password(payload: ChangePasswordIn, user: UserDep, db: DbDep):
    """Changement de mot de passe par l'utilisateur lui-même (corps JSON, jamais en query)."""
    if not verify_password(payload.mot_de_passe_actuel, user.mot_de_passe):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Mot de passe actuel incorrect")
    if verify_password(payload.nouveau_mot_de_passe, user.mot_de_passe):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Le nouveau mot de passe doit être différent de l'actuel")
    user.mot_de_passe = hash_password(payload.nouveau_mot_de_passe)
    await log_audit(db, user.id, "CHANGE_PASSWORD", "utilisateur", user.id, None, None)
    return {"detail": "Mot de passe modifié"}
