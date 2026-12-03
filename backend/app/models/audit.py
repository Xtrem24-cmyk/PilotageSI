from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.database import Base

TYPES_AUDIT = ("interne", "externe", "certification", "cyber", "controle_interne")
STATUTS_AUDIT = ("planifie", "en_cours", "termine", "annule")
TYPES_CONSTAT = (
    "ecart_majeur",
    "ecart_mineur",
    "point_fort",
    "recommandation",
    "opportunite_amelioration",
)


class Audit(Base):
    __tablename__ = "audit"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom: Mapped[str] = mapped_column(String(200))
    type: Mapped[str] = mapped_column(String(20))
    si_id: Mapped[int] = mapped_column(ForeignKey("si.id"), index=True)
    date_debut: Mapped[str | None] = mapped_column(String(10))
    date_fin: Mapped[str | None] = mapped_column(String(10))
    auditeur: Mapped[str | None] = mapped_column(String(200))
    statut: Mapped[str] = mapped_column(String(12), default="planifie", server_default="planifie")
    portee: Mapped[str | None] = mapped_column(Text)
    rapport_document_id: Mapped[int | None] = mapped_column(ForeignKey("document.id"), nullable=True)

    si = relationship("SI", lazy="selectin")
    constats: Mapped[list["ConstatAudit"]] = relationship(
        back_populates="audit", cascade="all, delete-orphan", lazy="selectin"
    )


class ConstatAudit(Base):
    __tablename__ = "constat_audit"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    audit_id: Mapped[int] = mapped_column(ForeignKey("audit.id", ondelete="CASCADE"), index=True)
    type: Mapped[str] = mapped_column(String(30))
    libelle: Mapped[str] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text)
    objet_type: Mapped[str | None] = mapped_column(String(40))
    objet_id: Mapped[int | None] = mapped_column(Integer)
    action_id: Mapped[int | None] = mapped_column(ForeignKey("action.id"), nullable=True)
    si_id: Mapped[int | None] = mapped_column(ForeignKey("si.id"), nullable=True)

    audit: Mapped["Audit"] = relationship(back_populates="constats")
    action = relationship("Action", lazy="selectin")

__all__ = ["Audit", "ConstatAudit", "TYPES_AUDIT", "STATUTS_AUDIT", "TYPES_CONSTAT"]
