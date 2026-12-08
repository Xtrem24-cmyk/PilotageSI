"""Endpoints RGPD : AIPD, autorisations spécifiques (workflow), chartes."""
from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import func, select, update, text as sql_text

from app.core.deps import DbDep, UserDep, require_roles
from app.core.config import settings
from app.models.ged import CategorieGed, Document, DocumentVersion
from app.models.rgpd import (
    Aipd, AipdMesure, AipdRisque, CATALOGUE_MESURES_AIPD, Autorisation, AutorisationEtape, Charte, CharteAcceptation,
)
from app.models.si import Utilisateur
from app.schemas.ged import DocumentRead
from app.schemas.rgpd import (
    AipdCreate, AipdRead, AipdRisqueCreate, AipdRisqueRead, AipdRisqueUpdate, AipdUpdate,
    AutorisationCreate, AutorisationEtapeRead, AutorisationRead, AutorisationUpdate, CharteAcceptationRead,
    AipdMesureCreate, AipdMesureRead, AipdMesureUpdate,
    CharteCreate, CharteRead, CharteUpdate, EtapeTraitementIn, LiaisonDocumentsIn, RevoquerIn,
)
from app.services.si_service import filtre_si, get_si_ids, log_audit, set_si_ids

router = APIRouter(
    prefix="/rgpd", tags=["rgpd"],
    dependencies=[Depends(require_roles("dsi", "rssi", "direction", "auditeur", "utilisateur"))],
)


# ---------------------------------------------------------------- helpers

async def _utilisateur_nom(db, utilisateur_id: int | None) -> str | None:
    if utilisateur_id is None:
        return None
    u = await db.get(Utilisateur, utilisateur_id)
    return u.nom_complet if u else None


async def _aipd_read(db, aipd: Aipd) -> AipdRead:
    data = AipdRead.model_validate(aipd, from_attributes=True)
    data.responsable_nom = await _utilisateur_nom(db, aipd.responsable_id)
    data.nb_risques = len(aipd.risques)
    data.criticite_max = max((r.criticite for r in aipd.risques), default=0)
    if aipd.document_id:
        doc = await db.get(Document, aipd.document_id)
        data.document_titre = doc.titre if doc else None
    data.si_ids = await get_si_ids(db, "aipd", aipd.id)
    return data


async def _autorisation_read(db, autorisation: Autorisation) -> AutorisationRead:
    data = AutorisationRead.model_validate(autorisation, from_attributes=True)
    data.demandeur_nom = await _utilisateur_nom(db, autorisation.demandeur_id)
    etapes = []
    for etape in autorisation.etapes:
        ed = AutorisationEtapeRead.model_validate(etape, from_attributes=True)
        ed.valideur_nom = await _utilisateur_nom(db, etape.valideur_id)
        etapes.append(ed)
    data.etapes = etapes
    data.si_ids = await get_si_ids(db, "autorisation", autorisation.id)
    return data


async def _charte_read(db, charte: Charte) -> CharteRead:
    data = CharteRead.model_validate(charte, from_attributes=True)
    data.nb_acceptations = len(charte.acceptations)
    if charte.document_id:
        doc = await db.get(Document, charte.document_id)
        data.document_titre = doc.titre if doc else None
    data.si_ids = await get_si_ids(db, "charte", charte.id)
    return data


async def _vers_ged(db, categorie_code: str, titre: str, description: str | None,
                    contenu: bytes, nom_original: str, mime_type: str | None,
                    user_id: int, objet_type: str, objet_id: int, commentaire: str) -> Document:
    """Dépose un fichier dans la GED (chiffré, versionné, indexé FTS) et le rattache à l'objet."""
    import hashlib
    import uuid
    from pathlib import Path

    from app.services.chiffrement import chiffrer

    extension = Path(nom_original).suffix.lower().lstrip(".")
    if extension not in settings.allowed_extension_list:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Extension non autorisée : .{extension}")
    if len(contenu) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"Fichier trop volumineux (max {settings.max_upload_mb} Mo)")

    categorie = (await db.scalars(select(CategorieGed).where(CategorieGed.code == categorie_code))).first()
    doc = Document(
        titre=titre, description=description, categorie_id=categorie.id if categorie else None,
        statut="brouillon", version_courante=1, createur_id=user_id,
    )
    db.add(doc)
    await db.flush()

    nom_fichier = f"{uuid.uuid4().hex}.{extension}"
    dossier = settings.storage_dir / "documents"
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / nom_fichier).write_bytes(chiffrer(contenu))
    db.add(DocumentVersion(
        document_id=doc.id, numero=1, nom_fichier=nom_fichier, nom_original=nom_original,
        taille_octets=len(contenu), sha256=hashlib.sha256(contenu).hexdigest(),
        mime_type=mime_type, auteur_id=user_id, commentaire=commentaire,
    ))
    await db.flush()
    await db.execute(sql_text("DELETE FROM document_fts WHERE rowid = :rid"), {"rid": doc.id})
    await db.execute(sql_text(
        "INSERT INTO document_fts(rowid, titre, description, nom_original, contenu_extrait) "
        "VALUES (:rid, :titre, :description, :nom_original, '')"
    ), {"rid": doc.id, "titre": doc.titre, "description": doc.description or "", "nom_original": nom_original})

    # Le document hérite du périmètre SI de l'objet d'origine
    si_ids = await get_si_ids(db, objet_type, objet_id)
    await set_si_ids(db, "document", doc.id, si_ids)
    return doc


# ---------------------------------------------------------------- AIPD

@router.get("/aipds", response_model=list[AipdRead])
async def liste_aipds(db: DbDep, user: UserDep, si_id: int | None = None, statut: str | None = None):
    query = select(Aipd).order_by(Aipd.maj_le.desc())
    query = filtre_si(query, "aipd", [], Aipd.id)
    aipds = (await db.scalars(query)).all()
    if si_id:
        from app.models.si import RattachementSI

        ids = set((await db.scalars(
            select(RattachementSI.objet_id).where(RattachementSI.objet_type == "aipd", RattachementSI.si_id == si_id)
        )).all())
        aipds = [a for a in aipds if a.id in ids]
    if statut:
        aipds = [a for a in aipds if a.statut == statut]
    return [await _aipd_read(db, a) for a in aipds]


@router.post("/aipds", response_model=AipdRead, status_code=201)
async def creer_aipd(payload: AipdCreate, db: DbDep, user: UserDep):
    donnees = payload.model_dump()
    si_ids = donnees.pop("si_ids")
    aipd = Aipd(**donnees)
    db.add(aipd)
    await db.flush()
    await db.refresh(aipd, ["risques"])
    await set_si_ids(db, "aipd", aipd.id, si_ids)
    await log_audit(db, user.id, "CREATE", "aipd", aipd.id, {"titre": aipd.titre}, None)
    return await _aipd_read(db, aipd)


@router.get("/aipds/{aipd_id}", response_model=AipdRead)
async def detail_aipd(aipd_id: int, db: DbDep):
    aipd = await db.get(Aipd, aipd_id)
    if not aipd:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "AIPD introuvable")
    return await _aipd_read(db, aipd)


@router.patch("/aipds/{aipd_id}", response_model=AipdRead)
async def modifier_aipd(aipd_id: int, payload: AipdUpdate, db: DbDep, user: UserDep):
    aipd = await db.get(Aipd, aipd_id)
    if not aipd:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "AIPD introuvable")
    donnees = payload.model_dump(exclude_unset=True)
    si_ids = donnees.pop("si_ids", None)
    for champ, valeur in donnees.items():
        setattr(aipd, champ, valeur)
    if si_ids is not None:
        await set_si_ids(db, "aipd", aipd.id, si_ids)
    await log_audit(db, user.id, "UPDATE", "aipd", aipd.id, None, None)
    return await _aipd_read(db, aipd)


@router.delete("/aipds/{aipd_id}", status_code=204)
async def supprimer_aipd(aipd_id: int, db: DbDep, user: UserDep):
    aipd = await db.get(Aipd, aipd_id)
    if not aipd:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "AIPD introuvable")
    await set_si_ids(db, "aipd", aipd.id, [])
    # Les pièces jointes restent dans la GED (catégorie RGPD), on les détache simplement
    await db.execute(update(Document).where(Document.aipd_id == aipd_id).values(aipd_id=None))
    await db.delete(aipd)
    await log_audit(db, user.id, "DELETE", "aipd", aipd_id, {"titre": aipd.titre}, None)


@router.get("/aipds/{aipd_id}/risques", response_model=list[AipdRisqueRead])
async def liste_risques_aipd(aipd_id: int, db: DbDep):
    """Risques analysés dans une AIPD (sans cet endpoint, le catch-all SPA
    renvoyait l'index.html en 200 et le frontend recevait un Blob au lieu d'une liste)."""
    aipd = await db.get(Aipd, aipd_id)
    if not aipd:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "AIPD introuvable")
    risques = (await db.scalars(
        select(AipdRisque).where(AipdRisque.aipd_id == aipd_id).order_by(AipdRisque.id)
    )).all()
    return [AipdRisqueRead.model_validate(r, from_attributes=True) for r in risques]


@router.post("/aipds/{aipd_id}/risques", response_model=AipdRisqueRead, status_code=201)
async def ajouter_risque_aipd(aipd_id: int, payload: AipdRisqueCreate, db: DbDep, user: UserDep):
    aipd = await db.get(Aipd, aipd_id)
    if not aipd:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "AIPD introuvable")
    risque = AipdRisque(aipd_id=aipd_id, **payload.model_dump())
    db.add(risque)
    await db.flush()
    await log_audit(db, user.id, "CREATE", "aipd_risque", risque.id, {"aipd_id": aipd_id}, None)
    return AipdRisqueRead.model_validate(risque, from_attributes=True)


@router.patch("/aipds/{aipd_id}/risques/{risque_id}", response_model=AipdRisqueRead)
async def modifier_risque_aipd(aipd_id: int, risque_id: int, payload: AipdRisqueUpdate, db: DbDep, user: UserDep):
    risque = await db.get(AipdRisque, risque_id)
    if not risque or risque.aipd_id != aipd_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Risque introuvable")
    for champ, valeur in payload.model_dump(exclude_unset=True).items():
        setattr(risque, champ, valeur)
    await log_audit(db, user.id, "UPDATE", "aipd_risque", risque.id, None, None)
    return AipdRisqueRead.model_validate(risque, from_attributes=True)


@router.delete("/aipds/{aipd_id}/risques/{risque_id}", status_code=204)
async def supprimer_risque_aipd(aipd_id: int, risque_id: int, db: DbDep, user: UserDep):
    risque = await db.get(AipdRisque, risque_id)
    if not risque or risque.aipd_id != aipd_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Risque introuvable")
    await db.delete(risque)
    await log_audit(db, user.id, "DELETE", "aipd_risque", risque_id, {"aipd_id": aipd_id}, None)


@router.get("/aipds/{aipd_id}/documents", response_model=list[DocumentRead])
async def documents_aipd(aipd_id: int, db: DbDep):
    """Documents GED rattachés à l'AIPD (analyse, avis DPO, rapport final…)."""
    aipd = await db.get(Aipd, aipd_id)
    if not aipd:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "AIPD introuvable")
    result = await db.execute(select(Document).where(Document.aipd_id == aipd_id).order_by(Document.maj_le.desc()))
    documents = []
    for doc in result.scalars():
        data = DocumentRead.model_validate(doc, from_attributes=True)
        data.si_ids = await get_si_ids(db, "document", doc.id)
        documents.append(data)
    return documents


@router.post("/aipds/{aipd_id}/documents", response_model=DocumentRead, status_code=201)
async def joindre_document_aipd(
    aipd_id: int, fichier: UploadFile = File(...), libelle: str | None = None,
    *, db: DbDep, user: UserDep,
):
    """Pièce jointe de l'AIPD : intégrée automatiquement à la GED (catégorie RGPD)."""
    aipd = await db.get(Aipd, aipd_id)
    if not aipd:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "AIPD introuvable")
    contenu = await fichier.read()
    nom_original = fichier.filename or "document"
    doc = await _vers_ged(
        db, "RGPD", libelle or nom_original, f"Pièce jointe de l'AIPD « {aipd.titre} »",
        contenu, nom_original, fichier.content_type, user.id, "aipd", aipd_id,
        "Ajout depuis l'AIPD",
    )
    doc.aipd_id = aipd_id
    await db.flush()
    await log_audit(db, user.id, "CREATE", "document_aipd", doc.id, {"aipd_id": aipd_id, "fichier": nom_original}, None)
    data = DocumentRead.model_validate(doc, from_attributes=True)
    data.si_ids = await get_si_ids(db, "document", doc.id)
    return data


@router.post("/aipds/{aipd_id}/documents/lier", response_model=list[DocumentRead])
async def lier_documents_aipd(aipd_id: int, payload: LiaisonDocumentsIn, *, db: DbDep, user: UserDep):
    """Rattache des documents GED existants à l'AIPD (analyse, avis DPO, registre…)."""
    aipd = await db.get(Aipd, aipd_id)
    if not aipd:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "AIPD introuvable")
    lies = []
    for document_id in payload.document_ids:
        doc = await db.get(Document, document_id)
        if not doc:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"Document {document_id} introuvable")
        doc.aipd_id = aipd_id
        lies.append(doc.id)
        await log_audit(db, user.id, "UPDATE", "document_aipd", doc.id, {"aipd_id": aipd_id, "lie": True}, None)
    await db.flush()
    result = await db.execute(select(Document).where(Document.aipd_id == aipd_id).order_by(Document.maj_le.desc()))
    documents = []
    for doc in result.scalars():
        data = DocumentRead.model_validate(doc, from_attributes=True)
        data.si_ids = await get_si_ids(db, "document", doc.id)
        documents.append(data)
    return documents


@router.get("/aipds/{aipd_id}/mesures", response_model=list[AipdMesureRead])
async def liste_mesures_aipd(aipd_id: int, db: DbDep):
    """Mesures de protection de l'AIPD."""
    aipd = await db.get(Aipd, aipd_id)
    if not aipd:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "AIPD introuvable")
    mesures = (await db.scalars(
        select(AipdMesure).where(AipdMesure.aipd_id == aipd_id).order_by(AipdMesure.id)
    )).all()
    return [AipdMesureRead.model_validate(m, from_attributes=True) for m in mesures]


@router.get("/mesures/catalogue")
async def catalogue_mesures(db: DbDep):
    """Catalogue des mesures standards (CNIL / ANSSI) proposées à la sélection."""
    return {"mesures": list(CATALOGUE_MESURES_AIPD)}


@router.post("/aipds/{aipd_id}/mesures", response_model=AipdMesureRead, status_code=201)
async def ajouter_mesure_aipd(aipd_id: int, payload: AipdMesureCreate, db: DbDep, user: UserDep):
    aipd = await db.get(Aipd, aipd_id)
    if not aipd:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "AIPD introuvable")
    mesure = AipdMesure(aipd_id=aipd_id, **payload.model_dump())
    db.add(mesure)
    await db.flush()
    await log_audit(db, user.id, "CREATE", "aipd_mesure", mesure.id, {"libelle": mesure.libelle, "aipd_id": aipd_id}, None)
    return AipdMesureRead.model_validate(mesure, from_attributes=True)


@router.patch("/mesures/{mesure_id}", response_model=AipdMesureRead)
async def modifier_mesure(mesure_id: int, payload: AipdMesureUpdate, db: DbDep, user: UserDep):
    mesure = await db.get(AipdMesure, mesure_id)
    if not mesure:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mesure introuvable")
    for champ, valeur in payload.model_dump(exclude_unset=True).items():
        setattr(mesure, champ, valeur)
    await log_audit(db, user.id, "UPDATE", "aipd_mesure", mesure_id, None, None)
    return AipdMesureRead.model_validate(mesure, from_attributes=True)


@router.delete("/mesures/{mesure_id}", status_code=204)
async def supprimer_mesure(mesure_id: int, db: DbDep, user: UserDep):
    mesure = await db.get(AipdMesure, mesure_id)
    if not mesure:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mesure introuvable")
    await db.delete(mesure)
    await log_audit(db, user.id, "DELETE", "aipd_mesure", mesure_id, {"libelle": mesure.libelle}, None)


# ---------------------------------------------------------------- Autorisations

@router.get("/autorisations", response_model=list[AutorisationRead])
async def liste_autorisations(db: DbDep, user: UserDep, si_id: int | None = None, statut: str | None = None, type_autorisation: str | None = None):
    query = select(Autorisation).order_by(Autorisation.maj_le.desc())
    query = filtre_si(query, "autorisation", [], Autorisation.id)
    autorisations = (await db.scalars(query)).all()
    if si_id:
        from app.models.si import RattachementSI

        ids = set((await db.scalars(
            select(RattachementSI.objet_id).where(RattachementSI.objet_type == "autorisation", RattachementSI.si_id == si_id)
        )).all())
        autorisations = [a for a in autorisations if a.id in ids]
    if statut:
        autorisations = [a for a in autorisations if a.statut == statut]
    if type_autorisation:
        autorisations = [a for a in autorisations if a.type == type_autorisation]
    return [await _autorisation_read(db, a) for a in autorisations]


@router.post("/autorisations", response_model=AutorisationRead, status_code=201)
async def creer_autorisation(payload: AutorisationCreate, db: DbDep, user: UserDep):
    donnees = payload.model_dump()
    si_ids = donnees.pop("si_ids")
    noms_etapes = donnees.pop("etapes")
    autorisation = Autorisation(demandeur_id=user.id, **donnees)
    db.add(autorisation)
    await db.flush()
    for ordre, nom in enumerate(noms_etapes, start=1):
        nom_propre = (nom or "").strip()
        if nom_propre:
            db.add(AutorisationEtape(autorisation_id=autorisation.id, ordre=ordre, nom=nom_propre[:200]))
    await db.flush()
    await db.refresh(autorisation, ["etapes"])
    await set_si_ids(db, "autorisation", autorisation.id, si_ids)
    await log_audit(db, user.id, "CREATE", "autorisation", autorisation.id, {"titre": autorisation.titre, "type": autorisation.type}, None)
    return await _autorisation_read(db, autorisation)


@router.get("/autorisations/{autorisation_id}", response_model=AutorisationRead)
async def detail_autorisation(autorisation_id: int, db: DbDep):
    autorisation = await db.get(Autorisation, autorisation_id)
    if not autorisation:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Autorisation introuvable")
    return await _autorisation_read(db, autorisation)


@router.patch("/autorisations/{autorisation_id}", response_model=AutorisationRead)
async def modifier_autorisation(autorisation_id: int, payload: AutorisationUpdate, db: DbDep, user: UserDep):
    autorisation = await db.get(Autorisation, autorisation_id)
    if not autorisation:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Autorisation introuvable")
    if autorisation.statut not in ("brouillon",):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Seule une autorisation en brouillon est modifiable")
    donnees = payload.model_dump(exclude_unset=True)
    si_ids = donnees.pop("si_ids", None)
    for champ, valeur in donnees.items():
        setattr(autorisation, champ, valeur)
    if si_ids is not None:
        await set_si_ids(db, "autorisation", autorisation.id, si_ids)
    await log_audit(db, user.id, "UPDATE", "autorisation", autorisation.id, None, None)
    return await _autorisation_read(db, autorisation)


@router.delete("/autorisations/{autorisation_id}", status_code=204)
async def supprimer_autorisation(autorisation_id: int, db: DbDep, user: UserDep):
    autorisation = await db.get(Autorisation, autorisation_id)
    if not autorisation:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Autorisation introuvable")
    if autorisation.statut not in ("brouillon", "refusee"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Seule une autorisation en brouillon ou refusée est supprimable — utilisez « révoquer »")
    await set_si_ids(db, "autorisation", autorisation.id, [])
    await db.delete(autorisation)
    await log_audit(db, user.id, "DELETE", "autorisation", autorisation_id, {"titre": autorisation.titre}, None)


@router.post("/autorisations/{autorisation_id}/soumettre", response_model=AutorisationRead)
async def soumettre_autorisation(autorisation_id: int, db: DbDep, user: UserDep):
    """Passe l'autorisation du brouillon au workflow de validation."""
    autorisation = await db.get(Autorisation, autorisation_id)
    if not autorisation:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Autorisation introuvable")
    if autorisation.statut != "brouillon":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Seule une autorisation en brouillon peut être soumise")
    if not autorisation.etapes:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Aucune étape de validation : ajoutez-en au moins une")
    autorisation.statut = "soumise"
    await log_audit(db, user.id, "SOUMETTRE", "autorisation", autorisation.id, None, None)
    return await _autorisation_read(db, autorisation)


@router.post("/autorisations/etapes/{etape_id}/traiter", response_model=AutorisationRead)
async def traiter_etape(etape_id: int, payload: EtapeTraitementIn, db: DbDep, user: UserDep):
    """Valide ou refuse l'étape en cours ; l'autorisation passe « validée » quand toutes les étapes le sont."""
    etape = await db.get(AutorisationEtape, etape_id)
    if not etape:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Étape introuvable")
    autorisation = await db.get(Autorisation, etape.autorisation_id)
    if not autorisation or autorisation.statut != "soumise":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "L'autorisation n'est pas en cours de validation")
    if etape.statut != "en_attente":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Étape déjà traitée")
    etape.statut = payload.decision
    etape.valideur_id = user.id
    etape.commentaire = payload.commentaire
    etape.traite_le = datetime.now(UTC)
    if payload.decision == "refuse":
        autorisation.statut = "refusee"
        autorisation.valideur_id = user.id
        autorisation.commentaire_decision = payload.commentaire
        autorisation.date_decision = datetime.now(UTC)
    elif all(e.statut == "valide" for e in autorisation.etapes):
        autorisation.statut = "validee"
        autorisation.valideur_id = user.id
        autorisation.date_decision = datetime.now(UTC)
    await log_audit(db, user.id, payload.decision.upper(), "autorisation_etape", etape.id, {"autorisation_id": autorisation.id}, None)
    return await _autorisation_read(db, autorisation)


@router.post("/autorisations/{autorisation_id}/revoquer", response_model=AutorisationRead)
async def revoquer_autorisation(autorisation_id: int, payload: RevoquerIn | None = None, *, db: DbDep, user: UserDep):
    """Révoque une autorisation validée (retrait d'accès, arrêt d'usage de l'IA…)."""
    autorisation = await db.get(Autorisation, autorisation_id)
    if not autorisation:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Autorisation introuvable")
    if autorisation.statut != "validee":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Seule une autorisation validée peut être révoquée")
    autorisation.statut = "revoquee"
    autorisation.date_decision = datetime.now(UTC)
    autorisation.valideur_id = user.id
    autorisation.commentaire_decision = payload.commentaire if payload else None
    await log_audit(db, user.id, "REVOQUER", "autorisation", autorisation.id, None, None)
    return await _autorisation_read(db, autorisation)


# ---------------------------------------------------------------- Chartes

@router.get("/chartes", response_model=list[CharteRead])
async def liste_chartes(db: DbDep, user: UserDep, si_id: int | None = None):
    query = select(Charte).order_by(Charte.titre, Charte.version)
    query = filtre_si(query, "charte", [], Charte.id)
    chartes = (await db.scalars(query)).all()
    if si_id:
        from app.models.si import RattachementSI

        ids = set((await db.scalars(
            select(RattachementSI.objet_id).where(RattachementSI.objet_type == "charte", RattachementSI.si_id == si_id)
        )).all())
        chartes = [c for c in chartes if c.id in ids]
    return [await _charte_read(db, c) for c in chartes]


@router.post("/chartes", response_model=CharteRead, status_code=201)
async def creer_charte(payload: CharteCreate, db: DbDep, user: UserDep):
    donnees = payload.model_dump()
    si_ids = donnees.pop("si_ids")
    charte = Charte(**donnees)
    db.add(charte)
    await db.flush()
    await db.refresh(charte, ["acceptations"])
    await set_si_ids(db, "charte", charte.id, si_ids)
    await log_audit(db, user.id, "CREATE", "charte", charte.id, {"titre": charte.titre, "version": charte.version}, None)
    return await _charte_read(db, charte)


@router.get("/chartes/{charte_id}", response_model=CharteRead)
async def detail_charte(charte_id: int, db: DbDep):
    charte = await db.get(Charte, charte_id)
    if not charte:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Charte introuvable")
    return await _charte_read(db, charte)


@router.patch("/chartes/{charte_id}", response_model=CharteRead)
async def modifier_charte(charte_id: int, payload: CharteUpdate, db: DbDep, user: UserDep):
    charte = await db.get(Charte, charte_id)
    if not charte:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Charte introuvable")
    donnees = payload.model_dump(exclude_unset=True)
    si_ids = donnees.pop("si_ids", None)
    for champ, valeur in donnees.items():
        setattr(charte, champ, valeur)
    if si_ids is not None:
        await set_si_ids(db, "charte", charte.id, si_ids)
    await log_audit(db, user.id, "UPDATE", "charte", charte.id, None, None)
    return await _charte_read(db, charte)


@router.delete("/chartes/{charte_id}", status_code=204)
async def supprimer_charte(charte_id: int, db: DbDep, user: UserDep):
    charte = await db.get(Charte, charte_id)
    if not charte:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Charte introuvable")
    await set_si_ids(db, "charte", charte.id, [])
    await db.delete(charte)
    await log_audit(db, user.id, "DELETE", "charte", charte_id, {"titre": charte.titre}, None)


@router.post("/chartes/{charte_id}/document", response_model=CharteRead)
async def joindre_document_charte(
    charte_id: int, fichier: UploadFile = File(...), *, db: DbDep, user: UserDep,
):
    """Dépose le fichier de la charte dans la GED (catégorie CHARTES)."""
    charte = await db.get(Charte, charte_id)
    if not charte:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Charte introuvable")
    contenu = await fichier.read()
    nom_original = fichier.filename or "charte"
    doc = await _vers_ged(
        db, "CHARTES", f"{charte.titre} v{charte.version}", charte.description,
        contenu, nom_original, fichier.content_type, user.id, "charte", charte_id,
        "Fichier de la charte",
    )
    charte.document_id = doc.id
    await db.flush()
    await log_audit(db, user.id, "CREATE", "document_charte", doc.id, {"charte_id": charte_id, "fichier": nom_original}, None)
    return await _charte_read(db, charte)


@router.post("/chartes/{charte_id}/accepter", response_model=CharteRead)
async def accepter_charte(charte_id: int, db: DbDep, user: UserDep):
    """L'utilisateur connecté accepte (signature électronique légère) la charte."""
    charte = await db.get(Charte, charte_id)
    if not charte:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Charte introuvable")
    existe = (await db.scalars(
        select(CharteAcceptation).where(CharteAcceptation.charte_id == charte_id, CharteAcceptation.utilisateur_id == user.id)
    )).first()
    if not existe:
        db.add(CharteAcceptation(charte_id=charte_id, utilisateur_id=user.id))
        await db.flush()
        await db.refresh(charte, ["acceptations"])
        await log_audit(db, user.id, "ACCEPTE", "charte", charte_id, {"version": charte.version}, None)
    return await _charte_read(db, charte)


@router.get("/chartes/{charte_id}/acceptations", response_model=list[CharteAcceptationRead])
async def acceptations_charte(charte_id: int, db: DbDep, user: UserDep):
    charte = await db.get(Charte, charte_id)
    if not charte:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Charte introuvable")
    lignes = (await db.scalars(
        select(CharteAcceptation).where(CharteAcceptation.charte_id == charte_id).order_by(CharteAcceptation.accepte_le)
    )).all()
    resultats = []
    for ligne in lignes:
        data = CharteAcceptationRead.model_validate(ligne, from_attributes=True)
        data.utilisateur_nom = await _utilisateur_nom(db, ligne.utilisateur_id)
        resultats.append(data)
    return resultats


@router.get("/chartes/{charte_id}/manquantes", response_model=list[dict])
async def acceptations_manquantes(charte_id: int, db: DbDep, user: UserDep):
    """Utilisateurs actifs n'ayant pas encore accepté la charte (relances)."""
    charte = await db.get(Charte, charte_id)
    if not charte:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Charte introuvable")
    acceptees = set((await db.scalars(
        select(CharteAcceptation.utilisateur_id).where(CharteAcceptation.charte_id == charte_id)
    )).all())
    utilisateurs = (await db.scalars(select(Utilisateur).where(Utilisateur.actif.is_(True)))).all()
    return [
        {"id": u.id, "email": u.email, "nom": u.nom_complet}
        for u in utilisateurs if u.id not in acceptees
    ]
