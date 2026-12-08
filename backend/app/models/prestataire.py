from __future__ import annotations

from sqlalchemy import Boolean, CheckConstraint, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TimestampMixin
from app.models.database import Base

TYPES_PRESTATAIRE = ("hebergeur", "editeur", "integrateur", "maintenance", "telecom", "autre")
TYPES_CONTRAT = ("contrat", "licence", "maintenance", "hebergement", "support", "prestation", "autre")
STATUTS_PAS = ("non_lance", "en_cours", "valide", "a_reviser")
STATUTS_CONTRAT = ("actif", "suspendu", "expire", "resilie")


class Prestataire(Base, TimestampMixin):
    """Fournisseur / prestataire externe (hébergeur, éditeur, intégrateur…)."""

    __tablename__ = "prestataire"
    __table_args__ = (CheckConstraint("pas_statut IN ('non_lance','en_cours','valide','a_reviser')", name="ck_prestataire_pas"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom: Mapped[str] = mapped_column(String(200))
    type: Mapped[str] = mapped_column(String(20), default="autre", server_default="autre", index=True)
    contact_nom: Mapped[str | None] = mapped_column(String(200))
    contact_email: Mapped[str | None] = mapped_column(String(200))
    contact_tel: Mapped[str | None] = mapped_column(String(50))
    # Localisation des données (RGPD) : pays d'hébergement / siège du fournisseur
    pays: Mapped[str | None] = mapped_column(String(100))
    criticite: Mapped[str] = mapped_column(String(10), default="moyenne", server_default="moyenne")
    # PAS — plan de sécurisation (exigences fournisseur, article 28 RGPD / HDS)
    pas_statut: Mapped[str] = mapped_column(String(15), default="non_lance", server_default="non_lance")
    pas_date: Mapped[str | None] = mapped_column(String(10))
    pas_prochaine_revision: Mapped[str | None] = mapped_column(String(10))
    pas_notes: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)

    contrats = relationship(
        "ContratPrestataire", back_populates="prestataire", cascade="all, delete-orphan", lazy="selectin"
    )


class ContratPrestataire(Base):
    """Contrat, licence ou maintenance d'un prestataire (suivi des échéances)."""

    __tablename__ = "contrat_prestataire"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    prestataire_id: Mapped[int] = mapped_column(ForeignKey("prestataire.id", ondelete="CASCADE"), index=True)
    libelle: Mapped[str] = mapped_column(String(200))
    type: Mapped[str] = mapped_column(String(20), default="contrat", server_default="contrat", index=True)
    numero: Mapped[str | None] = mapped_column(String(100))
    date_debut: Mapped[str | None] = mapped_column(String(10))
    date_fin: Mapped[str | None] = mapped_column(String(10), index=True)
    renouvellement_auto: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    montant_annuel: Mapped[float] = mapped_column(Float, default=0, server_default="0")
    statut: Mapped[str] = mapped_column(String(12), default="actif", server_default="actif")
    notes: Mapped[str | None] = mapped_column(Text)

    prestataire = relationship("Prestataire", back_populates="contrats", lazy="selectin")


__all__ = [
    "Prestataire",
    "ContratPrestataire",
    "TYPES_PRESTATAIRE",
    "TYPES_CONTRAT",
    "STATUTS_PAS",
    "STATUTS_CONTRAT",
]
