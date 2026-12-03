from __future__ import annotations

from sqlalchemy import func, CheckConstraint, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.database import Base

TYPES_APPLICATION_HEBERGEMENT = ("interne", "saas", "hebergeur_hds", "externe")
CRITICITES_APPLICATION = ("basse", "moyenne", "haute", "vitale")
TYPES_EQUIPEMENT = (
    "serveur",
    "switch",
    "firewall",
    "routeur",
    "poste",
    "vpn",
    "imprimante",
    "autre",
)
TYPES_VUE = ("applicative", "technique", "reseau", "flux")


class Application(Base):
    __tablename__ = "application"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom: Mapped[str] = mapped_column(String(200))
    editeur: Mapped[str | None] = mapped_column(String(200))
    version: Mapped[str | None] = mapped_column(String(50))
    hebergement: Mapped[str | None] = mapped_column(String(20))
    criticite: Mapped[str] = mapped_column(String(10), default="moyenne", server_default="moyenne")
    responsable_id: Mapped[int | None] = mapped_column(ForeignKey("utilisateur.id"), nullable=True)
    description: Mapped[str | None] = mapped_column(Text)

    responsable = relationship("Utilisateur", lazy="selectin")


class Equipement(Base):
    __tablename__ = "equipement"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom: Mapped[str] = mapped_column(String(200))
    type: Mapped[str] = mapped_column(String(20), index=True)
    adresse_ip: Mapped[str | None] = mapped_column(String(45))
    localisation: Mapped[str | None] = mapped_column(String(200))
    systeme: Mapped[str | None] = mapped_column(String(100))
    statut: Mapped[str] = mapped_column(String(12), default="actif", server_default="actif")
    notes: Mapped[str | None] = mapped_column(Text)


class Flux(Base):
    __tablename__ = "flux"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nom: Mapped[str | None] = mapped_column(String(200))
    source_type: Mapped[str] = mapped_column(String(15))
    source_id: Mapped[int] = mapped_column(Integer)
    destination_type: Mapped[str] = mapped_column(String(15))
    destination_id: Mapped[int | None] = mapped_column(Integer)
    destination_externe: Mapped[str | None] = mapped_column(String(200))
    protocole: Mapped[str | None] = mapped_column(String(20))
    port: Mapped[str | None] = mapped_column(String(20))
    chiffre: Mapped[bool] = mapped_column(default=False, server_default="0")
    description: Mapped[str | None] = mapped_column(Text)


class CartographieVue(Base):
    __tablename__ = "cartographie_vue"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    si_id: Mapped[int] = mapped_column(ForeignKey("si.id", ondelete="CASCADE"), index=True)
    nom: Mapped[str] = mapped_column(String(200))
    type: Mapped[str] = mapped_column(String(15))
    contenu_json: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")
    maj_le: Mapped[str] = mapped_column(String(19), server_default=func.now())

    si = relationship("SI", lazy="selectin")

__all__ = [
    "Application",
    "Equipement",
    "Flux",
    "CartographieVue",
    "TYPES_APPLICATION_HEBERGEMENT",
    "CRITICITES_APPLICATION",
    "TYPES_EQUIPEMENT",
    "TYPES_VUE",
]
