"""Tests du MFA OTP (TOTP RFC 6238) : service, activation, confirmation et double étape de connexion."""
from app.services.otp import _code, generer_secret, verifier_code


def test_totp_service():
    secret = generer_secret()
    assert len(secret) >= 32
    code = _code(secret, 50_000_000)
    assert len(code) == 6 and code.isdigit()
    # Le code du compteur courant (time.time() // 30) doit être accepté
    import time

    compteur = int(time.time()) // 30
    assert verifier_code(secret, _code(secret, compteur))
    assert verifier_code(secret, " " + _code(secret, compteur) + " ")  # tolérant aux espaces
    assert not verifier_code(secret, "abc123")
    assert not verifier_code(secret, "12345")
    assert not verifier_code("", "123456")


def test_mfa_cycle_complet(client, auth_headers):
    """Activation par l'admin, confirmation par code, connexion en deux étapes, puis désactivation."""
    # Activation (self) : renvoie le secret + URI otpauth
    r = client.post("/api/v1/auth/mfa/activer", headers=auth_headers)
    assert r.status_code == 200, r.text
    secret = r.json()["secret"]
    assert r.json()["otpauth_uri"].startswith("otpauth://totp/PilotageSI:")

    # Avant confirmation, /auth/me indique toujours otp_actif = False
    me = client.get("/api/v1/auth/me", headers=auth_headers).json()
    assert me["otp_actif"] is False

    # Connexion sans code confirmé : accès normal (MFA pas encore actif)
    r = client.post("/api/v1/auth/login", json={"email": "admin@local", "mot_de_passe": "ChangeMe!2025"})
    assert r.status_code == 200
    assert r.json()["mfa_requis"] is False

    # Mauvais code : confirmation refusée
    r = client.post("/api/v1/auth/mfa/confirmer", headers=auth_headers, json={"code": "000000"})
    assert r.status_code == 400

    # Bon code : MFA actif
    import time

    code = _code(secret, int(time.time()) // 30)
    r = client.post("/api/v1/auth/mfa/confirmer", headers=auth_headers, json={"code": code})
    assert r.status_code == 200, r.text

    me = client.get("/api/v1/auth/me", headers=auth_headers).json()
    assert me["otp_actif"] is True

    # Désormais, le login exige le code OTP
    r = client.post("/api/v1/auth/login", json={"email": "admin@local", "mot_de_passe": "ChangeMe!2025"})
    assert r.status_code == 200
    corps = r.json()
    assert corps["mfa_requis"] is True
    pre_auth = corps["access_token"]

    # Mauvais code OTP : refusé
    r = client.post("/api/v1/auth/mfa/verifier", json={"pre_auth": pre_auth, "code": "000000"})
    assert r.status_code == 401

    # Bon code OTP : connexion complète
    code = _code(secret, int(time.time()) // 30)
    r = client.post("/api/v1/auth/mfa/verifier", json={"pre_auth": pre_auth, "code": code})
    assert r.status_code == 200, r.text
    assert r.json()["mfa_requis"] is False

    # Désactivation (remet le compte dans son état initial pour les autres tests)
    r = client.post("/api/v1/auth/mfa/desactiver", headers=auth_headers)
    assert r.status_code == 200
    me = client.get("/api/v1/auth/me", headers=auth_headers).json()
    assert me["otp_actif"] is False
