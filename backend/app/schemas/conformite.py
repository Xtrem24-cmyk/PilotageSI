from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.conformite import STATUTS_EVALUATION_EXIGENCE
from app.schemas.base import ORMModel


class EvaluationExigenceIn(BaseModel):
    exigence_id: int
    si_id: int
    applicable: bool = True
    statut: str = "non_mis_en_oeuvre"
    maturite: int | None = Field(default=None, ge=0, le=5)
    commentaire: str | None = None
    date_evaluation: str | None = None


class EvaluationExigenceRead(ORMModel):
    id: int
    exigence_id: int
    si_id: int
    applicable: bool
    statut: str
    maturite: int | None
    commentaire: str | None
    date_evaluation: str | None
    evaluateur_id: int | None


__all__ = ["EvaluationExigenceIn", "EvaluationExigenceRead", "STATUTS_EVALUATION_EXIGENCE"]
