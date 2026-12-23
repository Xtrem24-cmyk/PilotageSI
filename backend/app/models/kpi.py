from __future__ import annotations

from sqlalchemy import Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import TimestampMixin
from app.models.database import Base


class InstantaneKpi(Base, TimestampMixin):
    """Instantané quotidien des indicateurs de pilotage (historisation).

    Un enregistrement par jour (clé unique sur `date`) : la valeur JSON porte les
    compteurs et taux du jour (projets, actions, risques, conformité HAS/NIS2,
    CVE ouvertes…) afin de tracer les courbes d'évolution dans les tableaux de bord.
    """

    __tablename__ = "instantane_kpi"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    date: Mapped[str] = mapped_column(String(10), unique=True, index=True)
    valeurs: Mapped[str] = mapped_column(Text, default="{}", server_default="{}")


__all__ = ["InstantaneKpi"]
