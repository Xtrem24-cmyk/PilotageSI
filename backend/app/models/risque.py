from __future__ import annotations

from sqlalchemy import func, CheckConstraint, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.database import Base

CATEGORIES_RISQUE = (
    "cybersecurite",
    "continuite",
    "donnees_personnelles",
    "exploitation",
    "juridique",
    "financier",
    "projet",
    "interne",
)
TRAITEMENTS = ("accepte", "traite", "transfere", "refuse")


class EchelleImpact(Base):
    __tablename__ = "echelle_impact"

    niveau: Mapped[int] = mapped_column(Integer, primary_key=True)
    libelle: Mapped[str] = mapped_column(String(50))
    description: Mapped[str | None] = mapped_column(Text)


class EchelleVraisemblance(Base):
    __tablename__ = "echelle_vraisemblance"

    niveau: Mapped[int] = mapped_column(Integer, primary_key=True)
    libelle: Mapped[str] = mapped_column(String(50))
    description: Mapped[str | None] = mapped_column(Text)


class Risque(Base):
    __tablename__ = "risque"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom: Mapped[str] = mapped_column(String(200))
    categorie: Mapped[str] = mapped_column(String(30), index=True)
    description: Mapped[str | None] = mapped_column(Text)
    origine: Mapped[str] = mapped_column(String(20), default="risque", server_default="risque")
    objet_origine_id: Mapped[int | None] = mapped_column(Integer)
    proprietaire_id: Mapped[int | None] = mapped_column(ForeignKey("utilisateur.id"), nullable=True)
    cree_le: Mapped[str] = mapped_column(String(19), server_default=func.now())

    proprietaire = relationship("Utilisateur", lazy="selectin")
    scenarios: Mapped[list["ScenarioRisque"]] = relationship(
        back_populates="risque", cascade="all, delete-orphan", lazy="selectin"
    )


class ScenarioRisque(Base):
    __tablename__ = "scenario_risque"
    __table_args__ = (
        UniqueConstraint("risque_id", "phase"),
        CheckConstraint("phase IN ('brut','net')", name="phase"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    risque_id: Mapped[int] = mapped_column(ForeignKey("risque.id", ondelete="CASCADE"), index=True)
    libelle: Mapped[str] = mapped_column(String(300))
    phase: Mapped[str] = mapped_column(String(4), default="net", server_default="net")
    impact: Mapped[int | None] = mapped_column(ForeignKey("echelle_impact.niveau"))
    vraisemblance: Mapped[int | None] = mapped_column(ForeignKey("echelle_vraisemblance.niveau"))
    criticite: Mapped[int | None] = mapped_column(Integer)
    impact_net: Mapped[int | None] = mapped_column(ForeignKey("echelle_impact.niveau"))
    vraisemblance_net: Mapped[int | None] = mapped_column(ForeignKey("echelle_vraisemblance.niveau"))
    criticite_net: Mapped[int | None] = mapped_column(Integer)
    traitement: Mapped[str | None] = mapped_column(String(12))
    mesures_existantes: Mapped[str | None] = mapped_column(Text)

    risque: Mapped["Risque"] = relationship(back_populates="scenarios")
    actions: Mapped[list["LienRisqueAction"]] = relationship(
        back_populates="scenario", cascade="all, delete-orphan", lazy="selectin"
    )


class LienRisqueAction(Base):
    __tablename__ = "lien_risque_action"

    scenario_id: Mapped[int] = mapped_column(
        ForeignKey("scenario_risque.id", ondelete="CASCADE"), primary_key=True
    )
    action_id: Mapped[int] = mapped_column(ForeignKey("action.id", ondelete="CASCADE"), primary_key=True)

    scenario: Mapped["ScenarioRisque"] = relationship(back_populates="actions")
    action = relationship("Action", lazy="selectin")


Index("idx_risque_categorie", Risque.categorie)

__all__ = [
    "EchelleImpact",
    "EchelleVraisemblance",
    "Risque",
    "ScenarioRisque",
    "LienRisqueAction",
    "CATEGORIES_RISQUE",
    "TRAITEMENTS",
]
