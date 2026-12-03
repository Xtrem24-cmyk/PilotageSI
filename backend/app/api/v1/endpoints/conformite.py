from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select

from app.core.deps import DbDep, UserDep, require_roles
from app.models.conformite import (
    DomaineConformite, EvaluationExigence, Exigence, ReferentielConformite,
)
from app.schemas.conformite import EvaluationExigenceIn, EvaluationExigenceRead
from app.services.conformite_service import (
    creer_action_remediation, gap_analysis, jointure_evaluations, taux_conformite, taux_maturite,
)
from app.services.si_service import log_audit

router = APIRouter(prefix="/conformite", tags=["conformite"], dependencies=[Depends(require_roles("dsi", "rssi", "direction", "auditeur", "utilisateur"))])


@router.get("/referentiels")
async def referentiels(db: DbDep, avec_exigences: bool = Query(default=False)):
    result = await db.execute(select(ReferentielConformite).order_by(ReferentielConformite.code))
    refs = result.scalars().all()
    reponse = []
    for r in refs:
        ref = {"id": r.id, "code": r.code, "nom": r.nom, "description": r.description, "domaines": []}
        if avec_exigences:
            ref["domaines"] = [
                {
                    "id": d.id, "reference": d.reference, "libelle": d.libelle,
                    "exigences": [
                        {"id": e.id, "reference": e.reference, "libelle": e.libelle, "description": e.description}
                        for e in d.exigences
                    ],
                }
                for d in r.domaines
            ]
        else:
            ref["domaines"] = [
                {"id": d.id, "reference": d.reference, "libelle": d.libelle} for d in r.domaines
            ]
        reponse.append(ref)
    return reponse


@router.get("/evaluations/{si_id}", response_model=list[EvaluationExigenceRead])
async def evaluations_si(si_id: int, db: DbDep, referentiel_code: str | None = None):
    query = (
        select(EvaluationExigence)
        .join(Exigence, EvaluationExigence.exigence_id == Exigence.id)
        .join(DomaineConformite, Exigence.domaine_id == DomaineConformite.id)
        .join(ReferentielConformite, DomaineConformite.referentiel_id == ReferentielConformite.id)
        .where(EvaluationExigence.si_id == si_id)
    )
    if referentiel_code:
        query = query.where(ReferentielConformite.code == referentiel_code.upper())
    result = await db.execute(query)
    return [EvaluationExigenceRead.model_validate(e, from_attributes=True) for e in result.scalars()]


@router.put("/evaluations", response_model=EvaluationExigenceRead)
async def enregistrer_evaluation(payload: EvaluationExigenceIn, db: DbDep, user: UserDep):
    exigence = await db.get(Exigence, payload.exigence_id)
    if not exigence:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Exigence introuvable")
    result = await db.execute(
        select(EvaluationExigence).where(
            EvaluationExigence.exigence_id == payload.exigence_id,
            EvaluationExigence.si_id == payload.si_id,
        )
    )
    evaluation = result.scalar_one_or_none()
    donnees = payload.model_dump()
    if evaluation is None:
        evaluation = EvaluationExigence(evaluateur_id=user.id, **donnees)
        db.add(evaluation)
    else:
        for champ, valeur in donnees.items():
            setattr(evaluation, champ, valeur)
        evaluation.evaluateur_id = user.id
    await db.flush()

    if evaluation.statut in ("non_mis_en_oeuvre", "partiellement_mis_en_oeuvre") and evaluation.applicable:
        result_code = await db.execute(
            select(ReferentielConformite.code)
            .join(DomaineConformite, DomaineConformite.referentiel_id == ReferentielConformite.id)
            .where(DomaineConformite.id == exigence.domaine_id)
        )
        code = result_code.scalar_one_or_none() or "MANUEL"
        await creer_action_remediation(
            db, code.lower(), exigence.id,
            libelle=f"[{code} {exigence.reference}] {exigence.libelle}",
            description=f"Mise en conformité requise ({evaluation.statut.replace('_', ' ')}).",
        )
    await log_audit(db, user.id, "UPDATE", "evaluation_exigence", evaluation.id, {"statut": evaluation.statut}, None)
    return EvaluationExigenceRead.model_validate(evaluation, from_attributes=True)


@router.get("/gap/{si_id}")
async def gap(si_id: int, db: DbDep, referentiel_code: str | None = None):
    query = jointure_evaluations().where(EvaluationExigence.si_id == si_id)
    if referentiel_code:
        query = query.where(ReferentielConformite.code == referentiel_code.upper())
    lignes = (await db.execute(query)).all()
    return gap_analysis(list(lignes))


@router.get("/dashboard/{si_id}")
async def dashboard_rssi(si_id: int, db: DbDep):
    lignes = (await db.execute(jointure_evaluations().where(EvaluationExigence.si_id == si_id))).all()
    par_referentiel: dict[str, list] = {}
    for ev, _ex, code in lignes:
        par_referentiel.setdefault(code, []).append(ev)
    return {
        "si_id": si_id,
        "referentiels": [
            {
                "code": code,
                "taux_conformite": taux_conformite([e.statut for e in evals]),
                "maturite": taux_maturite([e.maturite for e in evals]),
                "par_statut": {s: sum(1 for e in evals if e.statut == s) for s in {e.statut for e in evals}},
            }
            for code, evals in par_referentiel.items()
        ],
    }
