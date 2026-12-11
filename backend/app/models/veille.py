from __future__ import annotations

from sqlalchemy import Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import TimestampMixin
from app.models.database import Base

STATUTS_CVE = ("nouvelle", "non_concerne", "concerne", "en_cours", "traite")
TYPES_AVIS = ("avis", "alerte", "manuel")


class Cve(Base, TimestampMixin):
    """Bulletin de vulnérabilité de la veille (avis/alerte CERT-FR ou saisie manuelle).

    Un bulletin porte sa référence officielle (CERTFR-2026-AVI-1690, CVE-2026-105519…),
    les identifiants CVE détectés dans le texte, et son traitement : statut
    (nouvelle / non concerné / concerné / en cours / traité), notes, responsable,
    preuves (via PreuveLien, objet_type « cve ») et actions (origine « veille »).
    """

    __tablename__ = "cve"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    reference: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    titre: Mapped[str] = mapped_column(String(500))
    type_avis: Mapped[str] = mapped_column(String(10), default="avis", server_default="avis", index=True)
    date_publication: Mapped[str | None] = mapped_column(String(10), index=True)
    cve_ids: Mapped[str | None] = mapped_column(Text)
    score: Mapped[float | None] = mapped_column(Float)
    description: Mapped[str | None] = mapped_column(Text)
    lien: Mapped[str | None] = mapped_column(String(500))
    source: Mapped[str] = mapped_column(String(30), default="cert-fr", server_default="cert-fr")
    statut: Mapped[str] = mapped_column(String(20), default="nouvelle", server_default="nouvelle", index=True)
    notes: Mapped[str | None] = mapped_column(Text)
    responsable_id: Mapped[int | None] = mapped_column(ForeignKey("utilisateur.id"), nullable=True)
    date_traitement: Mapped[str | None] = mapped_column(String(10))


__all__ = ["Cve", "STATUTS_CVE", "TYPES_AVIS"]
