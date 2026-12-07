"""TOTP RFC 6238 (MFA) implémenté avec la bibliothèque standard — aucune dépendance externe.

Codes à 6 chiffres, pas de 30 s, HMAC-SHA1, tolérance ±1 période pour les horloges décalées.
Le secret est encodé en Base32 (compatible Google Authenticator, Aegis, Authy…).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote


def generer_secret(nb_octets: int = 20) -> str:
    """Génère un secret Base32 (par défaut 160 bits)."""
    return base64.b32encode(secrets.token_bytes(nb_octets)).decode().rstrip("=")


def _code(secret: str, compteur: int) -> str:
    remplissage = (8 - len(secret) % 8) % 8
    cle = base64.b32decode(secret.upper() + "=" * remplissage)
    mac = hmac.new(cle, struct.pack(">Q", compteur), hashlib.sha1).digest()
    offset = mac[-1] & 0x0F
    numero = (struct.unpack(">I", mac[offset:offset + 4])[0] & 0x7FFFFFFF) % 1_000_000
    return f"{numero:06d}"


def verifier_code(secret: str, code: str, fenetre: int = 1, pas: int = 30) -> bool:
    """Vérifie un code TOTP à 6 chiffres, avec tolérance ±`fenetre` périodes."""
    if not secret or not code:
        return False
    code = code.strip().replace(" ", "")
    if not (code.isdigit() and len(code) == 6):
        return False
    compteur = int(time.time()) // pas
    for delta in range(-fenetre, fenetre + 1):
        if hmac.compare_digest(_code(secret, compteur + delta), code):
            return True
    return False


def uri_otpauth(secret: str, email: str, nom_app: str = "PilotageSI") -> str:
    """URI otpauth:// à saisir (ou scanner) dans une application d'authentification."""
    return (
        f"otpauth://totp/{quote(nom_app)}:{quote(email)}"
        f"?secret={secret}&issuer={quote(nom_app)}&algorithm=SHA1&digits=6&period=30"
    )
