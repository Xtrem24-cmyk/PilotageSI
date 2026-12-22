from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.action import ETATS_ACTION, ORIGINES
from app.schemas.base import ORMModel


class ActionCreate(BaseModel):
    libelle: str = Field(max_length=300)
    description: str | None = None
    origine: str = "manuel"
    objet_origine_id: int | None = None
    responsable_id: int | None = None
    date_cible: str | None = None
    priorite: str = "moyenne"
    etat: str = "a_faire"
    avancement: int = Field(default=0, ge=0, le=100)
    si_ids: list[int] = []


class ActionUpdate(BaseModel):
    libelle: str | None = None
    description: str | None = None
    responsable_id: int | None = None
    date_cible: str | None = None
    priorite: str | None = None
    etat: str | None = None
    avancement: int | None = Field(default=None, ge=0, le=100)
    si_ids: list[int] | None = None


class ActionRead(ORMModel):
    id: int
    reference: str | None
    libelle: str
    description: str | None
    origine: str
    objet_origine_id: int | None
    responsable_id: int | None
    date_creation: datetime | None = None
    date_cible: str | None
    date_cloture: str | None
    priorite: str
    etat: str
    avancement: int
    responsable_nom: str | None = None
    si_ids: list[int] = []
    # Données brutes BlueKango (JSON) pour les actions importées
    source_data: str | None = None
    projet_id: int | None = None


__all__ = ["ActionCreate", "ActionUpdate", "ActionRead", "ORIGINES", "ETATS_ACTION"]
