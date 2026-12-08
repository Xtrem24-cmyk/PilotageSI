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


class PrestataireCreate(BaseModel):
    nom: str = Field(max_length=200)
    type: str = "autre"
    contact_nom: str | None = None
    contact_email: str | None = None
    contact_tel: str | None = None
    pays: str | None = None
    criticite: str = "moyenne"
    pas_statut: str = "non_lance"
    pas_date: str | None = None
    pas_prochaine_revision: str | None = None
    pas_notes: str | None = None
    notes: str | None = None
    si_ids: list[int] = []


class PrestataireUpdate(BaseModel):
    nom: str | None = None
    type: str | None = None
    contact_nom: str | None = None
    contact_email: str | None = None
    contact_tel: str | None = None
    pays: str | None = None
    criticite: str | None = None
    pas_statut: str | None = None
    pas_date: str | None = None
    pas_prochaine_revision: str | None = None
    pas_notes: str | None = None
    notes: str | None = None
    si_ids: list[int] | None = None


class AlerteContrat(BaseModel):
    contrat_id: int
    libelle: str
    type: str
    date_fin: str | None
    jours_restants: int | None


class PrestataireRead(ORMModel):
    id: int
    nom: str
    type: str
    contact_nom: str | None
    contact_email: str | None
    contact_tel: str | None
    pays: str | None
    criticite: str
    pas_statut: str
    pas_date: str | None
    pas_prochaine_revision: str | None
    pas_notes: str | None
    notes: str | None
    si_ids: list[int] = []
    # Compteurs calculés côté API (statistiques du portefeuille fournisseur)
    nb_contrats: int = 0
    nb_licences: int = 0
    nb_maintenances: int = 0
    montant_annuel_total: float = 0
    # Contrats actifs arrivant à échéance dans les 90 jours (ou échus non soldés)
    alertes: list[AlerteContrat] = []


class ContratCreate(BaseModel):
    libelle: str = Field(max_length=200)
    type: str = "contrat"
    numero: str | None = None
    date_debut: str | None = None
    date_fin: str | None = None
    renouvellement_auto: bool = False
    montant_annuel: float = 0
    statut: str = "actif"
    notes: str | None = None


class ContratUpdate(BaseModel):
    libelle: str | None = None
    type: str | None = None
    numero: str | None = None
    date_debut: str | None = None
    date_fin: str | None = None
    renouvellement_auto: bool | None = None
    montant_annuel: float | None = None
    statut: str | None = None
    notes: str | None = None


class ContratRead(ORMModel):
    id: int
    prestataire_id: int
    libelle: str
    type: str
    numero: str | None
    date_debut: str | None
    date_fin: str | None
    renouvellement_auto: bool
    montant_annuel: float
    statut: str
    notes: str | None
    jours_restants: int | None = None


__all__ = [
    "ApplicationCreate", "ApplicationUpdate", "ApplicationRead",
    "EquipementCreate", "EquipementUpdate", "EquipementRead",
    "FluxCreate", "FluxUpdate", "FluxRead",
    "VueCreate", "VueUpdate", "VueRead",
    "PrestataireCreate", "PrestataireUpdate", "PrestataireRead",
    "ContratCreate", "ContratUpdate", "ContratRead", "AlerteContrat",
    "CRITICITES_APPLICATION", "TYPES_EQUIPEMENT", "TYPES_VUE",
]
