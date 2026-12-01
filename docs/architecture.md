# Architecture — PilotageSI

Application intégrée de pilotage SI, HAS, NIS2, GED, risques et projets pour établissements de santé et médico-sociaux.

## Vue d'ensemble

```mermaid
flowchart TB
    subgraph Client["Poste Windows 11 (local, hors ligne)"]
        UI["Frontend React 18 + Vite + TypeScript<br/>TailwindCSS + ShadCN UI<br/>DHTMLX Gantt · React Flow · Recharts"]
    end

    subgraph App["Exécutable unique (PyInstaller)"]
        API["Backend FastAPI (Uvicorn intégré)<br/>http://127.0.0.1:8420"]
        SVC["Services métier<br/>Risques · Conformité · GED · Imports/Exports · Sauvegardes"]
        ORC["SQLAlchemy 2.0 (async) · Alembic"]
        LAUNCH["Lanceur : démarre Uvicorn,<br/>ouvre le navigateur, icône tray"]
    end

    subgraph Donnees["Données"]
        DB[("SQLite (mode WAL)<br/>database/pilotagesi.db")]
        FS[("storage/<br/>documents · preuves · cartographies<br/>audits · exports · backups")]
    end

    UI -->|"API REST /api/v1 · JWT httpOnly"| API
    API --> SVC --> ORC --> DB
    SVC --> FS
```

## Décisions structurantes

| Sujet | Décision | Justification |
|---|---|---|
| Backend | Python 3.13, FastAPI, SQLAlchemy 2.0 async, Alembic, Pydantic v2 | Types stricts, OpenAPI auto, migrations versionnées |
| BDD | SQLite (WAL, `foreign_keys=ON`) par défaut ; PostgreSQL via `DATABASE_URL` | Un seul code, zéro modification du modèle |
| Multi-SI | Table polymorphe `rattachement_si(objet_type, objet_id, si_id)` | Une donnée rattachée à 1..n SI (mutualisation) sans duplication |
| Actions | Table unique `action` + liaison polymorphe vers l'origine | Le plan d'actions central est la vue principale |
| Preuves | Relation N:N polymorphe `preuve_lien` | Une preuve ↔ projets, critères HAS, mesures NIS2, risques, audits |
| Conformité | Modèle générique référentiel/domaine/exigence/évaluation | NIS2, ISO 27001, HDS, ANSSI, CIS Controls partagent le même moteur |
| GED | Fichiers sur disque (uuid, SHA-256), métadonnées en base, recherche FTS5 | 50 000 documents ; indexation native SQLite |
| Auth | JWT access+refresh (cookies httpOnly, SameSite=Strict), Argon2id | OWASP ; provider interchangeable (LDAP/AD/Entra ID/OIDC en évolution) |
| Gantt | DHTMLX Gantt (GPL, usage interne) | Respect du cahier des charges |
| Packaging | Un `.exe` PyInstaller servant API + frontend sur `127.0.0.1` | Lancement double-clic, aucune exposition réseau |
| Évolutivité | Mode serveur = variables d'environnement (PostgreSQL, CORS, OIDC) | Migration « poste → serveur central » sans réécriture |

## Modules fonctionnels

1. **Dashboard global** — vues DSI / RSSI / Direction, KPI, graphiques Recharts.
2. **Plan d'actions central** — table unique `action` alimentée par tous les modules ; vue principale de l'application.
3. **Projets** — portefeuille, tâches, Gantt (DHTMLX), jalons, dépendances, charges prévisionnelles/réalisées, budgets, ressources, risques projet, import XLSX/CSV.
4. **Certification HAS** — référentiel (chapitres/critères/sous-critères), évaluations (conforme / partiellement / non conforme / non évalué), plan d'actions, preuves, taux de conformité.
5. **Conformité NIS2 & référentiels** — NIS2, ISO 27001, HDS, ANSSI, CIS Controls ; mesures, gap analysis, maturité 0–5, plan de remédiation, dashboard RSSI.
6. **Risques** — registre, scénarios brut/net, cotation Impact × Vraisemblance (1–4), heatmap, matrice, liste des risques critiques, plans de traitement.
7. **GED** — arborescence par SI (HAS, NIS2, Projets, Cartographie, Procédures, Contrats, Audits, Preuves), versionning, recherche FTS5, archivage.
8. **Preuves** — N:N polymorphe vers tous les objets, dépôt de fichiers, SHA-256.
9. **Audits** — audits internes/externes/certification/cyber, constats (écarts, points forts, recommandations) générant des actions.
10. **Cartographie** — applications, équipements (serveur, switch, firewall, poste, VPN), flux (protocole/port/chiffrement), vues interactives React Flow.
11. **Imports/Exports** — XLSX, CSV (import) ; XLSX, PDF, DOCX, CSV (export).
12. **Sauvegardes** — manuelle et automatique, format `backup.zip`, restauration vérifiée.

## Arborescence

```
PilotageSI/
├── backend/
│   ├── app/
│   │   ├── core/          # config, sécurité, base de données
│   │   ├── models/        # SQLAlchemy (1 fichier par module)
│   │   ├── schemas/       # Pydantic
│   │   ├── api/v1/        # routers REST
│   │   └── services/      # logique métier, imports/exports, sauvegardes
│   ├── alembic/           # migrations
│   └── tests/             # pytest
├── frontend/              # React + Vite + TS + Tailwind + ShadCN
├── database/              # pilotagesi.db (créé au premier lancement) + schema.sql
├── storage/               # documents, preuves, cartographies, audits, exports, backups
├── docker/                # Dockerfile, docker-compose.yml
├── scripts/               # build_windows.ps1, backup.ps1, restauration
└── docs/                  # cette documentation
```

## Sécurité (OWASP)

- **A01 Contrôle d'accès** : rôles (admin, dsi, rssi, direction, auditeur, utilisateur) + périmètre SI (`si_utilisateur`) appliqué dans chaque requête.
- **A02 Cryptographie** : Argon2id pour les mots de passe, secrets hors base, SHA-256 d'intégrité des fichiers.
- **A03 Injections** : ORM exclusivement, requêtes paramétrées (FTS5 inclus).
- **A05 Configuration** : API liée à `127.0.0.1` en mode local, CORS restreint, mode debug désactivé.
- **A07 Authentification** : cookies httpOnly + SameSite=Strict, verrouillage après 5 échecs, expiration des sessions.
- **A08 Intégrité** : uploads en liste blanche (extension + MIME + taille), renommage uuid, journalisation, vérification avant restauration.
- **A09 Traçabilité** : `journal_audit` alimentée par middleware sur toute écriture, connexion, export, sauvegarde.

## Déploiement — aujourd'hui et demain

```mermaid
flowchart LR
    subgraph Phase1["Phase 1 — Poste local"]
        EXE["PilotageSI.exe (PyInstaller)"] --> S1[("SQLite + storage/")]
        B1["Navigateur localhost:8420"]
    end
    subgraph Phase2["Phase 2 — Serveur centralisé"]
        NG["Nginx (reverse proxy TLS)"] --> UC["Uvicorn × workers"]
        UC --> PG[("PostgreSQL")]
        UC --> S2[("Volume documents")]
        LD["LDAP / AD / Entra ID / OIDC"] --> UC
        BK["Sauvegarde planifiée backup.zip"]
    end
```

Changements en phase 2 uniquement : `DATABASE_URL=postgresql+asyncpg://…`, montage du volume `storage/`, fournisseur d'authentification OIDC/LDAP. Le code métier est inchangé.
