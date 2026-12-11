from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.veille import STATUTS_CVE


class CveCreate(BaseModel):
    reference: str | None = Field(default=None, max_length=60)
    titre: str = Field(min_length=1, max_length=500)
    type_avis: str = "manuel"
    date_publication: str | None = Field(default=None, max_length=10)
    cve_ids: str | None = None
    score: float | None = Field(default=None, ge=0, le=10)
    description: str | None = None
    lien: str | None = Field(default=None, max_length=500)
    source: str = "manuel"
    statut: str = "nouvelle"
    notes: str | None = None
    responsable_id: int | None = None
    date_traitement: str | None = Field(default=None, max_length=10)
    si_ids: list[int] = []


class CveUpdate(BaseModel):
    titre: str | None = Field(default=None, min_length=1, max_length=500)
    type_avis: str | None = None
    date_publication: str | None = Field(default=None, max_length=10)
    cve_ids: str | None = None
    score: float | None = Field(default=None, ge=0, le=10)
    description: str | None = None
    lien: str | None = Field(default=None, max_length=500)
    statut: str | None = None
    notes: str | None = None
    responsable_id: int | None = None
    date_traitement: str | None = Field(default=None, max_length=10)
    si_ids: list[int] | None = None


class CveRead(BaseModel):
    id: int
    reference: str
    titre: str
    type_avis: str
    date_publication: str | None
    cve_ids: str | None
    score: float | None
    description: str | None
    lien: str | None
    source: str
    statut: str
    notes: str | None
    responsable_id: int | None
    date_traitement: str | None
    si_ids: list[int] = []


class ImportFluxIn(BaseModel):
    url: str | None = Field(default=None, max_length=500)


class ImportResultat(BaseModel):
    importes: int
    ignores: int
    total: int


class CompletionScores(BaseModel):
    cibles: int


__all__ = ["CveCreate", "CveUpdate", "CveRead", "ImportFluxIn", "ImportResultat", "CompletionScores", "STATUTS_CVE"]
