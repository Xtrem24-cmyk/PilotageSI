from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TimestampMixin
from app.models.database import Base

PRIORITES = ("basse", "moyenne", "haute", "critique")
STATUTS_PROJET = ("ideation", "en_cours", "en_pause", "termine", "annule", "en_retard")
TYPES_DEPENDANCE = ("fin_debut", "debut_debut", "fin_fin", "debut_fin")
TYPES_RESSOURCE = ("interne", "externe", "materiel")


class Projet(Base, TimestampMixin):
    __tablename__ = "projet"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str | None] = mapped_column(String(30), unique=True)
    nom: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    responsable_id: Mapped[int | None] = mapped_column(ForeignKey("utilisateur.id"), nullable=True)
    date_debut: Mapped[date | None] = mapped_column(String(10))
    date_fin: Mapped[date | None] = mapped_column(String(10))
    budget_prevu: Mapped[float] = mapped_column(Float, default=0, server_default="0")
    budget_engage: Mapped[float] = mapped_column(Float, default=0, server_default="0")
    priorite: Mapped[str] = mapped_column(String(12), default="moyenne", server_default="moyenne")
    statut: Mapped[str] = mapped_column(String(12), default="en_cours", server_default="en_cours")
    avancement: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # Origine du projet : "manuel" (créé dans l'outil) ou "bluekango" (synchronisé depuis une saisie BK)
    origine: Mapped[str] = mapped_column(String(20), default="manuel", server_default="manuel", index=True)
    # N° de saisie BlueKango d'origine (n_de_saisie) quand origine = "bluekango"
    objet_origine_id: Mapped[int | None] = mapped_column(Integer, index=True)

    responsable: Mapped["Utilisateur | None"] = relationship(lazy="selectin")
    taches: Mapped[list["Tache"]] = relationship(
        back_populates="projet", cascade="all, delete-orphan", lazy="selectin"
    )
    budget_lignes: Mapped[list["BudgetLigne"]] = relationship(
        back_populates="projet", cascade="all, delete-orphan", lazy="selectin"
    )


class Tache(Base):
    __tablename__ = "tache"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    projet_id: Mapped[int] = mapped_column(ForeignKey("projet.id", ondelete="CASCADE"), index=True)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("tache.id", ondelete="CASCADE"))
    libelle: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    date_debut: Mapped[date | None] = mapped_column(String(10))
    date_fin: Mapped[date | None] = mapped_column(String(10))
    charge_prevue: Mapped[float] = mapped_column(Float, default=0, server_default="0")
    charge_reelle: Mapped[float] = mapped_column(Float, default=0, server_default="0")
    avancement: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    est_jalon: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    couleur: Mapped[str | None] = mapped_column(String(9))
    ordre: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    affecte_a_id: Mapped[int | None] = mapped_column(ForeignKey("utilisateur.id"), nullable=True)

    projet: Mapped["Projet"] = relationship(back_populates="taches")
    dependances_source: Mapped[list["TacheDependance"]] = relationship(
        foreign_keys="TacheDependance.tache_source_id",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class TacheDependance(Base):
    __tablename__ = "tache_dependance"

    tache_source_id: Mapped[int] = mapped_column(
        ForeignKey("tache.id", ondelete="CASCADE"), primary_key=True
    )
    tache_cible_id: Mapped[int] = mapped_column(
        ForeignKey("tache.id", ondelete="CASCADE"), primary_key=True
    )
    type: Mapped[str] = mapped_column(String(12), default="fin_debut", primary_key=True)
    decalage_jours: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class Ressource(Base):
    __tablename__ = "ressource"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom: Mapped[str] = mapped_column(String(200))
    type: Mapped[str] = mapped_column(String(12), default="interne", server_default="interne")
    taux_journalier: Mapped[float | None] = mapped_column(Float)
    capacite_jh: Mapped[float | None] = mapped_column(Float)


class AffectationRessource(Base):
    __tablename__ = "affectation_ressource"

    tache_id: Mapped[int] = mapped_column(
        ForeignKey("tache.id", ondelete="CASCADE"), primary_key=True
    )
    ressource_id: Mapped[int] = mapped_column(
        ForeignKey("ressource.id", ondelete="CASCADE"), primary_key=True
    )
    charge_jh: Mapped[float] = mapped_column(Float, default=0, server_default="0")

    ressource: Mapped["Ressource"] = relationship(lazy="selectin")


class TacheCommentaire(Base, TimestampMixin):
    __tablename__ = "tache_commentaire"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tache_id: Mapped[int] = mapped_column(ForeignKey("tache.id", ondelete="CASCADE"), index=True)
    auteur_id: Mapped[int | None] = mapped_column(ForeignKey("utilisateur.id"), nullable=True)
    contenu: Mapped[str] = mapped_column(Text)

    auteur: Mapped["Utilisateur | None"] = relationship(lazy="selectin")


class BudgetLigne(Base):
    __tablename__ = "budget_ligne"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    projet_id: Mapped[int] = mapped_column(ForeignKey("projet.id", ondelete="CASCADE"), index=True)
    libelle: Mapped[str] = mapped_column(String(200))
    annee: Mapped[int | None] = mapped_column(Integer)
    nature: Mapped[str] = mapped_column(String(20), default="investissement", server_default="investissement")
    montant_prevu: Mapped[float] = mapped_column(Float, default=0, server_default="0")
    montant_engage: Mapped[float] = mapped_column(Float, default=0, server_default="0")
    montant_realise: Mapped[float] = mapped_column(Float, default=0, server_default="0")

    projet: Mapped["Projet"] = relationship(back_populates="budget_lignes")


Index("idx_tache_projet", Tache.projet_id)

__all__ = [
    "Projet",
    "Tache",
    "TacheDependance",
    "Ressource",
    "AffectationRessource",
    "BudgetLigne",
    "PRIORITES",
    "STATUTS_PROJET",
    "TYPES_DEPENDANCE",
    "TYPES_RESSOURCE",
    "datetime",
]
