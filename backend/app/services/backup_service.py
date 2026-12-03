"""Service sauvegarde / restauration : backup.zip = base SQLite + storage/."""

from __future__ import annotations

import hashlib
import zipfile
from datetime import datetime
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.ops import Sauvegarde
from app.services.si_service import log_audit


def chemin_database() -> Path:
    return Path("database/pilotagesi.db")


def creer_sauvegarde(type_sauvegarde: str = "manuelle") -> Path:
    """Crée storage/backups/backup_AAAA-MM-JJ_HHMM.zip (base + fichiers storage)."""
    horodatage = datetime.now().strftime("%Y-%m-%d_%H%M")
    dossier = settings.storage_dir / "backups"
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / f"backup_{horodatage}.zip"
    with zipfile.ZipFile(chemin, "w", zipfile.ZIP_DEFLATED) as zf:
        db_path = chemin_database()
        if db_path.exists():
            zf.write(db_path, arcname=f"database/{db_path.name}")
        racine_storage = settings.storage_dir
        for fichier in racine_storage.rglob("*"):
            if fichier.is_file() and fichier.parent.name != "backups":
                zf.write(fichier, arcname=str(fichier.relative_to(racine_storage.parent)))
    # Chiffrement au repos de l'archive (clé .storage_key) ; les sauvegardes
    # historiques en clair restent restaurables (détection automatique).
    from app.services.chiffrement import chiffrer

    chemin.write_bytes(chiffrer(chemin.read_bytes()))
    return chemin


async def enregistrer_sauvegarde(
    db: AsyncSession, chemin: Path, type_sauvegarde: str, utilisateur_id: int | None, ip: str | None
) -> Sauvegarde:
    contenu = chemin.read_bytes()
    sha = hashlib.sha256(contenu).hexdigest()
    sauvegarde = Sauvegarde(
        type=type_sauvegarde,
        nom_fichier=chemin.name,
        taille_octets=len(contenu),
        sha256=sha,
    )
    db.add(sauvegarde)
    await db.flush()
    await log_audit(
        db, utilisateur_id, "BACKUP", "sauvegarde", sauvegarde.id,
        {"fichier": chemin.name, "type": type_sauvegarde}, ip,
    )
    return sauvegarde


def restaurer_sauvegarde(chemin: Path) -> dict:
    """Restaure une sauvegarde : vérifie l'intégrité puis écrase base + storage.

    À exécuter après arrêt de l'application (ou via redémarrage immédiat).
    """
    if not chemin.exists():
        raise FileNotFoundError("Fichier de sauvegarde introuvable")
    from io import BytesIO

    from app.services.chiffrement import dechiffrer

    restaurees = []
    archive = BytesIO(dechiffrer(chemin.read_bytes()))
    with zipfile.ZipFile(archive) as zf:
        noms = zf.namelist()
        if not any(n.startswith("database/") for n in noms):
            raise ValueError("Sauvegarde invalide : base de données absente")
        for nom in noms:
            cible = Path(".") / nom
            if nom.endswith("/") or nom.startswith("storage/backups/"):
                continue
            cible.parent.mkdir(parents=True, exist_ok=True)
            zf.extract(nom, ".")
            restaurees.append(nom)
    return {"fichiers_restaures": len(restaurees)}


def liste_sauvegardes_fichiers() -> list[dict]:
    dossier = settings.storage_dir / "backups"
    if not dossier.exists():
        return []
    resultats = []
    for fichier in sorted(dossier.glob("backup_*.zip"), reverse=True):
        resultats.append({
            "nom": fichier.name,
            "taille_octets": fichier.stat().st_size,
            "date": datetime.fromtimestamp(fichier.stat().st_mtime).isoformat(timespec="seconds"),
        })
    return resultats
