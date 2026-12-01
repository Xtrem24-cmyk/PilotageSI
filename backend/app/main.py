"""PilotageSI — Backend FastAPI."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.database import AsyncSessionLocal, engine
from app.services.bootstrap import bootstrap


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        if settings.database_url.startswith("sqlite"):
            await conn.execute(text("PRAGMA journal_mode=WAL"))
    async with AsyncSessionLocal() as db:
        await bootstrap(db)
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    description="Pilotage SI, HAS, NIS2, GED, risques et projets — établissements de santé et médico-sociaux",
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(api_router, prefix="/api/v1")


@app.get("/api/v1/health", tags=["systeme"])
async def health():
    return {"status": "ok", "app": settings.app_name, "version": settings.version}


@app.exception_handler(Exception)
async def erreur_globale(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": "Erreur interne du serveur"})


frontend_dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/assets", StaticFiles(directory=frontend_dist / "assets"), name="assets")

    @app.get("/{chemin:path}", include_in_schema=False)
    async def frontend(chemin: str):
        fichier = frontend_dist / chemin
        if fichier.is_file():
            return FileResponse(fichier)
        return FileResponse(frontend_dist / "index.html")


def demarrer() -> None:
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        log_level="info",
    )


if __name__ == "__main__":
    demarrer()
