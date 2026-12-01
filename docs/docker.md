# Déploiement Docker — PilotageSI

L'image Docker regroupe le backend FastAPI et le frontend React compilé dans un conteneur unique
exposant un seul port (`8000`). Les données (base SQLite, documents, preuves, cartographies,
exports, sauvegardes) sont stockées dans un volume Docker persistant monté sur `/data`.

## Prérequis

- Docker Engine 24+ (Docker Desktop sous Windows 11)

## Premier démarrage

```bash
docker compose -f docker/docker-compose.yml up -d --build
```

- Build multi-étapes : compilation du frontend (node:22-alpine) puis image applicative (python:3.13-slim) ;
- Le bootstrap idempotent crée la base, les référentiels (NIS2, ISO 27001, HDS, ANSSI, CIS, HAS),
  les catégories de GED et le compte administrateur initial `admin@local` / `ChangeMe!2025`
  (**à modifier immédiatement** dans Administration → Utilisateurs) ;
- Application disponible sur http://localhost:8000.

## Variables d'environnement

| Variable | Défaut (image) | Rôle |
|---|---|---|
| `PILOTAGESI_DATABASE_URL` | `sqlite+aiosqlite:////data/database/pilotagesi.db` | Chaîne de connexion SQLAlchemy |
| `PILOTAGESI_STORAGE_DIR` | `/data/storage` | Racine des fichiers (documents, preuves, exports, sauvegardes) |
| `PILOTAGESI_SECRET_FILE` | `/data/.secret_key` | Clé de signature JWT (générée au premier lancement) |
| `PILOTAGESI_FIRST_ADMIN_EMAIL` | `admin@local` | Compte administrateur créé au premier démarrage |
| `PILOTAGESI_FIRST_ADMIN_PASSWORD` | `ChangeMe!2025` | Mot de passe initial de l'administrateur |

Renseignez ces variables dans la section `environment:` de `docker/docker-compose.yml`.

## Persistance

Le volume nommé `pilotagesi-data` contient tout l'état applicatif :

```
pilotagesi-data
├── database/pilotagesi.db      base SQLite
├── .secret_key                 clé de signature des jetons
└── storage/                    documents, preuves, cartographies, audits, exports, backups
```

Sauvegarde du volume :

```bash
docker run --rm -v pilotagesi-data:/data -v "$PWD:/sauvegarde" alpine \
  tar czf /sauvegarde/pilotagesi-data.tar.gz -C /data .
```

Restauration :

```bash
docker run --rm -v pilotagesi-data:/data -v "$PWD:/sauvegarde" alpine \
  sh -c "rm -rf /data/* && tar xzf /sauvegarde/pilotagesi-data.tar.gz -C /data"
```

En complément, la fonction intégrée **Sauvegardes** (menu Administration) produit des archives
`backup.zip` (base + documents) téléchargeables depuis l'interface, avec restauration en un clic.

## Supervision

Le conteneur embarque un `HEALTHCHECK` interrogant `GET /api/v1/health` toutes les 30 s :

```bash
docker inspect --format '{{.State.Health.Status}}' pilotagesi
docker logs -f pilotagesi
```

## Migration PostgreSQL (option future)

1. Décommentez le service `db` dans `docker/docker-compose.yml` (image `postgres:16-alpine`) ;
2. Ajoutez `asyncpg` aux dépendances backend ;
3. Passez `PILOTAGESI_DATABASE_URL` à
   `postgresql+asyncpg://pilotagesi:MOT_DE_PASSE@db:5432/pilotagesi` ;
4. Les migrations de schéma s'effectuent via Alembic (`backend/alembic/`).
