"""Maintenance de la base : création des tables, FTS5, seed initial."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import Base
from app.services.seed_service import seed

logger = logging.getLogger("pilotagesi.bootstrap")

FTS_DDL = """
CREATE VIRTUAL TABLE IF NOT EXISTS document_fts USING fts5(
    titre, description, nom_original, contenu_extrait
)
"""

FTS_TRIGGERS = [
    """
    CREATE TRIGGER IF NOT EXISTS document_fts_insert AFTER INSERT ON document BEGIN
        INSERT INTO document_fts(rowid, titre, description, nom_original, contenu_extrait)
        VALUES (new.id, new.titre, COALESCE(new.description, ''), '', '');
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS document_fts_update AFTER UPDATE ON document BEGIN
        DELETE FROM document_fts WHERE rowid = old.id;
        INSERT INTO document_fts(rowid, titre, description, nom_original, contenu_extrait)
        VALUES (new.id, new.titre, COALESCE(new.description, ''), '', '');
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS document_fts_delete AFTER DELETE ON document BEGIN
        DELETE FROM document_fts WHERE rowid = old.id;
    END
    """,
]

FTS_BACKFILL = """
INSERT INTO document_fts(rowid, titre, description, nom_original, contenu_extrait)
SELECT d.id, d.titre, COALESCE(d.description, ''), '', ''
FROM document d
WHERE d.id NOT IN (SELECT rowid FROM document_fts)
"""


async def ensure_fts(db: AsyncSession) -> None:
    if settings.database_url.startswith("sqlite"):
        await db.execute(text(FTS_DDL))
        for ddl in FTS_TRIGGERS:
            await db.execute(text(ddl))
        await db.execute(text(FTS_BACKFILL))


async def bootstrap(db: AsyncSession) -> None:
    """Crée le schéma si nécessaire puis seed les données initiales (idempotent)."""
    async with engine_begin() as conn:
        if settings.database_url.startswith("sqlite"):
            await conn.execute(text("PRAGMA journal_mode=WAL"))
            await conn.execute(text("PRAGMA foreign_keys=ON"))
        await conn.run_sync(Base.metadata.create_all)
        await _migrations(conn)
        if settings.database_url.startswith("sqlite"):
            await _reconstruire_preuve_lien(conn)
    await ensure_fts(db)
    await seed(db)
    await db.commit()
    logger.info("Base prête — %s", datetime.now(UTC).isoformat(timespec="seconds"))


MIGRATIONS_COLONNES = (
    # (table, colonne, définition SQL) — ajoutées si absentes (bases existantes)
    ("document", "projet_id", "INTEGER REFERENCES projet(id)"),
    ("document", "aipd_id", "INTEGER REFERENCES aipd(id)"),
    ("tache", "affecte_a_id", "INTEGER REFERENCES utilisateur(id)"),
    ("preuve", "document_id", "INTEGER REFERENCES document(id)"),
    ("budget_ligne", "nature", "TEXT DEFAULT 'investissement'"),
    ("utilisateur", "otp_secret", "TEXT"),
    ("utilisateur", "otp_actif", "INTEGER DEFAULT 0"),
    ("action", "source_data", "TEXT"),
    ("action", "projet_id", "INTEGER REFERENCES projet(id)"),
    ("projet", "origine", "VARCHAR(20) DEFAULT 'manuel'"),
    ("projet", "objet_origine_id", "INTEGER"),
)


async def _migrations(conn) -> None:
    """Migrations légères idempotentes pour les bases créées avant ces colonnes."""
    for table, colonne, definition in MIGRATIONS_COLONNES:
        resultats = await conn.execute(text(f"PRAGMA table_info({table})"))
        colonnes = {row[1] for row in resultats}
        if colonnes and colonne not in colonnes:
            await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {colonne} {definition}"))


async def _reconstruire_preuve_lien(conn) -> None:
    """Supprime la contrainte CHECK obsolète de preuve_lien (types d'objets étendus :
    aipd, prestataire, cve…). La validation se fait applicativement."""
    resultats = await conn.execute(
        text("SELECT sql FROM sqlite_master WHERE type='table' AND name='preuve_lien'")
    )
    ddl = resultats.scalar()
    if not ddl or "ck_preuve_lien_type_objet" not in ddl:
        return
    await conn.execute(text("ALTER TABLE preuve_lien RENAME TO preuve_lien_old"))
    await conn.execute(text(
        "CREATE TABLE preuve_lien ("
        "preuve_id INTEGER NOT NULL REFERENCES preuve(id) ON DELETE CASCADE, "
        "objet_type VARCHAR(30) NOT NULL, "
        "objet_id INTEGER NOT NULL, "
        "PRIMARY KEY (preuve_id, objet_type, objet_id))"
    ))
    await conn.execute(text(
        "INSERT INTO preuve_lien (preuve_id, objet_type, objet_id) "
        "SELECT preuve_id, objet_type, objet_id FROM preuve_lien_old"
    ))
    await conn.execute(text("DROP TABLE preuve_lien_old"))
    logger.info("Contrainte obsolète de preuve_lien supprimée")


def engine_begin():
    from app.core.database import engine

    return engine.begin()
