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
    await ensure_fts(db)
    await seed(db)
    await db.commit()
    logger.info("Base prête — %s", datetime.now(UTC).isoformat(timespec="seconds"))


def engine_begin():
    from app.core.database import engine

    return engine.begin()
