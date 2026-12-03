"""Service imports XLSX / CSV : projets, planning, charges, plan d'action, référentiel."""

from __future__ import annotations

import csv
import io
from datetime import date, datetime
from pathlib import Path

from openpyxl import load_workbook
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.action import Action
from app.models.projet import Projet, Tache

CHAMPS_PROJET = ["nom", "description", "date_debut", "date_fin", "budget_prevu", "priorite", "statut"]
CHAMPS_TACHE = ["projet_nom", "libelle", "description", "date_debut", "date_fin", "charge_prevue", "charge_reelle", "avancement", "est_jalon", "parent_libelle"]
CHAMPS_ACTION = ["libelle", "origine", "responsable", "priorite", "date_cible", "etat", "avancement", "description"]


def _normalise_cle(k: str) -> str:
    return (
        k.strip()
        .lower()
        .replace(" ", "_")
        .replace("-", "_")
        .replace("é", "e")
        .replace("è", "e")
        .replace("à", "a")
        .replace("ç", "c")
    )


def lire_tableau(contenu: bytes, nom_fichier: str) -> list[dict]:
    """Lit la première feuille d'un XLSX ou un CSV et renvoie des dicts normalisés."""
    if nom_fichier.lower().endswith((".xlsx", ".xlsm")):
        wb = load_workbook(io.BytesIO(contenu), read_only=True, data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return []
        entetes = [_normalise_cle(str(c)) if c is not None else f"col_{i}" for i, c in enumerate(rows[0])]
        return [
            {entetes[i]: cell for i, cell in enumerate(r) if i < len(entetes)}
            for r in rows[1:]
            if any(c is not None for c in r)
        ]
    texte = contenu.decode("utf-8-sig")
    lecteur = csv.reader(io.StringIO(texte), delimiter=";")
    rows = [r for r in lecteur if any(c.strip() for c in r)]
    if not rows:
        return []
    entetes = [_normalise_cle(c) for c in rows[0]]
    return [dict(zip(entetes, r)) for r in rows[1:]]


def _date(v) -> str | None:
    if v in (None, ""):
        return None
    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    s = str(v).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def _float(v, default=0.0) -> float:
    if v in (None, ""):
        return default
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return default


def _int(v, default=0) -> int:
    return int(_float(v, default))


async def import_projets(db: AsyncSession, lignes: list[dict]) -> dict:
    importes, rejets = 0, []
    n = await db.scalar(select(func.count(Projet.id)))
    for i, ligne in enumerate(lignes, start=2):
        nom = str(ligne.get("nom") or "").strip()
        if not nom:
            rejets.append({"ligne": i, "erreur": "Nom de projet manquant"})
            continue
        projet = Projet(
            code=ligne.get("code") or f"PRJ-IMP-{(n or 0) + importes + 1:04d}",
            nom=nom,
            description=ligne.get("description"),
            date_debut=_date(ligne.get("date_debut")),
            date_fin=_date(ligne.get("date_fin")),
            budget_prevu=_float(ligne.get("budget_prevu") or ligne.get("budget")),
            priorite=str(ligne.get("priorite") or "moyenne").lower().strip(),
            statut=str(ligne.get("statut") or "en_cours").lower().strip(),
        )
        db.add(projet)
        importes += 1
    return {"importes": importes, "rejets": rejets}


async def import_planning(db: AsyncSession, lignes: list[dict]) -> dict:
    """Import du planning : lignes de tâches rattachées aux projets par nom."""
    importes, rejets = 0, []
    projets = {p.nom.lower(): p for p in (await db.scalars(select(Projet))).all()}

    taches_par_projet = {}
    for t in (await db.scalars(select(Tache))).all():
        taches_par_projet.setdefault(t.projet_id, {})[t.libelle.lower()] = t

    for i, ligne in enumerate(lignes, start=2):
        projet_nom = str(ligne.get("projet_nom") or ligne.get("projet") or "").strip()
        libelle = str(ligne.get("libelle") or ligne.get("tache") or "").strip()
        if not projet_nom or not libelle:
            rejets.append({"ligne": i, "erreur": "projet_nom et libelle requis"})
            continue
        projet = projets.get(projet_nom.lower())
        if not projet:
            rejets.append({"ligne": i, "erreur": f"Projet introuvable : {projet_nom}"})
            continue
        parent = None
        parent_libelle = ligne.get("parent_libelle")
        if parent_libelle:
            parent = taches_par_projet.get(projet.id, {}).get(str(parent_libelle).lower())
        tache = taches_par_projet.get(projet.id, {}).get(libelle.lower())
        if tache is None:
            tache = Tache(projet_id=projet.id, libelle=libelle)
            db.add(tache)
            taches_par_projet.setdefault(projet.id, {})[libelle.lower()] = tache
        tache.description = ligne.get("description")
        tache.date_debut = _date(ligne.get("date_debut"))
        tache.date_fin = _date(ligne.get("date_fin"))
        tache.charge_prevue = _float(ligne.get("charge_prevue") or ligne.get("charge"))
        tache.charge_reelle = _float(ligne.get("charge_reelle"))
        tache.avancement = min(100, max(0, _int(ligne.get("avancement"))))
        tache.est_jalon = str(ligne.get("est_jalon", "")).lower() in ("1", "true", "oui", "jalon", "x")
        if parent:
            tache.parent_id = parent.id
        importes += 1
    return {"importes": importes, "rejets": rejets}


async def import_charges(db: AsyncSession, lignes: list[dict]) -> dict:
    """Import des charges réalisées : projet_nom, libelle, charge_reelle."""
    importes, rejets = 0, []
    projets = {p.nom.lower(): p for p in (await db.scalars(select(Projet))).all()}
    for i, ligne in enumerate(lignes, start=2):
        projet = projets.get(str(ligne.get("projet_nom") or "").strip().lower())
        libelle = str(ligne.get("libelle") or "").strip().lower()
        if not projet or not libelle:
            rejets.append({"ligne": i, "erreur": "projet_nom ou libelle manquant/introuvable"})
            continue
        taches = {
            t.libelle.lower(): t
            for t in (await db.scalars(select(Tache).where(Tache.projet_id == projet.id))).all()
        }
        tache = taches.get(libelle)
        if not tache:
            rejets.append({"ligne": i, "erreur": f"Tâche introuvable : {libelle}"})
            continue
        tache.charge_reelle = _float(ligne.get("charge_reelle"), tache.charge_reelle)
        importes += 1
    return {"importes": importes, "rejets": rejets}


async def import_plan_action(db: AsyncSession, lignes: list[dict]) -> dict:
    importes, rejets = 0, []
    n = await db.scalar(select(func.count(Action.id)))
    for i, ligne in enumerate(lignes, start=2):
        libelle = str(ligne.get("libelle") or ligne.get("action") or "").strip()
        if not libelle:
            rejets.append({"ligne": i, "erreur": "libelle manquant"})
            continue
        db.add(
            Action(
                reference=f"ACT-IMP-{(n or 0) + importes + 1:04d}",
                libelle=libelle,
                description=ligne.get("description"),
                origine=str(ligne.get("origine") or "manuel").lower().strip(),
                priorite=str(ligne.get("priorite") or "moyenne").lower().strip(),
                date_cible=_date(ligne.get("date_cible")),
                etat=str(ligne.get("etat") or "a_faire").lower().strip(),
                avancement=min(100, max(0, _int(ligne.get("avancement")))),
            )
        )
        importes += 1
    return {"importes": importes, "rejets": rejets}


async def executer_import(
    db: AsyncSession, type_import: str, contenu: bytes, nom_fichier: str
) -> dict:
    lignes = lire_tableau(contenu, nom_fichier)
    if not lignes:
        return {"importes": 0, "rejets": [{"ligne": 1, "erreur": "Fichier vide ou illisible"}]}
    if type_import == "projets":
        return await import_projets(db, lignes)
    if type_import == "planning":
        return await import_planning(db, lignes)
    if type_import == "charges":
        return await import_charges(db, lignes)
    if type_import == "plan_action":
        return await import_plan_action(db, lignes)
    raise ValueError(f"Type d'import inconnu : {type_import}")


def sauvegarder_upload(contenu: bytes, dossier: Path, nom_fichier: str) -> Path:
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / nom_fichier
    chemin.write_bytes(contenu)
    return chemin
