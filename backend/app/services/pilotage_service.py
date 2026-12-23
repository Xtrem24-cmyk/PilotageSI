"""Pilotage consolidé : alertes, indicateurs KPI et instantanés (historisation).

Les alertes regroupent ce qui demande une action : projets/actions en retard,
contrats arrivant à échéance (≤ 90 j), PAS à réviser, bulletins CVE à traiter,
autorisations RGPD en attente de validation et sauvegarde trop ancienne.

Les instantanés KPI (un par jour) alimentent les courbes d'évolution des
tableaux de bord — cf. `POST /ops/kpi/instantane` et l'auto-capture du
tableau de bord global.
"""

from __future__ import annotations

import json
from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.action import Action
from app.models.audit import Audit
from app.models.conformite import EvaluationExigence, Exigence, ReferentielConformite
from app.models.ged import Document
from app.models.has import EvaluationHas
from app.models.kpi import InstantaneKpi
from app.models.ops import Sauvegarde
from app.models.preuve import Preuve
from app.models.projet import Projet
from app.models.rgpd import Autorisation
from app.models.risque import Risque, ScenarioRisque
from app.models.si import RattachementSI
from app.models.veille import Cve
from app.services.conformite_service import taux_conformite, taux_conformite_has, taux_maturite
from app.services.si_service import filtre_si

JOURS_ALERTE_CONTRAT = 90
JOURS_ALERTE_SAUVEGARDE = 7
DELTA_ALERTE_SAUVEGARDE = 2  # un projet/action en retard de ≥ 2 j passe en urgence haute


def _retard_jours(date_texte: str, aujourd_hui: date) -> int:
    try:
        return (aujourd_hui - date.fromisoformat(date_texte)).days
    except ValueError:
        return 0


async def _ids_par_si(db: AsyncSession, objet_type: str, si_ids: list[int]) -> set[int]:
    if not si_ids:
        return set()
    liens = (await db.scalars(
        select(RattachementSI.objet_id).where(
            RattachementSI.objet_type == objet_type, RattachementSI.si_id.in_(si_ids)
        )
    )).all()
    return set(liens)


async def collecter_alertes(db: AsyncSession, perimetre: list[int]) -> list[dict]:
    """Liste consolidée des alertes ouvertes (toutes catégories)."""
    aujourd_hui = date.today()
    iso_aujourdhui = aujourd_hui.isoformat()
    alertes: list[dict] = []

    def _ajout(categorie: str, titre: str, detail: str, lien: str, urgence: str):
        alertes.append({
            "categorie": categorie, "titre": titre, "detail": detail,
            "lien": lien, "urgence": urgence,
        })

    # --- Projets en retard ---------------------------------------------------
    q_projets = select(Projet)
    q_projets = filtre_si(q_projets, "projet", perimetre, Projet.id)
    for projet in (await db.scalars(q_projets)).all():
        if projet.statut in ("termine", "annule") or not projet.date_fin:
            continue
        if projet.avancement >= 100 or projet.date_fin >= iso_aujourdhui:
            continue
        retard = _retard_jours(projet.date_fin, aujourd_hui)
        _ajout(
            "projets",
            projet.nom,
            f"Échéance dépassée depuis {retard} j (prévue le {projet.date_fin}), avancement {projet.avancement} %",
            "/suivi-projets",
            "haute" if retard >= DELTA_ALERTE_SAUVEGARDE else "moyenne",
        )

    # --- Actions en retard ---------------------------------------------------
    q_actions = select(Action).where(Action.etat.in_(("a_faire", "en_cours", "bloquee")))
    q_actions = filtre_si(q_actions, "action", perimetre, Action.id)
    for action in (await db.scalars(q_actions)).all():
        if not action.date_cible or action.date_cible >= iso_aujourdhui:
            continue
        retard = _retard_jours(action.date_cible, aujourd_hui)
        _ajout(
            "actions",
            action.libelle[:120],
            f"Échéance dépassée depuis {retard} j (cible le {action.date_cible}), état « {action.etat} »",
            "/actions",
            "haute" if retard >= DELTA_ALERTE_SAUVEGARDE or action.priorite == "critique" else "moyenne",
        )

    # --- Contrats arrivant à échéance (≤ 90 j) -------------------------------
    from app.models.prestataire import ContratPrestataire, Prestataire

    q_contrats = select(ContratPrestataire, Prestataire).join(
        Prestataire, ContratPrestataire.prestataire_id == Prestataire.id
    )
    q_contrats = filtre_si(q_contrats, "prestataire", perimetre, Prestataire.id)
    for contrat, prestataire in (await db.execute(q_contrats)).all():
        if contrat.statut != "actif" or not contrat.date_fin:
            continue
        jours = (date.fromisoformat(contrat.date_fin) - aujourd_hui).days
        if jours > JOURS_ALERTE_CONTRAT:
            continue
        detail = (
            f"Échéance le {contrat.date_fin} (dans {jours} j)"
            + (f" — tacite reconduction" if contrat.renouvellement_auto else "")
        )
        _ajout(
            "contrats",
            f"{prestataire.nom} — {contrat.libelle}",
            detail,
            "/cartographie",
            "haute" if jours < 30 else "moyenne",
        )

    # --- PAS à réviser -------------------------------------------------------
    q_pas = select(Prestataire)
    q_pas = filtre_si(q_pas, "prestataire", perimetre, Prestataire.id)
    for prestataire in (await db.scalars(q_pas)).all():
        if prestataire.pas_statut == "a_reviser":
            _ajout(
                "pas",
                prestataire.nom,
                f"PAS à réviser (statut « a_reviser »), dernière révision : {prestataire.pas_date or 'inconnue'}",
                "/cartographie",
                "moyenne",
            )
        elif prestataire.pas_prochaine_revision and prestataire.pas_prochaine_revision < iso_aujourdhui:
            _ajout(
                "pas",
                prestataire.nom,
                f"Prochaine révision du PAS dépassée (prévue le {prestataire.pas_prochaine_revision})",
                "/cartographie",
                "moyenne",
            )

    # --- CVE à traiter -------------------------------------------------------
    for bulletin in (await db.scalars(select(Cve))).all():
        if bulletin.statut in ("non_concerne", "traite"):
            continue
        score = f", score {bulletin.score}" if bulletin.score is not None else ""
        _ajout(
            "cve",
            bulletin.reference,
            f"Statut « {bulletin.statut} »{score} — {bulletin.titre[:110]}",
            "/veille",
            "haute" if bulletin.statut in ("concerne", "en_cours") else "moyenne",
        )

    # --- Autorisations RGPD en attente --------------------------------------
    for autorisation in (await db.scalars(select(Autorisation))).all():
        if autorisation.statut != "soumise":
            continue
        etapes_attente = [e.nom for e in autorisation.etapes if e.statut == "en_attente"]
        _ajout(
            "autorisations",
            autorisation.titre,
            "En attente de validation : " + (", ".join(etapes_attente) or "étapes à traiter"),
            "/rgpd",
            "moyenne",
        )

    # --- Sauvegarde trop ancienne -------------------------------------------
    derniere = (await db.scalars(select(Sauvegarde).order_by(Sauvegarde.id.desc()).limit(1))).first()
    if derniere is None:
        _ajout(
            "sauvegarde",
            "Aucune sauvegarde enregistrée",
            "Lancez une sauvegarde depuis Administration → Sauvegardes",
            "/admin",
            "haute",
        )
    else:
        try:
            age = (datetime.now() - datetime.fromisoformat(derniere.cree_le[:19])).days
        except ValueError:
            age = JOURS_ALERTE_SAUVEGARDE + 1
        if age >= JOURS_ALERTE_SAUVEGARDE:
            _ajout(
                "sauvegarde",
                f"Dernière sauvegarde il y a {age} j",
                f"Sauvegarde « {derniere.nom_fichier} » du {derniere.cree_le[:10]}",
                "/admin",
                "haute",
            )

    return alertes


CATEGORIES_ALERTES = {
    "projets": "Projets en retard",
    "actions": "Actions en retard",
    "contrats": "Contrats et licences à échéance",
    "pas": "PAS à réviser",
    "cve": "Veille CVE à traiter",
    "autorisations": "Autorisations RGPD en attente",
    "sauvegarde": "Sauvegardes",
}

URGENCES = ("haute", "moyenne", "faible")


async def collecter_kpis(db: AsyncSession, perimetre: list[int]) -> dict:
    """Indicateurs consolidés du jour (métriques du tableau de bord global)."""
    aujourd_hui = date.today()
    iso_aujourdhui = aujourd_hui.isoformat()

    q_projets = select(Projet)
    q_projets = filtre_si(q_projets, "projet", perimetre, Projet.id)
    projets = (await db.scalars(q_projets)).all()
    projets_en_retard = [
        p for p in projets
        if p.statut not in ("termine", "annule") and p.date_fin and p.date_fin < iso_aujourdhui and p.avancement < 100
    ]

    q_actions = select(Action).where(Action.etat.in_(("a_faire", "en_cours", "bloquee")))
    q_actions = filtre_si(q_actions, "action", perimetre, Action.id)
    actions_ouvertes = (await db.scalars(q_actions)).all()
    actions_en_retard = [a for a in actions_ouvertes if a.date_cible and a.date_cible < iso_aujourdhui]

    q_risques = select(Risque)
    q_risques = filtre_si(q_risques, "risque", perimetre, Risque.id)
    risque_ids = [r.id for r in (await db.scalars(q_risques)).all()]
    scenarios_brut = (
        (await db.scalars(select(ScenarioRisque).where(ScenarioRisque.phase == "brut"))).all()
        if risque_ids else []
    )
    risques_critiques = [s for s in scenarios_brut if s.risque_id in risque_ids and (s.criticite or 0) >= 8]

    evals_has = (await db.scalars(select(EvaluationHas))).all()
    taux_has = taux_conformite_has([e.statut for e in evals_has])

    from app.services.conformite_service import jointure_evaluations

    lignes_nis2 = (
        await db.execute(jointure_evaluations().where(ReferentielConformite.code == "NIS2"))
    ).all()
    taux_nis2 = taux_conformite([ev.statut for ev, _ex, _code in lignes_nis2])
    maturite_nis2 = taux_maturite([ev.maturite for ev, _ex, _code in lignes_nis2])

    cve_ouvertes = len([
        c for c in (await db.scalars(select(Cve))).all() if c.statut in ("nouvelle", "concerne", "en_cours")
    ])
    nb_documents = await db.scalar(select(func.count(Document.id)))
    nb_preuves = await db.scalar(select(func.count(Preuve.id)))
    audits_en_cours = len(
        (await db.scalars(select(Audit).where(Audit.statut == "en_cours"))).all()
    )

    return {
        "projets_total": len(projets),
        "projets_en_cours": sum(1 for p in projets if p.statut == "en_cours"),
        "projets_en_retard": len(projets_en_retard),
        "avancement_moyen": round(sum(p.avancement for p in projets) / len(projets), 1) if projets else 0,
        "budget_prevu": round(sum(p.budget_prevu or 0 for p in projets), 2),
        "budget_engage": round(sum(p.budget_engage or 0 for p in projets), 2),
        "actions_ouvertes": len(actions_ouvertes),
        "actions_en_retard": len(actions_en_retard),
        "risques_total": len(risque_ids),
        "risques_critiques": len(risques_critiques),
        "taux_has": taux_has,
        "taux_nis2": taux_nis2,
        "maturite_nis2": maturite_nis2,
        "cve_ouvertes": cve_ouvertes,
        "documents": nb_documents or 0,
        "preuves": nb_preuves or 0,
        "audits_en_cours": audits_en_cours,
    }


async def enregistrer_instantane(db: AsyncSession, valeurs: dict, jour: str | None = None) -> InstantaneKpi:
    """Enregistre (ou remplace) l'instantané KPI du jour — un seul par date."""
    jour = jour or date.today().isoformat()
    instantane = (await db.scalars(select(InstantaneKpi).where(InstantaneKpi.date == jour))).first()
    if instantane is None:
        instantane = InstantaneKpi(date=jour)
        db.add(instantane)
    instantane.valeurs = json.dumps(valeurs, ensure_ascii=False)
    return instantane
