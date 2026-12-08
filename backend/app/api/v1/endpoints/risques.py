from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.core.deps import DbDep, UserDep, get_user_si_ids, require_roles
from app.models.risque import EchelleImpact, EchelleVraisemblance, LienRisqueAction, Risque, ScenarioRisque
from app.models.si import RattachementSI
from app.schemas.risque import RisqueCreate, RisqueRead, RisqueUpdate, ScenarioIn, ScenarioRead
from app.services.risque_service import niveau_criticite, recalcule_scenario
from app.services.si_service import filtre_si, get_si_ids, log_audit, set_si_ids

router = APIRouter(prefix="/risques", tags=["risques"], dependencies=[Depends(require_roles("dsi", "rssi", "direction", "auditeur", "utilisateur"))])


async def _risque_read(db, risque: Risque) -> RisqueRead:
    data = RisqueRead.model_validate(risque, from_attributes=True)
    data.si_ids = await get_si_ids(db, "risque", risque.id)
    return data


@router.get("", response_model=list[RisqueRead])
async def liste_risques(db: DbDep, user: UserDep, categorie: str | None = None):
    query = select(Risque).order_by(Risque.nom)
    perimetre = await get_user_si_ids(db, user)
    query = filtre_si(query, "risque", perimetre, Risque.id)
    if categorie:
        query = query.where(Risque.categorie == categorie)
    return [await _risque_read(db, r) for r in (await db.scalars(query)).all()]


@router.post("", response_model=RisqueRead, status_code=201)
async def creer_risque(payload: RisqueCreate, db: DbDep, user: UserDep):
    donnees = payload.model_dump()
    si_ids = donnees.pop("si_ids", [])
    risque = Risque(**donnees)
    db.add(risque)
    await db.flush()
    await set_si_ids(db, "risque", risque.id, si_ids)
    await log_audit(db, user.id, "CREATE", "risque", risque.id, {"nom": risque.nom}, None)
    return await _risque_read(db, risque)


@router.get("/echelles")
async def echelles(db: DbDep):
    impacts = (await db.scalars(select(EchelleImpact).order_by(EchelleImpact.niveau))).all()
    vraisemblances = (await db.scalars(select(EchelleVraisemblance).order_by(EchelleVraisemblance.niveau))).all()
    return {
        "impact": [{"niveau": i.niveau, "libelle": i.libelle, "description": i.description} for i in impacts],
        "vraisemblance": [{"niveau": v.niveau, "libelle": v.libelle, "description": v.description} for v in vraisemblances],
        "seuils": {"mineur": "<= 2", "modere": "3-6", "important": "8-9", "majeur": ">= 12"},
    }


@router.get("/{risque_id}", response_model=RisqueRead)
async def detail_risque(risque_id: int, db: DbDep):
    risque = await db.get(Risque, risque_id)
    if not risque:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Risque introuvable")
    return await _risque_read(db, risque)


@router.get("/{risque_id}/scenarios", response_model=list[ScenarioRead])
async def scenarios_risque(risque_id: int, db: DbDep):
    risque = await db.get(Risque, risque_id)
    if not risque:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Risque introuvable")
    scenarios = (await db.scalars(
        select(ScenarioRisque)
        .where(ScenarioRisque.risque_id == risque_id)
        .order_by(ScenarioRisque.phase, ScenarioRisque.id)
    )).all()
    return [await _scenario_read(db, s) for s in scenarios]


@router.patch("/{risque_id}", response_model=RisqueRead)
async def modifier_risque(risque_id: int, payload: RisqueUpdate, db: DbDep, user: UserDep):
    risque = await db.get(Risque, risque_id)
    if not risque:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Risque introuvable")
    donnees = payload.model_dump(exclude_unset=True)
    si_ids = donnees.pop("si_ids", None)
    for champ, valeur in donnees.items():
        setattr(risque, champ, valeur)
    if si_ids is not None:
        await set_si_ids(db, "risque", risque.id, si_ids)
    await log_audit(db, user.id, "UPDATE", "risque", risque.id, None, None)
    return await _risque_read(db, risque)


@router.delete("/{risque_id}", status_code=204)
async def supprimer_risque(risque_id: int, db: DbDep, user: UserDep):
    risque = await db.get(Risque, risque_id)
    if not risque:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Risque introuvable")
    await db.delete(risque)
    await log_audit(db, user.id, "DELETE", "risque", risque_id, {"nom": risque.nom}, None)


async def _scenario_read(db, scenario: ScenarioRisque) -> ScenarioRead:
    data = ScenarioRead.model_validate(scenario, from_attributes=True)
    liens = (await db.scalars(select(LienRisqueAction).where(LienRisqueAction.scenario_id == scenario.id))).all()
    data.action_ids = [l.action_id for l in liens]
    return data


@router.post("/{risque_id}/scenarios", response_model=ScenarioRead, status_code=201)
async def creer_scenario(risque_id: int, payload: ScenarioIn, db: DbDep, user: UserDep):
    risque = await db.get(Risque, risque_id)
    if not risque:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Risque introuvable")
    donnees = payload.model_dump()
    action_ids = donnees.pop("action_ids", [])
    scenario = ScenarioRisque(risque_id=risque_id, **donnees)
    recalcule_scenario(scenario)
    db.add(scenario)
    await db.flush()
    for action_id in set(action_ids):
        db.add(LienRisqueAction(scenario_id=scenario.id, action_id=action_id))
    await log_audit(db, user.id, "CREATE", "scenario_risque", scenario.id, {"phase": scenario.phase}, None)
    return await _scenario_read(db, scenario)


@router.patch("/scenarios/{scenario_id}", response_model=ScenarioRead)
async def modifier_scenario(scenario_id: int, payload: ScenarioIn, db: DbDep, user: UserDep):
    scenario = await db.get(ScenarioRisque, scenario_id)
    if not scenario:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Scénario introuvable")
    donnees = payload.model_dump(exclude_unset=True)
    action_ids = donnees.pop("action_ids", None)
    for champ, valeur in donnees.items():
        setattr(scenario, champ, valeur)
    recalcule_scenario(scenario)
    if action_ids is not None:
        scenario.actions = [LienRisqueAction(scenario_id=scenario.id, action_id=a) for a in set(action_ids)]
    await log_audit(db, user.id, "UPDATE", "scenario_risque", scenario.id, None, None)
    return await _scenario_read(db, scenario)


@router.delete("/scenarios/{scenario_id}", status_code=204)
async def supprimer_scenario(scenario_id: int, db: DbDep, user: UserDep):
    scenario = await db.get(ScenarioRisque, scenario_id)
    if not scenario:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Scénario introuvable")
    await db.delete(scenario)
    await log_audit(db, user.id, "DELETE", "scenario_risque", scenario_id, None, None)


@router.get("/registre/heatmap")
async def heatmap(db: DbDep, user: UserDep, si_id: int | None = None):
    from app.services.risque_service import heatmap_data

    query = select(ScenarioRisque).where(ScenarioRisque.phase == "brut")
    scenarios = (await db.scalars(query)).all()
    if si_id:
        risque_ids = set((await db.scalars(
            select(RattachementSI.objet_id).where(RattachementSI.objet_type == "risque", RattachementSI.si_id == si_id)
        )).all())
        scenarios = [s for s in scenarios if s.risque_id in risque_ids]
    elif perimetre := await get_user_si_ids(db, user):
        risque_ids = set((await db.scalars(
            select(RattachementSI.objet_id).where(RattachementSI.objet_type == "risque", RattachementSI.si_id.in_(perimetre))
        )).all())
        scenarios = [s for s in scenarios if s.risque_id in risque_ids]
    return await heatmap_data(db, list(scenarios))


@router.get("/registre/critiques")
async def risques_critiques(db: DbDep, user: UserDep, seuil: int = 8):
    query = select(ScenarioRisque).where(ScenarioRisque.phase == "brut", ScenarioRisque.criticite >= seuil)
    scenarios = (await db.scalars(query)).all()
    reponse = []
    for s in scenarios:
        risque = await db.get(Risque, s.risque_id)
        reponse.append({
            "scenario_id": s.id,
            "risque_id": s.risque_id,
            "risque_nom": risque.nom if risque else None,
            "categorie": risque.categorie if risque else None,
            "libelle": s.libelle,
            "impact": s.impact,
            "vraisemblance": s.vraisemblance,
            "criticite": s.criticite,
            "niveau": niveau_criticite(s.criticite),
            "traitement": s.traitement,
        })
    return sorted(reponse, key=lambda r: -(r["criticite"] or 0))
