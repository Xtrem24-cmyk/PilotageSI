from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TimestampMixin
from app.models.database import Base

SI_TYPES = ("direction", "ghs", "ehpad", "ssiad", "plateforme", "autre")
ROLES = ("admin", "dsi", "rssi", "direction", "auditeur", "utilisateur")


class SI(Base, TimestampMixin):
    __tablename__ = "si"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    nom: Mapped[str] = mapped_column(String(200))
    type: Mapped[str] = mapped_column(String(20))
    description: Mapped[str | None] = mapped_column(String(2000))
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("si.id"), nullable=True)
    actif: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")

    parent: Mapped["SI | None"] = relationship(remote_side=[id], lazy="selectin")


class Utilisateur(Base):
    __tablename__ = "utilisateur"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    nom: Mapped[str] = mapped_column(String(100))
    prenom: Mapped[str | None] = mapped_column(String(100))
    mot_de_passe: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="utilisateur")
    actif: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    otp_secret: Mapped[str | None] = mapped_column(String(64), nullable=True)
    otp_actif: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    dernier_login: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    sis: Mapped[list["SIUtilisateur"]] = relationship(
        back_populates="utilisateur", cascade="all, delete-orphan", lazy="selectin"
    )

    @property
    def nom_complet(self) -> str:
        return f"{self.prenom or ''} {self.nom}".strip()


class SIUtilisateur(Base):
    __tablename__ = "si_utilisateur"

    si_id: Mapped[int] = mapped_column(ForeignKey("si.id", ondelete="CASCADE"), primary_key=True)
    utilisateur_id: Mapped[int] = mapped_column(
        ForeignKey("utilisateur.id", ondelete="CASCADE"), primary_key=True
    )

    si: Mapped["SI"] = relationship(lazy="selectin")
    utilisateur: Mapped["Utilisateur"] = relationship(back_populates="sis")


class RattachementSI(Base):
    """Rattachement polymorphe d'un objet métier à un ou plusieurs SI."""

    __tablename__ = "rattachement_si"

    objet_type: Mapped[str] = mapped_column(String(40), primary_key=True)
    objet_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    si_id: Mapped[int] = mapped_column(ForeignKey("si.id", ondelete="CASCADE"), primary_key=True)


OBJET_SI_TYPES = (
    "projet",
    "risque",
    "document",
    "preuve",
    "action",
    "audit",
    "application",
    "equipement",
    "flux",
    "ressource",
)

__all__ = [
    "Base",
    "SI",
    "SIUtilisateur",
    "Utilisateur",
    "RattachementSI",
    "OBJET_SI_TYPES",
    "SI_TYPES",
    "ROLES",
    "UniqueConstraint",
]
