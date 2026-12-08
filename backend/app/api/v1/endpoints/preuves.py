from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import select

from app.core.config import settings
from app.core.deps import DbDep, UserDep, get_user_si_ids, require_roles
from app.models.ged import CategorieGed, Document, DocumentVersion
from app.models.preuve import Preuve, PreuveLien, TYPES_OBJET_PREUVE
from app.schemas.preuve import LienIn, PreuveCreate, PreuveRead, PreuveUpdate
from app.services.si_service import filtre_si, get_si_ids, log_audit, set_si_ids

router = APIRouter(prefix="/preuves", tags=["preuves"], dependencies=[Depends(require_roles("dsi", "rssi", "direction", "auditeur", "utilisateur"))])


async def _preuve_read(db, preuve: Preuve) -> PreuveRead:
    data = PreuveRead.model_validate(preuve, from_attributes=True)
    data.si_ids = await get_si_ids(db, "preuve", preuve.id)
    if preuve.document_id:
        document = await db.get(Document, preuve.document_id)
        if document:
            data.document_titre = document.titre
    premier_lien = (await db.scalars(
        select(PreuveLien).where(PreuveLien.preuve_id == preuve.id).limit(1)
    )).first()
    data.origine = premier_lien.objet_type if premier_lien else None
    return data


async def _vers_ged(db, preuve: Preuve, nom_original: str, contenu: bytes, user_id: int, description: str | None) -> None:
    """Intègre le fichier de la preuve dans la GED (catégorie PREUVES, chiffré, versionné, indexé)."""
    import hashlib
    import uuid
    from pathlib import Path

    from sqlalchemy import text as sql_text

    from app.core.config import settings
    from app.services.chiffrement import chiffrer

    extension = Path(nom_original).suffix.lower().lstrip(".")
    if extension not in settings.allowed_extension_list:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Extension non autorisée : .{extension}")
    if len(contenu) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"Fichier trop volumineux (max {settings.max_upload_mb} Mo)")

    categorie = (await db.scalars(select(CategorieGed).where(CategorieGed.code == "PREUVES"))).first()
    document = Document(
        titre=preuve.nom,
        description=description or preuve.description,
        categorie_id=categorie.id if categorie else None,
        statut="brouillon",
        version_courante=1,
        createur_id=user_id,
    )
    db.add(document)
    await db.flush()

    nom_fichier = f"{uuid.uuid4().hex}.{extension}"
    dossier = settings.storage_dir / "documents"
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / nom_fichier).write_bytes(chiffrer(contenu))
    version = DocumentVersion(
        document_id=document.id, numero=1, nom_fichier=nom_fichier, nom_original=nom_original,
        taille_octets=len(contenu), sha256=hashlib.sha256(contenu).hexdigest(),
        mime_type=None, auteur_id=user_id, commentaire="Ajouté depuis une preuve",
    )
    db.add(version)
    await db.flush()
    await db.execute(sql_text("DELETE FROM document_fts WHERE rowid = :rid"), {"rid": document.id})
    await db.execute(
        sql_text(
            "INSERT INTO document_fts(rowid, titre, description, nom_original, contenu_extrait) "
            "VALUES (:rid, :titre, :description, :nom_original, '')"
        ),
        {"rid": document.id, "titre": document.titre, "description": document.description or "", "nom_original": nom_original},
    )
    preuve.document_id = document.id


@router.get("", response_model=list[PreuveRead])
async def liste_preuves(
    db: DbDep, user: UserDep,
    objet_type: str | None = None, objet_id: int | None = None,
):
    if objet_type:
        if objet_type not in TYPES_OBJET_PREUVE:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Type d'objet invalide : {objet_type}")
        ids = set((await db.scalars(
            select(PreuveLien.preuve_id).where(PreuveLien.objet_type == objet_type, PreuveLien.objet_id == objet_id)
        )).all())
        if not ids:
            return []
        query = select(Preuve).where(Preuve.id.in_(ids)).order_by(Preuve.nom)
    else:
        query = select(Preuve).order_by(Preuve.nom)
    perimetre = await get_user_si_ids(db, user)
    query = filtre_si(query, "preuve", perimetre, Preuve.id)
    return [await _preuve_read(db, p) for p in (await db.scalars(query)).all()]


@router.post("", response_model=PreuveRead, status_code=201)
async def creer_preuve(
    db: DbDep, user: UserDep,
    nom: str = Query(max_length=300),
    description: str | None = None,
    date_obtention: str | None = None,
    version: str | None = None,
    objet_type: str | None = None,
    objet_id: int | None = None,
    fichier: UploadFile | None = File(default=None),
):
    if objet_type and objet_type not in TYPES_OBJET_PREUVE:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Type d'objet invalide : {objet_type}")
    nom_fichier, sha = None, None
    if fichier:
        contenu = await fichier.read()
        extension = Path(fichier.filename or "").suffix.lower().lstrip(".")
        if extension not in settings.allowed_extension_list:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Extension non autorisée : .{extension}")
        if len(contenu) > settings.max_upload_mb * 1024 * 1024:
            raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"Fichier trop volumineux (max {settings.max_upload_mb} Mo)")
        nom_fichier = f"{uuid.uuid4().hex}.{extension}"
        dossier = settings.storage_dir / "preuves"
        dossier.mkdir(parents=True, exist_ok=True)
        from app.services.chiffrement import chiffrer

        (dossier / nom_fichier).write_bytes(chiffrer(contenu))
        sha = hashlib.sha256(contenu).hexdigest()
    preuve = Preuve(
        nom=nom, description=description, date_obtention=date_obtention, version=version,
        nom_fichier=nom_fichier, sha256=sha, cree_par_id=user.id,
    )
    db.add(preuve)
    await db.flush()
    if fichier:
        # Intégration automatique à la GED (document catégorie PREUVES, chiffré, versionné)
        await _vers_ged(db, preuve, fichier.filename or "document", contenu, user.id, None)
    if objet_type and objet_id:
        db.add(PreuveLien(preuve_id=preuve.id, objet_type=objet_type, objet_id=objet_id))
    await log_audit(db, user.id, "CREATE", "preuve", preuve.id, {"nom": nom}, None)
    return await _preuve_read(db, preuve)


@router.get("/{preuve_id}", response_model=PreuveRead)
async def detail_preuve(preuve_id: int, db: DbDep):
    preuve = await db.get(Preuve, preuve_id)
    if not preuve:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Preuve introuvable")
    return await _preuve_read(db, preuve)


@router.patch("/{preuve_id}", response_model=PreuveRead)
async def modifier_preuve(preuve_id: int, payload: PreuveUpdate, db: DbDep, user: UserDep):
    preuve = await db.get(Preuve, preuve_id)
    if not preuve:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Preuve introuvable")
    donnees = payload.model_dump(exclude_unset=True)
    si_ids = donnees.pop("si_ids", None)
    for champ, valeur in donnees.items():
        setattr(preuve, champ, valeur)
    if si_ids is not None:
        await set_si_ids(db, "preuve", preuve.id, si_ids)
        if preuve.document_id:
            # Le document GED associé hérite du même périmètre SI
            await set_si_ids(db, "document", preuve.document_id, si_ids)
    await log_audit(db, user.id, "UPDATE", "preuve", preuve.id, None, None)
    return await _preuve_read(db, preuve)


@router.delete("/{preuve_id}", status_code=204)
async def supprimer_preuve(preuve_id: int, db: DbDep, user: UserDep):
    preuve = await db.get(Preuve, preuve_id)
    if not preuve:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Preuve introuvable")
    await db.delete(preuve)
    await log_audit(db, user.id, "DELETE", "preuve", preuve_id, {"nom": preuve.nom}, None)


@router.get("/{preuve_id}/liens")
async def liens_preuve(preuve_id: int, db: DbDep):
    preuve = await db.get(Preuve, preuve_id)
    if not preuve:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Preuve introuvable")
    return [{"objet_type": l.objet_type, "objet_id": l.objet_id} for l in preuve.liens]


@router.post("/{preuve_id}/liens", status_code=201)
async def lier_preuve(preuve_id: int, payload: LienIn, db: DbDep, user: UserDep):
    if payload.objet_type not in TYPES_OBJET_PREUVE:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Type d'objet invalide : {payload.objet_type}")
    preuve = await db.get(Preuve, preuve_id)
    if not preuve:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Preuve introuvable")
    exists = (await db.execute(
        select(PreuveLien).where(
            PreuveLien.preuve_id == preuve_id,
            PreuveLien.objet_type == payload.objet_type,
            PreuveLien.objet_id == payload.objet_id,
        )
    )).scalar_one_or_none()
    if not exists:
        db.add(PreuveLien(preuve_id=preuve_id, objet_type=payload.objet_type, objet_id=payload.objet_id))
    await log_audit(db, user.id, "LIEN", "preuve", preuve_id, {"objet": payload.objet_type, "id": payload.objet_id}, None)
    return {"detail": "Lien créé"}


@router.delete("/{preuve_id}/liens/{objet_type}/{objet_id}", status_code=204)
async def delier_preuve(preuve_id: int, objet_type: str, objet_id: int, db: DbDep, user: UserDep):
    lien = (await db.execute(
        select(PreuveLien).where(
            PreuveLien.preuve_id == preuve_id,
            PreuveLien.objet_type == objet_type,
            PreuveLien.objet_id == objet_id,
        )
    )).scalar_one_or_none()
    if lien:
        await db.delete(lien)


@router.get("/{preuve_id}/telecharger")
async def telecharger_preuve(preuve_id: int, db: DbDep):
    from fastapi.responses import Response

    from app.services.chiffrement import dechiffrer

    preuve = await db.get(Preuve, preuve_id)
    if not preuve or not preuve.nom_fichier:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fichier de preuve introuvable")
    chemin = settings.storage_dir / "preuves" / preuve.nom_fichier
    if not chemin.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fichier absent du stockage")
    contenu = dechiffrer(chemin.read_bytes())
    return Response(
        content=contenu,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{preuve.nom}"'},
    )
