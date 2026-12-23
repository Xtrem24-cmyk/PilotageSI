from fastapi import APIRouter

from app.api.v1.endpoints import (
    actions, alertes, audits, auth, bluekango, cartographie, conformite, dashboard,
    ged, has, ops, preuves, projets, risques, rgpd, si, veille,
)
from app.core.config import settings

api_router = APIRouter()


@api_router.get("/health", tags=["systeme"])
async def sante() -> dict:
    return {"status": "ok", "app": settings.app_name, "version": settings.version}

api_router.include_router(auth.router)
api_router.include_router(alertes.router)
api_router.include_router(si.router)
api_router.include_router(si.admin_router)
api_router.include_router(projets.router)
api_router.include_router(projets.ressources_router)
api_router.include_router(actions.router)
api_router.include_router(has.router)
api_router.include_router(conformite.router)
api_router.include_router(risques.router)
api_router.include_router(audits.router)
api_router.include_router(ged.router)
api_router.include_router(preuves.router)
api_router.include_router(cartographie.router)
api_router.include_router(dashboard.router)
api_router.include_router(ops.router)
api_router.include_router(rgpd.router)
api_router.include_router(veille.router)
api_router.include_router(bluekango.router)
