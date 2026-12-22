from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.database import Base

ORIGINES = (
    "projet",
    "has",
    "nis2",
    "hds",
    "anssi",
    "iso27001",
    "cis",
    "audit",
    "risque",
    "controle_interne",
    "veille",
    "bluekango",
    "manuel",
)
ETATS_ACTION = ("a_faire", "en_cours", "bloquee", "terminee", "abandonnee")


class Action(Base):
    """Plan d'actions central : table unique alimentée par tous les modules."""

    __tablename__ = "action"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reference: Mapped[str | None] = mapped_column(String(30), unique=True)
    libelle: Mapped[str] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text)
    origine: Mapped[str] = mapped_column(String(20), index=True)
    objet_origine_id: Mapped[int | None] = mapped_column(Integer, index=True)
    responsable_id: Mapped[int | None] = mapped_column(ForeignKey("utilisateur.id"), nullable=True)
    date_creation: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    date_cible: Mapped[str | None] = mapped_column(String(10), index=True)
    date_cloture: Mapped[str | None] = mapped_column(String(10))
    priorite: Mapped[str] = mapped_column(String(12), default="moyenne", server_default="moyenne")
    etat: Mapped[str] = mapped_column(String(12), default="a_faire", server_default="a_faire")
    avancement: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # Données brutes de la saisie BlueKango d'origine (JSON) pour les actions importées
    source_data: Mapped[str | None] = mapped_column(Text)
    # Projet lié (même fonctionnement que Projets : tâches, budget, Gantt, documents)
    projet_id: Mapped[int | None] = mapped_column(ForeignKey("projet.id"), nullable=True)
    maj_le: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    responsable = relationship("Utilisateur", lazy="selectin")


Index("idx_action_origine", Action.origine, Action.objet_origine_id)

__all__ = ["Action", "ORIGINES", "ETATS_ACTION"]
