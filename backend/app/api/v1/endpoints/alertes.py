"""Alertes consolidées : tout ce qui demande une action de la DSI."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.deps import DbDep, UserDep, get_user_si_ids, require_roles
from app.services.pilotage_service import CATEGORIES_ALERTES, URGENCES, collecter_alertes

router = APIRouter(
    prefix="/alertes",
    tags=["alertes"],
    dependencies=[Depends(require_roles("dsi", "rssi", "direction", "auditeur", "utilisateur"))],
)


@router.get("")
async def liste_alertes(db: DbDep, user: UserDep):
    """Alertes regroupées par catégorie : projets/actions en retard, contrats
    à échéance (≤ 90 j), PAS à réviser, CVE à traiter, autorisations RGPD en
    attente, sauvegarde trop ancienne."""
    perimetre = await get_user_si_ids(db, user)
    alertes = await collecter_alertes(db, perimetre)
    alertes.sort(key=lambda a: (URGENCES.index(a["urgence"]), a["categorie"], a["titre"]))
    par_categorie = {
        categorie: [a for a in alertes if a["categorie"] == categorie]
        for categorie in CATEGORIES_ALERTES
    }
    return {
        "total": len(alertes),
        "categories": par_categorie,
        "alertes": alertes,
    }
