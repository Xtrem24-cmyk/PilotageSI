from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, UploadFile, File, status
from sqlalchemy import func, select

from app.core.deps import DbDep, UserDep, get_user_si_ids, require_roles
from app.models.ged import CategorieGed, Document, DocumentVersion
from app.models.action import Action
from app.models.projet import (
    AffectationRessource, BudgetLigne, Projet, Ressource, Tache, TacheCommentaire, TacheDependance,
)
from app.models.si import RattachementSI
from app.schemas.ged import DocumentRead
from app.schemas.projet import (
    BudgetLigneCreate, BudgetLigneRead, DependanceCreate, ProjetCreate, ProjetRead,
    ProjetUpdate, RessourceCreate, RessourceRead, SuiviProjetRead, TacheCommentaireCreate,
    TacheCommentaireRead, TacheCreate, TacheRead, TacheUpdate,
)
from app.services.import_service import executer_import
from app.services.si_service import get_si_ids, log_audit, set_si_ids

router = APIRouter(prefix="/projets", tags=["projets"], dependencies=[Depends(require_roles("dsi", "direction", "auditeur", "utilisateur"))])
ressources_router = APIRouter(prefix="/ressources", tags=["ressources"])


async def _projet_read(db, projet: Projet) -> ProjetRead:
    data = ProjetRead.model_validate(projet, from_attributes=True)
    data.si_ids = await get_si_ids(db, "projet", projet.id)
    return data


async def _recalcul_avancement(db, projet_id: int) -> None:
    projet = await db.get(Projet, projet_id)
    if not projet:
        return
    taches = (await db.scalars(select(Tache).where(Tache.projet_id == projet_id))).all()
    par_parent: dict[int | None, list[Tache]] = {}
    for tache in taches:
        par_parent.setdefault(tache.parent_id, []).append(tache)
    # L'avancement d'une tâche parente est dérivé de ses sous-étapes
    for parent_id, enfants in par_parent.items():
        if parent_id is not None:
            parent = next((t for t in taches if t.id == parent_id), None)
            if parent and enfants:
                parent.avancement = int(round(sum(e.avancement for e in enfants) / len(enfants)))
    # L'avancement du projet est la moyenne des tâches de premier niveau (hors sous-étapes)
    racines = par_parent.get(None, [])
    if racines:
        projet.avancement = int(round(sum(t.avancement for t in racines) / len(racines)))
    if projet.statut != "termine" and projet.date_fin and projet.avancement < 100:
        from datetime import date as d
        try:
            if d.fromisoformat(projet.date_fin) < d.today():
                projet.statut = "en_retard"
        except ValueError:
            pass


async def _projets_visibles(
    db, perimetre: list[int], si_id: int | None, origine: str | None = None,
) -> list[Projet]:
    """Projets visibles selon le périmètre SI de l'utilisateur et le SI actif.

    Un projet **d'origine BlueKango sans aucun rattachement SI** est considéré
    comme transversal (aucun « site concerné » ne portait le nom d'un SI lors de
    l'import) : il est visible dans tous les SI, y compris avec un SI actif
    sélectionné ou un compte à périmètre restreint. Les projets manuels sans SI
    restent masqués par les filtres (comportement historique conservé).
    """
    query = select(Projet).order_by(Projet.nom)
    if origine:
        query = query.where(Projet.origine == origine)
    projets = (await db.scalars(query)).all()
    if not perimetre and not si_id:
        return list(projets)
    liens = (await db.scalars(
        select(RattachementSI).where(RattachementSI.objet_type == "projet")
    )).all()
    par_projet: dict[int, set[int]] = {}
    for rattachement in liens:
        par_projet.setdefault(rattachement.objet_id, set()).add(rattachement.si_id)
    visibles: list[Projet] = []
    for projet in projets:
        si_du_projet = par_projet.get(projet.id, set())
        if not si_du_projet:
            if projet.origine != "bluekango":
                continue
            visibles.append(projet)
            continue
        if perimetre and not (si_du_projet & set(perimetre)):
            continue
        if si_id and si_id not in si_du_projet:
            continue
        visibles.append(projet)
    return visibles


@router.get("", response_model=list[ProjetRead])
async def liste_projets(
    db: DbDep, user: UserDep, si_id: int | None = None, statut: str | None = None,
    origine: str | None = None,
):
    """Liste des projets. Par défaut, les projets synchronisés depuis BlueKango sont exclus
    (ils sont gérés dans la rubrique BlueKango) ; passer origine="bluekango" pour les inclure."""
    perimetre = await get_user_si_ids(db, user)
    projets = await _projets_visibles(db, perimetre, si_id, origine)
    if not origine:
        projets = [p for p in projets if p.origine != "bluekango"]
    if statut:
        projets = [p for p in projets if p.statut == statut]
    return [await _projet_read(db, p) for p in projets]


@router.post("", response_model=ProjetRead, status_code=201)
async def creer_projet(payload: ProjetCreate, db: DbDep, user: UserDep):
    donnees = payload.model_dump()
    si_ids = donnees.pop("si_ids", [])
    projet = Projet(**donnees)
    if not projet.code:
        n = await db.scalar(select(func.count(Projet.id)))
        projet.code = f"PRJ-{projet.date_debut[:4] if projet.date_debut else '2025'}-{(n or 0) + 1:04d}"
    db.add(projet)
    await db.flush()
    await set_si_ids(db, "projet", projet.id, si_ids)
    await log_audit(db, user.id, "CREATE", "projet", projet.id, {"code": projet.code}, None)
    return await _projet_read(db, projet)


@router.get("/utilisateurs-affectables")
async def utilisateurs_affectables(db: DbDep):
    """Liste compacte des utilisateurs actifs pour l'affectation des tâches."""
    from app.models.si import Utilisateur

    result = await db.execute(select(Utilisateur).where(Utilisateur.actif == True).order_by(Utilisateur.nom))  # noqa: E712
    return [
        {"id": u.id, "nom_complet": f"{u.prenom or ''} {u.nom}".strip(), "email": u.email}
        for u in result.scalars()
    ]


@router.get("/synthese", response_model=list[SuiviProjetRead])
async def synthese_projets(db: DbDep, user: UserDep, si_id: int | None = None):
    """Tableau de bord commun Projets + BlueKango : une ligne par projet (y compris les
    projets synchronisés depuis BlueKango), avec avancement, budgets et charges."""
    from datetime import date as _date

    perimetre = await get_user_si_ids(db, user)
    projets = await _projets_visibles(db, perimetre, si_id)

    projets_ids = [p.id for p in projets]

    # Actions BlueKango liées (pour pointer vers la fiche BK depuis le tableau de bord)
    actions_par_projet: dict[int, int] = {}
    if projets_ids:
        for aid, pid in (await db.execute(
            select(Action.projet_id, Action.id).where(Action.projet_id.in_(projets_ids))
        )).all():
            actions_par_projet[pid] = aid

    charges: dict[int, tuple[float, float, int]] = {}
    if projets_ids:
        lignes = await db.execute(
            select(
                Tache.projet_id,
                func.coalesce(func.sum(Tache.charge_prevue), 0.0),
                func.coalesce(func.sum(Tache.charge_reelle), 0.0),
                func.count(Tache.id),
            )
            .where(Tache.projet_id.in_(projets_ids))
            .group_by(Tache.projet_id)
        )
        for pid, cp, cr, nb in lignes:
            charges[pid] = (float(cp), float(cr), int(nb))

    aujourd_hui = _date.today()
    resultat: list[SuiviProjetRead] = []
    for p in projets:
        cp, cr, nb = charges.get(p.id, (0.0, 0.0, 0))
        en_retard = False
        if p.statut not in ("termine", "annule") and p.date_fin:
            try:
                en_retard = _date.fromisoformat(p.date_fin) < aujourd_hui and p.avancement < 100
            except ValueError:
                pass
        resultat.append(SuiviProjetRead(
            id=p.id, code=p.code, nom=p.nom, origine=p.origine or "manuel", statut=p.statut,
            priorite=p.priorite, date_debut=p.date_debut, date_fin=p.date_fin,
            avancement=p.avancement, budget_prevu=p.budget_prevu or 0, budget_engage=p.budget_engage or 0,
            charge_prevue=cp, charge_reelle=cr, nb_taches=nb, en_retard=en_retard,
            action_id=actions_par_projet.get(p.id),
        ))
    return resultat


@router.get("/{projet_id}", response_model=ProjetRead)
async def detail_projet(projet_id: int, db: DbDep):
    projet = await db.get(Projet, projet_id)
    if not projet:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Projet introuvable")
    return await _projet_read(db, projet)


@router.patch("/{projet_id}", response_model=ProjetRead)
async def modifier_projet(projet_id: int, payload: ProjetUpdate, db: DbDep, user: UserDep):
    projet = await db.get(Projet, projet_id)
    if not projet:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Projet introuvable")
    donnees = payload.model_dump(exclude_unset=True)
    si_ids = donnees.pop("si_ids", None)
    for champ, valeur in donnees.items():
        setattr(projet, champ, valeur)
    if si_ids is not None:
        await set_si_ids(db, "projet", projet.id, si_ids)
    await _recalcul_avancement(db, projet.id)
    await log_audit(db, user.id, "UPDATE", "projet", projet.id, None, None)
    return await _projet_read(db, projet)


# Les projets ne sont pas supprimables : un projet abandonné passe en statut « annulé »
# (PATCH /projets/{id} {"statut": "annule"}), afin de préserver l'historique budgétaire
# et les documents rattachés dans la GED.


async def _tache_read(db, tache: Tache) -> TacheRead:
    data = TacheRead.model_validate(tache, from_attributes=True)
    if tache.affecte_a_id:
        from app.models.si import Utilisateur

        affecte = await db.get(Utilisateur, tache.affecte_a_id)
        if affecte:
            data.affecte_a_nom = f"{affecte.prenom or ''} {affecte.nom}".strip()
    return data


@router.get("/{projet_id}/taches", response_model=list[TacheRead])
async def liste_taches(projet_id: int, db: DbDep):
    result = await db.execute(select(Tache).where(Tache.projet_id == projet_id).order_by(Tache.ordre, Tache.id))
    return [await _tache_read(db, t) for t in result.scalars()]


@router.post("/{projet_id}/taches", response_model=TacheRead, status_code=201)
async def creer_tache(projet_id: int, payload: TacheCreate, db: DbDep, user: UserDep):
    projet = await db.get(Projet, projet_id)
    if not projet:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Projet introuvable")
    donnees = payload.model_dump(exclude={"projet_id"})
    if donnees.get("parent_id"):
        parent = await db.get(Tache, donnees["parent_id"])
        if not parent or parent.projet_id != projet_id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "La tâche parente doit appartenir au même projet")
    if donnees.get("affecte_a_id"):
        from app.models.si import Utilisateur

        if not await db.get(Utilisateur, donnees["affecte_a_id"]):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Utilisateur affecté introuvable")
    tache = Tache(projet_id=projet_id, **donnees)
    db.add(tache)
    await db.flush()
    await _recalcul_avancement(db, projet_id)
    await log_audit(db, user.id, "CREATE", "tache", tache.id, {"projet_id": projet_id}, None)
    return await _tache_read(db, tache)


@router.patch("/taches/{tache_id}", response_model=TacheRead)
async def modifier_tache(tache_id: int, payload: TacheUpdate, db: DbDep, user: UserDep):
    tache = await db.get(Tache, tache_id)
    if not tache:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tâche introuvable")
    donnees = payload.model_dump(exclude_unset=True)
    if "parent_id" in donnees:
        nouveau_parent = donnees["parent_id"]
        if nouveau_parent is not None:
            if nouveau_parent == tache.id:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, "Une tâche ne peut pas être sa propre parente")
            parent = await db.get(Tache, nouveau_parent)
            if not parent or parent.projet_id != tache.projet_id:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, "La tâche parente doit appartenir au même projet")
            # Interdit de créer une boucle (déplacer la tâche sous l'une de ses descendantes)
            curseur = parent
            while curseur is not None:
                if curseur.id == tache.id:
                    raise HTTPException(status.HTTP_400_BAD_REQUEST, "Déplacement impossible : la cible est une descendante de la tâche")
                curseur = await db.get(Tache, curseur.parent_id) if curseur.parent_id else None
    for champ, valeur in donnees.items():
        setattr(tache, champ, valeur)
    await _recalcul_avancement(db, tache.projet_id)
    await log_audit(db, user.id, "UPDATE", "tache", tache.id, None, None)
    return await _tache_read(db, tache)


@router.delete("/taches/{tache_id}", status_code=204)
async def supprimer_tache(tache_id: int, db: DbDep, user: UserDep):
    tache = await db.get(Tache, tache_id)
    if not tache:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tâche introuvable")
    projet_id = tache.projet_id
    await db.delete(tache)
    await _recalcul_avancement(db, projet_id)
    await log_audit(db, user.id, "DELETE", "tache", tache_id, None, None)


@router.post("/dependances", status_code=201)
async def creer_dependance(payload: DependanceCreate, db: DbDep):
    src = await db.get(Tache, payload.tache_source_id)
    cible = await db.get(Tache, payload.tache_cible_id)
    if not src or not cible:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tâche source ou cible introuvable")
    dep = TacheDependance(**payload.model_dump())
    db.add(dep)
    return {"detail": "Dépendance créée"}


@router.delete("/dependances/{tache_source_id}/{tache_cible_id}", status_code=204)
async def supprimer_dependance(tache_source_id: int, tache_cible_id: int, db: DbDep):
    result = await db.execute(
        select(TacheDependance).where(
            TacheDependance.tache_source_id == tache_source_id,
            TacheDependance.tache_cible_id == tache_cible_id,
        )
    )
    dep = result.scalar_one_or_none()
    if dep:
        await db.delete(dep)


@router.get("/taches/{tache_id}/commentaires", response_model=list[TacheCommentaireRead])
async def liste_commentaires(tache_id: int, db: DbDep):
    tache = await db.get(Tache, tache_id)
    if not tache:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tâche introuvable")
    result = await db.execute(
        select(TacheCommentaire).where(TacheCommentaire.tache_id == tache_id).order_by(TacheCommentaire.id)
    )
    return [
        TacheCommentaireRead(
            id=c.id, tache_id=c.tache_id, auteur_id=c.auteur_id,
            auteur_nom=f"{c.auteur.prenom or ''} {c.auteur.nom}".strip() if c.auteur else None,
            contenu=c.contenu, cree_le=c.cree_le,
        )
        for c in result.scalars()
    ]


@router.post("/taches/{tache_id}/commentaires", response_model=TacheCommentaireRead, status_code=201)
async def ajouter_commentaire(tache_id: int, payload: TacheCommentaireCreate, db: DbDep, user: UserDep):
    tache = await db.get(Tache, tache_id)
    if not tache:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tâche introuvable")
    commentaire = TacheCommentaire(tache_id=tache_id, auteur_id=user.id, contenu=payload.contenu)
    db.add(commentaire)
    await db.flush()
    await log_audit(db, user.id, "CREATE", "tache_commentaire", commentaire.id, {"tache_id": tache_id}, None)
    return TacheCommentaireRead(
        id=commentaire.id, tache_id=commentaire.tache_id, auteur_id=user.id,
        auteur_nom=f"{user.prenom or ''} {user.nom}".strip(), contenu=commentaire.contenu,
        cree_le=commentaire.cree_le,
    )


@router.delete("/taches/{tache_id}/commentaires/{commentaire_id}", status_code=204)
async def supprimer_commentaire(tache_id: int, commentaire_id: int, db: DbDep, user: UserDep):
    commentaire = await db.get(TacheCommentaire, commentaire_id)
    if not commentaire or commentaire.tache_id != tache_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Commentaire introuvable")
    await db.delete(commentaire)
    await log_audit(db, user.id, "DELETE", "tache_commentaire", commentaire_id, {"tache_id": tache_id}, None)


@router.delete("/{projet_id}/budget/{ligne_id}", status_code=204)
async def supprimer_ligne_budget(projet_id: int, ligne_id: int, db: DbDep, user: UserDep):
    ligne = await db.get(BudgetLigne, ligne_id)
    if not ligne or ligne.projet_id != projet_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ligne budgétaire introuvable")
    await db.delete(ligne)
    await log_audit(db, user.id, "DELETE", "budget_ligne", ligne_id, {"projet_id": projet_id}, None)


@router.get("/{projet_id}/documents", response_model=list[DocumentRead])
async def documents_projet(projet_id: int, db: DbDep):
    """Documents GED rattachés au projet (pièces jointes du projet et de ses lignes budgétaires)."""
    projet = await db.get(Projet, projet_id)
    if not projet:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Projet introuvable")
    result = await db.execute(
        select(Document).where(Document.projet_id == projet_id).order_by(Document.maj_le.desc())
    )
    documents = []
    for doc in result.scalars():
        data = DocumentRead.model_validate(doc, from_attributes=True)
        data.projet_titre = projet.nom
        data.si_ids = await get_si_ids(db, "document", doc.id)
        documents.append(data)
    return documents


@router.post("/{projet_id}/documents", response_model=DocumentRead, status_code=201)
async def joindre_document(
    projet_id: int,
    fichier: UploadFile = File(...),
    libelle: str | None = None,
    budget_ligne_id: int | None = None,
    db: DbDep = None, user: UserDep = None,
):
    """Ajoute une pièce jointe au projet : le fichier est intégré à la GED (catégorie PROJETS)."""
    import hashlib
    import uuid
    from pathlib import Path

    from sqlalchemy import text as sql_text

    from app.core.config import settings
    from app.services.chiffrement import chiffrer
    from app.services.si_service import set_si_ids as _set_si_ids

    projet = await db.get(Projet, projet_id)
    if not projet:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Projet introuvable")

    contenu = await fichier.read()
    nom_original = fichier.filename or "document"
    extension = Path(nom_original).suffix.lower().lstrip(".")
    if extension not in settings.allowed_extension_list:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Extension non autorisée : .{extension}")
    if len(contenu) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"Fichier trop volumineux (max {settings.max_upload_mb} Mo)")

    description = None
    if budget_ligne_id:
        ligne = await db.get(BudgetLigne, budget_ligne_id)
        if not ligne or ligne.projet_id != projet_id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Ligne budgétaire introuvable")
        description = f"Pièce jointe de la ligne budgétaire « {ligne.libelle} »"

    categorie = (await db.scalars(select(CategorieGed).where(CategorieGed.code == "PROJETS"))).first()

    doc = Document(
        titre=libelle or Path(nom_original).stem,
        description=description,
        categorie_id=categorie.id if categorie else None,
        statut="brouillon",
        version_courante=1,
        createur_id=user.id,
        projet_id=projet_id,
    )
    db.add(doc)
    await db.flush()

    nom_fichier = f"{uuid.uuid4().hex}.{extension}"
    dossier = settings.storage_dir / "documents"
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / nom_fichier).write_bytes(chiffrer(contenu))
    version = DocumentVersion(
        document_id=doc.id, numero=1, nom_fichier=nom_fichier, nom_original=nom_original,
        taille_octets=len(contenu), sha256=hashlib.sha256(contenu).hexdigest(),
        mime_type=fichier.content_type, auteur_id=user.id, commentaire="Ajout depuis la fiche projet",
    )
    db.add(version)
    await db.flush()
    await db.execute(sql_text("DELETE FROM document_fts WHERE rowid = :rid"), {"rid": doc.id})
    await db.execute(
        sql_text(
            "INSERT INTO document_fts(rowid, titre, description, nom_original, contenu_extrait) "
            "VALUES (:rid, :titre, :description, :nom_original, '')"
        ),
        {"rid": doc.id, "titre": doc.titre, "description": doc.description or "", "nom_original": nom_original},
    )
    # Rattachement au périmètre SI du projet (mutualisation)
    from app.services.si_service import get_si_ids

    await _set_si_ids(db, "document", doc.id, await get_si_ids(db, "projet", projet_id))
    await log_audit(db, user.id, "CREATE", "document_projet", doc.id, {"projet_id": projet_id, "fichier": nom_original}, None)
    data = DocumentRead.model_validate(doc, from_attributes=True)
    data.projet_titre = projet.nom
    data.si_ids = await get_si_ids(db, "document", doc.id)
    return data


@router.post("/{projet_id}/budget", response_model=BudgetLigneRead, status_code=201)
async def ajouter_budget(projet_id: int, payload: BudgetLigneCreate, db: DbDep):
    projet = await db.get(Projet, projet_id)
    if not projet:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Projet introuvable")
    ligne = BudgetLigne(projet_id=projet_id, **payload.model_dump())
    db.add(ligne)
    await db.flush()
    return BudgetLigneRead.model_validate(ligne, from_attributes=True)


@router.get("/{projet_id}/budget", response_model=list[BudgetLigneRead])
async def liste_budget(projet_id: int, db: DbDep):
    result = await db.execute(select(BudgetLigne).where(BudgetLigne.projet_id == projet_id))
    return [BudgetLigneRead.model_validate(l, from_attributes=True) for l in result.scalars()]


@router.post("/import", status_code=200)
async def importer(
    db: DbDep,
    user: UserDep,
    type_import: str = Query(...),
    fichier: UploadFile = File(...),
):
    contenu = await fichier.read()
    nom = fichier.filename or "import.xlsx"
    if not nom.lower().endswith((".xlsx", ".xlsm", ".csv")):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Formats acceptés : XLSX, CSV")
    if len(contenu) > 20 * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Fichier trop volumineux (max 20 Mo)")
    try:
        rapport = await executer_import(db, type_import, contenu, nom)
    except ValueError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e)) from e
    await log_audit(db, user.id, "IMPORT", type_import, None, {"fichier": nom, **{k: (len(v) if isinstance(v, list) else v) for k, v in rapport.items()}}, None)
    return rapport


@ressources_router.get("", response_model=list[RessourceRead])
async def liste_ressources(db: DbDep):
    result = await db.execute(select(Ressource).order_by(Ressource.nom))
    return [RessourceRead.model_validate(r, from_attributes=True) for r in result.scalars()]


@ressources_router.post("", response_model=RessourceRead, status_code=201)
async def creer_ressource(payload: RessourceCreate, db: DbDep):
    ressource = Ressource(**payload.model_dump())
    db.add(ressource)
    await db.flush()
    return RessourceRead.model_validate(ressource, from_attributes=True)


@ressources_router.delete("/{ressource_id}", status_code=204)
async def supprimer_ressource(ressource_id: int, db: DbDep):
    ressource = await db.get(Ressource, ressource_id)
    if ressource:
        await db.delete(ressource)
