# Sécurité — PilotageSI

Ce document décrit le modèle de sécurité de PilotageSI : ce qui est chiffré, où, comment, et les
responsabilités qui restent à la charge de l'exploitant (poste local ou serveur).

## 1. Authentification et mots de passe

| Élément | Mise en œuvre |
|---|---|
| Stockage des mots de passe | **Argon2id** (bibliothèque `argon2-cffi`, paramètres recommandés OWASP) — jamais de mot de passe en clair ni de hash réversible en base |
| Politique de robustesse | 10 caractères minimum, au moins une lettre et un chiffre (validation backend **et** frontend) |
| Changement de mot de passe | `POST /api/v1/auth/change-password` — corps **JSON uniquement** (l'ancien passage en paramètres d'URL, qui aurait exposé les mots de passe dans les journaux, a été supprimé). Vérification du mot de passe actuel, refus de la réutilisation immédiate |
| Réinitialisation par l'admin | `PATCH /api/v1/utilisateurs/{id}` avec `mot_de_passe` — réservé au rôle `admin`, hashé immédiatement |
| Anti brute-force | Verrouillage après N échecs de connexion sur une fenêtre glissante (HTTP 429), échecs journalisés |
| MFA TOTP (OTP) | **Authentification à deux facteurs optionnelle par utilisateur** : secret TOTP (RFC 6238) généré côté serveur, activation/désactivation exigeant un code valide. QR code affiché à l'activation — encodeur ISO 18004 **interne** (aucune dépendance front externe). Le code à 6 chiffres est demandé après le mot de passe ; les échecs sont journalisés |
| Comptes | Désactivation possible (`actif=false`), dernière connexion tracée |
| Interface | Menu latéral → « Mon mot de passe » ; Administration → « Réinitialiser » par utilisateur |

## 2. Jetons de session

- JWT **HS256** signés (accès 60 min, rafraîchissement 7 jours) ;
- clé de signature générée au premier lancement et stockée dans `.secret_key` **hors base**, jamais versionnée (`.gitignore`) ;
- cookies `HttpOnly` + `SameSite=Strict` + `Secure` activé en mode serveur ;
- le jeton d'accès est aussi accepté en en-tête `Authorization: Bearer` ;
- chaque mutation passe par une dépendance d'authentification : **aucun endpoint de données n'est accessible sans session** (vérifié par tests).

## 3. Chiffrement au repos

| Donnée | État |
|---|---|
| Mots de passe | Hashés Argon2id (irréversibles, pas besoin de chiffrement) |
| Fichiers GED (`storage/documents/`) | **Chiffrés Fernet** (AES-128-CBC + HMAC-SHA256) à l'écriture, déchiffrés à la volée au téléchargement |
| Fichiers de preuves (`storage/preuves/`) | **Chiffrés Fernet** idem |
| Sauvegardes (`storage/backups/backup_*.zip`) | **Archive chiffrée Fernet** (contient la base + les fichiers, eux-mêmes chiffrés) |
| Clé de chiffrement des fichiers | `.storage_key` générée au premier lancement (permissions 600), hors base, hors Git |
| Base SQLite (`database/pilotagesi.db`) | Contient des données métier et des empreintes SHA-256 ; **aucun secret en clair** (pas de mot de passe, pas de clé). Le chiffrement transparent de la base elle-même nécessite SQLCipher — voir §5 |
| Mot de passe du compte de service BlueKango | **Chiffré Fernet** (clé `.storage_key`) dans la table des paramètres ; jamais renvoyé par l'API (la configuration ne restitue que l'URL, le n° d'export et le login) |
| Compatibilité | Les fichiers/sauvegardes en clair antérieurs à cette version restent lisibles (détection automatique du format Fernet) — aucune migration manuelle |

> ⚠️ Perte de `.storage_key` = fichiers illisibles. Sauvegardez ce fichier avec le même soin que la base
> (il n'est volontairement **pas** inclus dans les archives de sauvegarde : la clé chiffrerait ses propres données).

## 4. API et requêtes

- **Entrée systématiquement validée** par des schémas Pydantic (types, longueurs, listes blanches d'extensions d'upload, taille max) ;
- **Requêtes SQL paramétrées** via SQLAlchemy (pas de concaténation → pas d'injection SQL) ;
- Recherche plein texte : requête FTS5 construite par paramètres, tokens échappés ;
- Uploads : extension et taille contrôlées, nom de fichier régénéré (UUID), empreinte SHA-256 enregistrée, contenu chiffré avant écriture disque ;
- Journal d'audit de toutes les mutations (qui, quoi, quand, IP) consultable dans Administration ;
- Contrôle d'accès par rôle (6 rôles) et périmètre SI sur chaque endpoint ;
- En-têtes HTTP durcis par middleware.

## 5. Ce qui reste à la charge de l'exploitant

PilotageSI ne pouvant pas chiffrer nativement la base SQLite en fonctionnement :

1. **Poste Windows 11 local (cas nominal hors ligne)** : activez **BitLocker** sur le disque (Paramètres →
   Confidentialité et sécurité → Chiffrement de l'appareil). C'est la protection au repos standard
   recommandée, elle couvre la base, le storage et les clés `.secret_key` / `.storage_key` ;
2. **Serveur centralisé (évolution)** : disque chiffré (BitLocker/LUKS) + TLS :
   - mode `serveur` : cookies `Secure` activés automatiquement ;
   - exposez l'application derrière un reverse proxy HTTPS (nginx/Caddy/Traefik) — ne jamais exposer
     le port 8000 en HTTP pur sur un réseau ;
3. **Clés** : sauvegardez `.secret_key` et `.storage_key` dans un coffre-fort de mots de passe ou un
   support chiffré distinct ;
4. Option future : migration **SQLCipher** (chiffrement transparent de la base, clé fournie au
   démarrage) — le code d'accès est isolé dans `app/core/database.py` pour faciliter cette évolution.

## 6. Tests de sécurité automatisés

La suite pytest couvre notamment :

- accès aux endpoints **refusé sans jeton** (401) ;
- login invalide refusé, verrouillage anti brute-force ;
- MFA TOTP : activation exige un code valide, login refusé sans code correct ;
- changement de mot de passe : ancien invalide refusé, politique de robustesse appliquée (422),
  réutilisation refusée, reconnexion avec le nouveau mot de passe ;
- **fichiers GED chiffrés au repos** : aucun fichier sur disque ne contient le texte en clair,
  téléchargement restitue le contenu d'origine ;
- sauvegarde chiffrée créée puis restaurée avec succès.

```bash
cd backend && python -m pytest tests/ -v    # 52 tests
```
