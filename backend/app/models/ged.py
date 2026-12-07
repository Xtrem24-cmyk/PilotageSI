from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TimestampMixin
from app.models.database import Base

STATUTS_DOCUMENT = ("brouillon", "en_relecture", "valide", "archive", "supprime")

CODES_CATEGORIES = (
    "HAS",
    "NIS2",
    "PROJETS",
    "CARTOGRAPHIE",
    "PROCEDURES",
    "CONTRATS",
    "AUDITS",
    "PREUVES",
)


class CategorieGed(Base):
    __tablename__ = "categorie_ged"
    __table_args__ = (UniqueConstraint("parent_id", "nom"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom: Mapped[str] = mapped_column(String(200))
    code: Mapped[str | None] = mapped_column(String(30), unique=True)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("categorie_ged.id", ondelete="CASCADE"))

    parent: Mapped["CategorieGed | None"] = relationship(remote_side=[id], lazy="selectin")
    documents: Mapped[list["Document"]] = relationship(back_populates="categorie")


class Document(Base, TimestampMixin):
    __tablename__ = "document"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    titre: Mapped[str] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text)
    categorie_id: Mapped[int | None] = mapped_column(ForeignKey("categorie_ged.id"), nullable=True)
    si_principal_id: Mapped[int | None] = mapped_column(ForeignKey("si.id"), nullable=True)
    statut: Mapped[str] = mapped_column(String(15), default="brouillon", server_default="brouillon")
    version_courante: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    createur_id: Mapped[int | None] = mapped_column(ForeignKey("utilisateur.id"), nullable=True)
    projet_id: Mapped[int | None] = mapped_column(ForeignKey("projet.id"), nullable=True)
    aipd_id: Mapped[int | None] = mapped_column(ForeignKey("aipd.id"), nullable=True)

    categorie: Mapped["CategorieGed | None"] = relationship(back_populates="documents")
    versions: Mapped[list["DocumentVersion"]] = relationship(
        back_populates="document", cascade="all, delete-orphan", lazy="selectin",
        order_by="DocumentVersion.numero.desc()",
    )


class DocumentVersion(Base):
    __tablename__ = "document_version"
    __table_args__ = (UniqueConstraint("document_id", "numero"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("document.id", ondelete="CASCADE"), index=True
    )
    numero: Mapped[int] = mapped_column(Integer)
    nom_fichier: Mapped[str] = mapped_column(String(300))
    nom_original: Mapped[str] = mapped_column(String(300))
    taille_octets: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    mime_type: Mapped[str | None] = mapped_column(String(100))
    auteur_id: Mapped[int | None] = mapped_column(ForeignKey("utilisateur.id"), nullable=True)
    commentaire: Mapped[str | None] = mapped_column(String(500))
    date_version: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    document: Mapped["Document"] = relationship(back_populates="versions")
    auteur = relationship("Utilisateur", lazy="selectin")


Index("idx_document_statut", Document.statut)

__all__ = [
    "CategorieGed",
    "Document",
    "DocumentVersion",
    "STATUTS_DOCUMENT",
    "CODES_CATEGORIES",
]
