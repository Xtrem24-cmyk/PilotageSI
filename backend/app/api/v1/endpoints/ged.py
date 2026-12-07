from __future__ import annotations

import hashlib
import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import select, text

from app.core.config import settings
from app.core.deps import DbDep, UserDep, get_user_si_ids, require_roles
from app.models.ged import CategorieGed, Document, DocumentVersion
from app.models.si import RattachementSI
from app.schemas.ged import CategorieCreate, CategorieRead, DocumentCreate, DocumentRead, DocumentUpdate, DocumentVersionRead
from app.services.si_service import filtre_si, get_si_ids, log_audit, set_si_ids

router = APIRouter(prefix="/ged", tags=["ged"], dependencies=[Depends(require_roles("dsi", "rssi", "direction", "auditeur", "utilisateur"))])


async def _document_read(db, doc: Document) -> DocumentRead:
    data = DocumentRead.model_validate(doc, from_attributes=True)
    data.si_ids = await get_si_ids(db, "document", doc.id)
    if doc.projet_id:
        from app.models.projet import Projet

        projet = await db.get(Projet, doc.projet_id)
        if projet:
            data.projet_titre = projet.nom
    return data


@router.get("/categories", response_model=list[CategorieRead])
async def categories(db: DbDep):
    result = await db.execute(select(CategorieGed).order_by(CategorieGed.nom))
    return [CategorieRead.model_validate(c, from_attributes=True) for c in result.scalars()]


@router.post("/categories", response_model=CategorieRead, status_code=201)
async def creer_categorie(payload: CategorieCreate, db: DbDep):
    categorie = CategorieGed(**payload.model_dump())
    db.add(categorie)
    await db.flush()
    return CategorieRead.model_validate(categorie, from_attributes=True)


@router.get("", response_model=list[DocumentRead])
async def liste_documents(
    db: DbDep, user: UserDep,
    categorie_id: int | None = None, statut: str | None = None, si_id: int | None = None,
):
    query = select(Document).order_by(Document.maj_le.desc())
    perimetre = await get_user_si_ids(db, user)
    query = filtre_si(query, "document", perimetre, Document.id)
    if categorie_id:
        query = query.where(Document.categorie_id == categorie_id)
    if statut:
        query = query.where(Document.statut == statut)
    documents = (await db.scalars(query)).all()
    if si_id:
        ids = set((await db.scalars(
            select(RattachementSI.objet_id).where(RattachementSI.objet_type == "document", RattachementSI.si_id == si_id)
        )).all())
        documents = [d for d in documents if d.id in ids]
    return [await _document_read(db, d) for d in documents]


@router.get("/recherche", response_model=list[DocumentRead])
async def recherche(db: DbDep, user: UserDep, q: str = Query(min_length=2, max_length=200)):
    """Recherche plein texte FTS5 sur titre, description et nom de fichier."""
    if not re.fullmatch(r"[\w\s\-']+", q):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Requête invalide")
    perimetre = await get_user_si_ids(db, user)
    condition = " OR ".join(f"{col} MATCH :q" for col in ("titre", "description", "nom_original", "contenu_extrait"))
    sql = text(f"SELECT rowid FROM document_fts WHERE {condition} LIMIT 200")
    result = await db.execute(sql, {"q": q})
    ids = [r[0] for r in result.all()]
    if not ids:
        return []
    query = select(Document).where(Document.id.in_(ids))
    query = filtre_si(query, "document", perimetre, Document.id)
    return [await _document_read(db, d) for d in (await db.scalars(query)).all()]


@router.post("", response_model=DocumentRead, status_code=201)
async def creer_document(payload: DocumentCreate, db: DbDep, user: UserDep):
    donnees = payload.model_dump()
    doc = Document(createur_id=user.id, **donnees)
    db.add(doc)
    await db.flush()
    await set_si_ids(db, "document", doc.id, [donnees["si_principal_id"]] if donnees.get("si_principal_id") else [])
    await log_audit(db, user.id, "CREATE", "document", doc.id, {"titre": doc.titre}, None)
    return await _document_read(db, doc)


@router.get("/{document_id}", response_model=DocumentRead)
async def detail_document(document_id: int, db: DbDep):
    doc = await db.get(Document, document_id)
    if not doc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document introuvable")
    return await _document_read(db, doc)


@router.patch("/{document_id}", response_model=DocumentRead)
async def modifier_document(document_id: int, payload: DocumentUpdate, db: DbDep, user: UserDep):
    doc = await db.get(Document, document_id)
    if not doc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document introuvable")
    for champ, valeur in payload.model_dump(exclude_unset=True).items():
        setattr(doc, champ, valeur)
    await log_audit(db, user.id, "UPDATE", "document", doc.id, None, None)
    return await _document_read(db, doc)


@router.delete("/{document_id}", status_code=204)
async def supprimer_document(document_id: int, db: DbDep, user: UserDep):
    doc = await db.get(Document, document_id)
    if not doc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document introuvable")
    doc.statut = "supprime"
    await log_audit(db, user.id, "DELETE", "document", doc.id, {"titre": doc.titre}, None)


@router.post("/{document_id}/versions", response_model=DocumentVersionRead, status_code=201)
async def deposer_version(
    document_id: int,
    fichier: UploadFile = File(...),
    commentaire: str | None = None,
    db: DbDep = None, user: UserDep = None,
):
    doc = await db.get(Document, document_id)
    if not doc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document introuvable")
    contenu = await fichier.read()
    nom_original = fichier.filename or "document"
    extension = Path(nom_original).suffix.lower().lstrip(".")
    if extension not in settings.allowed_extension_list:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Extension non autorisée : .{extension}")
    if len(contenu) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"Fichier trop volumineux (max {settings.max_upload_mb} Mo)")
    nom_fichier = f"{uuid.uuid4().hex}.{extension}"
    dossier = settings.storage_dir / "documents"
    dossier.mkdir(parents=True, exist_ok=True)
    from app.services.chiffrement import chiffrer

    (dossier / nom_fichier).write_bytes(chiffrer(contenu))
    version = DocumentVersion(
        document_id=document_id,
        numero=doc.version_courante,
        nom_fichier=nom_fichier,
        nom_original=nom_original,
        taille_octets=len(contenu),
        sha256=hashlib.sha256(contenu).hexdigest(),
        mime_type=fichier.content_type,
        auteur_id=user.id,
        commentaire=commentaire,
    )
    db.add(version)
    doc.version_courante += 1
    if doc.statut == "supprime":
        doc.statut = "brouillon"
    await db.flush()
    await db.execute(text("DELETE FROM document_fts WHERE rowid = :rid"), {"rid": doc.id})
    await db.execute(
        text(
            "INSERT INTO document_fts(rowid, titre, description, nom_original, contenu_extrait) "
            "VALUES (:rid, :titre, :description, :nom_original, '')"
        ),
        {
            "rid": doc.id,
            "titre": doc.titre,
            "description": doc.description or "",
            "nom_original": nom_original,
        },
    )
    await log_audit(db, user.id, "UPLOAD", "document_version", version.id, {"document_id": document_id, "numero": version.numero}, None)
    return DocumentVersionRead.model_validate(version, from_attributes=True)


@router.get("/{document_id}/versions", response_model=list[DocumentVersionRead])
async def versions_document(document_id: int, db: DbDep):
    result = await db.execute(
        select(DocumentVersion).where(DocumentVersion.document_id == document_id).order_by(DocumentVersion.numero.desc())
    )
    return [DocumentVersionRead.model_validate(v, from_attributes=True) for v in result.scalars()]


@router.get("/versions/{version_id}/telecharger")
async def telecharger(version_id: int, db: DbDep):
    from fastapi.responses import Response

    from app.services.chiffrement import dechiffrer

    version = await db.get(DocumentVersion, version_id)
    if not version:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Version introuvable")
    chemin = settings.storage_dir / "documents" / version.nom_fichier
    if not chemin.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Fichier absent du stockage")
    contenu = dechiffrer(chemin.read_bytes())
    return Response(
        content=contenu,
        media_type=version.mime_type or "application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{version.nom_original}"'},
    )
