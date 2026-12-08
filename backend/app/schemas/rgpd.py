"""Schémas Pydantic de la brique RGPD (AIPD, autorisations, chartes)."""
from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field

from app.models.rgpd import (
    RISQUES_RESIDUELS, STATUTS_AIPD, STATUTS_AUTORISATION, TYPES_AUTORISATION,
)
from app.schemas.base import ORMModel

__all__ = [
    "AipdCreate", "AipdUpdate", "AipdRead", "AipdRisqueCreate", "AipdRisqueUpdate", "AipdRisqueRead",
    "AutorisationCreate", "AutorisationUpdate", "AutorisationRead", "EtapeTraitementIn", "RevoquerIn",
    "AutorisationEtapeRead", "CharteCreate", "CharteUpdate", "CharteRead", "CharteAcceptationRead",
    "AipdMesureCreate", "AipdMesureUpdate", "AipdMesureRead",
    "LiaisonDocumentsIn",
]

VOICES_AIPD = ", ".join(STATUTS_AIPD)
VOICES_AUTORISATION = ", ".join(STATUTS_AUTORISATION)
VOICES_RESIDUEL = ", ".join(RISQUES_RESIDUELS)
VOICES_TYPE = ", ".join(TYPES_AUTORISATION)


# ---------------------------------------------------------------- AIPD

class AipdCreate(BaseModel):
    titre: str = Field(max_length=200)
    traitement: str | None = Field(default=None, max_length=200)
    description: str | None = None
    responsable_id: int | None = None
    statut: str = Field(default="brouillon", pattern="^(brouillon|en_cours|a_revoir|validee|refusee)$")
    risque_residuel: str | None = Field(default=None, pattern="^(faible|moyen|eleve)$")
    consultation_cnil: bool = False
    mesures: str | None = None
    date_validation: date | None = None
    si_ids: list[int] = []


class AipdUpdate(BaseModel):
    titre: str | None = Field(default=None, max_length=200)
    traitement: str | None = Field(default=None, max_length=200)
    description: str | None = None
    responsable_id: int | None = None
    statut: str | None = Field(default=None, pattern="^(brouillon|en_cours|a_revoir|validee|refusee)$")
    risque_residuel: str | None = Field(default=None, pattern="^(faible|moyen|eleve)$")
    consultation_cnil: bool | None = None
    mesures: str | None = None
    date_validation: date | None = None
    si_ids: list[int] | None = None


class AipdRead(ORMModel):
    id: int
    titre: str
    traitement: str | None = None
    description: str | None = None
    responsable_id: int | None = None
    responsable_nom: str | None = None
    statut: str
    risque_residuel: str | None = None
    consultation_cnil: bool
    mesures: str | None = None
    date_validation: date | None = None
    document_id: int | None = None
    document_titre: str | None = None
    nb_risques: int = 0
    criticite_max: int = 0
    si_ids: list[int] = []


class AipdMesureCreate(BaseModel):
    libelle: str = Field(max_length=300)
    type: str = "technique"
    statut: str = "prevue"
    description: str | None = None
    responsable: str | None = None


class AipdMesureUpdate(BaseModel):
    libelle: str | None = None
    type: str | None = None
    statut: str | None = None
    description: str | None = None
    responsable: str | None = None


class AipdMesureRead(ORMModel):
    id: int
    aipd_id: int
    libelle: str
    type: str
    statut: str
    description: str | None
    responsable: str | None


class LiaisonDocumentsIn(BaseModel):
    """Liaison de documents GED existants à une AIPD."""

    document_ids: list[int] = Field(min_length=1)


class AipdRisqueCreate(BaseModel):
    nom: str = Field(max_length=200)
    description: str | None = None
    gravite: int = Field(default=2, ge=1, le=4)
    vraisemblance: int = Field(default=2, ge=1, le=4)
    mesures_prevues: str | None = None
    mesures_appliquees: str | None = None
    gravite_residuelle: int | None = Field(default=None, ge=1, le=4)
    vraisemblance_residuelle: int | None = Field(default=None, ge=1, le=4)


class AipdRisqueUpdate(BaseModel):
    nom: str | None = Field(default=None, max_length=200)
    description: str | None = None
    gravite: int | None = Field(default=None, ge=1, le=4)
    vraisemblance: int | None = Field(default=None, ge=1, le=4)
    mesures_prevues: str | None = None
    mesures_appliquees: str | None = None
    gravite_residuelle: int | None = Field(default=None, ge=1, le=4)
    vraisemblance_residuelle: int | None = Field(default=None, ge=1, le=4)


class AipdRisqueRead(ORMModel):
    id: int
    aipd_id: int
    nom: str
    description: str | None = None
    gravite: int
    vraisemblance: int
    criticite: int
    mesures_prevues: str | None = None
    mesures_appliquees: str | None = None
    gravite_residuelle: int | None = None
    vraisemblance_residuelle: int | None = None
    criticite_residuelle: int | None = None


# ---------------------------------------------------------------- Autorisations

class AutorisationCreate(BaseModel):
    titre: str = Field(max_length=200)
    type: str = Field(pattern="^(ia|acces_repertoire|acces_serveur|acces_application|acces_bdd|acces_physique|autre)$")
    description: str | None = None
    beneficiaire: str | None = Field(default=None, max_length=200)
    date_expiration: date | None = None
    etapes: list[str] = Field(default_factory=lambda: ["Validation hiérarchique", "Avis DPO", "Validation RSSI"])
    si_ids: list[int] = []


class AutorisationUpdate(BaseModel):
    titre: str | None = Field(default=None, max_length=200)
    type: str | None = Field(default=None, pattern="^(ia|acces_repertoire|acces_serveur|acces_application|acces_bdd|acces_physique|autre)$")
    description: str | None = None
    beneficiaire: str | None = Field(default=None, max_length=200)
    date_expiration: date | None = None
    si_ids: list[int] | None = None


class EtapeTraitementIn(BaseModel):
    decision: str = Field(pattern="^(valide|refuse)$")
    commentaire: str | None = None


class RevoquerIn(BaseModel):
    commentaire: str | None = None


class AutorisationEtapeRead(ORMModel):
    id: int
    autorisation_id: int
    ordre: int
    nom: str
    statut: str
    valideur_id: int | None = None
    valideur_nom: str | None = None
    commentaire: str | None = None
    traite_le: datetime | None = None


class AutorisationRead(ORMModel):
    id: int
    titre: str
    type: str
    description: str | None = None
    beneficiaire: str | None = None
    demandeur_id: int | None = None
    demandeur_nom: str | None = None
    statut: str
    date_expiration: date | None = None
    valideur_id: int | None = None
    commentaire_decision: str | None = None
    date_decision: datetime | None = None
    etapes: list[AutorisationEtapeRead] = []
    si_ids: list[int] = []


# ---------------------------------------------------------------- Chartes

class CharteCreate(BaseModel):
    titre: str = Field(max_length=200)
    version: str = Field(default="1.0", max_length=20)
    description: str | None = None
    obligatoire: bool = True
    date_application: date | None = None
    si_ids: list[int] = []


class CharteUpdate(BaseModel):
    titre: str | None = Field(default=None, max_length=200)
    version: str | None = Field(default=None, max_length=20)
    description: str | None = None
    obligatoire: bool | None = None
    date_application: date | None = None
    si_ids: list[int] | None = None


class CharteRead(ORMModel):
    id: int
    titre: str
    version: str
    description: str | None = None
    obligatoire: bool
    date_application: date | None = None
    document_id: int | None = None
    document_titre: str | None = None
    nb_acceptations: int = 0
    si_ids: list[int] = []


class CharteAcceptationRead(ORMModel):
    id: int
    charte_id: int
    utilisateur_id: int
    utilisateur_nom: str | None = None
    accepte_le: datetime
