from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.ged import STATUTS_DOCUMENT
from app.schemas.base import ORMModel


class DocumentCreate(BaseModel):
    titre: str = Field(max_length=300)
    description: str | None = None
    categorie_id: int | None = None
    si_principal_id: int | None = None


class DocumentUpdate(BaseModel):
    titre: str | None = None
    description: str | None = None
    categorie_id: int | None = None
    si_principal_id: int | None = None
    statut: str | None = None


class DocumentVersionRead(ORMModel):
    id: int
    numero: int
    nom_original: str
    taille_octets: int
    sha256: str
    mime_type: str | None
    auteur_id: int | None
    commentaire: str | None
    date_version: datetime | None = None


class DocumentRead(ORMModel):
    id: int
    titre: str
    description: str | None
    categorie_id: int | None
    si_principal_id: int | None
    statut: str
    version_courante: int
    createur_id: int | None
    projet_id: int | None = None
    projet_titre: str | None = None
    aipd_id: int | None = None
    si_ids: list[int] = []


class CategorieCreate(BaseModel):
    nom: str = Field(max_length=200)
    code: str | None = None
    parent_id: int | None = None


class CategorieRead(ORMModel):
    id: int
    nom: str
    code: str | None
    parent_id: int | None


__all__ = [
    "DocumentCreate", "DocumentUpdate", "DocumentRead", "DocumentVersionRead",
    "CategorieCreate", "CategorieRead", "STATUTS_DOCUMENT",
]
