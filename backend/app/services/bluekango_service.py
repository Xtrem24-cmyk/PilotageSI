"""Intégration BlueKango : import des actions pilotées dans le plan d'action.

BlueKango reste la source de vérité : à chaque import manuel, les champs mappés
(libellé, statut, priorité, dates) des actions déjà importées sont écrasés par les
valeurs BK ; les éléments locaux de PilotageSI (preuves, rattachements SI,
avancement) sont préservés. Aucune écriture vers BlueKango.

API (documentation BlueKango) :
- GET  {base}/app/rest/login?timeout=300  — Authorization: Basic login:mdp (base64)
  → {"data": {"token": "...", "exp": ...}}
- GET  {base}/app/rest/entries/export/{id}?page=1&limit=200 — Bearer token
  → {"data": [...], "count": n, "paging": {"next": ...|null}}
- dates acceptées : timestamp (s), dd/mm/yyyy, yyyy-mm-dd
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import unicodedata
import urllib.request
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.action import Action
from app.models.projet import Projet
from app.models.si import SI, Utilisateur
from app.models.ops import Parametre
from app.services.chiffrement import chiffrer, dechiffrer
from app.services.si_service import get_si_ids, log_audit, set_si_ids

logger = logging.getLogger(__name__)

CLE_CONFIG = "bluekango"
CLE_DERNIER_IMPORT = "bluekango_dernier_import"
URL_DEFAUT = "https://app.bluekango.com/hplh_Levre/"
TIMEOUT_DEFAUT = 20

# ---------------------------------------------------------------- configuration


async def lire_config(db: AsyncSession) -> dict | None:
    """Configuration stockée chiffrée en base (paramètre « bluekango »)."""
    param = await db.get(Parametre, CLE_CONFIG)
    if param is None:
        return None
    try:
        donnees = json.loads(param.valeur)
    except ValueError:
        return None
    mot_de_passe = donnees.get("mot_de_passe")
    if mot_de_passe:
        try:
            donnees["mot_de_passe"] = dechiffrer(mot_de_passe.encode("ascii")).decode("utf-8")
        except (ValueError, UnicodeError):
            donnees["mot_de_passe"] = ""
    return donnees


async def ecrire_config(
    db: AsyncSession, url: str, export_id: int, login: str, mot_de_passe: str | None = None
) -> None:
    actuelle = await lire_config(db) or {}
    if mot_de_passe is None or mot_de_passe == "":
        mot_de_passe = actuelle.get("mot_de_passe", "")
    param = await db.get(Parametre, CLE_CONFIG)
    if param is None:
        param = Parametre(cle=CLE_CONFIG, valeur="")
        db.add(param)
    param.valeur = json.dumps(
        {
            "url": url.rstrip("/") or URL_DEFAUT,
            "export_id": int(export_id),
            "login": login,
            "mot_de_passe": chiffrer(mot_de_passe.encode("utf-8")).decode("ascii"),
        }
    )


# ------------------------------------------------------------------ appels HTTP


def _requete(url: str, entetes: dict, timeout: int = TIMEOUT_DEFAUT) -> bytes:
    requete = urllib.request.Request(url, headers={"User-Agent": "PilotageSI/0.16 (BlueKango)", **entetes})
    with urllib.request.urlopen(requete, timeout=timeout) as reponse:
        return reponse.read()


def obtenir_jeton(url: str, login: str, mot_de_passe: str, timeout: int = TIMEOUT_DEFAUT) -> str:
    """Jeton Bearer via GET /app/rest/login?timeout=300 (Authorization: Basic)."""
    identifiants = base64.b64encode(f"{login}:{mot_de_passe}".encode("utf-8")).decode("ascii")
    brut = _requete(
        f"{url}/app/rest/login?timeout=300",
        {"Authorization": f"Basic {identifiants}", "Cookie": "BMS_LOCALE=fr"},
        timeout,
    )
    donnees = json.loads(brut.decode("utf-8"))
    jeton = (donnees.get("data") or {}).get("token")
    if not jeton:
        raise ValueError("Réponse de login BlueKango sans jeton")
    return str(jeton)


def exporter_saisies(
    url: str, jeton: str, export_id: int, since: str | None = None, timeout: int = TIMEOUT_DEFAUT
) -> list[dict]:
    """Export paginé des saisies de la BlueApp configurée."""
    entetes = {"Authorization": f"Bearer {jeton}", "Cookie": "BMS_LOCALE=fr"}
    saisies: list[dict] = []
    page = 1
    while True:
        params = f"page={page}&limit=200"
        if since:
            params += f"&since={since}"
        brut = _requete(f"{url}/app/rest/entries/export/{export_id}?{params}", entetes, timeout)
        reponse = json.loads(brut.decode("utf-8"))
        lot = reponse.get("data") or []
        saisies.extend(lot)
        total = reponse.get("count")
        page += 1
        if not lot or (isinstance(total, int) and len(saisies) >= total) or page > 100:
            break
    return saisies


# ------------------------------------------------------------------- mappages


def _en_texte(valeur) -> str | None:
    """Convertit n'importe quelle valeur BK en texte simple.

    L'export BlueKango peut renvoyer une chaîne, une liste (choix multiple,
    parfois même pour un champ à choix unique) ou un dictionnaire ; cette
    fonction garantit qu'aucun traitement en aval ne reçoive autre chose
    qu'une chaîne (ou None).
    """
    if valeur is None:
        return None
    if isinstance(valeur, str):
        return valeur.strip() or None
    if isinstance(valeur, (int, float, bool)):
        return str(valeur)
    if isinstance(valeur, dict):
        valeur = list(valeur.values())
    if isinstance(valeur, list):
        elements = [_en_texte(e) for e in valeur]
        elements = [e for e in elements if e]
        if not elements:
            return None
        return elements[0] if len(elements) == 1 else " ; ".join(elements)
    return str(valeur).strip() or None


def sans_accents(texte) -> str:
    texte = _en_texte(texte) or ""
    return "".join(
        c for c in unicodedata.normalize("NFKD", texte.lower().strip()) if not unicodedata.combining(c)
    )


MAP_STATUTS = {
    "a_demarrer": "a_faire",
    "a_faire": "a_faire",
    "nouvelle": "a_faire",
    "non_demarree": "a_faire",
    "a_planifier": "a_faire",
    "en_cours": "en_cours",
    "en_cours_de_realisation": "en_cours",
    "en_poursuite": "en_cours",
    "terminee": "terminee",
    "termine": "terminee",
    "cloturee": "terminee",
    "cloture": "terminee",
    "realisee": "terminee",
    "soldee": "terminee",
    "bloquee": "bloquee",
    "suspendue": "bloquee",
    "en_attente": "bloquee",
    "en_pause": "bloquee",
    "abandonnee": "abandonnee",
    "annulee": "abandonnee",
    "abandon": "abandonnee",
}

MAP_PRIORITES = {
    "basse": "basse",
    "faible": "basse",
    "mineure": "basse",
    "moyenne": "moyenne",
    "normale": "moyenne",
    "haute": "haute",
    "forte": "haute",
    "elevee": "haute",
    "importante": "haute",
    "critique": "critique",
    "urgente": "critique",
    "majeure": "critique",
    "vitale": "critique",
}


def mapper_statut(valeur) -> str:
    if isinstance(valeur, list):
        valeur = _en_texte(valeur)
    if not valeur:
        return "a_faire"
    cle = sans_accents(valeur).replace(" ", "_").replace("-", "_")
    for fragment, etat in (
        ("en_cours_de", "en_cours"),
        ("en_cours", "en_cours"),
        ("clotur", "terminee"),
        ("termin", "terminee"),
        ("realis", "terminee"),
        ("bloqu", "bloquee"),
        ("abandonn", "abandonnee"),
        ("annul", "abandonnee"),
        ("suspend", "bloquee"),
        ("a_faire", "a_faire"),
        ("demarr", "a_faire"),
        ("planifi", "a_faire"),
    ):
        if fragment in cle:
            return etat
    return MAP_STATUTS.get(cle, "a_faire")


def mapper_priorite(valeur) -> str:
    if isinstance(valeur, list):
        valeur = _en_texte(valeur)
    if not valeur:
        return "moyenne"
    cle = sans_accents(valeur).replace(" ", "_")
    for fragment, priorite in (
        ("critiqu", "critique"),
        ("urgent", "critique"),
        ("majeur", "critique"),
        ("vital", "critique"),
        ("fort", "haute"),
        ("haut", "haute"),
        ("eleve", "haute"),
        ("important", "haute"),
        ("faibl", "basse"),
        ("bas", "basse"),
        ("mineur", "basse"),
    ):
        if fragment in cle:
            return priorite
    return MAP_PRIORITES.get(cle, "moyenne")


def normalise_date(valeur) -> str | None:
    """Timestamp (s), dd/mm/yyyy ou yyyy-mm-dd → 'YYYY-MM-DD'."""
    if isinstance(valeur, (list, dict)):
        valeur = _en_texte(valeur)
    if valeur is None or valeur == "":
        return None
    if isinstance(valeur, (int, float)):
        try:
            return datetime.fromtimestamp(valeur).strftime("%Y-%m-%d")
        except (ValueError, OSError, OverflowError):
            return None
    texte = str(valeur).strip()
    for candidat in (texte, texte.split("T")[0], texte.split(" ")[0]):
        for format_ in ("%Y-%m-%d", "%d/%m/%Y"):
            try:
                return datetime.strptime(candidat, format_).strftime("%Y-%m-%d")
            except ValueError:
                continue
    try:
        return datetime.fromtimestamp(int(texte)).strftime("%Y-%m-%d")
    except (ValueError, OSError):
        return None


CLE_NOMS_DICT = ("nomprenom", "nom_prenom", "nomPrenom", "nom", "prenom", "libelle", "name", "value")


def extraire_noms(valeur) -> list[str]:
    """Champ à choix multiple BK (liste ou texte séparé par ; / ,) → liste de noms.

    Les éléments de liste peuvent être des chaînes ou des dictionnaires
    ({"nomprenom": …}, {"nom": …, "prenom": …}…) — l'export BK varie selon
    la configuration de la BlueApp.
    """
    if valeur is None:
        return []
    if isinstance(valeur, dict):
        valeur = [valeur]
    if isinstance(valeur, list):
        elements = valeur
    else:
        elements = str(valeur).replace("\n", ";").replace(",", ";").split(";")
    noms = []
    for element in elements:
        if isinstance(element, dict):
            nom = None
            for cle in CLE_NOMS_DICT:
                if element.get(cle):
                    nom = str(element[cle]).strip()
                    break
            if nom is None:
                nom = " ".join(str(v) for v in element.values() if v).strip()
        else:
            nom = str(element).strip()
        if nom:
            noms.append(nom)
    return noms


# ------------------------------------------------------------------ synchronisation


# état action PilotageSI → statut projet (fiche projet synchronisée)
STATUT_PROJET_PAR_ETAT = {
    "a_faire": "ideation",
    "en_cours": "en_cours",
    "bloquee": "en_pause",
    "terminee": "termine",
    "abandonnee": "annule",
}


def _champs_source(entree: dict) -> str:
    return json.dumps(entree, ensure_ascii=False)


async def _code_projet_unique(db: AsyncSession, projet: Projet) -> str:
    """Génère un code PRJ-AAAA-NNNN libre (même convention que la création manuelle)."""
    if projet.code:
        return projet.code
    n = await db.scalar(select(func.count(Projet.id))) or 0
    annee = (projet.date_debut or str(datetime.now(UTC).year))[:4]
    code = f"PRJ-{annee}-{n + 1:04d}"
    while (await db.scalars(select(Projet.id).where(Projet.code == code))).first() is not None:
        n += 1
        code = f"PRJ-{annee}-{n + 1:04d}"
    return code


async def _synchroniser_projet(db: AsyncSession, utilisateur_id: int | None, entree: dict,
                               n_saisie: int, champs: dict,
                               si_ids_fallback: list[int] | None = None) -> Projet:
    """Crée ou met à jour le projet lié à une saisie BlueKango (même fonctionnement
    que Projets : tâches, budget, Gantt, documents GED, commentaires).

    Rattachements SI : sites concernés ↔ noms des SI ; si aucun site ne porte le
    nom d'un SI, héritage des rattachements de l'action (`si_ids_fallback`). À
    la mise à jour, les rattachements ne sont (re)posés que si le projet n'en a
    aucun (auto-réparation, les choix locaux sont préservés)."""
    projet = (await db.scalars(
        select(Projet).where(Projet.origine == "bluekango", Projet.objet_origine_id == n_saisie)
    )).first()
    statut = STATUT_PROJET_PAR_ETAT.get(champs["etat"], "en_cours")
    # sites concernés ↔ noms des SI, sinon héritage des rattachements de l'action
    sis = (await db.scalars(select(SI))).all()
    si_par_nom = {sans_accents(s.nom): s.id for s in sis}
    si_ids = [si_par_nom[sans_accents(site)] for site in extraire_noms(
        entree.get("sites_concernes_choix_multiple_possible")
    ) if sans_accents(site) in si_par_nom]
    if not si_ids and si_ids_fallback:
        si_ids = list(si_ids_fallback)
    if projet is None:
        projet = Projet(
            nom=str(champs["libelle"])[:200],
            description=champs["description"],
            origine="bluekango",
            objet_origine_id=n_saisie,
            statut=statut,
            priorite=champs["priorite"],
            date_debut=champs["date_debut"],
            date_fin=champs["date_cible"],
            avancement=100 if champs["etat"] == "terminee" else 0,
        )
        projet.code = await _code_projet_unique(db, projet)
        db.add(projet)
        await db.flush()
        if si_ids:
            await set_si_ids(db, "projet", projet.id, si_ids)
        await log_audit(db, utilisateur_id, "CREATE", "projet_bluekango", projet.id,
                        {"code": projet.code, "n_saisie": n_saisie}, None)
    else:
        projet.nom = str(champs["libelle"])[:200]
        projet.description = champs["description"]
        projet.statut = statut
        projet.priorite = champs["priorite"]
        projet.date_debut = champs["date_debut"]
        projet.date_fin = champs["date_cible"]
        if champs["etat"] == "terminee":
            projet.avancement = 100
        # auto-réparation : projet sans aucun rattachement SI (imports anciens)
        if si_ids and not await get_si_ids(db, "projet", projet.id):
            await set_si_ids(db, "projet", projet.id, si_ids)
        await log_audit(db, utilisateur_id, "UPDATE", "projet_bluekango", projet.id,
                        {"code": projet.code, "n_saisie": n_saisie, "statut": statut}, None)
    return projet


async def synchroniser(db: AsyncSession, utilisateur_id: int | None, saisies: list[dict]) -> dict:
    """Crée / met à jour les actions d'origine « bluekango » depuis les saisies BK.

    Règles (validées) : BK écrase les champs mappés ; l'avancement local et les
    éléments locaux (preuves, rattachements SI) sont préservés ; pilote BK
    apparié par nom/prénom aux comptes, sans correspondance → pas de responsable
    (nom conservé dans les métadonnées) ; rattachement SI automatique à la
    création si un site concerné porte le nom d'un SI.
    """
    utilisateurs = (await db.scalars(select(Utilisateur))).all()
    par_nom = {}
    for u in utilisateurs:
        for variante in (
            sans_accents(f"{u.prenom or ''} {u.nom or ''}"),
            sans_accents(f"{u.nom or ''} {u.prenom or ''}"),
        ):
            if variante.strip():
                par_nom.setdefault(variante, u.id)
    sis = (await db.scalars(select(SI))).all()
    si_par_nom = {sans_accents(s.nom): s.id for s in sis}

    creees = mises_a_jour = ignorees = 0
    erreurs: list[str] = []

    for entree in saisies:
        try:
            n_saisie = int(_en_texte(entree.get("n_de_saisie")))
        except (TypeError, ValueError):
            ignorees += 1
            erreurs.append(f"Saisie sans n° exploitable : {entree.get('concat_n_et_nom_de_laction') or '?'}")
            continue

        libelle = (
            _en_texte(entree.get("concat_n_et_nom_de_laction"))
            or _en_texte(entree.get("nom_de_laction_pour_avoir_de_laide_pour_formuler_v"))
            or f"Action BK n° {n_saisie}"
        )
        description = " \n\n".join(
            partie
            for partie in (
                _en_texte(entree.get("objectif_pour_avoir_de_laide_pour_formuler_votre_o")),
                _en_texte(entree.get("description_de_laction_ne_pas_utiliser")),
                _en_texte(entree.get("commentaire")),
            )
            if partie
        ) or None
        etat = mapper_statut(entree.get("statut_2") or entree.get("statut"))
        priorite = mapper_priorite(entree.get("priorite") or entree.get("priorite_2"))
        date_cible = normalise_date(
            entree.get("date_de_fin_previsionnelle") or entree.get("date_de_cloture")
        )
        date_cloture = normalise_date(
            entree.get("date_de_fin_reelle") or entree.get("date_de_fin_reelle_ne_pas_utiliser")
        )
        pilotes = extraire_noms(entree.get("pilotes_choix_multiple_possible"))
        responsable_id = None
        for pilote in pilotes:
            responsable_id = par_nom.get(sans_accents(pilote))
            if responsable_id:
                break
        date_debut = normalise_date(entree.get("date_de_debut"))
        champs = {
            "libelle": libelle,
            "description": description,
            "etat": etat,
            "priorite": priorite,
            "date_debut": date_debut,
            "date_cible": date_cible,
        }
        # Projet lié (tâches / budget / Gantt / documents) — créé si absent, sinon écrasé
        projet = await _synchroniser_projet(db, utilisateur_id, entree, n_saisie, champs)

        action = (await db.scalars(
            select(Action).where(Action.origine == "bluekango", Action.objet_origine_id == n_saisie)
        )).first()
        si_ids_action: list[int] = []

        if action is None:
            action = Action(
                libelle=str(libelle)[:300],
                description=description,
                origine="bluekango",
                objet_origine_id=n_saisie,
                reference=f"BK-{n_saisie}"[:30],
                etat=etat,
                priorite=priorite,
                date_cible=date_cible,
                date_cloture=date_cloture,
                responsable_id=responsable_id,
                avancement=100 if etat == "terminee" else 0,
                source_data=_champs_source(entree),
                projet_id=projet.id,
            )
            db.add(action)
            await db.flush()
            # Rattachement SI initial : sites concernés ↔ nom des SI
            si_ids = [si_par_nom[sans_accents(site)] for site in extraire_noms(
                entree.get("sites_concernes_choix_multiple_possible")
            ) if sans_accents(site) in si_par_nom]
            if si_ids:
                await set_si_ids(db, "action", action.id, si_ids)
                si_ids_action = si_ids
            creees += 1
            await log_audit(db, utilisateur_id, "CREATE", "action_bluekango", action.id,
                            {"reference": action.reference, "n_saisie": n_saisie}, None)
        else:
            action.libelle = str(libelle)[:300]
            action.description = description
            action.etat = etat
            action.priorite = priorite
            action.date_cible = date_cible
            action.date_cloture = date_cloture
            action.responsable_id = responsable_id
            if etat == "terminee":
                action.avancement = 100
            action.source_data = _champs_source(entree)
            # les anciens imports (sans projet) sont rattachés au prochain import
            action.projet_id = projet.id
            si_ids_action = await get_si_ids(db, "action", action.id)
            mises_a_jour += 1
            await log_audit(db, utilisateur_id, "UPDATE", "action_bluekango", action.id,
                            {"reference": action.reference, "n_saisie": n_saisie, "etat": etat}, None)

        # Le projet hérite des rattachements SI de l'action s'il n'en a aucun
        # (auto-réparation des projets créés avant la reconnaissance des sites)
        if si_ids_action and not await get_si_ids(db, "projet", projet.id):
            await set_si_ids(db, "projet", projet.id, si_ids_action)

    await log_audit(db, utilisateur_id, "CREATE", "bluekango_import", None,
                    {"creees": creees, "mises_a_jour": mises_a_jour, "ignorees": ignorees}, None)
    return {
        "creees": creees,
        "mises_a_jour": mises_a_jour,
        "ignorees": ignorees,
        "total": len(saisies),
        "erreurs": erreurs,
    }


async def lier_projet(db: AsyncSession, utilisateur_id: int | None, action: Action) -> Projet:
    """Crée (ou retrouve) le projet lié d'une action BlueKango déjà importée.

    Sert aux actions importées avant l'ajout du projet lié : les données
    nécessaires sont reconstituées depuis la fiche action et le JSON de source
    BlueKango, sans nouvel appel à l'API BK.
    """
    if action.origine != "bluekango":
        raise ValueError("Seules les actions d'origine BlueKango ont un projet lié")
    try:
        entree = json.loads(action.source_data) if action.source_data else {}
    except ValueError:
        entree = {}
    if not isinstance(entree, dict):
        entree = {}
    n_saisie = action.objet_origine_id or 0
    if not n_saisie:
        try:
            n_saisie = int(_en_texte(entree.get("n_de_saisie")))
        except (TypeError, ValueError):
            raise ValueError("Action sans n° de saisie BlueKango exploitable")
    champs = {
        "libelle": action.libelle,
        "description": action.description,
        "etat": action.etat,
        "priorite": action.priorite,
        "date_debut": normalise_date(entree.get("date_de_debut")),
        "date_cible": action.date_cible,
    }
    si_ids_action = await get_si_ids(db, "action", action.id)
    projet = await _synchroniser_projet(
        db, utilisateur_id, entree, n_saisie, champs, si_ids_fallback=si_ids_action
    )
    action.projet_id = projet.id
    await log_audit(db, utilisateur_id, "UPDATE", "action_bluekango", action.id,
                    {"projet_lie": projet.id, "n_saisie": n_saisie}, None)
    return projet


async def importer_depuis_api(db: AsyncSession, utilisateur_id: int | None, depuis_dernier: bool = True) -> dict:
    """Import manuel complet : login → export paginé (incrémental si demandé) → synchro."""
    config = await lire_config(db)
    if not config or not config.get("login") or not config.get("mot_de_passe"):
        raise ValueError("Intégration BlueKango non configurée (Administration → Intégrations)")

    dernier = await db.get(Parametre, CLE_DERNIER_IMPORT)
    since = None
    if depuis_dernier and dernier is not None:
        try:
            since = json.loads(dernier.valeur).get("date")
        except ValueError:
            since = None

    def _appel() -> list[dict]:
        jeton = obtenir_jeton(config["url"], config["login"], config["mot_de_passe"])
        return exporter_saisies(config["url"], jeton, config["export_id"], since=since)

    saisies = await asyncio.to_thread(_appel)
    resultat = await synchroniser(db, utilisateur_id, saisies)
    param = await db.get(Parametre, CLE_DERNIER_IMPORT)
    if param is None:
        param = Parametre(cle=CLE_DERNIER_IMPORT, valeur="")
        db.add(param)
    maintenant = datetime.now(UTC)
    param.valeur = json.dumps(
        {"date": maintenant.strftime("%Y-%m-%d"), "quand": maintenant.isoformat(timespec="seconds"), **resultat},
        ensure_ascii=False,
    )
    return resultat
