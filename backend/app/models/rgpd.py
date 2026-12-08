"""Brique RGPD : AIPD, autorisations spécifiques (workflow) et chartes."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TimestampMixin
from app.models.database import Base

TYPES_AUTORISATION = (
    "ia",
    "acces_repertoire",
    "acces_serveur",
    "acces_application",
    "acces_bdd",
    "acces_physique",
    "autre",
)
STATUTS_AIPD = ("brouillon", "en_cours", "a_revoir", "validee", "refusee")
RISQUES_RESIDUELS = ("faible", "moyen", "eleve")
STATUTS_AUTORISATION = ("brouillon", "soumise", "validee", "refusee", "revoquee", "expiree")
STATUTS_ETAPE = ("en_attente", "valide", "refuse")


class Aipd(Base, TimestampMixin):
    """Analyse d'impact relative à la protection des données (RGPD art. 35)."""

    __tablename__ = "aipd"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    titre: Mapped[str] = mapped_column(String(200))
    traitement: Mapped[str | None] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    responsable_id: Mapped[int | None] = mapped_column(ForeignKey("utilisateur.id"), nullable=True)
    statut: Mapped[str] = mapped_column(String(20), default="brouillon", server_default="brouillon", index=True)
    risque_residuel: Mapped[str | None] = mapped_column(String(20), nullable=True)
    consultation_cnil: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    mesures: Mapped[str | None] = mapped_column(Text)
    date_validation: Mapped[date | None] = mapped_column(Date, nullable=True)
    document_id: Mapped[int | None] = mapped_column(ForeignKey("document.id"), nullable=True)

    responsable = relationship("Utilisateur", lazy="selectin")
    risques: Mapped[list["AipdRisque"]] = relationship(
        back_populates="aipd", cascade="all, delete-orphan", lazy="selectin", order_by="AipdRisque.id"
    )


class AipdRisque(Base, TimestampMixin):
    """Risque identifié dans une AIPD (gravité × vraisemblance, avant/après mesures)."""

    __tablename__ = "aipd_risque"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    aipd_id: Mapped[int] = mapped_column(ForeignKey("aipd.id", ondelete="CASCADE"), index=True)
    nom: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    gravite: Mapped[int] = mapped_column(Integer, default=2, server_default="2")
    vraisemblance: Mapped[int] = mapped_column(Integer, default=2, server_default="2")
    mesures_prevues: Mapped[str | None] = mapped_column(Text)
    mesures_appliquees: Mapped[str | None] = mapped_column(Text)
    gravite_residuelle: Mapped[int | None] = mapped_column(Integer, nullable=True)
    vraisemblance_residuelle: Mapped[int | None] = mapped_column(Integer, nullable=True)

    aipd: Mapped["Aipd"] = relationship(back_populates="risques")

    @property
    def criticite(self) -> int:
        return self.gravite * self.vraisemblance

    @property
    def criticite_residuelle(self) -> int | None:
        if self.gravite_residuelle is None or self.vraisemblance_residuelle is None:
            return None
        return self.gravite_residuelle * self.vraisemblance_residuelle


class AipdMesure(Base, TimestampMixin):
    """Mesure de protection attachée à une AIPD (issue du catalogue ou libre)."""

    __tablename__ = "aipd_mesure"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    aipd_id: Mapped[int] = mapped_column(ForeignKey("aipd.id", ondelete="CASCADE"), index=True)
    libelle: Mapped[str] = mapped_column(String(300))
    type: Mapped[str] = mapped_column(String(20), default="technique", server_default="technique", index=True)
    statut: Mapped[str] = mapped_column(String(20), default="prevue", server_default="prevue", index=True)
    description: Mapped[str | None] = mapped_column(Text)
    responsable: Mapped[str | None] = mapped_column(String(200))


# Catalogue des mesures standards proposées à la sélection (CNIL / ANSSI)
CATALOGUE_MESURES_AIPD = (
    "Minimisation des données collectées",
    "Durée de conservation limitée et purges automatiques",
    "Chiffrement des données au repos",
    "Chiffrement des données en transit (TLS)",
    "Authentification forte (MFA)",
    "Gestion fine des habilitations (moindre privilège)",
    "Journalisation des accès et consultations",
    "Cloisonnement / segmentation des environnements",
    "Pseudonymisation ou anonymisation des données",
    "Sauvegardes chiffrées testées régulièrement",
    "Procédure de gestion des droits d'accès (entrée/mobilité/sortie)",
    "Information des personnes concernées (mention légale)",
    "Contrat de sous-traitance (article 28 RGPD) signé",
    "Clause de localisation des données (hébergement HDS/UE)",
    "Sensibilisation et formation des utilisateurs",
    "Procédure en cas de violation de données (notification 72 h)",
    "Hébergement certifié HDS",
    "Plan de sécurisation fournisseur (PAS) à jour",
    "Tests d'intrusion / audit de sécurité périodiques",
)


class Autorisation(Base, TimestampMixin):
    """Autorisation spécifique soumise à un workflow de validation (IA, accès répertoires, serveurs…)."""

    __tablename__ = "autorisation"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    titre: Mapped[str] = mapped_column(String(200))
    type: Mapped[str] = mapped_column(String(30), index=True)
    description: Mapped[str | None] = mapped_column(Text)
    beneficiaire: Mapped[str | None] = mapped_column(String(200))
    demandeur_id: Mapped[int | None] = mapped_column(ForeignKey("utilisateur.id"), nullable=True)
    statut: Mapped[str] = mapped_column(String(20), default="brouillon", server_default="brouillon", index=True)
    date_expiration: Mapped[date | None] = mapped_column(Date, nullable=True)
    valideur_id: Mapped[int | None] = mapped_column(ForeignKey("utilisateur.id"), nullable=True)
    commentaire_decision: Mapped[str | None] = mapped_column(Text)
    date_decision: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    demandeur = relationship("Utilisateur", foreign_keys=[demandeur_id], lazy="selectin")
    valideur = relationship("Utilisateur", foreign_keys=[valideur_id], lazy="selectin")
    etapes: Mapped[list["AutorisationEtape"]] = relationship(
        back_populates="autorisation", cascade="all, delete-orphan", lazy="selectin", order_by="AutorisationEtape.ordre"
    )


class AutorisationEtape(Base, TimestampMixin):
    """Étape de validation d'une autorisation (ex. : hiérarchie, DPO, RSSI)."""

    __tablename__ = "autorisation_etape"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    autorisation_id: Mapped[int] = mapped_column(ForeignKey("autorisation.id", ondelete="CASCADE"), index=True)
    ordre: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    nom: Mapped[str] = mapped_column(String(200))
    statut: Mapped[str] = mapped_column(String(20), default="en_attente", server_default="en_attente")
    valideur_id: Mapped[int | None] = mapped_column(ForeignKey("utilisateur.id"), nullable=True)
    commentaire: Mapped[str | None] = mapped_column(Text)
    traite_le: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    autorisation: Mapped["Autorisation"] = relationship(back_populates="etapes")
    valideur = relationship("Utilisateur", lazy="selectin")


class Charte(Base, TimestampMixin):
    """Charte (informatique, IA, RGPD…), versionnée, fichier déposé dans la GED."""

    __tablename__ = "charte"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    titre: Mapped[str] = mapped_column(String(200))
    version: Mapped[str] = mapped_column(String(20), default="1.0", server_default="1.0")
    description: Mapped[str | None] = mapped_column(Text)
    obligatoire: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    date_application: Mapped[date | None] = mapped_column(Date, nullable=True)
    document_id: Mapped[int | None] = mapped_column(ForeignKey("document.id"), nullable=True)

    acceptations: Mapped[list["CharteAcceptation"]] = relationship(
        back_populates="charte", cascade="all, delete-orphan", lazy="selectin"
    )


class CharteAcceptation(Base):
    """Acceptation d'une charte par un utilisateur (horodatée, une seule par charte/utilisateur)."""

    __tablename__ = "charte_acceptation"
    __table_args__ = (UniqueConstraint("charte_id", "utilisateur_id", name="uq_charte_utilisateur"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    charte_id: Mapped[int] = mapped_column(ForeignKey("charte.id", ondelete="CASCADE"), index=True)
    utilisateur_id: Mapped[int] = mapped_column(ForeignKey("utilisateur.id", ondelete="CASCADE"), index=True)
    accepte_le: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    charte: Mapped["Charte"] = relationship(back_populates="acceptations")
    utilisateur: Mapped["Utilisateur"] = relationship("Utilisateur", lazy="selectin")


Index("idx_autorisation_type_statut", Autorisation.type, Autorisation.statut)

__all__ = [
    "Aipd", "AipdRisque", "AipdMesure", "CATALOGUE_MESURES_AIPD", "Autorisation", "AutorisationEtape", "Charte", "CharteAcceptation",
    "TYPES_AUTORISATION", "STATUTS_AIPD", "RISQUES_RESIDUELS", "STATUTS_AUTORISATION", "STATUTS_ETAPE",
]
