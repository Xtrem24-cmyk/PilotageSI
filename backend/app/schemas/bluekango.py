from __future__ import annotations

from pydantic import BaseModel, Field


class ConfigBK(BaseModel):
    url: str = Field(default="https://app.bluekango.com/hplh_Levre/", max_length=300)
    export_id: int = Field(ge=1)
    login: str = Field(min_length=1, max_length=200)
    # Laisser vide (ou absent) pour conserver le mot de passe existant
    mot_de_passe: str | None = Field(default=None, max_length=300)


class ConfigBKRead(BaseModel):
    url: str
    export_id: int
    login: str
    configuree: bool
    dernier_import: dict | None = None


class ResultatImportBK(BaseModel):
    creees: int
    mises_a_jour: int
    ignorees: int
    total: int
    erreurs: list[str] = []


class ImportBKIn(BaseModel):
    depuis_dernier: bool = True


__all__ = ["ConfigBK", "ConfigBKRead", "ResultatImportBK", "ImportBKIn"]
