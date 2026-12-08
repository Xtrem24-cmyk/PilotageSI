# Guide d'utilisation — PilotageSI

## Connexion

Ouvrez l'application (http://127.0.0.1:8000 en mode production locale, http://localhost:5173 en
développement). Compte initial : `admin@local` / `ChangeMe!2025` — **changez ce mot de passe
immédiatement** (menu Administration → Utilisateurs).

Le sélecteur en haut de page choisit le **SI actif** (EHPAD Vihiers, EHPAD Lys-Haut-Layon, SSIAD,
Direction commune, Plateforme médico-sociale…). Toutes les vues filtrent sur ce périmètre ; une
donnée peut être mutualisée entre plusieurs SI (champ « SIs rattachés » dans les formulaires).

## Vue principale : Plan d'actions

Le menu **Plan d'actions** est la vue centrale de l'application. Il regroupe toutes les actions
quelle que soit leur origine : Projet, HAS, NIS2, Audit, Risque, Contrôle interne, HDS, ANSSI,
ISO 27001, CIS, Manuelle.

- Filtres par origine, responsable, SI, priorité, état (À faire / En cours / Terminée / Annulée) ;
- chaque action porte une référence automatique `ACT-AAAA-NNNN`, un responsable, une date cible
  et un taux d'avancement ;
- les actions créées depuis les autres modules (remédiation NIS2, plan d'action HAS, traitement
  d'un risque, constat d'audit) apparaissent automatiquement ici.

## Modules

| Menu | Contenu |
|---|---|
| **Tableau de bord DSI** | Projets en cours/en retard, risques critiques, conformité HAS et NIS2 |
| **Tableau de bord Direction** | Indicateurs synthétiques et KPI graphiques |
| **Projets** | Portefeuille, fiches projet (budget, ressources, charges), Gantt, tâches, jalons, dépendances. Références `PRJ-AAAA-NNNN`. Un projet dont la date de fin est dépassée passe automatiquement « En retard » |
| **Conformité (NIS2)** | Référentiels NIS2, ISO 27001, HDS, ANSSI, CIS Controls. Évaluation par mesure (Applicable, Mis en œuvre, Partiellement, Non mis en œuvre, Non applicable), niveaux de maturité 0 à 5, gap analysis et plan de remédiation |
| **Certification HAS** | Référentiel (chapitres, critères, sous-critères), évaluations Conforme / Partiellement conforme / Non conforme / Non évalué, plans d'actions, preuves, taux de conformité |
| **Risques** | Registre (impact × vraisemblance = criticité), scénarios brut/net, matrice heatmap, liste des risques critiques, plans de traitement liés aux actions |
| **GED** | Documents catégorisés (HAS, NIS2, Projets, Cartographie, Procédures, Contrats, Audits, Preuves), versionning complet (auteur, date), recherche plein texte, téléchargement, archivage |
| **Preuves** | Pièces rattachables simultanément à un projet, un critère HAS, une mesure NIS2, un risque ou un audit (relations N:N), fichier + SHA-256 |
| **Cartographie** | Applications, équipements (serveur, switch, firewall, poste, VPN) et flux (source, destination, protocole, port) — vue graphique interactive |
| **Cartographie fournisseurs** | Fournisseurs/prestataires (hébergeur, éditeur, intégrateur, télécom…) avec contacts, pays d'hébergement des données (RGPD), contrats/licences/maintenances (échéances, coût annuel, tacite reconduction, alertes à 90 jours), PAS (plan de sécurisation : statut, date, prochaine révision), pièces jointes intégrées à la GED |
| **Audits** | Audits internes/externes, constats (point fort, écart, remarque), constats convertibles en actions |
| **Administration** | Utilisateurs et rôles (admin, dsi, rssi, direction, auditeur, utilisateur), périmètre SI de chaque compte, SIs, journal d'audit, sauvegardes |

## Exports

Depuis chaque module, bouton d'export vers **Excel (.xlsx)**, **PDF** ou **Word (.docx)** selon le
type d'objet (registre des risques, plan d'actions, évaluations de conformité, journaux…).

## Sauvegardes

Menu **Administration → Sauvegardes** :

- **Sauvegarde manuelle** : produit une archive `backup.zip` (base + documents) téléchargeable ;
- **Historique** : liste des sauvegardes avec taille et empreinte SHA-256 ;
- **Restauration** : recharge une archive depuis l'interface.

Sous Docker, les données résident dans le volume `pilotagesi-data` (voir
[docker.md](docker.md)) ; pensez aussi à sauvegarder ce volume.

## Rôles et périmètre

| Rôle | Usage |
|---|---|
| `admin` | Tout, y compris administration des comptes et des SIs |
| `dsi` | Pilotage complet des projets, GED, cartographie, exports, sauvegardes |
| `rssi` | Conformité NIS2, risques, audits, preuves |
| `direction` | Tableaux de bord, plan d'actions, validation |
| `auditeur` | Lecture générale, audits, preuves |
| `utilisateur` | Consultation et saisie dans son périmètre SI |

Un compte peut être limité à certains SI : il ne voit alors que les données de son périmètre
(les comptes `admin` et sans restriction voient tous les SI).

## Tests et qualité

```bash
# Backend
cd backend && python -m pytest tests/ -v          # 22 tests

# Frontend
cd frontend && npm run test                       # 20 tests
npm run build                                     # vérification TypeScript + build

# CI
# .github/workflows/ci.yml : les deux suites s'exécutent à chaque push et sur la PR
```
