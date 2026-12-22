from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.projet import PRIORITES, STATUTS_PROJET, TYPES_DEPENDANCE, TYPES_RESSOURCE
from app.schemas.base import ORMModel


class ProjetCreate(BaseModel):
    nom: str = Field(max_length=200)
    description: str | None = None
    code: str | None = None
    responsable_id: int | None = None
    date_debut: str | None = None
    date_fin: str | None = None
    budget_prevu: float = 0
    budget_engage: float = 0
    priorite: str = "moyenne"
    statut: str = "en_cours"
    avancement: int = Field(default=0, ge=0, le=100)
    si_ids: list[int] = []


class ProjetUpdate(BaseModel):
    nom: str | None = None
    description: str | None = None
    code: str | None = None
    responsable_id: int | None = None
    date_debut: str | None = None
    date_fin: str | None = None
    budget_prevu: float | None = None
    budget_engage: float | None = None
    priorite: str | None = None
    statut: str | None = None
    avancement: int | None = Field(default=None, ge=0, le=100)
    si_ids: list[int] | None = None


class ProjetRead(ORMModel):
    id: int
    code: str | None
    nom: str
    description: str | None
    responsable_id: int | None
    date_debut: str | None
    date_fin: str | None
    budget_prevu: float
    budget_engage: float
    priorite: str
    statut: str
    avancement: int
    origine: str = "manuel"
    objet_origine_id: int | None = None
    si_ids: list[int] = []


class SuiviProjetRead(BaseModel):
    """Synthèse d'un projet (ou projet lié à une action BlueKango) pour le tableau de bord commun."""

    id: int
    code: str | None
    nom: str
    origine: str = "manuel"
    statut: str
    priorite: str
    date_debut: str | None
    date_fin: str | None
    avancement: int
    budget_prevu: float
    budget_engage: float
    charge_prevue: float = 0
    charge_reelle: float = 0
    nb_taches: int = 0
    en_retard: bool = False
    # Pour un projet d'origine bluekango : id de l'action liée (fiche BK)
    action_id: int | None = None


class TacheCreate(BaseModel):
    projet_id: int | None = None
    libelle: str = Field(max_length=200)
    description: str | None = None
    parent_id: int | None = None
    date_debut: str | None = None
    date_fin: str | None = None
    charge_prevue: float = 0
    charge_reelle: float = 0
    avancement: int = Field(default=0, ge=0, le=100)
    est_jalon: bool = False
    couleur: str | None = None
    ordre: int = 0
    affecte_a_id: int | None = None


class TacheUpdate(BaseModel):
    libelle: str | None = None
    description: str | None = None
    parent_id: int | None = None
    date_debut: str | None = None
    date_fin: str | None = None
    charge_prevue: float | None = None
    charge_reelle: float | None = None
    avancement: int | None = Field(default=None, ge=0, le=100)
    est_jalon: bool | None = None
    couleur: str | None = None
    ordre: int | None = None
    affecte_a_id: int | None = None


class TacheRead(ORMModel):
    id: int
    projet_id: int
    parent_id: int | None
    libelle: str
    description: str | None
    date_debut: str | None
    date_fin: str | None
    charge_prevue: float
    charge_reelle: float
    avancement: int
    est_jalon: bool
    couleur: str | None
    ordre: int
    affecte_a_id: int | None = None
    affecte_a_nom: str | None = None


class TacheCommentaireCreate(BaseModel):
    contenu: str = Field(min_length=1, max_length=5000)


class TacheCommentaireRead(ORMModel):
    id: int
    tache_id: int
    auteur_id: int | None
    auteur_nom: str | None = None
    contenu: str
    cree_le: datetime | None = None


class DependanceCreate(BaseModel):
    tache_source_id: int
    tache_cible_id: int
    type: str = "fin_debut"
    decalage_jours: int = 0


class RessourceCreate(BaseModel):
    nom: str = Field(max_length=200)
    type: str = "interne"
    taux_journalier: float | None = None
    capacite_jh: float | None = None


class RessourceRead(ORMModel):
    id: int
    nom: str
    type: str
    taux_journalier: float | None
    capacite_jh: float | None


class BudgetLigneCreate(BaseModel):
    libelle: str = Field(max_length=200)
    annee: int | None = None
    nature: str = Field(default="investissement", pattern="^(investissement|exploitation)$")
    montant_prevu: float = 0
    montant_engage: float = 0
    montant_realise: float = 0


class BudgetLigneRead(ORMModel):
    id: int
    projet_id: int
    libelle: str
    annee: int | None
    nature: str
    montant_prevu: float
    montant_engage: float
    montant_realise: float


__all__ = [
    "TacheCommentaireCreate", "TacheCommentaireRead",
    "PRIORITES", "STATUTS_PROJET", "TYPES_DEPENDANCE", "TYPES_RESSOURCE",
    "ProjetCreate", "ProjetUpdate", "ProjetRead",
    "TacheCreate", "TacheUpdate", "TacheRead",
    "DependanceCreate", "RessourceCreate", "RessourceRead",
    "BudgetLigneCreate", "BudgetLigneRead",
]
