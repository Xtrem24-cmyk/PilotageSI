"""Tests de l'intégration BlueKango : configuration, import, mapping, droits.

L'API BlueKango est simulée (monkeypatch de `obtenir_jeton` et
`exporter_saisies`) : aucun appel réseau n'est effectué. Les saisies
reproduisent fidèlement les balises de l'export BlueKango (n° 13).
"""

from __future__ import annotations

import json

import pytest

from app.services import bluekango_service

SAISIES_BK = [
    {
        "n_de_saisie": 101,
        "statut": "En cours",
        "statut_2": "En cours",
        "concat_n_et_nom_de_laction": "101 - Sécuriser les accès distants",
        "nom_de_laction_pour_avoir_de_laide_pour_formuler_v": "Sécuriser les accès distants",
        "objectif_pour_avoir_de_laide_pour_formuler_votre_o": (
            "Réduire l'exposition aux accès distants non maîtrisés"
        ),
        "commentaire": "Point fait en comité du 12/03/2026",
        "pilotes_choix_multiple_possible": "Martin Sophie",
        "priorite": "Haute",
        "date_de_debut": "01/03/2026",
        "date_de_fin_previsionnelle": "30/06/2026",
        "date_de_fin_reelle": None,
        "sites_concernes_choix_multiple_possible": "EHPAD Vihiers",
        "services_concernes_choix_multiple_possible": "Direction",
        "instances": "CSE",
        "processus": "Sécurité",
        "elements_de_preuve": "Matrice des comptes distants",
        "tdc_3043": [
            {
                "nomprenom": "Martin Sophie",
                "date": "05/04/2026",
                "nouveau_commentaire": "Premier point d'avancement",
            }
        ],
    },
    {
        "n_de_saisie": 102,
        "statut": "Clôturée",
        "statut_2": "Clôturée",
        "concat_n_et_nom_de_laction": "102 - Mise à jour des chartes",
        "pilotes_choix_multiple_possible": "Inconnu Absent",
        "priorite": "Faible",
        "date_de_fin_previsionnelle": 1750118400,  # timestamp → 2025-06-17
        "date_de_fin_reelle": "2026-06-20",
        "sites_concernes_choix_multiple_possible": "Direction Commune",
        "elements_de_preuve": None,
    },
]


@pytest.fixture()
def api_bk(monkeypatch):
    """Simule l'API BlueKango (login + export paginé) et capture les paramètres."""
    capture: dict = {}

    def faux_jeton(url, login, mot_de_passe, timeout=bluekango_service.TIMEOUT_DEFAUT):
        assert login == "svc-api"
        assert mot_de_passe == "S3cret!"
        capture["login"] = login
        return "jeton-factice"

    def faux_export(url, jeton, export_id, since=None, timeout=bluekango_service.TIMEOUT_DEFAUT):
        capture["jeton"] = jeton
        capture["export_id"] = export_id
        capture["since"] = since
        return json.loads(json.dumps(SAISIES_BK))  # copie fraîche à chaque appel

    monkeypatch.setattr(bluekango_service, "obtenir_jeton", faux_jeton)
    monkeypatch.setattr(bluekango_service, "exporter_saisies", faux_export)
    return capture


def _action_par_reference(client, auth_headers, reference):
    reponse = client.get("/api/v1/actions?limite=1000", headers=auth_headers)
    assert reponse.status_code == 200, reponse.text
    for action in reponse.json():
        if action["reference"] == reference:
            return action
    return None


def test_config_cycle(client, auth_headers):
    """GET → non configurée ; PUT → configurée (jamais de mot de passe en
    retour) ; PUT sans mot de passe → conservé."""
    reponse = client.put(
        "/api/v1/bluekango/config",
        json={
            "url": "https://app.bluekango.com/hplh_Levre/",
            "export_id": 13,
            "login": "svc-api",
            "mot_de_passe": "S3cret!",
        },
        headers=auth_headers,
    )
    assert reponse.status_code == 200, reponse.text
    config = reponse.json()
    assert config["configuree"] is True
    assert config["export_id"] == 13
    assert config["login"] == "svc-api"
    assert "mot_de_passe" not in config

    reponse = client.get("/api/v1/bluekango/config", headers=auth_headers)
    assert reponse.status_code == 200
    assert reponse.json()["configuree"] is True
    assert "mot_de_passe" not in reponse.json()

    # Mot de passe vide → conservé ; seul l'export change
    reponse = client.put(
        "/api/v1/bluekango/config",
        json={
            "url": "https://app.bluekango.com/hplh_Levre/",
            "export_id": 14,
            "login": "svc-api",
            "mot_de_passe": "",
        },
        headers=auth_headers,
    )
    assert reponse.status_code == 200
    config = reponse.json()
    assert config["export_id"] == 14
    assert config["configuree"] is True
    # Retour à l'export 13 pour les autres tests
    client.put(
        "/api/v1/bluekango/config",
        json={"url": "https://app.bluekango.com/hplh_Levre/", "export_id": 13, "login": "svc-api"},
        headers=auth_headers,
    )


def test_import_cree_puis_mise_a_jour(client, auth_headers, api_bk):
    """1er import → 2 créations ; 2e import → mises à jour (BK écrase les champs
    mappés, les rattachements SI locaux sont préservés)."""
    # Pilote BK apparié par nom/prénom à un compte PilotageSI
    reponse = client.post(
        "/api/v1/utilisateurs",
        json={
            "email": "sophie.martin@local",
            "nom": "Martin",
            "prenom": "Sophie",
            "mot_de_passe": "MotDePasse!2026",
            "role": "utilisateur",
        },
        headers=auth_headers,
    )
    assert reponse.status_code in (200, 201), reponse.text
    id_martin = reponse.json()["id"]

    # --- 1er import (complet : depuis_dernier=False → pas de since)
    reponse = client.post(
        "/api/v1/bluekango/importer",
        json={"depuis_dernier": False},
        headers=auth_headers,
    )
    assert reponse.status_code == 200, reponse.text
    resultat = reponse.json()
    assert resultat["creees"] == 2
    assert resultat["mises_a_jour"] == 0
    assert resultat["total"] == 2
    assert api_bk["jeton"] == "jeton-factice"
    assert api_bk["export_id"] == 13
    assert api_bk["since"] is None

    action_101 = _action_par_reference(client, auth_headers, "BK-101")
    assert action_101 is not None
    assert action_101["libelle"] == "101 - Sécuriser les accès distants"
    assert action_101["origine"] == "bluekango"
    assert action_101["objet_origine_id"] == 101
    assert action_101["etat"] == "en_cours"
    assert action_101["priorite"] == "haute"
    assert action_101["date_cible"] == "2026-06-30"
    assert action_101["date_cloture"] is None
    assert action_101["responsable_id"] == id_martin
    # Rattachement SI automatique : site « EHPAD Vihiers » ↔ SI du même nom
    assert 2 in action_101["si_ids"]
    source = json.loads(action_101["source_data"])
    assert source["elements_de_preuve"] == "Matrice des comptes distants"
    assert source["tdc_3043"][0]["nouveau_commentaire"] == "Premier point d'avancement"

    action_102 = _action_par_reference(client, auth_headers, "BK-102")
    assert action_102 is not None
    assert action_102["etat"] == "terminee"
    assert action_102["avancement"] == 100
    assert action_102["date_cloture"] == "2026-06-20"
    assert action_102["date_cible"] == "2025-06-17"  # timestamp → ISO
    assert action_102["responsable_id"] is None  # pilote sans compte → aucun responsable

    # --- 2e import incrémental : BK passe la saisie 101 en « Clôturée »
    SAISIES_BK[0]["statut"] = "Clôturée"
    SAISIES_BK[0]["statut_2"] = "Clôturée"
    reponse = client.post(
        "/api/v1/bluekango/importer",
        json={"depuis_dernier": True},
        headers=auth_headers,
    )
    assert reponse.status_code == 200, reponse.text
    resultat = reponse.json()
    assert resultat["creees"] == 0
    assert resultat["mises_a_jour"] == 2
    assert isinstance(api_bk["since"], str)  # date du dernier import envoyée à BK

    action_101 = _action_par_reference(client, auth_headers, "BK-101")
    assert action_101["etat"] == "terminee"
    assert action_101["avancement"] == 100
    assert 2 in action_101["si_ids"]  # rattachement local préservé

    # La date du dernier import est mémorisée (paramètre interne)
    reponse = client.get("/api/v1/bluekango/config", headers=auth_headers)
    dernier = reponse.json()["dernier_import"]
    assert dernier is not None
    assert dernier["creees"] == 0
    assert dernier["mises_a_jour"] == 2


def test_import_sans_config(client, auth_headers):
    """Import sans configuration préalable → 400 explicite.

    Doit rester le premier test d'import de ce fichier (aucune config posée)."""
    # Sécurité : retire toute config résiduelle en réinitialisant via la base
    import asyncio

    from sqlalchemy import delete

    from app.models.ops import Parametre
    from app.core.database import AsyncSessionLocal

    async def _purge():
        async with AsyncSessionLocal() as session:
            await session.execute(
                delete(Parametre).where(Parametre.cle.in_(
                    (bluekango_service.CLE_CONFIG, bluekango_service.CLE_DERNIER_IMPORT)
                ))
            )
            await session.commit()

    asyncio.run(_purge())

    reponse = client.post(
        "/api/v1/bluekango/importer",
        json={"depuis_dernier": False},
        headers=auth_headers,
    )
    assert reponse.status_code == 400
    assert "non configurée" in reponse.json()["detail"]


def test_config_acces_refuse_non_admin(client, auth_headers):
    """Un utilisateur simple n'accède pas à la configuration BlueKango."""
    reponse = client.post(
        "/api/v1/utilisateurs",
        json={
            "email": "basique.bk@local",
            "nom": "Basique",
            "prenom": "BK",
            "mot_de_passe": "MotDePasse!2026",
            "role": "utilisateur",
        },
        headers=auth_headers,
    )
    assert reponse.status_code in (200, 201), reponse.text
    reponse = client.post(
        "/api/v1/auth/login",
        json={"email": "basique.bk@local", "mot_de_passe": "MotDePasse!2026"},
    )
    assert reponse.status_code == 200, reponse.text
    entetes = {"Authorization": f"Bearer {reponse.json()['access_token']}"}

    assert client.get("/api/v1/bluekango/config", headers=entetes).status_code == 403
    assert client.post("/api/v1/bluekango/importer", json={}, headers=entetes).status_code == 403


def test_mapping_statuts_priorites_dates():
    """Mapping par fragments : libellés BK courants → états/priorités PilotageSI."""
    assert bluekango_service.mapper_statut("En cours de réalisation") == "en_cours"
    assert bluekango_service.mapper_statut("Clôturée") == "terminee"
    assert bluekango_service.mapper_statut("Réalisée") == "terminee"
    assert bluekango_service.mapper_statut("Bloquée") == "bloquee"
    assert bluekango_service.mapper_statut("Abandonnée") == "abandonnee"
    assert bluekango_service.mapper_statut("À démarrer") == "a_faire"
    assert bluekango_service.mapper_statut(None) == "a_faire"
    assert bluekango_service.mapper_statut("Libellé inconnu") == "a_faire"

    assert bluekango_service.mapper_priorite("Haute") == "haute"
    assert bluekango_service.mapper_priorite("Très élevée") == "haute"
    assert bluekango_service.mapper_priorite("Faible") == "basse"
    assert bluekango_service.mapper_priorite("Urgente") == "critique"
    assert bluekango_service.mapper_priorite(None) == "moyenne"
    assert bluekango_service.mapper_priorite("Autre chose") == "moyenne"

    assert bluekango_service.normalise_date(1750118400) == "2025-06-17"
    assert bluekango_service.normalise_date("30/06/2026") == "2026-06-30"
    assert bluekango_service.normalise_date("2026-06-30") == "2026-06-30"
    assert bluekango_service.normalise_date("2026-06-30T14:00:00") == "2026-06-30"
    assert bluekango_service.normalise_date(None) is None
    assert bluekango_service.normalise_date("") is None


def test_champs_listes_choix_multiple(client, auth_headers, monkeypatch):
    """L'export BlueKango renvoie certains champs sous forme de listes
    (parfois même pour un champ à choix unique) et de dictionnaires :
    l'import doit rester robuste (corrige « 'list' object has no attribute
    'lower' » observé sur un premier import réel)."""
    saisies = [
        {
            "n_de_saisie": 201,
            "statut": ["En cours"],
            "statut_2": ["En cours"],
            "concat_n_et_nom_de_laction": ["201 - Action en liste"],
            "nom_de_laction_pour_avoir_de_laide_pour_formuler_v": None,
            "objectif_pour_avoir_de_laide_pour_formuler_votre_o": ["Objectif", "complément"],
            "pilotes_choix_multiple_possible": ["Martin Sophie", "Durand Paul"],
            "priorite": ["Haute"],
            "date_de_fin_previsionnelle": ["30/06/2026"],
            "date_de_fin_reelle": [],
            "sites_concernes_choix_multiple_possible": ["EHPAD Vihiers", "SSIAD"],
            "tdc_3043": [
                {"nomprenom": "Martin Sophie", "date": "10/04/2026", "nouveau_commentaire": "Point OK"}
            ],
        },
        {
            "n_de_saisie": 202,
            "statut": "Clôturée",
            "concat_n_et_nom_de_laction": "202 - Pilote en dictionnaire",
            "pilotes_choix_multiple_possible": [{"nomprenom": "Martin Sophie"}],
            "priorite": None,
            "date_de_fin_previsionnelle": None,
            "sites_concernes_choix_multiple_possible": None,
        },
    ]

    def faux_export(url, jeton, export_id, since=None, timeout=bluekango_service.TIMEOUT_DEFAUT):
        return json.loads(json.dumps(saisies))

    monkeypatch.setattr(bluekango_service, "obtenir_jeton", lambda *a, **k: "jeton-factice")
    monkeypatch.setattr(bluekango_service, "exporter_saisies", faux_export)

    # La configuration est purgée par test_import_sans_config → on la repose
    reponse = client.put(
        "/api/v1/bluekango/config",
        json={
            "url": "https://app.bluekango.com/hplh_Levre/",
            "export_id": 13,
            "login": "svc-api",
            "mot_de_passe": "S3cret!",
        },
        headers=auth_headers,
    )
    assert reponse.status_code == 200, reponse.text

    reponse = client.post(
        "/api/v1/bluekango/importer",
        json={"depuis_dernier": False},
        headers=auth_headers,
    )
    assert reponse.status_code == 200, reponse.text
    resultat = reponse.json()
    assert resultat["creees"] == 2, resultat
    assert resultat["erreurs"] == []

    reponse = client.get("/api/v1/actions?limite=1000", headers=auth_headers)
    actions = {a["reference"]: a for a in reponse.json() if a["reference"] in ("BK-201", "BK-202")}

    a201 = actions["BK-201"]
    assert a201["libelle"] == "201 - Action en liste"
    assert a201["etat"] == "en_cours"
    assert a201["priorite"] == "haute"
    assert a201["date_cible"] == "2026-06-30"
    assert a201["responsable_id"] is not None  # premier pilote apparié
    assert 2 in a201["si_ids"] and 4 in a201["si_ids"]  # deux sites appariés
    source = json.loads(a201["source_data"])
    assert source["tdc_3043"][0]["nouveau_commentaire"] == "Point OK"

    a202 = actions["BK-202"]
    assert a202["etat"] == "terminee"
    assert a202["priorite"] == "moyenne"  # None → valeur par défaut
    assert a202["responsable_id"] is not None  # pilote fourni en dictionnaire


def test_utilitaires_valeurs_non_simples():
    """_en_texte : listes, dictionnaires, valeurs vides → chaînes ou None."""
    f = bluekango_service._en_texte
    assert f(["En cours"]) == "En cours"
    assert f(["A", "B"]) == "A ; B"
    assert f([]) is None
    assert f({"nomprenom": "Martin Sophie"}) == "Martin Sophie"
    assert f(None) is None
    assert f("  ") is None
    assert f(1750118400) == "1750118400"

    assert bluekango_service.mapper_statut(["Clôturée"]) == "terminee"
    assert bluekango_service.mapper_priorite(["Urgente"]) == "critique"
    assert bluekango_service.extraire_noms([{"nom": "Martin", "prenom": "Sophie"}]) == ["Martin"]
    assert bluekango_service.extraire_noms("Martin Sophie;Durand Paul") == ["Martin Sophie", "Durand Paul"]
    assert bluekango_service.extraire_noms(None) == []
    assert bluekango_service.normalise_date(["30/06/2026"]) == "2026-06-30"


def test_import_projet_lie_taches_synthese(client, auth_headers, monkeypatch):
    """Chaque action BlueKango est adossée à un vrai projet (tâches / budget /
    Gantt / documents) : l'import crée le projet lié, le met à jour au fil des
    imports (statut, dates, avancement) et la synthèse commune Projets +
    BlueKango l'expose. Le projet BK n'apparaît pas dans la liste des projets
    manuels (rubrique Projets)."""
    saisies = [
        {
            "n_de_saisie": 301,
            "statut": "En cours",
            "statut_2": "En cours",
            "concat_n_et_nom_de_laction": "301 - Refonte du plan de sauvegarde",
            "nom_de_laction_pour_avoir_de_laide_pour_formuler_v": "Refonte du plan de sauvegarde",
            "pilotes_choix_multiple_possible": "Martin Sophie",
            "priorite": "Haute",
            "date_de_debut": "02/03/2026",
            "date_de_fin_previsionnelle": "31/12/2099",
            "sites_concernes_choix_multiple_possible": "EHPAD Vihiers",
        },
    ]

    def faux_export(url, jeton, export_id, since=None, timeout=bluekango_service.TIMEOUT_DEFAUT):
        return json.loads(json.dumps(saisies))

    monkeypatch.setattr(bluekango_service, "obtenir_jeton", lambda *a, **k: "jeton-factice")
    monkeypatch.setattr(bluekango_service, "exporter_saisies", faux_export)

    # La configuration est purgée par test_import_sans_config → on la repose
    reponse = client.put(
        "/api/v1/bluekango/config",
        json={"url": "https://app.bluekango.com/hplh_Levre/", "export_id": 13, "login": "svc-api", "mot_de_passe": "S3cret!"},
        headers=auth_headers,
    )
    assert reponse.status_code == 200, reponse.text

    # --- 1er import : création de l'action ET du projet lié
    reponse = client.post("/api/v1/bluekango/importer", json={"depuis_dernier": False}, headers=auth_headers)
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["creees"] == 1

    action = _action_par_reference(client, auth_headers, "BK-301")
    assert action is not None
    assert action["projet_id"] is not None
    id_projet = action["projet_id"]

    reponse = client.get(f"/api/v1/projets/{id_projet}", headers=auth_headers)
    assert reponse.status_code == 200, reponse.text
    projet = reponse.json()
    assert projet["nom"] == "301 - Refonte du plan de sauvegarde"
    assert projet["origine"] == "bluekango"
    assert projet["objet_origine_id"] == 301
    assert projet["statut"] == "en_cours"
    assert projet["date_debut"] == "2026-03-02"
    assert projet["date_fin"] == "2099-12-31"
    assert projet["code"] and projet["code"].startswith("PRJ-")

    # Liste des projets manuels : le projet BK est exclu par défaut
    reponse = client.get("/api/v1/projets", headers=auth_headers)
    assert reponse.status_code == 200
    assert all(p["origine"] != "bluekango" for p in reponse.json())
    # ...mais accessible explicitement
    reponse = client.get("/api/v1/projets?origine=bluekango", headers=auth_headers)
    assert any(p["id"] == id_projet for p in reponse.json())

    # Une tâche sur le projet → visible dans la synthèse (charges)
    reponse = client.post(
        f"/api/v1/projets/{id_projet}/taches",
        json={"libelle": "Recenser les applications", "charge_prevue": 3, "charge_reelle": 1, "avancement": 50},
        headers=auth_headers,
    )
    assert reponse.status_code == 201, reponse.text

    reponse = client.get("/api/v1/projets/synthese", headers=auth_headers)
    assert reponse.status_code == 200, reponse.text
    synthese = {s["id"]: s for s in reponse.json()}
    ligne = synthese[id_projet]
    assert ligne["origine"] == "bluekango"
    assert ligne["statut"] == "en_cours"
    assert ligne["charge_prevue"] == 3
    assert ligne["charge_reelle"] == 1
    assert ligne["nb_taches"] == 1
    assert ligne["en_retard"] is False  # échéance future (2099-12-31)

    # --- 2e import : BK clôture la saisie → action et projet terminés
    saisies[0]["statut"] = "Clôturée"
    saisies[0]["statut_2"] = "Clôturée"
    reponse = client.post("/api/v1/bluekango/importer", json={"depuis_dernier": True}, headers=auth_headers)
    assert reponse.status_code == 200, reponse.text
    assert reponse.json()["mises_a_jour"] == 1

    action = _action_par_reference(client, auth_headers, "BK-301")
    assert action["etat"] == "terminee"
    assert action["avancement"] == 100
    assert action["projet_id"] == id_projet  # même projet réutilisé (pas de doublon)
    reponse = client.get(f"/api/v1/projets/{id_projet}", headers=auth_headers)
    projet = reponse.json()
    assert projet["statut"] == "termine"
    assert projet["avancement"] == 100


def test_creation_projet_lie_a_la_demande(client, auth_headers, monkeypatch):
    """Les actions importées avant l'évolution (sans projet lié) peuvent être
    rattachées à la demande depuis leur fiche (POST /actions/{id}/projet-lie),
    sans nouvel appel à l'API BlueKango."""
    saisies = [
        {
            "n_de_saisie": 401,
            "statut": "En cours",
            "statut_2": "En cours",
            "concat_n_et_nom_de_laction": "401 - Renouveler les licences",
            "nom_de_laction_pour_avoir_de_laide_pour_formuler_v": "Renouveler les licences",
            "priorite": "Moyenne",
            "date_de_debut": "01/06/2026",
            "date_de_fin_previsionnelle": "31/12/2099",
            "sites_concernes_choix_multiple_possible": None,
        },
    ]

    def faux_export(url, jeton, export_id, since=None, timeout=bluekango_service.TIMEOUT_DEFAUT):
        return json.loads(json.dumps(saisies))

    monkeypatch.setattr(bluekango_service, "obtenir_jeton", lambda *a, **k: "jeton-factice")
    monkeypatch.setattr(bluekango_service, "exporter_saisies", faux_export)

    reponse = client.put(
        "/api/v1/bluekango/config",
        json={"url": "https://app.bluekango.com/hplh_Levre/", "export_id": 13, "login": "svc-api", "mot_de_passe": "S3cret!"},
        headers=auth_headers,
    )
    assert reponse.status_code == 200, reponse.text

    reponse = client.post("/api/v1/bluekango/importer", json={"depuis_dernier": False}, headers=auth_headers)
    assert reponse.status_code == 200, reponse.text

    action = _action_par_reference(client, auth_headers, "BK-401")
    assert action is not None and action["projet_id"] is not None
    id_action = action["id"]
    id_projet = action["projet_id"]

    # Simulation d'une action importée avant l'évolution : projet détaché
    import asyncio

    from sqlalchemy import update

    from app.core.database import AsyncSessionLocal
    from app.models.action import Action as ModeleAction

    async def _detacher():
        async with AsyncSessionLocal() as session:
            await session.execute(
                update(ModeleAction).where(ModeleAction.id == id_action).values(projet_id=None)
            )
            await session.commit()

    asyncio.run(_detacher())
    action = _action_par_reference(client, auth_headers, "BK-401")
    assert action["projet_id"] is None

    # Création du projet lié à la demande (bouton de la fiche)
    reponse = client.post(f"/api/v1/actions/{id_action}/projet-lie", headers=auth_headers)
    assert reponse.status_code == 200, reponse.text
    action = reponse.json()
    assert action["projet_id"] == id_projet  # le même projet est retrouvé (pas de doublon)

    # Une action non BlueKango → 400 explicite
    reponse = client.post(
        "/api/v1/actions",
        json={"libelle": "Action manuelle", "origine": "manuel"},
        headers=auth_headers,
    )
    assert reponse.status_code == 201, reponse.text
    id_manuelle = reponse.json()["id"]
    reponse = client.post(f"/api/v1/actions/{id_manuelle}/projet-lie", headers=auth_headers)
    assert reponse.status_code == 400
    assert "BlueKango" in reponse.json()["detail"]


def test_projet_bk_transversal_visible_avec_si_actif(client, auth_headers, monkeypatch):
    """Régression : un projet BlueKango sans rattachement SI (aucun « site concerné »
    ne porte le nom d'un SI) doit rester visible dans le suivi des projets, y compris
    avec un SI actif sélectionné (paramètre si_id) ou un compte à périmètre restreint."""
    saisies = [
        {
            "n_de_saisie": 501,
            "statut": "En cours",
            "statut_2": "En cours",
            "concat_n_et_nom_de_laction": "501 - Migration messagerie",
            "nom_de_laction_pour_avoir_de_laide_pour_formuler_v": "Migration messagerie",
            "priorite": "Haute",
            "date_de_debut": "02/03/2026",
            "date_de_fin_previsionnelle": "31/12/2099",
            # site BK qui ne correspond à aucun SI de PilotageSI
            "sites_concernes_choix_multiple_possible": "Direction Générale",
        },
        {
            "n_de_saisie": 502,
            "statut": "En cours",
            "statut_2": "En cours",
            "concat_n_et_nom_de_laction": "502 - Refonte du parc",
            "nom_de_laction_pour_avoir_de_laide_pour_formuler_v": "Refonte du parc",
            "priorite": "Moyenne",
            "date_de_debut": "02/03/2026",
            "date_de_fin_previsionnelle": "31/12/2099",
            # site BK apparié au SI « SSIAD » (id 4)
            "sites_concernes_choix_multiple_possible": "SSIAD",
        },
    ]

    def faux_export(url, jeton, export_id, since=None, timeout=bluekango_service.TIMEOUT_DEFAUT):
        return json.loads(json.dumps(saisies))

    monkeypatch.setattr(bluekango_service, "obtenir_jeton", lambda *a, **k: "jeton-factice")
    monkeypatch.setattr(bluekango_service, "exporter_saisies", faux_export)

    reponse = client.put(
        "/api/v1/bluekango/config",
        json={"url": "https://app.bluekango.com/hplh_Levre/", "export_id": 13, "login": "svc-api", "mot_de_passe": "S3cret!"},
        headers=auth_headers,
    )
    assert reponse.status_code == 200, reponse.text
    reponse = client.post("/api/v1/bluekango/importer", json={"depuis_dernier": False}, headers=auth_headers)
    assert reponse.status_code == 200, reponse.text

    projet_501 = client.get(
        f"/api/v1/projets/{_action_par_reference(client, auth_headers, 'BK-501')['projet_id']}",
        headers=auth_headers,
    ).json()
    projet_502 = client.get(
        f"/api/v1/projets/{_action_par_reference(client, auth_headers, 'BK-502')['projet_id']}",
        headers=auth_headers,
    ).json()
    # 501 : site non reconnu → aucun rattachement ; 502 : hérite du site apparié
    assert projet_501["si_ids"] == []
    assert projet_502["si_ids"] == [4]

    # SI actif sélectionné : le projet transversal 501 reste visible, 502 filtré sur SI 4
    synthese = client.get("/api/v1/projets/synthese?si_id=1", headers=auth_headers).json()
    ids = {s["id"] for s in synthese}
    assert projet_501["id"] in ids
    assert projet_502["id"] not in ids

    liste = client.get("/api/v1/projets?origine=bluekango&si_id=1", headers=auth_headers).json()
    assert any(p["id"] == projet_501["id"] for p in liste)


def test_projet_bk_rattachements_reparation_import(client, auth_headers, monkeypatch):
    """Auto-réparation : un projet BlueKango qui a perdu ses rattachements SI
    (créé avant la reconnaissance des sites) les récupère au prochain import."""
    saisies = [
        {
            "n_de_saisie": 601,
            "statut": "En cours",
            "statut_2": "En cours",
            "concat_n_et_nom_de_laction": "601 - Sauvegarde externalisée",
            "nom_de_laction_pour_avoir_de_laide_pour_formuler_v": "Sauvegarde externalisée",
            "priorite": "Haute",
            "date_de_debut": "02/03/2026",
            "date_de_fin_previsionnelle": "31/12/2099",
            "sites_concernes_choix_multiple_possible": "SSIAD",
        },
    ]

    def faux_export(url, jeton, export_id, since=None, timeout=bluekango_service.TIMEOUT_DEFAUT):
        return json.loads(json.dumps(saisies))

    monkeypatch.setattr(bluekango_service, "obtenir_jeton", lambda *a, **k: "jeton-factice")
    monkeypatch.setattr(bluekango_service, "exporter_saisies", faux_export)

    reponse = client.put(
        "/api/v1/bluekango/config",
        json={"url": "https://app.bluekango.com/hplh_Levre/", "export_id": 13, "login": "svc-api", "mot_de_passe": "S3cret!"},
        headers=auth_headers,
    )
    assert reponse.status_code == 200, reponse.text
    reponse = client.post("/api/v1/bluekango/importer", json={"depuis_dernier": False}, headers=auth_headers)
    assert reponse.status_code == 200, reponse.text

    id_action = _action_par_reference(client, auth_headers, "BK-601")["id"]
    id_projet = _action_par_reference(client, auth_headers, "BK-601")["projet_id"]

    # Simulation d'un projet créé avant la reconnaissance des sites : sans rattachement
    import asyncio

    from sqlalchemy import delete

    from app.core.database import AsyncSessionLocal
    from app.models.si import RattachementSI

    async def _detacher():
        async with AsyncSessionLocal() as session:
            await session.execute(
                delete(RattachementSI).where(
                    RattachementSI.objet_type == "projet", RattachementSI.objet_id == id_projet
                )
            )
            await session.commit()

    asyncio.run(_detacher())
    projet = client.get(f"/api/v1/projets/{id_projet}", headers=auth_headers).json()
    assert projet["si_ids"] == []

    # Prochain import (mise à jour) → le projet récupère les rattachements de l'action
    reponse = client.post("/api/v1/bluekango/importer", json={"depuis_dernier": True}, headers=auth_headers)
    assert reponse.status_code == 200, reponse.text
    projet = client.get(f"/api/v1/projets/{id_projet}", headers=auth_headers).json()
    assert projet["si_ids"] == [4]
