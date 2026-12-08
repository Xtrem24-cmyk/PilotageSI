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


def test_mfa_admin_pour_autre_utilisateur(client, auth_headers):
    """Un dsi/rssi active le MFA d'un autre utilisateur ; la liste /utilisateurs reflète otp_actif."""
    # Création d'un utilisateur simple
    r = client.post(
        "/api/v1/utilisateurs",
        headers=auth_headers,
        json={"email": "agent@local", "nom": "Agent", "mot_de_passe": "MotDePasse!2026", "role": "utilisateur", "si_ids": []},
    )
    assert r.status_code == 201, r.text
    uid = r.json()["id"]

    # Activation par l'admin (chemin /{utilisateur_id})
    r = client.post(f"/api/v1/auth/mfa/activer/{uid}", headers=auth_headers)
    assert r.status_code == 200, r.text
    secret = r.json()["secret"]

    # La liste admin affiche otp_actif False avant confirmation
    lu = next(u for u in client.get("/api/v1/utilisateurs", headers=auth_headers).json() if u["id"] == uid)
    assert lu["otp_actif"] is False

    # Connexion de l'utilisateur : pas encore de MFA exigé
    r = client.post("/api/v1/auth/login", json={"email": "agent@local", "mot_de_passe": "MotDePasse!2026"})
    assert r.status_code == 200 and r.json()["mfa_requis"] is False

    # Confirmation par code valide
    import time

    code = _code(secret, int(time.time()) // 30)
    r = client.post(f"/api/v1/auth/mfa/confirmer/{uid}", headers=auth_headers, json={"code": code})
    assert r.status_code == 200, r.text

    # La liste admin affiche désormais otp_actif True
    lu = next(u for u in client.get("/api/v1/utilisateurs", headers=auth_headers).json() if u["id"] == uid)
    assert lu["otp_actif"] is True

    # Connexion de l'utilisateur : MFA exigé puis code accepté
    r = client.post("/api/v1/auth/login", json={"email": "agent@local", "mot_de_passe": "MotDePasse!2026"})
    assert r.json()["mfa_requis"] is True
    pre_auth = r.json()["access_token"]
    code = _code(secret, int(time.time()) // 30)
    r = client.post("/api/v1/auth/mfa/verifier", json={"pre_auth": pre_auth, "code": code})
    assert r.status_code == 200, r.text

    # Un rôle non autorisé ne peut pas gérer le MFA d'autrui (connexion complète de l'agent d'abord)
    r = client.post("/api/v1/auth/login", json={"email": "agent@local", "mot_de_passe": "MotDePasse!2026"})
    pre_auth = r.json()["access_token"]
    code = _code(secret, int(time.time()) // 30)
    r = client.post("/api/v1/auth/mfa/verifier", json={"pre_auth": pre_auth, "code": code})
    jeton_agent = r.json()["access_token"]
    entetes_agent = {"Authorization": f"Bearer {jeton_agent}"}
    admin_id = client.get("/api/v1/auth/me", headers=auth_headers).json()["id"]
    r = client.post(f"/api/v1/auth/mfa/activer/{admin_id}", headers=entetes_agent)
    assert r.status_code == 403
    # … mais il peut gérer son propre MFA
    r = client.post("/api/v1/auth/mfa/activer", headers=entetes_agent)
    assert r.status_code == 200
    r = client.post("/api/v1/auth/mfa/desactiver", headers=entetes_agent)
    assert r.status_code == 200

    # Nettoyage : désactivation par l'admin
    r = client.post(f"/api/v1/auth/mfa/desactiver/{uid}", headers=auth_headers)
    assert r.status_code == 200
