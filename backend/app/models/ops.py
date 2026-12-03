from __future__ import annotations

from sqlalchemy import func, CheckConstraint, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.database import Base

TYPES_IMPORT = ("projets", "planning", "charges", "plan_action", "referentiel")
TYPES_EXPORT = ("xlsx", "pdf", "docx", "csv")


class ImportJob(Base):
    __tablename__ = "import_job"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    type: Mapped[str] = mapped_column(String(20))
    nom_fichier: Mapped[str] = mapped_column(String(300))
    statut: Mapped[str] = mapped_column(String(12), default="en_attente", server_default="en_attente")
    rapport: Mapped[str | None] = mapped_column(Text)
    cree_par_id: Mapped[int | None] = mapped_column(ForeignKey("utilisateur.id"), nullable=True)
    cree_le: Mapped[str] = mapped_column(String(19), server_default=func.now())
    termine_le: Mapped[str | None] = mapped_column(String(19))


class ExportJob(Base):
    __tablename__ = "export_job"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    format: Mapped[str] = mapped_column(String(5))
    objet_type: Mapped[str] = mapped_column(String(40))
    nom_fichier: Mapped[str] = mapped_column(String(300))
    cree_par_id: Mapped[int | None] = mapped_column(ForeignKey("utilisateur.id"), nullable=True)
    cree_le: Mapped[str] = mapped_column(String(19), server_default=func.now())


class Sauvegarde(Base):
    __tablename__ = "sauvegarde"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    type: Mapped[str] = mapped_column(String(12))  # manuelle | automatique
    nom_fichier: Mapped[str] = mapped_column(String(300))
    taille_octets: Mapped[int | None] = mapped_column(Integer)
    sha256: Mapped[str | None] = mapped_column(String(64))
    cree_le: Mapped[str] = mapped_column(String(19), server_default=func.now())


class JournalAudit(Base):
    __tablename__ = "journal_audit"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    utilisateur_id: Mapped[int | None] = mapped_column(ForeignKey("utilisateur.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(30))
    objet_type: Mapped[str | None] = mapped_column(String(40))
    objet_id: Mapped[int | None] = mapped_column(Integer)
    details: Mapped[str | None] = mapped_column(Text)
    ip: Mapped[str | None] = mapped_column(String(45))
    horodatage: Mapped[str] = mapped_column(String(19), server_default=func.now())


Index("idx_journal_date", JournalAudit.horodatage)


class Parametre(Base):
    __tablename__ = "parametre"

    cle: Mapped[str] = mapped_column(String(100), primary_key=True)
    valeur: Mapped[str] = mapped_column(Text)


__all__ = [
    "ImportJob",
    "ExportJob",
    "Sauvegarde",
    "JournalAudit",
    "Parametre",
    "TYPES_IMPORT",
    "TYPES_EXPORT",
    "CheckConstraint",
]
