from __future__ import annotations

from sqlalchemy import func, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.database import Base

TYPES_OBJET_PREUVE = (
    "projet",
    "critere_has",
    "sous_critere_has",
    "exigence",
    "risque",
    "audit",
    "action",
    "document",
    "aipd",
    "prestataire",
    "cve",
)


class Preuve(Base):
    __tablename__ = "preuve"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom: Mapped[str] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text)
    date_obtention: Mapped[str | None] = mapped_column(String(10))
    version: Mapped[str | None] = mapped_column(String(30))
    nom_fichier: Mapped[str | None] = mapped_column(String(300))
    sha256: Mapped[str | None] = mapped_column(String(64))
    # Document GED correspondant (intégration automatique à la GED quand un fichier est joint)
    document_id: Mapped[int | None] = mapped_column(ForeignKey("document.id"), nullable=True)
    cree_par_id: Mapped[int | None] = mapped_column(ForeignKey("utilisateur.id"), nullable=True)
    cree_le: Mapped[str] = mapped_column(String(19), server_default=func.now())

    liens: Mapped[list["PreuveLien"]] = relationship(
        back_populates="preuve", cascade="all, delete-orphan", lazy="selectin"
    )


class PreuveLien(Base):
    """Liaison N:N polymorphe : une preuve ↔ plusieurs objets de types différents."""

    __tablename__ = "preuve_lien"
    # Pas de contrainte CHECK SQL : la liste des types évolue (aipd, prestataire, cve…),
    # la validation se fait applicativement via TYPES_OBJET_PREUVE.

    preuve_id: Mapped[int] = mapped_column(ForeignKey("preuve.id", ondelete="CASCADE"), primary_key=True)
    objet_type: Mapped[str] = mapped_column(String(30), primary_key=True)
    objet_id: Mapped[int] = mapped_column(Integer, primary_key=True)

    preuve: Mapped["Preuve"] = relationship(back_populates="liens")

__all__ = ["Preuve", "PreuveLien", "TYPES_OBJET_PREUVE"]
