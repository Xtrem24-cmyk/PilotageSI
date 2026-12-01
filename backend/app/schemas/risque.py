from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.risque import CATEGORIES_RISQUE, TRAITEMENTS
from app.schemas.base import ORMModel


class RisqueCreate(BaseModel):
    nom: str = Field(max_length=200)
    categorie: str = "cybersecurite"
    description: str | None = None
    proprietaire_id: int | None = None
    si_ids: list[int] = []


class RisqueUpdate(BaseModel):
    nom: str | None = None
    categorie: str | None = None
    description: str | None = None
    proprietaire_id: int | None = None
    si_ids: list[int] | None = None


class RisqueRead(ORMModel):
    id: int
    nom: str
    categorie: str
    description: str | None
    proprietaire_id: int | None
    si_ids: list[int] = []


class ScenarioIn(BaseModel):
    libelle: str = Field(max_length=300)
    phase: str = "net"
    impact: int | None = Field(default=None, ge=1, le=4)
    vraisemblance: int | None = Field(default=None, ge=1, le=4)
    impact_net: int | None = Field(default=None, ge=1, le=4)
    vraisemblance_net: int | None = Field(default=None, ge=1, le=4)
    traitement: str | None = None
    mesures_existantes: str | None = None
    action_ids: list[int] = []


class ScenarioRead(ORMModel):
    id: int
    risque_id: int
    libelle: str
    phase: str
    impact: int | None
    vraisemblance: int | None
    criticite: int | None
    impact_net: int | None
    vraisemblance_net: int | None
    criticite_net: int | None
    traitement: str | None
    mesures_existantes: str | None
    action_ids: list[int] = []


__all__ = [
    "RisqueCreate", "RisqueUpdate", "RisqueRead",
    "ScenarioIn", "ScenarioRead",
    "CATEGORIES_RISQUE", "TRAITEMENTS",
]
