from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.has import STATUTS_EVALUATION_HAS
from app.schemas.base import ORMModel


class EvaluationHasIn(BaseModel):
    si_id: int
    critere_id: int | None = None
    sous_critere_id: int | None = None
    statut: str = "non_evalue"
    commentaire: str | None = None
    date_evaluation: str | None = None


class EvaluationHasRead(ORMModel):
    id: int
    si_id: int
    critere_id: int | None
    sous_critere_id: int | None
    statut: str
    commentaire: str | None
    date_evaluation: str | None
    evaluateur_id: int | None


class ConformiteTaux(BaseModel):
    si_id: int
    taux: float | None
    par_statut: dict[str, int]
    conforme: int = 0
    partiellement_conforme: int = 0
    non_conforme: int = 0
    non_evalue: int = 0


__all__ = ["EvaluationHasIn", "EvaluationHasRead", "ConformiteTaux", "STATUTS_EVALUATION_HAS", "Field"]
