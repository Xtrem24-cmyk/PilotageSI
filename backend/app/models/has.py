from __future__ import annotations

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.database import Base

STATUTS_EVALUATION_HAS = (
    "conforme",
    "partiellement_conforme",
    "non_conforme",
    "non_applicable",
    "non_evalue",
)


class ReferentielHas(Base):
    __tablename__ = "referentiel_has"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    version: Mapped[str] = mapped_column(String(100))
    actif: Mapped[bool] = mapped_column(default=True, server_default="1")

    chapitres: Mapped[list["ChapitreHas"]] = relationship(
        back_populates="referentiel", cascade="all, delete-orphan", lazy="selectin"
    )


class ChapitreHas(Base):
    __tablename__ = "chapitre_has"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    referentiel_id: Mapped[int] = mapped_column(
        ForeignKey("referentiel_has.id", ondelete="CASCADE"), index=True
    )
    reference: Mapped[str] = mapped_column(String(20))
    libelle: Mapped[str] = mapped_column(String(300))
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("chapitre_has.id"), nullable=True)

    referentiel: Mapped["ReferentielHas"] = relationship(back_populates="chapitres")
    criteres: Mapped[list["CritereHas"]] = relationship(
        back_populates="chapitre", cascade="all, delete-orphan", lazy="selectin"
    )


class CritereHas(Base):
    __tablename__ = "critere_has"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    chapitre_id: Mapped[int] = mapped_column(
        ForeignKey("chapitre_has.id", ondelete="CASCADE"), index=True
    )
    reference: Mapped[str] = mapped_column(String(20))
    libelle: Mapped[str] = mapped_column(String(500))
    description: Mapped[str | None] = mapped_column(Text)

    chapitre: Mapped["ChapitreHas"] = relationship(back_populates="criteres")
    sous_criteres: Mapped[list["SousCritereHas"]] = relationship(
        back_populates="critere", cascade="all, delete-orphan", lazy="selectin"
    )


class SousCritereHas(Base):
    __tablename__ = "sous_critere_has"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    critere_id: Mapped[int] = mapped_column(
        ForeignKey("critere_has.id", ondelete="CASCADE"), index=True
    )
    reference: Mapped[str] = mapped_column(String(20))
    libelle: Mapped[str] = mapped_column(String(500))
    niveau_attendu: Mapped[str | None] = mapped_column(Text)

    critere: Mapped["CritereHas"] = relationship(back_populates="sous_criteres")


class EvaluationHas(Base):
    __tablename__ = "evaluation_has"
    __table_args__ = (
        CheckConstraint("critere_id IS NOT NULL OR sous_critere_id IS NOT NULL", name="cible_requise"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    si_id: Mapped[int] = mapped_column(ForeignKey("si.id", ondelete="CASCADE"), index=True)
    critere_id: Mapped[int | None] = mapped_column(ForeignKey("critere_has.id", ondelete="CASCADE"))
    sous_critere_id: Mapped[int | None] = mapped_column(
        ForeignKey("sous_critere_has.id", ondelete="CASCADE")
    )
    statut: Mapped[str] = mapped_column(String(30), default="non_evalue", server_default="non_evalue")
    evaluateur_id: Mapped[int | None] = mapped_column(ForeignKey("utilisateur.id"), nullable=True)
    date_evaluation: Mapped[str | None] = mapped_column(String(10))
    commentaire: Mapped[str | None] = mapped_column(Text)

    critere: Mapped["CritereHas | None"] = relationship(lazy="selectin")
    sous_critere: Mapped["SousCritereHas | None"] = relationship(lazy="selectin")
    evaluateur = relationship("Utilisateur", lazy="selectin")

__all__ = [
    "ReferentielHas",
    "ChapitreHas",
    "CritereHas",
    "SousCritereHas",
    "EvaluationHas",
    "STATUTS_EVALUATION_HAS",
]
