from __future__ import annotations

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.database import Base

CODES_REFERENTIELS = ("NIS2", "ISO27001", "HDS", "ANSSI", "CIS")
STATUTS_EVALUATION_EXIGENCE = (
    "mis_en_oeuvre",
    "partiellement_mis_en_oeuvre",
    "non_mis_en_oeuvre",
    "non_applicable",
)
NIVEAUX_MATURITE = {
    0: "Initial",
    1: "Basique",
    2: "Répétable",
    3: "Défini",
    4: "Maîtrisé",
    5: "Optimisé",
}


class ReferentielConformite(Base):
    __tablename__ = "referentiel_conformite"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    nom: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    actif: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")

    domaines: Mapped[list["DomaineConformite"]] = relationship(
        back_populates="referentiel", cascade="all, delete-orphan", lazy="selectin"
    )


class DomaineConformite(Base):
    __tablename__ = "domaine_conformite"
    __table_args__ = (UniqueConstraint("referentiel_id", "reference"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    referentiel_id: Mapped[int] = mapped_column(
        ForeignKey("referentiel_conformite.id", ondelete="CASCADE"), index=True
    )
    reference: Mapped[str] = mapped_column(String(30))
    libelle: Mapped[str] = mapped_column(String(300))

    referentiel: Mapped["ReferentielConformite"] = relationship(back_populates="domaines")
    exigences: Mapped[list["Exigence"]] = relationship(
        back_populates="domaine", cascade="all, delete-orphan", lazy="selectin"
    )


class Exigence(Base):
    """Mesure de sécurité du référentiel."""

    __tablename__ = "exigence"
    __table_args__ = (UniqueConstraint("domaine_id", "reference"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    domaine_id: Mapped[int] = mapped_column(
        ForeignKey("domaine_conformite.id", ondelete="CASCADE"), index=True
    )
    reference: Mapped[str] = mapped_column(String(30))
    libelle: Mapped[str] = mapped_column(String(500))
    description: Mapped[str | None] = mapped_column(Text)
    priorite_defaut: Mapped[str] = mapped_column(
        String(12), default="moyenne", server_default="moyenne"
    )

    domaine: Mapped["DomaineConformite"] = relationship(back_populates="exigences")


class EvaluationExigence(Base):
    __tablename__ = "evaluation_exigence"
    __table_args__ = (UniqueConstraint("exigence_id", "si_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    exigence_id: Mapped[int] = mapped_column(
        ForeignKey("exigence.id", ondelete="CASCADE"), index=True
    )
    si_id: Mapped[int] = mapped_column(ForeignKey("si.id", ondelete="CASCADE"), index=True)
    applicable: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    statut: Mapped[str] = mapped_column(
        String(40), default="non_mis_en_oeuvre", server_default="non_mis_en_oeuvre"
    )
    maturite: Mapped[int | None] = mapped_column(Integer)
    commentaire: Mapped[str | None] = mapped_column(Text)
    date_evaluation: Mapped[str | None] = mapped_column(String(10))
    evaluateur_id: Mapped[int | None] = mapped_column(ForeignKey("utilisateur.id"), nullable=True)

    exigence: Mapped["Exigence"] = relationship(lazy="selectin")

__all__ = [
    "ReferentielConformite",
    "DomaineConformite",
    "Exigence",
    "EvaluationExigence",
    "CODES_REFERENTIELS",
    "STATUTS_EVALUATION_EXIGENCE",
    "NIVEAUX_MATURITE",
]
