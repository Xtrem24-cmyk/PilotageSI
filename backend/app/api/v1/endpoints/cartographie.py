from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy import select

from app.core.deps import DbDep, UserDep, get_user_si_ids, require_roles
from app.models.cartographie import Application, CartographieVue, Equipement, Flux
from app.models.prestataire import ContratPrestataire, Prestataire
from app.models.si import RattachementSI
from app.schemas.cartographie import (
    AlerteContrat,
    ApplicationCreate, ApplicationRead, ApplicationUpdate,
    ContratCreate, ContratRead, ContratUpdate,
    EquipementCreate, EquipementRead, EquipementUpdate,
    FluxCreate, FluxRead, FluxUpdate,
    PrestataireCreate, PrestataireRead, PrestataireUpdate,
    VueCreate, VueRead, VueUpdate,
)
from app.services.export_service import export_pdf_pca
from app.services.plan_blanc_service import (
    _cle as cle_rapprochement,
    importer_plan_blanc as importer_plan_blanc_service,
)
from app.services.si_service import filtre_si, get_si_ids, log_audit, set_si_ids

router = APIRouter(prefix="/cartographie", tags=["cartographie"], dependencies=[Depends(require_roles("dsi", "rssi", "direction", "auditeur", "utilisateur"))])


async def _with_si(db, data, objet_type: str, objet_id: int):
    data.si_ids = await get_si_ids(db, objet_type, objet_id)
    return data


@router.get("/applications", response_model=list[ApplicationRead])
async def liste_applications(db: DbDep, user: UserDep, si_id: int | None = None):
    query = select(Application).order_by(Application.nom)
    perimetre = await get_user_si_ids(db, user)
    query = filtre_si(query, "application", perimetre, Application.id)
    elements = (await db.scalars(query)).all()
    if si_id:
        ids = set((await db.scalars(
            select(RattachementSI.objet_id).where(RattachementSI.objet_type == "application", RattachementSI.si_id == si_id)
        )).all())
        elements = [a for a in elements if a.id in ids]
    return [await _with_si(db, ApplicationRead.model_validate(a, from_attributes=True), "application", a.id) for a in elements]


@router.post("/applications", response_model=ApplicationRead, status_code=201)
async def creer_application(payload: ApplicationCreate, db: DbDep, user: UserDep):
    donnees = payload.model_dump()
    si_ids = donnees.pop("si_ids", [])
    application = Application(**donnees)
    db.add(application)
    await db.flush()
    await set_si_ids(db, "application", application.id, si_ids)
    await log_audit(db, user.id, "CREATE", "application", application.id, {"nom": application.nom}, None)
    return await _with_si(db, ApplicationRead.model_validate(application, from_attributes=True), "application", application.id)


@router.patch("/applications/{application_id}", response_model=ApplicationRead)
async def modifier_application(application_id: int, payload: ApplicationUpdate, db: DbDep, user: UserDep):
    application = await db.get(Application, application_id)
    if not application:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application introuvable")
    donnees = payload.model_dump(exclude_unset=True)
    si_ids = donnees.pop("si_ids", None)
    for champ, valeur in donnees.items():
        setattr(application, champ, valeur)
    if si_ids is not None:
        await set_si_ids(db, "application", application_id, si_ids)
    return await _with_si(db, ApplicationRead.model_validate(application, from_attributes=True), "application", application_id)


@router.delete("/applications/{application_id}", status_code=204)
async def supprimer_application(application_id: int, db: DbDep, user: UserDep):
    application = await db.get(Application, application_id)
    if application:
        await db.delete(application)
        await log_audit(db, user.id, "DELETE", "application", application_id, {"nom": application.nom}, None)


@router.get("/equipements", response_model=list[EquipementRead])
async def liste_equipements(db: DbDep, user: UserDep, type_equipement: str | None = None, si_id: int | None = None):
    query = select(Equipement).order_by(Equipement.nom)
    perimetre = await get_user_si_ids(db, user)
    query = filtre_si(query, "equipement", perimetre, Equipement.id)
    if type_equipement:
        query = query.where(Equipement.type == type_equipement)
    elements = (await db.scalars(query)).all()
    if si_id:
        ids = set((await db.scalars(
            select(RattachementSI.objet_id).where(RattachementSI.objet_type == "equipement", RattachementSI.si_id == si_id)
        )).all())
        elements = [e for e in elements if e.id in ids]
    return [await _with_si(db, EquipementRead.model_validate(e, from_attributes=True), "equipement", e.id) for e in elements]


@router.post("/equipements", response_model=EquipementRead, status_code=201)
async def creer_equipement(payload: EquipementCreate, db: DbDep, user: UserDep):
    donnees = payload.model_dump()
    si_ids = donnees.pop("si_ids", [])
    equipement = Equipement(**donnees)
    db.add(equipement)
    await db.flush()
    await set_si_ids(db, "equipement", equipement.id, si_ids)
    await log_audit(db, user.id, "CREATE", "equipement", equipement.id, {"nom": equipement.nom}, None)
    return await _with_si(db, EquipementRead.model_validate(equipement, from_attributes=True), "equipement", equipement.id)


@router.patch("/equipements/{equipement_id}", response_model=EquipementRead)
async def modifier_equipement(equipement_id: int, payload: EquipementUpdate, db: DbDep, user: UserDep):
    equipement = await db.get(Equipement, equipement_id)
    if not equipement:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Équipement introuvable")
    donnees = payload.model_dump(exclude_unset=True)
    si_ids = donnees.pop("si_ids", None)
    for champ, valeur in donnees.items():
        setattr(equipement, champ, valeur)
    if si_ids is not None:
        await set_si_ids(db, "equipement", equipement_id, si_ids)
    return await _with_si(db, EquipementRead.model_validate(equipement, from_attributes=True), "equipement", equipement_id)


@router.delete("/equipements/{equipement_id}", status_code=204)
async def supprimer_equipement(equipement_id: int, db: DbDep, user: UserDep):
    equipement = await db.get(Equipement, equipement_id)
    if equipement:
        await db.delete(equipement)
        await log_audit(db, user.id, "DELETE", "equipement", equipement_id, {"nom": equipement.nom}, None)


@router.get("/flux", response_model=list[FluxRead])
async def liste_flux(db: DbDep, user: UserDep, si_id: int | None = None):
    query = select(Flux).order_by(Flux.id)
    perimetre = await get_user_si_ids(db, user)
    query = filtre_si(query, "flux", perimetre, Flux.id)
    elements = (await db.scalars(query)).all()
    if si_id:
        ids = set((await db.scalars(
            select(RattachementSI.objet_id).where(RattachementSI.objet_type == "flux", RattachementSI.si_id == si_id)
        )).all())
        elements = [f for f in elements if f.id in ids]
    return [await _with_si(db, FluxRead.model_validate(f, from_attributes=True), "flux", f.id) for f in elements]


@router.post("/flux", response_model=FluxRead, status_code=201)
async def creer_flux(payload: FluxCreate, db: DbDep, user: UserDep):
    donnees = payload.model_dump()
    si_ids = donnees.pop("si_ids", [])
    flux = Flux(**donnees)
    db.add(flux)
    await db.flush()
    await set_si_ids(db, "flux", flux.id, si_ids)
    return await _with_si(db, FluxRead.model_validate(flux, from_attributes=True), "flux", flux.id)


@router.patch("/flux/{flux_id}", response_model=FluxRead)
async def modifier_flux(flux_id: int, payload: FluxUpdate, db: DbDep, user: UserDep):
    flux = await db.get(Flux, flux_id)
    if not flux:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Flux introuvable")
    donnees = payload.model_dump(exclude_unset=True)
    si_ids = donnees.pop("si_ids", None)
    for champ, valeur in donnees.items():
        setattr(flux, champ, valeur)
    if si_ids is not None:
        await set_si_ids(db, "flux", flux_id, si_ids)
    return await _with_si(db, FluxRead.model_validate(flux, from_attributes=True), "flux", flux_id)


@router.delete("/flux/{flux_id}", status_code=204)
async def supprimer_flux(flux_id: int, db: DbDep, user: UserDep):
    flux = await db.get(Flux, flux_id)
    if flux:
        await db.delete(flux)


@router.get("/vues/{si_id}", response_model=list[VueRead])
async def liste_vues(si_id: int, db: DbDep):
    result = await db.execute(select(CartographieVue).where(CartographieVue.si_id == si_id))
    return [VueRead.model_validate(v, from_attributes=True) for v in result.scalars()]


@router.post("/vues", response_model=VueRead, status_code=201)
async def creer_vue(payload: VueCreate, db: DbDep, user: UserDep):
    vue = CartographieVue(**payload.model_dump())
    db.add(vue)
    await db.flush()
    return VueRead.model_validate(vue, from_attributes=True)


@router.patch("/vues/{vue_id}", response_model=VueRead)
async def modifier_vue(vue_id: int, payload: VueUpdate, db: DbDep, user: UserDep):
    vue = await db.get(CartographieVue, vue_id)
    if not vue:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Vue introuvable")
    for champ, valeur in payload.model_dump(exclude_unset=True).items():
        setattr(vue, champ, valeur)
    return VueRead.model_validate(vue, from_attributes=True)


@router.delete("/vues/{vue_id}", status_code=204)
async def supprimer_vue(vue_id: int, db: DbDep, user: UserDep):
    vue = await db.get(CartographieVue, vue_id)
    if vue:
        await db.delete(vue)


# ------------------------------------------------------------------ Fournisseurs

async def _jours_restants(date_fin: str | None) -> int | None:
    if not date_fin:
        return None
    try:
        from datetime import datetime

        echeance = datetime.strptime(date_fin[:10], "%Y-%m-%d")
        return (echeance - datetime.now()).days
    except ValueError:
        return None


async def _prestataire_read(db, prestataire: Prestataire) -> PrestataireRead:
    data = PrestataireRead.model_validate(prestataire, from_attributes=True)
    data.si_ids = await get_si_ids(db, "prestataire", prestataire.id)
    data.nb_contrats = 0
    data.nb_licences = 0
    data.nb_maintenances = 0
    data.montant_annuel_total = 0.0
    data.alertes = []
    contrats = (await db.scalars(
        select(ContratPrestataire).where(ContratPrestataire.prestataire_id == prestataire.id)
    )).all()
    for contrat in contrats:
        data.montant_annuel_total += contrat.montant_annuel or 0
        if contrat.statut in ("actif", "suspendu"):
            data.nb_contrats += 1
            if contrat.type == "licence":
                data.nb_licences += 1
            elif contrat.type == "maintenance":
                data.nb_maintenances += 1
        jours = await _jours_restants(contrat.date_fin)
        if contrat.statut == "actif" and jours is not None and jours <= 90:
            data.alertes.append(
                AlerteContrat(
                    contrat_id=contrat.id, libelle=contrat.libelle, type=contrat.type,
                    date_fin=contrat.date_fin, jours_restants=jours,
                )
            )
    data.alertes.sort(key=lambda a: a.jours_restants if a.jours_restants is not None else 10**9)
    return data


ORDRE_CRITICITE = {"vitale": 4, "haute": 3, "moyenne": 2, "basse": 1}
LIBELLE_DISPONIBILITE = {
    "vitale": "4 — Critique (≤ 1 h)",
    "haute": "3 — Important (≤ 4 h)",
    "moyenne": "2 — Significatif (≤ 24 h)",
    "basse": "1 — Faible (≤ 28 j)",
}


@router.post("/importer-plan-blanc")
async def importer_plan_blanc(
    db: DbDep,
    user: UserDep,
    file: UploadFile = File(...),
    si_id: int | None = None,
):
    """Import du classeur « Plan blanc numérique — Annexe 4 » (xlsx).

    Synchronisation par upsert (aucune suppression) : les applications sont
    rapprochées par nom, les prestataires/contrats par fournisseur.
    """
    contenu = await file.read()
    if not contenu:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Fichier vide")
    si_ids = [si_id] if si_id else []
    try:
        stats = await importer_plan_blanc_service(db, user.id, contenu, si_ids)
    except HTTPException:
        raise
    except Exception as erreur:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Import impossible : fichier xlsx non reconnu ({erreur})",
        )
    return stats


@router.get("/plan-continuite")
async def plan_continuite(db: DbDep, user: UserDep):
    """PDF PCA / PCRA : applications par criticité décroissante + contacts éditeurs."""
    perimetre = await get_user_si_ids(db, user)

    query = select(Application).order_by(Application.nom)
    query = filtre_si(query, "application", perimetre, Application.id)
    applications = (await db.scalars(query)).all()

    query_p = select(Prestataire).order_by(Prestataire.nom)
    query_p = filtre_si(query_p, "prestataire", perimetre, Prestataire.id)
    prestataires = (await db.scalars(query_p)).all()

    par_cle = {cle_rapprochement(p.nom): p for p in prestataires}

    def _support(editeur: str | None) -> Prestataire | None:
        if not editeur:
            return None
        cle = cle_rapprochement(editeur)
        if cle in par_cle:
            return par_cle[cle]
        for cle_presta, prestataire in par_cle.items():
            if cle in cle_presta or cle_presta in cle:
                return prestataire
        return None

    lignes_apps = []
    for application in sorted(
        applications,
        key=lambda a: (-ORDRE_CRITICITE.get(a.criticite or "", 0), a.nom.lower()),
    ):
        support = _support(application.editeur)
        contact = ""
        if support:
            contact = " · ".join(
                valeur
                for valeur in (support.contact_tel, support.contact_email)
                if valeur
            )
        lignes_apps.append([
            application.nom,
            application.editeur or "—",
            LIBELLE_DISPONIBILITE.get(application.criticite or "", application.criticite or "—"),
            application.hebergement or "—",
            support.nom if support else "—",
            contact or "—",
        ])

    lignes_contacts = []
    for prestataire in prestataires:
        contrat = next((c for c in prestataire.contrats if c.statut == "actif"), None) \
            or (prestataire.contrats[0] if prestataire.contrats else None)
        lignes_contacts.append([
            prestataire.nom,
            contrat.libelle if contrat else "—",
            prestataire.contact_tel or "—",
            prestataire.contact_email or "—",
            (contrat.notes if contrat else None) or prestataire.notes or "—",
        ])

    sous_titre = (
        f"Édité le {date.today().strftime('%d/%m/%Y')} — "
        f"{len(lignes_apps)} application(s), {len(lignes_contacts)} éditeur(s)/fournisseur(s)"
    )
    contenu_pdf = export_pdf_pca(sous_titre, lignes_apps, lignes_contacts)
    return Response(
        content=contenu_pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="pca-pcra-plan-continuite.pdf"'},
    )


@router.get("/prestataires", response_model=list[PrestataireRead])
async def liste_prestataires(db: DbDep, user: UserDep, si_id: int | None = None, type_prestataire: str | None = None):
    query = select(Prestataire).order_by(Prestataire.nom)
    perimetre = await get_user_si_ids(db, user)
    query = filtre_si(query, "prestataire", perimetre, Prestataire.id)
    if type_prestataire:
        query = query.where(Prestataire.type == type_prestataire)
    elements = (await db.scalars(query)).all()
    if si_id:
        ids = set((await db.scalars(
            select(RattachementSI.objet_id).where(RattachementSI.objet_type == "prestataire", RattachementSI.si_id == si_id)
        )).all())
        elements = [p for p in elements if p.id in ids]
    return [await _prestataire_read(db, p) for p in elements]


@router.post("/prestataires", response_model=PrestataireRead, status_code=201)
async def creer_prestataire(payload: PrestataireCreate, db: DbDep, user: UserDep):
    donnees = payload.model_dump()
    si_ids = donnees.pop("si_ids", [])
    prestataire = Prestataire(**donnees)
    db.add(prestataire)
    await db.flush()
    await set_si_ids(db, "prestataire", prestataire.id, si_ids)
    await log_audit(db, user.id, "CREATE", "prestataire", prestataire.id, {"nom": prestataire.nom}, None)
    return await _prestataire_read(db, prestataire)


@router.get("/prestataires/{prestataire_id}", response_model=PrestataireRead)
async def detail_prestataire(prestataire_id: int, db: DbDep):
    prestataire = await db.get(Prestataire, prestataire_id)
    if not prestataire:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Prestataire introuvable")
    return await _prestataire_read(db, prestataire)


@router.patch("/prestataires/{prestataire_id}", response_model=PrestataireRead)
async def modifier_prestataire(prestataire_id: int, payload: PrestataireUpdate, db: DbDep, user: UserDep):
    prestataire = await db.get(Prestataire, prestataire_id)
    if not prestataire:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Prestataire introuvable")
    donnees = payload.model_dump(exclude_unset=True)
    si_ids = donnees.pop("si_ids", None)
    for champ, valeur in donnees.items():
        setattr(prestataire, champ, valeur)
    if si_ids is not None:
        await set_si_ids(db, "prestataire", prestataire_id, si_ids)
    await log_audit(db, user.id, "UPDATE", "prestataire", prestataire_id, None, None)
    return await _prestataire_read(db, prestataire)


@router.delete("/prestataires/{prestataire_id}", status_code=204)
async def supprimer_prestataire(prestataire_id: int, db: DbDep, user: UserDep):
    prestataire = await db.get(Prestataire, prestataire_id)
    if not prestataire:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Prestataire introuvable")
    await db.delete(prestataire)
    await log_audit(db, user.id, "DELETE", "prestataire", prestataire_id, {"nom": prestataire.nom}, None)


@router.get("/prestataires/{prestataire_id}/contrats", response_model=list[ContratRead])
async def liste_contrats(prestataire_id: int, db: DbDep):
    prestataire = await db.get(Prestataire, prestataire_id)
    if not prestataire:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Prestataire introuvable")
    contrats = (await db.scalars(
        select(ContratPrestataire).where(ContratPrestataire.prestataire_id == prestataire_id).order_by(ContratPrestataire.date_fin)
    )).all()
    reponse = []
    for c in contrats:
        data = ContratRead.model_validate(c, from_attributes=True)
        data.jours_restants = await _jours_restants(c.date_fin)
        reponse.append(data)
    return reponse


@router.post("/prestataires/{prestataire_id}/contrats", response_model=ContratRead, status_code=201)
async def creer_contrat(prestataire_id: int, payload: ContratCreate, db: DbDep, user: UserDep):
    prestataire = await db.get(Prestataire, prestataire_id)
    if not prestataire:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Prestataire introuvable")
    contrat = ContratPrestataire(prestataire_id=prestataire_id, **payload.model_dump())
    db.add(contrat)
    await db.flush()
    await log_audit(db, user.id, "CREATE", "contrat_prestataire", contrat.id, {"libelle": contrat.libelle, "prestataire": prestataire.nom}, None)
    data = ContratRead.model_validate(contrat, from_attributes=True)
    data.jours_restants = await _jours_restants(contrat.date_fin)
    return data


@router.patch("/contrats/{contrat_id}", response_model=ContratRead)
async def modifier_contrat(contrat_id: int, payload: ContratUpdate, db: DbDep, user: UserDep):
    contrat = await db.get(ContratPrestataire, contrat_id)
    if not contrat:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Contrat introuvable")
    for champ, valeur in payload.model_dump(exclude_unset=True).items():
        setattr(contrat, champ, valeur)
    await log_audit(db, user.id, "UPDATE", "contrat_prestataire", contrat_id, None, None)
    data = ContratRead.model_validate(contrat, from_attributes=True)
    data.jours_restants = await _jours_restants(contrat.date_fin)
    return data


@router.delete("/contrats/{contrat_id}", status_code=204)
async def supprimer_contrat(contrat_id: int, db: DbDep, user: UserDep):
    contrat = await db.get(ContratPrestataire, contrat_id)
    if not contrat:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Contrat introuvable")
    await db.delete(contrat)
    await log_audit(db, user.id, "DELETE", "contrat_prestataire", contrat_id, {"libelle": contrat.libelle}, None)
