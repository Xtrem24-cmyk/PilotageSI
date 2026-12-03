from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.si import ROLES, SI_TYPES
from app.schemas.base import ORMModel


class SICreate(BaseModel):
    code: str = Field(max_length=50)
    nom: str = Field(max_length=200)
    type: str = "direction"
    description: str | None = None
    parent_id: int | None = None
    actif: bool = True


class SIUpdate(BaseModel):
    code: str | None = Field(default=None, max_length=50)
    nom: str | None = Field(default=None, max_length=200)
    type: str | None = None
    description: str | None = None
    parent_id: int | None = None
    actif: bool | None = None


class SIRead(ORMModel):
    id: int
    code: str
    nom: str
    type: str
    description: str | None = None
    parent_id: int | None = None
    actif: bool


class UtilisateurCreate(BaseModel):
    email: str
    nom: str = Field(max_length=100)
    prenom: str | None = None
    mot_de_passe: str = Field(min_length=10, max_length=128)
    role: str = "utilisateur"
    si_ids: list[int] = []


class UtilisateurUpdate(BaseModel):
    email: str | None = None
    nom: str | None = None
    prenom: str | None = None
    mot_de_passe: str | None = Field(default=None, min_length=10, max_length=128)
    role: str | None = None
    actif: bool | None = None
    si_ids: list[int] | None = None


class UtilisateurRead(ORMModel):
    id: int
    email: str
    nom: str
    prenom: str | None
    role: str
    actif: bool
    dernier_login: datetime | None = None
    si_ids: list[int] = []


class LoginIn(BaseModel):
    email: str
    mot_de_passe: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    nom: str
