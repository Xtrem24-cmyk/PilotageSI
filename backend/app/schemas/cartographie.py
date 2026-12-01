from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.cartographie import (
    CRITICITES_APPLICATION,
    TYPES_EQUIPEMENT,
    TYPES_VUE,
)
from app.schemas.base import ORMModel


class ApplicationCreate(BaseModel):
    nom: str = Field(max_length=200)
    editeur: str | None = None
    version: str | None = None
    hebergement: str | None = None
    criticite: str = "moyenne"
    responsable_id: int | None = None
    description: str | None = None
    si_ids: list[int] = []


class ApplicationUpdate(BaseModel):
    nom: str | None = None
    editeur: str | None = None
    version: str | None = None
    hebergement: str | None = None
    criticite: str | None = None
    responsable_id: int | None = None
    description: str | None = None
    si_ids: list[int] | None = None


class ApplicationRead(ORMModel):
    id: int
    nom: str
    editeur: str | None
    version: str | None
    hebergement: str | None
    criticite: str
    responsable_id: int | None
    description: str | None
    si_ids: list[int] = []


class EquipementCreate(BaseModel):
    nom: str = Field(max_length=200)
    type: str = "serveur"
    adresse_ip: str | None = None
    localisation: str | None = None
    systeme: str | None = None
    statut: str = "actif"
    notes: str | None = None
    si_ids: list[int] = []


class EquipementUpdate(BaseModel):
    nom: str | None = None
    type: str | None = None
    adresse_ip: str | None = None
    localisation: str | None = None
    systeme: str | None = None
    statut: str | None = None
    notes: str | None = None
    si_ids: list[int] | None = None


class EquipementRead(ORMModel):
    id: int
    nom: str
    type: str
    adresse_ip: str | None
    localisation: str | None
    systeme: str | None
    statut: str
    notes: str | None
    si_ids: list[int] = []


class FluxCreate(BaseModel):
    nom: str | None = None
    source_type: str
    source_id: int
    destination_type: str
    destination_id: int | None = None
    destination_externe: str | None = None
    protocole: str | None = None
    port: str | None = None
    chiffre: bool = False
    description: str | None = None
    si_ids: list[int] = []


class FluxUpdate(BaseModel):
    nom: str | None = None
    protocole: str | None = None
    port: str | None = None
    chiffre: bool | None = None
    description: str | None = None
    destination_type: str | None = None
    destination_id: int | None = None
    destination_externe: str | None = None
    si_ids: list[int] | None = None


class FluxRead(ORMModel):
    id: int
    nom: str | None
    source_type: str
    source_id: int
    destination_type: str
    destination_id: int | None
    destination_externe: str | None
    protocole: str | None
    port: str | None
    chiffre: bool
    description: str | None
    si_ids: list[int] = []


class VueCreate(BaseModel):
    si_id: int
    nom: str = Field(max_length=200)
    type: str = "applicative"
    contenu_json: str = "{}"


class VueUpdate(BaseModel):
    nom: str | None = None
    type: str | None = None
    contenu_json: str | None = None


class VueRead(ORMModel):
    id: int
    si_id: int
    nom: str
    type: str
    contenu_json: str


__all__ = [
    "ApplicationCreate", "ApplicationUpdate", "ApplicationRead",
    "EquipementCreate", "EquipementUpdate", "EquipementRead",
    "FluxCreate", "FluxUpdate", "FluxRead",
    "VueCreate", "VueUpdate", "VueRead",
    "CRITICITES_APPLICATION", "TYPES_EQUIPEMENT", "TYPES_VUE",
]
