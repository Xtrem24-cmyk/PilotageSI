"""Tests de conformité (NIS2 et apparentés) : référentiels, évaluations, remédiation, gap."""


def test_referentiels_ensemencés(client, auth_headers):
    r = client.get("/api/v1/conformite/referentiels", headers=auth_headers)
    assert r.status_code == 200
    codes = {ref["code"].upper() for ref in r.json()}
    assert {"NIS2", "ISO27001", "HDS", "ANSSI", "CIS"} <= codes


def test_evaluation_et_remediation(client, auth_headers):
    r = client.get("/api/v1/conformite/referentiels?avec_exigences=true", headers=auth_headers)
    assert r.status_code == 200
    nis2 = next(ref for ref in r.json() if ref["code"].upper().startswith("NIS2"))
    exigences = [e for d in nis2["domaines"] for e in d.get("exigences", [])]
    assert len(exigences) >= 1

    r = client.put(
        "/api/v1/conformite/evaluations",
        headers=auth_headers,
        json={
            "exigence_id": exigences[0]["id"],
            "si_id": 1,
            "statut": "non_mis_en_oeuvre",
            "maturite": 1,
            "applicable": True,
        },
    )
    assert r.status_code in (200, 201), r.text

    r = client.get("/api/v1/actions", headers=auth_headers, params={"origine": "nis2"})
    assert r.status_code == 200
    assert len(r.json()) >= 1

    r = client.get("/api/v1/conformite/gap/1", headers=auth_headers)
    assert r.status_code == 200
    lignes = r.json()
    assert any(l["exigence_id"] == exigences[0]["id"] for l in lignes)

    r = client.get("/api/v1/conformite/dashboard/1", headers=auth_headers)
    assert r.status_code == 200
    corps = r.json()
    assert corps["si_id"] == 1
    assert isinstance(corps["referentiels"], list)
