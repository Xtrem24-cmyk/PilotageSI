# Guide d'utilisation — PilotageSI

## Connexion

Ouvrez l'application (http://127.0.0.1:8000 en mode production locale, http://localhost:5173 en
développement). Compte initial : `admin@local` / `ChangeMe!2025` — **changez ce mot de passe
immédiatement** (menu Administration → Utilisateurs).

### Double authentification (MFA OTP)

Chaque utilisateur peut activer le MFA depuis **Mon mot de passe → Authentification à deux
facteurs** : un secret TOTP est généré et affiché sous forme de **QR code** à scanner avec une
application d'authentification (Google Authenticator, Microsoft Authenticator, FreeOTP…). À la
connexion suivante, un code à 6 chiffres est demandé après le mot de passe. L'activation et la
désactivation demandent la saisie d'un code valide (voir [securite.md](securite.md)).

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

### Vue Kanban

Basculez entre **Tableau** et **Kanban** en haut de la vue. En Kanban, les actions sont des cartes
glisssables-déposables entre les colonnes ; le regroupement est choisissable par **état** (À faire /
En cours / Terminée / Annulée), par **priorité** ou par **origine**. Déposer une carte dans une
colonne enregistre immédiatement le changement (par exemple passer une action « À faire » en
« En cours »).

## Modules

| Menu | Contenu |
|---|---|
| **Tableau de bord DSI** | Projets en cours/en retard, risques critiques, conformité HAS et NIS2 |
| **Tableau de bord Direction** | Indicateurs synthétiques et KPI graphiques |
| **Projets** | Portefeuille, fiches projet (budget exploitation/investissement par exercice, ressources, charges), Gantt, tâches avec sous-étapes hiérarchiques, affectation à un utilisateur, commentaires, jalons, dépendances, pièces jointes intégrées à la GED. Références `PRJ-AAAA-NNNN`. Un projet dont la date de fin est dépassée passe automatiquement « En retard » ; un projet n'est jamais supprimé mais passe au statut **« Annulé »** (traçabilité conservée). Vue **Kanban** par statut ou priorité |
| **Conformité (NIS2)** | Référentiels NIS2, ISO 27001, HDS, ANSSI, CIS Controls. Évaluation par mesure (Applicable, Mis en œuvre, Partiellement, Non mis en œuvre, Non applicable), niveaux de maturité 0 à 5, gap analysis et plan de remédiation, preuves et actions rattachées |
| **Certification HAS** | Référentiel (chapitres, critères, sous-critères), évaluations Conforme / Partiellement conforme / Non conforme / Non évalué, plans d'actions, preuves. Taux de conformité calculé « conforme + 0,5 × partiellement / évalués » avec code couleur : **vert ≥ 75 %**, **jaune ≥ 50 %**, **rouge < 50 %** (KPI global et taux par chapitre) |
| **Risques** | Registre (impact × vraisemblance = criticité), scénarios brut/net consultables dans la fiche du risque, matrice heatmap, liste des risques critiques. Chaque risque déclenche des **actions d'atténuation** et des **preuves** (depuis sa fiche, avec pièces jointes vers la GED) ; les rattachements SI sont gérables dans la fiche |
| **Veille CVE** | Import des bulletins de vulnérabilités du **CERT-FR** (flux RSS en un clic, ou import d'un fichier XML pour un usage 100 % hors ligne, ou saisie manuelle). Chaque bulletin (avis/alerte, référence CERTFR-…, identifiants CVE détectés automatiquement) suit un workflow : **Nouvelle → Non concerné → Concerné → En cours → Traité**, avec responsable, score CVSS, notes d'analyse, **actions** (plan d'actions, origine « Veille CVE ») et **preuves/pièces jointes** intégrées à la GED |
| **RGPD** | Registre des traitements : **AIPD** (analyse d'impact) avec risques propres et **mesures de protection** issues d'un catalogue de 19 mesures CNIL/ANSSI (ou saisie libre ; statuts prévue / en cours / mise en œuvre / non retenue), documents GED liés à l'AIPD ; **autorisations spécifiques** (IA, accès répertoires, serveurs…) avec workflow d'approbation par étapes ; **chartes** informatiques avec suivi des acceptations |
| **GED** | Documents catégorisés (HAS, NIS2, Projets, Cartographie, Procédures, Contrats, Audits, Preuves), versionning complet (auteur, date), recherche plein texte, téléchargement, archivage. La sélection d'un **dossier** dans la colonne de gauche filtre immédiatement la liste des fichiers à droite |
| **Preuves** | Pièces rattachables simultanément à un projet, un critère HAS, une mesure NIS2, un risque, un AIPD ou un audit (relations N:N), fichier + SHA-256. Colonne **Origine** (premier rattachement) avec filtre et recherche ; toutes les colonnes sont **triables** par clic sur l'en-tête |
| **Cartographie** | Applications, équipements (serveur, switch, firewall, poste, VPN) et flux (source, destination, protocole, port) — vue graphique interactive |
| **Cartographie fournisseurs** | Fournisseurs/prestataires (hébergeur, éditeur, intégrateur, télécom…) avec contacts, pays d'hébergement des données (RGPD), contrats/licences/maintenances (échéances, coût annuel, tacite reconduction, alertes à 90 jours), PAS (plan de sécurisation : statut, date, prochaine révision), pièces jointes intégrées à la GED |
| **Audits** | Audits internes/externes, constats (point fort, écart, remarque), constats convertibles en actions |
| **Administration** | Utilisateurs et rôles (admin, dsi, rssi, direction, auditeur, utilisateur), périmètre SI de chaque compte, SIs, journal d'audit, sauvegardes |

## Conformité RGPD

Le menu **RGPD** regroupe la gestion de la conformité protection des données :

- **AIPD** (analyses d'impact) : chaque AIPD porte ses risques propres et sa carte
  **« Mesures de protection »**. Les mesures peuvent être choisies dans un **catalogue de
  19 mesures issues des référentiels CNIL et ANSSI** (minimisation, durées de conservation,
  journalisation, chiffrement, cloisonnement…) ou saisies librement ; leur statut évolue
  (Prévue / En cours / Mise en œuvre / Non retenue). Les documents justificatifs sont liés
  depuis la GED directement dans la fiche AIPD ;
- **Autorisations spécifiques** : demandes d'autorisation pour l'IA, les accès répertoires,
  les serveurs, etc., avec un **workflow d'approbation par étapes** (demandeur, validateurs,
  décision) ;
- **Chartes** : chartes informatiques avec suivi des acceptations par utilisateur.

## Veille des vulnérabilités (CERT-FR)

Le menu **Veille CVE** centralise la surveillance des vulnérabilités :

- **Importer le flux CERT-FR** : le backend télécharge le flux RSS officiel
  (`cert.ssi.gouv.fr/feed/`) et crée les bulletins manquants — l'import est **idempotent**
  (les bulletins déjà connus sont ignorés, les ré-imports sont sans effet) ;
- **Importer un fichier XML** : si le poste n'a pas d'accès réseau, enregistrez le flux
  depuis un poste connecté et déposez le fichier ;
- **Bulletin manuel** : saisie directe d'une CVE ou d'un avis (référence, identifiants
  CVE, score CVSS, lien) ;
- **Score CVSS automatique** : les scores sont récupérés automatiquement depuis l'API
  officielle **NVD** (base nationale américaine des CVE) pour chaque bulletin porteur
  d'identifiants CVE — en arrière-plan après l'import du flux, à la création d'un bulletin
  manuel, ou via le bouton **« Compléter les scores »** pour les bulletins plus anciens ;
  les scores apparaissent au fil de l'eau dans la liste (l'API NVD est interrogée à un rythme
  limité pour respecter son quota public) ;
- **Traitement** : pour chaque bulletin, qualification en un clic (Non concerné, Concerné,
  En cours, Traité — la date de traitement est enregistrée), responsable, notes d'analyse ;
- **Traçabilité** : chaque bulletin déclenche des **actions** dans le plan d'actions
  (origine « Veille CVE ») et porte ses **preuves** (captures, tickets, captures de déploiement
  de correctifs) automatiquement intégrées à la GED. Les bulletins sont rattachables aux SI
  et filtrés par le SI actif.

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
cd backend && python -m pytest tests/ -v          # 60 tests

# Frontend
cd frontend && npm run test                       # 27 tests
npm run build                                     # vérification TypeScript + build

# CI
# .github/workflows/ci.yml : les deux suites s'exécutent à chaque push et sur la PR
```
