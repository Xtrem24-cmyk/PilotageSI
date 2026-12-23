# PilotageSI

Outil intégré de pilotage DSI pour établissements de santé et médico-sociaux :
portefeuille projets (Gantt, charges, budgets), plan d'actions central, certification HAS,
conformité NIS2 / ISO 27001 / HDS / ANSSI / CIS, registre des risques, GED avec versionning,
preuves d'audit, cartographie applicative / technique / des flux et fournisseurs (contrats, PAS),
brique RGPD (AIPD, autorisations spécifiques, chartes), veille CVE CERT-FR avec traitement des vulnérabilités et scores CVSS automatiques,
intégration BlueKango (import du plan d'action via l'API BlueKango, projets liés avec tâches/budget/Gantt, tableau de bord commun de suivi), vues Kanban, MFA TOTP,
tableaux de bord DSI / RSSI / Direction, exports Excel-PDF-Word et sauvegardes `backup.zip`.

Conçu pour fonctionner **100 % hors ligne** sur un poste Windows 11 (ou sous Docker), avec une base SQLite,
et migrable ultérieurement vers PostgreSQL + serveur centralisé.

## Démarrage local (développement)

### Backend (port 8000)

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate            # Windows (source .venv/bin/activate sous Linux)
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Au premier démarrage, la base `backend/database/pilotagesi.db` est créée et alimentée automatiquement :

- 5 SI d'exemple (Direction commune, EHPAD Vihiers, EHPAD Lys-Haut-Layon, SSIAD, Plateforme médico-sociale) ;
- référentiels NIS2, ISO 27001, HDS, ANSSI, CIS Controls ;
- référentiel HAS avec chapitres / critères / sous-critères ;
- catégories de GED ;
- compte administrateur : `admin@local` / `ChangeMe!2025` (**à modifier immédiatement**).

### Frontend (port 5173, proxifié vers le backend)

```bash
cd frontend
npm install
npm run dev
```

Ouvrir http://localhost:5173

### Mode « production locale » (un seul port)

```bash
cd frontend && npm run build
cd ../backend && uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Le backend sert alors automatiquement l'application React sur http://127.0.0.1:8000 (SPA + API).

## Docker

```bash
docker compose -f docker/docker-compose.yml up --build
```

## Structure

```
PilotageSI/
├── backend/          FastAPI + SQLAlchemy + SQLite (alembic pour les migrations)
│   ├── app/api/v1/endpoints/   projets, actions, conformite, has, risques, ged, preuves,
│   │                           cartographie, audits, dashboard, ops (exports/sauvegardes), si
│   ├── app/models/             modèle de données complet
│   ├── app/services/           bootstrap/seed, exports, sauvegardes, imports
│   └── tests/                  tests unitaires (pytest)
├── frontend/         React 18 + Vite + TypeScript + TailwindCSS (kit UI shadcn-style)
│   └── src/pages/    Dashboard DSI & Direction, Plan d'actions, Projets + Gantt,
│                     Conformité NIS2 (gap/maturité), HAS, Risques (heatmap), GED, Preuves,
│                     Cartographie (React Flow), Audits, Administration
├── database/         base SQLite (créée au premier lancement)
├── storage/          documents/, preuves/, cartographies/, audits/, exports/, backups/
├── docker/           docker-compose + Dockerfiles
├── docs/             architecture.md, modele-donnees.md, docker.md, guide-utilisation.md
└── scripts/          utilitaires (sauvegarde planifiée, lancement Windows)
```

## Documentation

- [Architecture](docs/architecture.md) — vue d'ensemble, diagrammes, choix techniques ;
- [Modèle de données](docs/modele-donnees.md) — entités, relations, schéma SQLite ;
- [Déploiement Docker](docs/docker.md) — image, volumes, sauvegardes, migration PostgreSQL ;
- [Sécurité](docs/securite.md) — chiffrement, mots de passe, jetons, responsabilités d'exploitation ;
- [Guide d'utilisation](docs/guide-utilisation.md) — modules, rôles, plan d'actions, exports.

## Tests et CI

```bash
cd backend && python -m pytest tests/ -v      # 78 tests unitaires
cd frontend && npm run test                   # 31 tests unitaires (vitest)
```

Le workflow `.github/workflows/ci.yml` exécute les deux suites et le build frontend à chaque
push et sur chaque pull request.

## Sécurité

- Mots de passe hachés **Argon2id**, changement de mot de passe en interface (menu latéral) et
  réinitialisation par l'admin, anti brute-force, journal d'audit de toutes les opérations ;
- **chiffrement au repos** des fichiers (GED, preuves) et des sauvegardes `backup.zip` (Fernet AES + HMAC,
  clé `.storage_key` hors base) ; aucun mot de passe ni secret en clair en base ;
- validation et filtrage stricts des uploads (extensions, taille, SHA-256) ;
- contrôle d'accès par rôle (admin, dsi, rssi, direction, auditeur, utilisateur) et périmètre par SI ;
- OWASP : pas de secrets en base, en-têtes durcis, cookies HttpOnly/Secure/SameSite, requêtes paramétrées ;
- détail complet et responsabilités d'exploitation : [docs/securite.md](docs/securite.md).

## Évolutions prévues

- LDAP / Active Directory / Azure AD / OpenID Connect (couche `app/core/security.py` à étendre) ;
- PostgreSQL (changer `PILOTAGESI_DATABASE_URL`) ;
- imports Excel/CSV avancés, planification de sauvegardes, génération PDF des rapports.
