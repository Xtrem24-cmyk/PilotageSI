from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.audit import STATUTS_AUDIT, TYPES_AUDIT, TYPES_CONSTAT
from app.schemas.base import ORMModel


class AuditCreate(BaseModel):
    nom: str = Field(max_length=200)
    type: str = "interne"
    si_id: int
    date_debut: str | None = None
    date_fin: str | None = None
    auditeur: str | None = None
    statut: str = "planifie"
    portee: str | None = None


class AuditUpdate(BaseModel):
    nom: str | None = None
    type: str | None = None
    si_id: int | None = None
    date_debut: str | None = None
    date_fin: str | None = None
    auditeur: str | None = None
    statut: str | None = None
    portee: str | None = None


class AuditRead(ORMModel):
    id: int
    nom: str
    type: str
    si_id: int
    date_debut: str | None
    date_fin: str | None
    auditeur: str | None
    statut: str
    portee: str | None
    rapport_document_id: int | None


class ConstatCreate(BaseModel):
    type: str = "ecart_mineur"
    libelle: str = Field(max_length=300)
    description: str | None = None
    objet_type: str | None = None
    objet_id: int | None = None
    generer_action: bool = True


class ConstatRead(ORMModel):
    id: int
    audit_id: int
    type: str
    libelle: str
    description: str | None
    objet_type: str | None
    objet_id: int | None
    action_id: int | None
    si_id: int | None


__all__ = ["AuditCreate", "AuditUpdate", "AuditRead", "ConstatCreate", "ConstatRead", "TYPES_AUDIT", "STATUTS_AUDIT", "TYPES_CONSTAT"]
