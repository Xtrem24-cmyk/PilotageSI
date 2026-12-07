"""Sécurité : hachage Argon2id, JWT, compteur de tentatives de connexion."""

from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import HTTPException, status

from app.core.config import settings

_ph = PasswordHasher()

_login_attempts: dict[str, list[float]] = {}


def hash_password(plain: str) -> str:
    return _ph.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return _ph.verify(hashed, plain)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def _create_token(subject: str, token_type: str, lifetime: timedelta) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": subject,
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int((now + lifetime).timestamp()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def create_access_token(user_id: int) -> str:
    return _create_token(str(user_id), "access", timedelta(minutes=settings.access_token_minutes))


def create_refresh_token(user_id: int) -> str:
    return _create_token(str(user_id), "refresh", timedelta(days=settings.refresh_token_days))


def create_mfa_token(user_id: int) -> str:
    """Jeton provisoire délivré après mot de passe correct, en attente du code OTP (5 min)."""
    return _create_token(str(user_id), "mfa", timedelta(minutes=5))


def decode_token(token: str, expected_type: str) -> int:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
    except jwt.ExpiredSignatureError as e:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expirée") from e
    except jwt.InvalidTokenError as e:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Jeton invalide") from e
    if payload.get("type") != expected_type:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Type de jeton invalide")
    try:
        return int(payload["sub"])
    except (KeyError, ValueError) as e:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Jeton invalide") from e


def check_login_allowed(key: str) -> None:
    """Anti brute-force local : verrouillage après N échecs sur une fenêtre glissante."""
    now = time.monotonic()
    window = settings.login_lock_minutes * 60
    attempts = [t for t in _login_attempts.get(key, []) if now - t < window]
    if len(attempts) >= settings.login_max_attempts:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"Trop de tentatives. Réessayez dans {settings.login_lock_minutes} minutes.",
        )
    _login_attempts[key] = attempts


def register_login_failure(key: str) -> None:
    _login_attempts.setdefault(key, []).append(time.monotonic())


def register_login_success(key: str) -> None:
    _login_attempts.pop(key, None)
