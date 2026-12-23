from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import func, select

from app.core.deps import DbDep, UserDep, get_user_si_ids
from app.models.action import Action
from app.models.audit import Audit
from app.models.conformite import EvaluationExigence, Exigence
from app.models.ged import Document
from app.models.has import EvaluationHas
from app.models.projet import Projet
from app.models.risque import Risque, ScenarioRisque
from app.models.conformite import ReferentielConformite
from app.services.conformite_service import taux_conformite, taux_maturite
from app.services.si_service import filtre_si

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/global")
async def dashboard_global(db: DbDep, user: UserDep):
    today = date.today().isoformat()
    perimetre = await get_user_si_ids(db, user)

    q_projets = select(Projet)
    q_projets = filtre_si(q_projets, "projet", perimetre, Projet.id)
    projets = (await db.scalars(q_projets)).all()

    q_actions = select(Action).where(Action.etat.in_(("a_faire", "en_cours", "bloquee")))
    q_actions = filtre_si(q_actions, "action", perimetre, Action.id)
    actions_ouvertes = (await db.scalars(q_actions)).all()
    actions_en_retard = [a for a in actions_ouvertes if a.date_cible and a.date_cible < today]

    q_risques = select(Risque)
    q_risques = filtre_si(q_risques, "risque", perimetre, Risque.id)
    risque_ids = [r.id for r in (await db.scalars(q_risques)).all()]
    scenarios_brut = (
        (await db.scalars(select(ScenarioRisque).where(ScenarioRisque.phase == "brut"))).all()
        if risque_ids else []
    )
    risques_critiques = [s for s in scenarios_brut if s.risque_id in risque_ids and (s.criticite or 0) >= 8]

    evals_has = (await db.scalars(select(EvaluationHas))).all()
    has_par_si: dict[int, list] = {}
    for e in evals_has:
        has_par_si.setdefault(e.si_id, []).append(e)

    from app.services.conformite_service import jointure_evaluations

    lignes_conf = (await db.execute(jointure_evaluations().where(ReferentielConformite.code == "NIS2"))).all()
    nis2_par_si: dict[int, list] = {}
    for ev, _ex, _code in lignes_conf:
        nis2_par_si.setdefault(ev.si_id, []).append(ev)

    nb_documents = await db.scalar(select(func.count(Document.id)))

    # Historisation KPI : enregistre (ou met à jour) l'instantané du jour sans
    # jamais casser l'affichage du tableau de bord en cas d'erreur.
    try:
        from app.services.pilotage_service import collecter_kpis, enregistrer_instantane

        await enregistrer_instantane(db, await collecter_kpis(db, perimetre))
    except Exception:  # pragma: no cover - l'auto-capture ne doit pas bloquer le dashboard
        pass

    return {
        "projets": {
            "total": len(projets),
            "en_retard": sum(1 for p in projets if p.statut == "en_retard"),
            "en_cours": sum(1 for p in projets if p.statut == "en_cours"),
            "avancement_moyen": round(sum(p.avancement for p in projets) / len(projets), 1) if projets else 0,
            "budget_prevu_total": round(sum(p.budget_prevu for p in projets), 2),
        },
        "actions": {
            "ouvertes": len(actions_ouvertes),
            "en_retard": len(actions_en_retard),
            "critiques": sum(1 for a in actions_ouvertes if a.priorite == "critique"),
            "par_origine": {o: sum(1 for a in actions_ouvertes if a.origine == o) for o in {a.origine for a in actions_ouvertes}},
            "par_etat": {e: sum(1 for a in actions_ouvertes if a.etat == e) for e in {a.etat for a in actions_ouvertes}},
        },
        "risques": {
            "total": len(risque_ids),
            "critiques": len(risques_critiques),
            "majeurs": sum(1 for s in risques_critiques if (s.criticite or 0) >= 12),
        },
        "conformite_has": [
            {"si_id": si_id, "taux": taux_conformite([e.statut for e in evals])}
            for si_id, evals in has_par_si.items()
        ],
        "conformite_nis2": [
            {
                "si_id": si_id,
                "taux": taux_conformite([e.statut for e in evals]),
                "maturite": taux_maturite([e.maturite for e in evals]),
            }
            for si_id, evals in nis2_par_si.items()
        ],
        "ged": {"documents": nb_documents or 0},
        "audits": {
            "en_cours": len((await db.scalars(select(Audit).where(Audit.statut == "en_cours"))).all()),
        },
    }


@router.get("/direction")
async def dashboard_direction(db: DbDep, user: UserDep):
    data = await dashboard_global(db, user)
    return {
        "kpis": [
            {"nom": "Projets actifs", "valeur": data["projets"]["en_cours"]},
            {"nom": "Projets en retard", "valeur": data["projets"]["en_retard"]},
            {"nom": "Actions ouvertes", "valeur": data["actions"]["ouvertes"]},
            {"nom": "Actions en retard", "valeur": data["actions"]["en_retard"]},
            {"nom": "Risques critiques", "valeur": data["risques"]["critiques"]},
            {"nom": "Documents GED", "valeur": data["ged"]["documents"]},
        ],
        "conformite_has": data["conformite_has"],
        "conformite_nis2": data["conformite_nis2"],
        "avancement_projets_moyen": data["projets"]["avancement_moyen"],
    }
