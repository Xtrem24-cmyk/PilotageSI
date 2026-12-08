"""Service conformité : taux, gap analysis, maturité, plan de remédiation."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.action import Action
from app.models.conformite import (
    DomaineConformite,
    EvaluationExigence,
    Exigence,
    ReferentielConformite,
)

TAUX_PARTIEL = 0.5


def taux_conformite(statuts: list[str]) -> float | None:
    """(mis_en_oeuvre + 0,5 × partiellement) / évalués × 100."""
    evaluable = [s for s in statuts if s in (
        "mis_en_oeuvre", "partiellement_mis_en_oeuvre", "non_mis_en_oeuvre"
    )]
    if not evaluable:
        return None
    score = sum(
        1.0 if s == "mis_en_oeuvre" else TAUX_PARTIEL if s == "partiellement_mis_en_oeuvre" else 0.0
        for s in evaluable
    )
    return round(score / len(evaluable) * 100, 1)


def taux_conformite_has(statuts: list[str]) -> float | None:
    """Taux HAS : (conforme + 0,5 × partiellement_conforme) / évalués × 100.

    Contrairement au taux NIS2, les statuts HAS sont conforme / partiellement_conforme
    / non_conforme (non_evalue n'entre pas dans le calcul).
    """
    evaluable = [s for s in statuts if s in ("conforme", "partiellement_conforme", "non_conforme")]
    if not evaluable:
        return None
    score = sum(
        1.0 if s == "conforme" else TAUX_PARTIEL if s == "partiellement_conforme" else 0.0
        for s in evaluable
    )
    return round(score / len(evaluable) * 100, 1)


def taux_maturite(maturites: list[int | None]) -> float | None:
    vals = [m for m in maturites if m is not None]
    if not vals:
        return None
    return round(sum(vals) / len(vals), 2)


def jointure_evaluations():
    """Sélection (évaluation, exigence, code référentiel) sans traversée de relations."""
    return (
        select(EvaluationExigence, Exigence, ReferentielConformite.code)
        .join(Exigence, EvaluationExigence.exigence_id == Exigence.id)
        .join(DomaineConformite, Exigence.domaine_id == DomaineConformite.id)
        .join(ReferentielConformite, DomaineConformite.referentiel_id == ReferentielConformite.id)
    )


def gap_analysis(lignes: list[tuple[EvaluationExigence, Exigence, str]]) -> list[dict]:
    """Écarts entre cible (mis_en_oeuvre) et statut réel, triés par écart décroissant."""
    poids_statut = {
        "non_mis_en_oeuvre": 2.0,
        "partiellement_mis_en_oeuvre": 1.0,
        "mis_en_oeuvre": 0.0,
        "non_applicable": 0.0,
    }
    gaps = []
    for ev, ex, code in lignes:
        if not ev.applicable:
            continue
        ecart = poids_statut.get(ev.statut, 0.0)
        if ecart <= 0:
            continue
        gaps.append({
            "evaluation_id": ev.id,
            "exigence_id": ev.exigence_id,
            "referentiel": code,
            "exigence_reference": ex.reference,
            "exigence_libelle": ex.libelle,
            "statut": ev.statut,
            "maturite": ev.maturite,
            "ecart": ecart,
        })
    return sorted(gaps, key=lambda g: -g["ecart"])


async def action_origine_existante(
    db: AsyncSession, origine: str, objet_origine_id: int
) -> Action | None:
    result = await db.execute(
        select(Action).where(Action.origine == origine, Action.objet_origine_id == objet_origine_id)
    )
    return result.scalar_one_or_none()


async def creer_action_remediation(
    db: AsyncSession,
    origine: str,
    objet_origine_id: int,
    libelle: str,
    responsable_id: int | None = None,
    priorite: str = "haute",
    date_cible: str | None = None,
    description: str | None = None,
) -> Action:
    """Crée (ou réactive) l'action de remédiation liée à une exigence non couverte."""
    existante = await action_origine_existante(db, origine, objet_origine_id)
    if existante:
        if existante.etat in ("terminee", "abandonnee"):
            existante.etat = "a_faire"
            existante.date_cloture = None
        return existante
    action = Action(
        libelle=libelle,
        description=description,
        origine=origine,
        objet_origine_id=objet_origine_id,
        responsable_id=responsable_id,
        priorite=priorite,
        date_cible=date_cible,
        etat="a_faire",
    )
    db.add(action)
    await db.flush()
    return action
