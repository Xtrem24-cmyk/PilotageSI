"""Chiffrement au repos des fichiers stockés (GED, preuves, sauvegardes).

Principe : chaque fichier écrit dans storage/ est chiffré avec Fernet (AES-128-CBC + HMAC-SHA256).
La clé est générée au premier lancement et persistée dans `.storage_key` (même dossier que la
clé de signature JWT), jamais en base. La lecture déchiffre automatiquement ; les fichiers en
clair antérieurs au déploiement restent lisibles (détection du format Fernet), ce qui rend la
migration transparente sans opération manuelle.
"""

from __future__ import annotations

import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

_PREFIXE_CHIFFRE = b"gAAAAA"  # jetons Fernet versionnés commencent ainsi


def _fichier_cle() -> Path:
    env = os.environ.get("PILOTAGESI_STORAGE_KEY_FILE")
    if env:
        return Path(env)
    base = Path(os.environ.get("PILOTAGESI_SECRET_FILE", ".secret_key"))
    return base.parent / ".storage_key"


def _charger_cle() -> bytes:
    chemin = _fichier_cle()
    if chemin.exists():
        return chemin.read_text(encoding="utf-8").strip().encode("ascii")
    cle = Fernet.generate_key()
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(cle.decode("ascii"), encoding="utf-8")
    try:
        os.chmod(chemin, 0o600)
    except OSError:
        pass
    return cle


def chiffrer(donnees: bytes) -> bytes:
    return Fernet(_charger_cle()).encrypt(donnees)


def dechiffrer(donnees: bytes) -> bytes:
    """Déchiffre si le contenu est chiffré ; renvoie tel quel sinon (fichiers historiques)."""
    if not donnees.startswith(_PREFIXE_CHIFFRE):
        return donnees
    try:
        return Fernet(_charger_cle()).decrypt(donnees)
    except (InvalidToken, ValueError) as e:
        raise ValueError(
            "Fichier chiffré illisible : la clé .storage_key ne correspond pas à celle du chiffrement."
        ) from e
