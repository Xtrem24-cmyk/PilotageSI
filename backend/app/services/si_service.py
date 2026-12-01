"""Services multi-SI : rattachements polymorphes + journal d'audit."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.si import RattachementSI
from app.models.ops import JournalAudit


async def get_si_ids(db: AsyncSession, objet_type: str, objet_id: int) -> list[int]:
    result = await db.execute(
        select(RattachementSI.si_id).where(
            RattachementSI.objet_type == objet_type, RattachementSI.objet_id == objet_id
        )
    )
    return list(result.scalars().all())


async def set_si_ids(
    db: AsyncSession, objet_type: str, objet_id: int, si_ids: list[int]
) -> None:
    await db.execute(
        delete(RattachementSI).where(
            RattachementSI.objet_type == objet_type, RattachementSI.objet_id == objet_id
        )
    )
    for si_id in set(si_ids or []):
        db.add(RattachementSI(objet_type=objet_type, objet_id=objet_id, si_id=si_id))


def filtre_si(query, objet_type: str, si_ids: list[int], id_column):
    """Applique le filtrage par périmètre SI à une requête sur table rattachée.

    si_ids vide => aucun filtrage (accès global).
    """
    if not si_ids:
        return query
    subq = (
        select(RattachementSI.objet_id)
        .where(RattachementSI.objet_type == objet_type, RattachementSI.si_id.in_(si_ids))
        .scalar_subquery()
    )
    return query.where(id_column.in_(subq))


async def log_audit(
    db: AsyncSession,
    utilisateur_id: int | None,
    action: str,
    objet_type: str | None = None,
    objet_id: int | None = None,
    details: dict[str, Any] | None = None,
    ip: str | None = None,
) -> None:
    db.add(
        JournalAudit(
            utilisateur_id=utilisateur_id,
            action=action,
            objet_type=objet_type,
            objet_id=objet_id,
            details=json.dumps(details, ensure_ascii=False, default=str) if details else None,
            ip=ip,
        )
    )
