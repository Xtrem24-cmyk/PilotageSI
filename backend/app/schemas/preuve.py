from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.preuve import TYPES_OBJET_PREUVE
from app.schemas.base import ORMModel


class PreuveCreate(BaseModel):
    nom: str = Field(max_length=300)
    description: str | None = None
    date_obtention: str | None = None
    version: str | None = None
    objet_type: str | None = None
    objet_id: int | None = None


class PreuveUpdate(BaseModel):
    nom: str | None = None
    description: str | None = None
    date_obtention: str | None = None
    version: str | None = None
    si_ids: list[int] | None = None


class PreuveRead(ORMModel):
    id: int
    nom: str
    description: str | None
    date_obtention: str | None
    version: str | None
    nom_fichier: str | None
    sha256: str | None
    document_id: int | None = None
    si_ids: list[int] = []
    document_titre: str | None = None
    # Origine de la preuve : type du premier objet rattaché (projet, critere_has, exigence, risque, audit…)
    origine: str | None = None


class LienIn(BaseModel):
    objet_type: str
    objet_id: int


__all__ = ["PreuveCreate", "PreuveUpdate", "PreuveRead", "LienIn", "TYPES_OBJET_PREUVE"]
