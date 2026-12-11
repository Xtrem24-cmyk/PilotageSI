from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile, status
from sqlalchemy import func, or_, select

from app.core.deps import DbDep, UserDep, get_user_si_ids, require_roles
from app.models.veille import STATUTS_CVE, Cve
from app.models.si import RattachementSI
from app.schemas.veille import CveCreate, CveRead, CveUpdate, CompletionScores, ImportFluxIn, ImportResultat
from app.services.si_service import get_si_ids, log_audit, set_si_ids
from app.services.veille_service import (
    URL_FLUX_CERT_FR,
    ErreurFlux,
    enrichir_scores_async,
    extraire_cve_ids,
    parse_flux,
    telecharger_flux_async,
)

router = APIRouter(
    prefix="/cves",
    tags=["veille"],
    dependencies=[Depends(require_roles("dsi", "rssi", "direction", "auditeur", "utilisateur"))],
)


async def _cve_read(db, cve: Cve) -> CveRead:
    data = CveRead.model_validate(cve, from_attributes=True)
    data.si_ids = await get_si_ids(db, "cve", cve.id)
    return data


def _filtre_cve_si(query, ids_si: list[int], id_colonne):
    """Filtre multi-SI adapté à la veille : un bulletin **sans aucun rattachement SI**
    est considéré mutualisé (il concerne l'ensemble des établissements) et reste donc
    visible dans tous les périmètres. Les bulletins rattachés ne sont visibles que des
    SI auxquels ils sont rattachés."""
    if not ids_si:
        return query
    rattaches = (
        select(RattachementSI.objet_id)
        .where(RattachementSI.objet_type == "cve", RattachementSI.si_id.in_(ids_si))
        .scalar_subquery()
    )
    tous_rattaches = (
        select(RattachementSI.objet_id)
        .where(RattachementSI.objet_type == "cve")
        .scalar_subquery()
    )
    return query.where(or_(id_colonne.in_(rattaches), ~id_colonne.in_(tous_rattaches)))


@router.get("", response_model=list[CveRead])
async def liste_cves(
    db: DbDep, user: UserDep,
    statut: str | None = None, q: str | None = None, si_id: int | None = None,
):
    query = select(Cve).order_by(Cve.date_publication.desc(), Cve.id.desc())
    perimetre = await get_user_si_ids(db, user)
    query = _filtre_cve_si(query, perimetre, Cve.id)
    if statut:
        if statut not in STATUTS_CVE:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Statut invalide : {statut}")
        query = query.where(Cve.statut == statut)
    if q:
        motif = f"%{q.lower()}%"
        query = query.where(
            or_(
                func.lower(Cve.titre).like(motif),
                func.lower(Cve.reference).like(motif),
                func.lower(func.coalesce(Cve.cve_ids, "")).like(motif),
                func.lower(func.coalesce(Cve.description, "")).like(motif),
            )
        )
    elements = (await db.scalars(query)).all()
    if si_id:
        rattaches = set((await db.scalars(
            select(RattachementSI.objet_id).where(RattachementSI.objet_type == "cve", RattachementSI.si_id == si_id)
        )).all())
        ayant_rattachement = set((await db.scalars(
            select(RattachementSI.objet_id).where(RattachementSI.objet_type == "cve")
        )).all())
        elements = [c for c in elements if c.id in rattaches or c.id not in ayant_rattachement]
    return [await _cve_read(db, c) for c in elements]


@router.post("", response_model=CveRead, status_code=201)
async def creer_cve(payload: CveCreate, background: BackgroundTasks, db: DbDep, user: UserDep):
    donnees = payload.model_dump()
    si_ids = donnees.pop("si_ids", [])
    reference = (donnees.get("reference") or "").strip()
    if not reference:
        reference = _reference_auto(donnees["titre"], donnees.get("cve_ids"))
    existant = await db.scalar(select(Cve).where(Cve.reference == reference))
    if existant:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Un bulletin {reference} existe déjà (id {existant.id})")
    cve = Cve(**{**donnees, "reference": reference})
    db.add(cve)
    await db.flush()
    await set_si_ids(db, "cve", cve.id, si_ids)
    await log_audit(db, user.id, "CREATE", "cve", cve.id, {"reference": cve.reference}, None)
    background.add_task(enrichir_scores_async, [cve.id])
    return await _cve_read(db, cve)


def _reference_auto(titre: str, cve_ids: str | None) -> str:
    from app.services.veille_service import RE_CVE

    if cve_ids:
        premiere = cve_ids.strip().split()[0]
        if RE_CVE.fullmatch(premiere):
            return premiere
    return titre[:60]


@router.get("/{cve_id}", response_model=CveRead)
async def detail_cve(cve_id: int, db: DbDep):
    cve = await db.get(Cve, cve_id)
    if not cve:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bulletin introuvable")
    return await _cve_read(db, cve)


@router.patch("/{cve_id}", response_model=CveRead)
async def modifier_cve(cve_id: int, payload: CveUpdate, db: DbDep, user: UserDep):
    cve = await db.get(Cve, cve_id)
    if not cve:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bulletin introuvable")
    donnees = payload.model_dump(exclude_unset=True)
    si_ids = donnees.pop("si_ids", None)
    if "statut" in donnees and donnees["statut"] not in STATUTS_CVE:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Statut invalide : {donnees['statut']}")
    for champ, valeur in donnees.items():
        setattr(cve, champ, valeur)
    if si_ids is not None:
        await set_si_ids(db, "cve", cve_id, si_ids)
    await log_audit(db, user.id, "UPDATE", "cve", cve_id, {"statut": cve.statut}, None)
    return await _cve_read(db, cve)


@router.delete("/{cve_id}", status_code=204)
async def supprimer_cve(cve_id: int, db: DbDep, user: UserDep):
    cve = await db.get(Cve, cve_id)
    if not cve:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bulletin introuvable")
    await db.delete(cve)
    await log_audit(db, user.id, "DELETE", "cve", cve_id, {"reference": cve.reference}, None)


async def _importer_entrees(db, user, entrees: list[dict]) -> tuple[ImportResultat, list[int]]:
    """Insertion idempotente : les références déjà connues sont ignorées.
    Retourne le résultat et les identifiants des bulletins nouvellement créés."""
    importes = ignores = 0
    ids_crees: list[int] = []
    for entree in entrees:
        existant = await db.scalar(select(Cve).where(Cve.reference == entree["reference"]))
        if existant:
            ignores += 1
            continue
        cve_ids = " ".join(extraire_cve_ids(entree.get("titre"), entree.get("description")))
        cve = Cve(
            reference=entree["reference"],
            titre=entree["titre"],
            type_avis=entree.get("type_avis", "avis"),
            date_publication=entree.get("date_publication"),
            description=entree.get("description"),
            lien=entree.get("lien"),
            cve_ids=cve_ids or None,
            source="cert-fr",
            statut="nouvelle",
        )
        db.add(cve)
        ids_crees.append(cve.id)
        importes += 1
    await db.flush()
    await log_audit(
        db, user.id, "CREATE", "veille_import", None,
        {"importes": importes, "ignores": ignores, "total": len(entrees)}, None,
    )
    return ImportResultat(importes=importes, ignores=ignores, total=len(entrees)), ids_crees


@router.post("/importer-flux", response_model=ImportResultat)
async def importer_flux(payload: ImportFluxIn, background: BackgroundTasks, db: DbDep, user: UserDep):
    """Télécharge le flux CERT-FR (ou toute URL RSS/Atom) et crée les bulletins manquants.
    Les scores CVSS des nouveaux bulletins sont complétés en arrière-plan via l'API NVD."""
    url = (payload.url or "").strip() or URL_FLUX_CERT_FR
    try:
        contenu = await telecharger_flux_async(url)
        entrees = parse_flux(contenu)
    except ErreurFlux as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    resultat, ids_crees = await _importer_entrees(db, user, entrees)
    if ids_crees:
        background.add_task(enrichir_scores_async, ids_crees)
    return resultat


@router.post("/importer-fichier", response_model=ImportResultat)
async def importer_fichier(fichier: UploadFile, background: BackgroundTasks, db: DbDep, user: UserDep):
    """Import hors ligne : déposez le XML du flux (RSS/Atom) enregistré depuis un poste connecté.
    Les scores CVSS seront complétés dès qu'un accès réseau sera disponible
    (bouton « Compléter les scores » ou prochain import du flux)."""
    brut = await fichier.read()
    if not brut:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Fichier vide")
    try:
        entrees = parse_flux(brut)
    except ErreurFlux as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    resultat, ids_crees = await _importer_entrees(db, user, entrees)
    if ids_crees:
        background.add_task(enrichir_scores_async, ids_crees)
    return resultat


@router.post("/completer-scores", response_model=CompletionScores)
async def completer_scores(background: BackgroundTasks, db: DbDep, user: UserDep, limite: int = 50):
    """Complète en arrière-plan le score CVSS des bulletins qui n'en ont pas
    (interrogation de l'API NVD, en pause entre chaque appel pour respecter
    sa limite de débit). Les scores apparaissent au fil de l'eau dans la liste."""
    limite = max(1, min(limite, 100))
    ids = list((await db.scalars(
        select(Cve.id)
        .where(Cve.score.is_(None), Cve.cve_ids.is_not(None))
        .order_by(Cve.date_publication.desc(), Cve.id.desc())
        .limit(limite)
    )).all())
    if ids:
        background.add_task(enrichir_scores_async, ids)
    await log_audit(db, user.id, "UPDATE", "veille_scores", None, {"cibles": len(ids)}, None)
    return CompletionScores(cibles=len(ids))
