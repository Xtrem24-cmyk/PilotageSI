from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.deps import DbDep, require_roles
from app.models.ops import Parametre
from app.schemas.bluekango import ConfigBK, ConfigBKRead, ImportBKIn, ResultatImportBK
from app.services.bluekango_service import (
    CLE_DERNIER_IMPORT,
    URL_DEFAUT,
    _requete,
    ecrire_config,
    exporter_saisies,
    importer_depuis_api,
    lire_config,
    obtenir_jeton,
)
from app.services.si_service import log_audit

router = APIRouter(
    prefix="/bluekango",
    tags=["bluekango"],
    dependencies=[Depends(require_roles("admin", "dsi"))],
)


async def _config_read(db) -> ConfigBKRead:
    config = await lire_config(db)
    dernier = await db.get(Parametre, CLE_DERNIER_IMPORT)
    dernier_import = None
    if dernier is not None:
        try:
            dernier_import = json.loads(dernier.valeur)
        except ValueError:
            dernier_import = None
    if config is None:
        return ConfigBKRead(url=URL_DEFAUT, export_id=13, login="", configuree=False, dernier_import=dernier_import)
    return ConfigBKRead(
        url=config.get("url", URL_DEFAUT),
        export_id=int(config.get("export_id", 13)),
        login=config.get("login", ""),
        configuree=bool(config.get("mot_de_passe")),
        dernier_import=dernier_import,
    )


@router.get("/config", response_model=ConfigBKRead)
async def lire_configuration(db: DbDep):
    """Configuration de l'intégration (jamais le mot de passe)."""
    return await _config_read(db)


@router.put("/config", response_model=ConfigBKRead, dependencies=[Depends(require_roles("admin"))])
async def enregistrer_configuration(payload: ConfigBK, db: DbDep):
    """Enregistre la configuration ; le mot de passe est chiffré au repos
    (laisser le champ vide pour conserver l'existant)."""
    await ecrire_config(db, payload.url, payload.export_id, payload.login, payload.mot_de_passe)
    await db.flush()
    await log_audit(db, None, "UPDATE", "bluekango_config", None, {"url": payload.url, "export_id": payload.export_id}, None)
    return await _config_read(db)


@router.post("/tester")
async def tester_connexion(db: DbDep):
    """Vérifie la configuration sans importer : login puis export limité à 1 saisie."""
    config = await lire_config(db)
    if not config or not config.get("login") or not config.get("mot_de_passe"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Configuration incomplète (login/mot de passe)")

    def _appel() -> dict:
        jeton = obtenir_jeton(config["url"], config["login"], config["mot_de_passe"])
        entetes = {"Authorization": f"Bearer {jeton}", "Cookie": "BMS_LOCALE=fr"}
        brut = _requete(f"{config['url']}/app/rest/entries/export/{config['export_id']}?page=1&limit=1", entetes)
        return json.loads(brut.decode("utf-8"))

    try:
        reponse = await asyncio.to_thread(_appel)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Échec de connexion BlueKango : {exc}") from exc
    total = reponse.get("count")
    return {"ok": True, "total": total if isinstance(total, int) else None}


@router.post("/importer", response_model=ResultatImportBK)
async def importer(payload: ImportBKIn, db: DbDep):
    """Import manuel des actions BlueKango (source de vérité : BK écrase les
    champs mappés ; l'avancement et les éléments locaux sont préservés)."""
    try:
        resultat = await importer_depuis_api(db, None, depuis_dernier=payload.depuis_dernier)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 — réseau / authentification / format
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Import BlueKango impossible : {exc}") from exc
    return ResultatImportBK(**resultat)
