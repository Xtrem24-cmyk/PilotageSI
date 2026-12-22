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
