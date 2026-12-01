-- =====================================================================
-- PilotageSI — Schéma de base de données (SQLite, mode WAL)
-- Source de la migration initiale Alembic (backend/alembic/versions)
-- =====================================================================

PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

-- ================= NOYAU : SI, UTILISATEURS, RATTACHEMENT =================

CREATE TABLE si (
    id          INTEGER PRIMARY KEY,
    code        TEXT NOT NULL UNIQUE,              -- 'EHPAD_VIHIER'
    nom         TEXT NOT NULL,
    type        TEXT NOT NULL CHECK (type IN ('direction','ghs','ehpad','ssiad','plateforme','autre')),
    description TEXT,
    parent_id   INTEGER REFERENCES si(id) ON DELETE SET NULL,
    actif       INTEGER NOT NULL DEFAULT 1 CHECK (actif IN (0,1)),
    cree_le     TEXT NOT NULL DEFAULT (datetime('now')),
    maj_le      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE utilisateur (
    id            INTEGER PRIMARY KEY,
    email         TEXT NOT NULL UNIQUE COLLATE NOCASE,
    nom           TEXT NOT NULL,
    prenom        TEXT,
    mot_de_passe  TEXT NOT NULL,                   -- hash Argon2id
    role          TEXT NOT NULL DEFAULT 'utilisateur'
                  CHECK (role IN ('admin','dsi','rssi','direction','auditeur','utilisateur')),
    actif         INTEGER NOT NULL DEFAULT 1,
    dernier_login TEXT,
    cree_le       TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE si_utilisateur (                      -- périmètre de pilotage de l'utilisateur
    si_id          INTEGER NOT NULL REFERENCES si(id) ON DELETE CASCADE,
    utilisateur_id INTEGER NOT NULL REFERENCES utilisateur(id) ON DELETE CASCADE,
    PRIMARY KEY (si_id, utilisateur_id)
);

-- Rattachement générique : UN objet métier -> 1..n SI (mutualisation)
CREATE TABLE rattachement_si (
    objet_type TEXT NOT NULL,                      -- projet,risque,document,preuve,action,audit,application,equipement,flux
    objet_id   INTEGER NOT NULL,
    si_id      INTEGER NOT NULL REFERENCES si(id) ON DELETE CASCADE,
    PRIMARY KEY (objet_type, objet_id, si_id)
);
CREATE INDEX idx_rattachement_objet ON rattachement_si(objet_type, objet_id);

-- ================= MODULE PROJETS =================

CREATE TABLE projet (
    id             INTEGER PRIMARY KEY,
    code           TEXT UNIQUE,                    -- 'PRJ-2025-001'
    nom            TEXT NOT NULL,
    description    TEXT,
    responsable_id INTEGER REFERENCES utilisateur(id) ON DELETE SET NULL,
    date_debut     TEXT,
    date_fin       TEXT,
    budget_prevu   REAL NOT NULL DEFAULT 0,
    budget_engage  REAL NOT NULL DEFAULT 0,
    priorite       TEXT NOT NULL DEFAULT 'moyenne'
                   CHECK (priorite IN ('basse','moyenne','haute','critique')),
    statut         TEXT NOT NULL DEFAULT 'en_cours'
                   CHECK (statut IN ('ideation','en_cours','en_pause','termine','annule','en_retard')),
    avancement     INTEGER NOT NULL DEFAULT 0 CHECK (avancement BETWEEN 0 AND 100),
    cree_le        TEXT NOT NULL DEFAULT (datetime('now')),
    maj_le         TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX idx_projet_statut ON projet(statut);

CREATE TABLE tache (
    id             INTEGER PRIMARY KEY,
    projet_id      INTEGER NOT NULL REFERENCES projet(id) ON DELETE CASCADE,
    parent_id      INTEGER REFERENCES tache(id) ON DELETE CASCADE,   -- WBS
    libelle        TEXT NOT NULL,
    description    TEXT,
    date_debut     TEXT,
    date_fin       TEXT,
    charge_prevue  REAL NOT NULL DEFAULT 0,        -- jours-homme
    charge_reelle  REAL NOT NULL DEFAULT 0,
    avancement     INTEGER NOT NULL DEFAULT 0 CHECK (avancement BETWEEN 0 AND 100),
    est_jalon      INTEGER NOT NULL DEFAULT 0,
    couleur        TEXT,
    ordre          INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX idx_tache_projet ON tache(projet_id);

CREATE TABLE tache_dependance (
    tache_source_id INTEGER NOT NULL REFERENCES tache(id) ON DELETE CASCADE,
    tache_cible_id  INTEGER NOT NULL REFERENCES tache(id) ON DELETE CASCADE,
    type            TEXT NOT NULL DEFAULT 'fin_debut'
                    CHECK (type IN ('fin_debut','debut_debut','fin_fin','debut_fin')),
    decalage_jours  INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (tache_source_id, tache_cible_id, type)
);

CREATE TABLE ressource (
    id              INTEGER PRIMARY KEY,
    nom             TEXT NOT NULL,
    type            TEXT NOT NULL DEFAULT 'interne' CHECK (type IN ('interne','externe','materiel')),
    taux_journalier REAL,
    capacite_jh     REAL
);

CREATE TABLE affectation_ressource (
    tache_id     INTEGER NOT NULL REFERENCES tache(id) ON DELETE CASCADE,
    ressource_id INTEGER NOT NULL REFERENCES ressource(id) ON DELETE CASCADE,
    charge_jh    REAL NOT NULL DEFAULT 0,
    PRIMARY KEY (tache_id, ressource_id)
);

CREATE TABLE budget_ligne (
    id              INTEGER PRIMARY KEY,
    projet_id       INTEGER NOT NULL REFERENCES projet(id) ON DELETE CASCADE,
    libelle         TEXT NOT NULL,
    annee           INTEGER,
    montant_prevu   REAL NOT NULL DEFAULT 0,
    montant_engage  REAL NOT NULL DEFAULT 0,
    montant_realise REAL NOT NULL DEFAULT 0
);

-- ================= PLAN D'ACTIONS CENTRAL (vue principale) =================

CREATE TABLE action (
    id               INTEGER PRIMARY KEY,
    reference        TEXT UNIQUE,                  -- 'ACT-2025-0001'
    libelle          TEXT NOT NULL,
    description      TEXT,
    origine          TEXT NOT NULL
                     CHECK (origine IN ('projet','has','nis2','hds','anssi','iso27001','cis','audit','risque','controle_interne','manuel')),
    objet_origine_id INTEGER,                      -- id dans la table d'origine
    responsable_id   INTEGER REFERENCES utilisateur(id) ON DELETE SET NULL,
    date_creation    TEXT NOT NULL DEFAULT (datetime('now')),
    date_cible       TEXT,
    date_cloture     TEXT,
    priorite         TEXT NOT NULL DEFAULT 'moyenne'
                     CHECK (priorite IN ('basse','moyenne','haute','critique')),
    etat             TEXT NOT NULL DEFAULT 'a_faire'
                     CHECK (etat IN ('a_faire','en_cours','bloquee','terminee','abandonnee')),
    avancement       INTEGER NOT NULL DEFAULT 0 CHECK (avancement BETWEEN 0 AND 100),
    maj_le           TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX idx_action_etat    ON action(etat);
CREATE INDEX idx_action_origine ON action(origine, objet_origine_id);
CREATE INDEX idx_action_cible   ON action(date_cible);

-- ================= MODULE HAS =================

CREATE TABLE referentiel_has (
    id      INTEGER PRIMARY KEY,
    version TEXT NOT NULL,                         -- ex. 'Référentiel certification 2024'
    actif   INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE chapitre_has (
    id             INTEGER PRIMARY KEY,
    referentiel_id INTEGER NOT NULL REFERENCES referentiel_has(id) ON DELETE CASCADE,
    reference      TEXT NOT NULL,                  -- '3.1'
    libelle        TEXT NOT NULL,
    parent_id      INTEGER REFERENCES chapitre_has(id)
);

CREATE TABLE critere_has (
    id          INTEGER PRIMARY KEY,
    chapitre_id INTEGER NOT NULL REFERENCES chapitre_has(id) ON DELETE CASCADE,
    reference   TEXT NOT NULL,
    libelle     TEXT NOT NULL,
    description TEXT
);

CREATE TABLE sous_critere_has (
    id             INTEGER PRIMARY KEY,
    critere_id     INTEGER NOT NULL REFERENCES critere_has(id) ON DELETE CASCADE,
    reference      TEXT NOT NULL,
    libelle        TEXT NOT NULL,
    niveau_attendu TEXT
);

CREATE TABLE evaluation_has (
    id              INTEGER PRIMARY KEY,
    si_id           INTEGER NOT NULL REFERENCES si(id) ON DELETE CASCADE,
    critere_id      INTEGER REFERENCES critere_has(id) ON DELETE CASCADE,
    sous_critere_id INTEGER REFERENCES sous_critere_has(id) ON DELETE CASCADE,
    statut          TEXT NOT NULL DEFAULT 'non_evalue'
                    CHECK (statut IN ('conforme','partiellement_conforme','non_conforme','non_applicable','non_evalue')),
    evaluateur_id   INTEGER REFERENCES utilisateur(id),
    date_evaluation TEXT,
    commentaire     TEXT,
    CHECK (critere_id IS NOT NULL OR sous_critere_id IS NOT NULL)
);

-- ============ MODULE CONFORMITÉ (NIS2 / ISO27001 / HDS / ANSSI / CIS) ============

CREATE TABLE referentiel_conformite (
    id          INTEGER PRIMARY KEY,
    code        TEXT NOT NULL UNIQUE,              -- 'NIS2','ISO27001','HDS','ANSSI','CIS'
    nom         TEXT NOT NULL,
    description TEXT,
    actif       INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE domaine_conformite (
    id             INTEGER PRIMARY KEY,
    referentiel_id INTEGER NOT NULL REFERENCES referentiel_conformite(id) ON DELETE CASCADE,
    reference      TEXT NOT NULL,
    libelle        TEXT NOT NULL,
    UNIQUE (referentiel_id, reference)
);

CREATE TABLE exigence (                            -- "mesure de sécurité"
    id              INTEGER PRIMARY KEY,
    domaine_id      INTEGER NOT NULL REFERENCES domaine_conformite(id) ON DELETE CASCADE,
    reference       TEXT NOT NULL,
    libelle         TEXT NOT NULL,
    description     TEXT,
    priorite_defaut TEXT NOT NULL DEFAULT 'moyenne',
    UNIQUE (domaine_id, reference)
);

CREATE TABLE evaluation_exigence (
    id              INTEGER PRIMARY KEY,
    exigence_id     INTEGER NOT NULL REFERENCES exigence(id) ON DELETE CASCADE,
    si_id           INTEGER NOT NULL REFERENCES si(id) ON DELETE CASCADE,
    applicable      INTEGER NOT NULL DEFAULT 1,
    statut          TEXT NOT NULL DEFAULT 'non_mis_en_oeuvre'
                    CHECK (statut IN ('mis_en_oeuvre','partiellement_mis_en_oeuvre','non_mis_en_oeuvre','non_applicable')),
    maturite        INTEGER CHECK (maturite BETWEEN 0 AND 5),   -- 0 Initial ... 5 Optimisé
    commentaire     TEXT,
    date_evaluation TEXT,
    evaluateur_id   INTEGER REFERENCES utilisateur(id),
    UNIQUE (exigence_id, si_id)
);

-- ================= MODULE RISQUES =================

CREATE TABLE echelle_impact (
    niveau      INTEGER PRIMARY KEY,               -- 1..4
    libelle     TEXT NOT NULL,                     -- mineur, modéré, important, majeur
    description TEXT
);

CREATE TABLE echelle_vraisemblance (
    niveau      INTEGER PRIMARY KEY,               -- 1..4
    libelle     TEXT NOT NULL,
    description TEXT
);

CREATE TABLE risque (
    id               INTEGER PRIMARY KEY,
    nom              TEXT NOT NULL,
    categorie        TEXT NOT NULL
                     CHECK (categorie IN ('cybersecurite','continuite','donnees_personnelles','exploitation','juridique','financier','projet','interne')),
    description      TEXT,
    origine          TEXT NOT NULL DEFAULT 'risque' CHECK (origine IN ('risque','projet','audit','nis2')),
    objet_origine_id INTEGER,
    proprietaire_id  INTEGER REFERENCES utilisateur(id) ON DELETE SET NULL,
    cree_le          TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE scenario_risque (
    id                INTEGER PRIMARY KEY,
    risque_id         INTEGER NOT NULL REFERENCES risque(id) ON DELETE CASCADE,
    libelle           TEXT NOT NULL,
    phase             TEXT NOT NULL DEFAULT 'net' CHECK (phase IN ('brut','net')),
    -- cotations brutes (avant traitement)
    impact            INTEGER REFERENCES echelle_impact(niveau),
    vraisemblance     INTEGER REFERENCES echelle_vraisemblance(niveau),
    criticite         INTEGER,                     -- impact × vraisemblance, recalculée par le service
    -- cotations nettes (après mesures)
    impact_net        INTEGER REFERENCES echelle_impact(niveau),
    vraisemblance_net INTEGER REFERENCES echelle_vraisemblance(niveau),
    criticite_net     INTEGER,
    traitement        TEXT CHECK (traitement IN ('accepte','traite','transfere','refuse')),
    mesures_existantes TEXT,
    UNIQUE (risque_id, phase)
);

CREATE TABLE lien_risque_action (
    scenario_id INTEGER NOT NULL REFERENCES scenario_risque(id) ON DELETE CASCADE,
    action_id   INTEGER NOT NULL REFERENCES action(id) ON DELETE CASCADE,
    PRIMARY KEY (scenario_id, action_id)
);

-- ================= MODULE AUDITS =================

CREATE TABLE audit (
    id         INTEGER PRIMARY KEY,
    nom        TEXT NOT NULL,
    type       TEXT NOT NULL CHECK (type IN ('interne','externe','certification','cyber','controle_interne')),
    si_id      INTEGER NOT NULL REFERENCES si(id),
    date_debut TEXT,
    date_fin   TEXT,
    auditeur   TEXT,
    statut     TEXT NOT NULL DEFAULT 'planifie' CHECK (statut IN ('planifie','en_cours','termine','annule')),
    portee     TEXT,
    rapport_document_id INTEGER REFERENCES document(id)
);

CREATE TABLE constat_audit (
    id          INTEGER PRIMARY KEY,
    audit_id    INTEGER NOT NULL REFERENCES audit(id) ON DELETE CASCADE,
    type        TEXT NOT NULL CHECK (type IN ('ecart_majeur','ecart_mineur','point_fort','recommandation','opportunite_amelioration')),
    libelle     TEXT NOT NULL,
    description TEXT,
    objet_type  TEXT,                              -- critere_has | exigence | ...
    objet_id    INTEGER,
    action_id   INTEGER REFERENCES action(id),     -- l'écart génère une action du plan central
    si_id       INTEGER REFERENCES si(id)
);

-- ================= MODULE GED =================

CREATE TABLE categorie_ged (
    id        INTEGER PRIMARY KEY,
    nom       TEXT NOT NULL,
    code      TEXT UNIQUE,                         -- HAS,NIS2,PROJETS,CARTOGRAPHIE,PROCEDURES,CONTRATS,AUDITS,PREUVES
    parent_id INTEGER REFERENCES categorie_ged(id) ON DELETE CASCADE,
    UNIQUE (parent_id, nom)
);

CREATE TABLE document (
    id               INTEGER PRIMARY KEY,
    titre            TEXT NOT NULL,
    description      TEXT,
    categorie_id     INTEGER REFERENCES categorie_ged(id),
    si_principal_id  INTEGER REFERENCES si(id),
    statut           TEXT NOT NULL DEFAULT 'brouillon'
                     CHECK (statut IN ('brouillon','en_relecture','valide','archive','supprime')),
    version_courante INTEGER NOT NULL DEFAULT 1,
    createur_id      INTEGER REFERENCES utilisateur(id),
    cree_le          TEXT NOT NULL DEFAULT (datetime('now')),
    maj_le           TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX idx_document_categorie ON document(categorie_id);
CREATE INDEX idx_document_statut    ON document(statut);

CREATE TABLE document_version (
    id            INTEGER PRIMARY KEY,
    document_id   INTEGER NOT NULL REFERENCES document(id) ON DELETE CASCADE,
    numero        INTEGER NOT NULL,
    nom_fichier   TEXT NOT NULL,                   -- nom interne (uuid.ext) dans storage/documents/
    nom_original  TEXT NOT NULL,
    taille_octets INTEGER NOT NULL,
    sha256        TEXT NOT NULL,
    mime_type     TEXT,
    auteur_id     INTEGER REFERENCES utilisateur(id),
    commentaire   TEXT,
    date_version  TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (document_id, numero)
);

CREATE VIRTUAL TABLE document_fts USING fts5(
    titre, description, nom_original, contenu_extrait
);  -- rowid = document.id, maintenu par la couche service

-- ================= MODULE PREUVES (N:N polymorphe) =================

CREATE TABLE preuve (
    id             INTEGER PRIMARY KEY,
    nom            TEXT NOT NULL,
    description    TEXT,
    date_obtention TEXT,
    version        TEXT,
    nom_fichier    TEXT,                           -- storage/preuves/
    sha256         TEXT,
    cree_par_id    INTEGER REFERENCES utilisateur(id),
    cree_le        TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE preuve_lien (
    preuve_id  INTEGER NOT NULL REFERENCES preuve(id) ON DELETE CASCADE,
    objet_type TEXT NOT NULL CHECK (objet_type IN
               ('projet','critere_has','sous_critere_has','exigence','risque','audit','action','document')),
    objet_id   INTEGER NOT NULL,
    PRIMARY KEY (preuve_id, objet_type, objet_id)
);
CREATE INDEX idx_preuve_lien_objet ON preuve_lien(objet_type, objet_id);

-- ================= MODULE CARTOGRAPHIE =================

CREATE TABLE application (
    id             INTEGER PRIMARY KEY,
    nom            TEXT NOT NULL,
    editeur        TEXT,
    version        TEXT,
    hebergement    TEXT CHECK (hebergement IN ('interne','saas','hebergeur_hds','externe')),
    criticite      TEXT NOT NULL DEFAULT 'moyenne' CHECK (criticite IN ('basse','moyenne','haute','vitale')),
    responsable_id INTEGER REFERENCES utilisateur(id),
    description    TEXT
);

CREATE TABLE equipement (
    id           INTEGER PRIMARY KEY,
    nom          TEXT NOT NULL,
    type         TEXT NOT NULL CHECK (type IN ('serveur','switch','firewall','routeur','poste','vpn','imprimante','autre')),
    adresse_ip   TEXT,
    localisation TEXT,
    systeme      TEXT,
    statut       TEXT NOT NULL DEFAULT 'actif',
    notes        TEXT
);

CREATE TABLE flux (
    id                  INTEGER PRIMARY KEY,
    nom                 TEXT,
    source_type         TEXT NOT NULL CHECK (source_type IN ('application','equipement')),
    source_id           INTEGER NOT NULL,
    destination_type    TEXT NOT NULL CHECK (destination_type IN ('application','equipement','externe')),
    destination_id      INTEGER,
    destination_externe TEXT,                      -- nom libre si destination = 'externe'
    protocole           TEXT,
    port                TEXT,
    chiffre             INTEGER NOT NULL DEFAULT 0,
    description         TEXT
);

CREATE TABLE cartographie_vue (                    -- positions / layout React Flow
    id           INTEGER PRIMARY KEY,
    si_id        INTEGER NOT NULL REFERENCES si(id) ON DELETE CASCADE,
    nom          TEXT NOT NULL,
    type         TEXT NOT NULL CHECK (type IN ('applicative','technique','reseau','flux')),
    contenu_json TEXT NOT NULL DEFAULT '{}',
    maj_le       TEXT NOT NULL DEFAULT (datetime('now'))
);

-- ============ IMPORTS / SAUVEGARDES / JOURNAL / PARAMÈTRES ============

CREATE TABLE import_job (
    id          INTEGER PRIMARY KEY,
    type        TEXT NOT NULL CHECK (type IN ('projets','planning','charges','plan_action','referentiel')),
    nom_fichier TEXT NOT NULL,
    statut      TEXT NOT NULL DEFAULT 'en_attente' CHECK (statut IN ('en_attente','en_cours','termine','echec')),
    rapport     TEXT,                              -- JSON : lignes importées / rejetées
    cree_par_id INTEGER REFERENCES utilisateur(id),
    cree_le     TEXT NOT NULL DEFAULT (datetime('now')),
    termine_le  TEXT
);

CREATE TABLE export_job (
    id          INTEGER PRIMARY KEY,
    format      TEXT NOT NULL CHECK (format IN ('xlsx','pdf','docx','csv')),
    objet_type  TEXT NOT NULL,
    nom_fichier TEXT NOT NULL,
    cree_par_id INTEGER REFERENCES utilisateur(id),
    cree_le     TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE sauvegarde (
    id            INTEGER PRIMARY KEY,
    type          TEXT NOT NULL CHECK (type IN ('manuelle','automatique')),
    nom_fichier   TEXT NOT NULL,                   -- backup_AAAA-MM-JJ_HHMM.zip dans storage/backups/
    taille_octets INTEGER,
    sha256        TEXT,
    cree_le       TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE journal_audit (                       -- traçabilité OWASP A09
    id             INTEGER PRIMARY KEY,
    utilisateur_id INTEGER REFERENCES utilisateur(id),
    action         TEXT NOT NULL,                  -- CREATE,UPDATE,DELETE,LOGIN,LOGIN_ECHEC,EXPORT,BACKUP,RESTORE
    objet_type     TEXT,
    objet_id       INTEGER,
    details        TEXT,                           -- JSON (diff sans données sensibles)
    ip             TEXT,
    horodatage     TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX idx_journal_date ON journal_audit(horodatage);

CREATE TABLE parametre (
    cle    TEXT PRIMARY KEY,
    valeur TEXT NOT NULL                            -- 'backup_auto_actif','backup_heure','nom_dsi',...
);
