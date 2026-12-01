# Modèle de données — PilotageSI

Le schéma complet (36 tables) est défini dans [`database/schema.sql`](../database/schema.sql) et versionné par la migration Alembic initiale.

## Diagramme Entités-Associations (agrégats)

```mermaid
erDiagram
    SI ||--o{ SI_UTILISATEUR : "périmètre"
    SI ||--o{ RATTACHEMENT_SI : "rattachement 1..n SI"

    PROJET ||--o{ TACHE : contient
    TACHE ||--o{ TACHE_DEPENDANCE : "précède/suit"
    TACHE ||--o{ AFFECTATION_RESSOURCE : mobilise
    PROJET ||--o{ BUDGET_LIGNE : budget

    ACTION ||--o{ PREUVE_LIEN : "preuve associee"
    PROJET ||--o{ PREUVE_LIEN : "preuve associee"
    RISQUE ||--o{ PREUVE_LIEN : "preuve associee"

    REFERENTIEL_HAS ||--o{ CHAPITRE_HAS : contient
    CHAPITRE_HAS ||--o{ CRITERE_HAS : contient
    CRITERE_HAS ||--o{ SOUS_CRITERE_HAS : detaille
    CRITERE_HAS ||--o{ EVALUATION_HAS : "evalue par SI"
    SI ||--o{ EVALUATION_HAS : evalue

    REFERENTIEL_CONFORMITE ||--o{ DOMAINE_CONFORMITE : contient
    DOMAINE_CONFORMITE ||--o{ EXIGENCE : contient
    EXIGENCE ||--o{ EVALUATION_EXIGENCE : "evaluee par SI"
    SI ||--o{ EVALUATION_EXIGENCE : evalue

    RISQUE ||--o{ SCENARIO_RISQUE : "brut/net"
    SCENARIO_RISQUE ||--o{ LIEN_RISQUE_ACTION : "traite par"

    AUDIT ||--o{ CONSTAT_AUDIT : produit
    CONSTAT_AUDIT }o--|| ACTION : "genere"

    CATEGORIE_GED ||--o{ DOCUMENT : classe
    DOCUMENT ||--o{ DOCUMENT_VERSION : versionne

    APPLICATION ||--o{ FLUX : source
    EQUIPEMENT ||--o{ FLUX : source
    SI ||--o{ CARTOGRAPHIE_VUE : "vue React Flow"
```

## Multi-SI : principe de rattachement

Chaque objet métier (projet, risque, document, preuve, action, audit, application, équipement, flux, évaluation…) est **détaché du SI** et lié par la table polymorphe `rattachement_si` :

```sql
CREATE TABLE rattachement_si (
    objet_type TEXT NOT NULL,
    objet_id   INTEGER NOT NULL,
    si_id      INTEGER NOT NULL REFERENCES si(id) ON DELETE CASCADE,
    PRIMARY KEY (objet_type, objet_id, si_id)
);
```

Conséquences :

- une donnée appartient à **un ou plusieurs SI** (mutualisation direction commune ↔ EHPAD ↔ SSIAD) ;
- le filtrage par périmètre (`si_utilisateur`) s'applique à toutes les requêtes ;
- un objet sans rattachement est visible de tous (donnée direction).

## Plan d'actions central

Tous les modules alimentent la **même table `action`** via `origine` + `objet_origine_id` :

| Origine | Objet d'origine | Déclencheur |
|---|---|---|
| `has` | critère/sous-critère non conforme | évaluation HAS |
| `nis2`, `iso27001`, `hds`, `anssi`, `cis` | exigence partiellement/non mise en œuvre | évaluation conformité (plan de remédiation) |
| `audit` | constat d'écart | constat d'audit |
| `risque` | scénario de risque | plan de traitement |
| `projet` | projet/tâche | feuille de route projet |
| `controle_interne`, `manuel` | — | saisie libre |

## Cotation des risques

- Échelles **Impact** et **Vraisemblance** de 1 à 4 (référentiel `echelle_impact` / `echelle_vraisemblance`, paramétrable).
- `Criticité = Impact × Vraisemblance` (1–16), recalculée par le service à chaque écriture.
- Seuils de lecture : `≤ 2` mineur · `3–6` modéré · `8–9` important · `≥ 12` majeur.
- Chaque risque porte un scénario **brut** (avant mesures) et un scénario **net** (après mesures), avec traitement (accepté/traité/transféré/refusé).

## Conformité et maturité

- Statuts d'exigence : `mis_en_oeuvre`, `partiellement_mis_en_oeuvre`, `non_mis_en_oeuvre`, `non_applicable` (+ flag `applicable`).
- **Gap analysis** = écart entre statut cible (`mis_en_oeuvre`) et statut réel, par domaine/référentiel/SI.
- **Maturité** 0–5 : 0 Initial, 1 Basique, 2 Répétable, 3 Défini, 4 Maîtrisé, 5 Optimisé.
- Taux de conformité (HAS comme NIS2) : `conforme + 0,5 × partiellement) / évalués × 100`.

## GED et preuves

- `document` (métadonnées) + `document_version` (fichiers : uuid, taille, SHA-256, auteur, commentaire) — versionning complet, jamais d'écrasement.
- Recherche plein texte : table virtuelle FTS5 `document_fts` (rowid = `document.id`), maintenue par le service.
- `preuve_lien(preuve_id, objet_type, objet_id)` : une preuve est rattachable **simultanément** à un projet, un critère HAS, une mesure NIS2, un risque, un audit, une action, un document (N:N polymorphe).

## Règles de gestion intégrées

| Règle | Implémentation |
|---|---|
| `avancement` projet | moyenne pondérée des tâches, recalculée par le service |
| `statut` projet `en_retard` | date_fin dépassée et avancement < 100 |
| `reference` action | `ACT-<année>-<numéro>` séquentiel |
| `criticité` scénario | `impact × vraisemblance` recalculée côté service |
| `version_courante` document | numéro max des versions |
| sauvegarde | `backup_<date>_<heure>.zip` = base + `storage/`, SHA-256 enregistré |
