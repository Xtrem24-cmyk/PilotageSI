from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.core.deps import DbDep, UserDep, require_roles
from app.models.has import ChapitreHas, CritereHas, EvaluationHas, ReferentielHas, SousCritereHas
from app.schemas.has import ConformiteTaux, EvaluationHasIn, EvaluationHasRead
from app.services.si_service import log_audit

router = APIRouter(prefix="/has", tags=["has"], dependencies=[Depends(require_roles("dsi", "rssi", "direction", "auditeur", "utilisateur"))])


def _arbre(referentiel: ReferentielHas) -> dict:
    return {
        "id": referentiel.id,
        "version": referentiel.version,
        "actif": referentiel.actif,
        "chapitres": [
            {
                "id": ch.id,
                "reference": ch.reference,
                "libelle": ch.libelle,
                "criteres": [
                    {
                        "id": c.id,
                        "reference": c.reference,
                        "libelle": c.libelle,
                        "description": c.description,
                        "sous_criteres": [
                            {"id": s.id, "reference": s.reference, "libelle": s.libelle}
                            for s in c.sous_criteres
                        ],
                    }
                    for c in ch.criteres
                ],
            }
            for ch in referentiel.chapitres
        ],
    }


@router.get("/referentiel")
async def referentiel(db: DbDep):
    result = await db.execute(select(ReferentielHas).where(ReferentielHas.actif.is_(True)))
    refs = result.scalars().all()
    return [_arbre(r) for r in refs]


@router.get("/evaluations/{si_id}", response_model=list[EvaluationHasRead])
async def evaluations_si(si_id: int, db: DbDep):
    result = await db.execute(select(EvaluationHas).where(EvaluationHas.si_id == si_id))
    return [EvaluationHasRead.model_validate(e, from_attributes=True) for e in result.scalars()]


@router.put("/evaluations", response_model=EvaluationHasRead)
async def enregistrer_evaluation(payload: EvaluationHasIn, db: DbDep, user: UserDep):
    if not payload.critere_id and not payload.sous_critere_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "critere_id ou sous_critere_id requis")
    if payload.critere_id:
        result = await db.execute(
            select(EvaluationHas).where(
                EvaluationHas.si_id == payload.si_id, EvaluationHas.critere_id == payload.critere_id
            )
        )
    else:
        result = await db.execute(
            select(EvaluationHas).where(
                EvaluationHas.si_id == payload.si_id, EvaluationHas.sous_critere_id == payload.sous_critere_id
            )
        )
    evaluation = result.scalar_one_or_none()
    donnees = payload.model_dump()
    if evaluation is None:
        evaluation = EvaluationHas(evaluateur_id=user.id, **donnees)
        db.add(evaluation)
    else:
        for champ, valeur in donnees.items():
            setattr(evaluation, champ, valeur)
        evaluation.evaluateur_id = user.id
    await db.flush()
    await log_audit(db, user.id, "UPDATE", "evaluation_has", evaluation.id, {"statut": evaluation.statut}, None)
    return EvaluationHasRead.model_validate(evaluation, from_attributes=True)


@router.get("/taux", response_model=list[ConformiteTaux])
async def taux_conformite(db: DbDep):
    from collections import Counter

    from app.services.conformite_service import taux_conformite_has as calc

    result = await db.execute(select(EvaluationHas))
    evaluations = list(result.scalars())
    par_si: dict[int, list] = {}
    for e in evaluations:
        par_si.setdefault(e.si_id, []).append(e)
    reponse = []
    for si_id, evals in par_si.items():
        statuts = [e.statut for e in evals]
        comptes = Counter(statuts)
        par_statut = {s: comptes.get(s, 0) for s in ("conforme", "partiellement_conforme", "non_conforme", "non_evalue")}
        reponse.append(
            ConformiteTaux(
                si_id=si_id,
                taux=calc(statuts),
                par_statut=par_statut,
                conforme=par_statut["conforme"],
                partiellement_conforme=par_statut["partiellement_conforme"],
                non_conforme=par_statut["non_conforme"],
                non_evalue=par_statut["non_evalue"],
            )
        )
    return reponse
