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
ISO 27001, CIS, Veille CVE, Manuelle. (Les actions importées de BlueKango sont traitées dans
leur rubrique dédiée **« BlueKango »**, voir section « Intégration BlueKango ».)

- Filtres par origine, responsable, SI, priorité, état (À faire / En cours / Bloquée / Terminée / Abandonnée) ;
- chaque action porte une référence automatique `ACT-AAAA-NNNN`, un responsable, une date cible
  et un taux d'avancement ;
- les actions créées depuis les autres modules (remédiation NIS2, plan d'action HAS, traitement
  d'un risque, constat d'audit) apparaissent automatiquement ici.

### Vue Kanban

Basculez entre **Tableau** et **Kanban** en haut de la vue. En Kanban, les actions sont des cartes
glisssables-déposables entre les colonnes ; le regroupement est choisissable par **état** (À faire /
En cours / Bloquée / Terminée / Abandonnée), par **priorité** ou par **origine**. Déposer une carte dans une
colonne enregistre immédiatement le changement (par exemple passer une action « À faire » en
« En cours »).

## Modules

| Menu | Contenu |
|---|---|
| **Tableau de bord DSI** | Projets en cours/en retard, risques critiques, conformité HAS et NIS2, **courbe d'évolution des indicateurs** (historisation quotidienne des KPI), **rapport de pilotage mensuel en un clic** (PDF direction) et bouton « Prendre un instantané » |
| **Tableau de bord Direction** | Indicateurs synthétiques et KPI graphiques |
| **Mes alertes** | **Centre d'alertes consolidé** : projets et actions en retard, contrats/licences à échéance (≤ 90 j), PAS à réviser, bulletins CVE à traiter, autorisations RGPD en attente de validation, sauvegarde trop ancienne ou absente. Regroupement par catégorie, niveau d'urgence (haute/moyenne/faible) et lien direct vers le module concerné ; **badge compteur** sur le menu, rafraîchi toutes les 5 minutes |
| **Projets** | Portefeuille, fiches projet (budget exploitation/investissement par exercice, ressources, charges), Gantt (fenêtre de **15 mois glissants** par défaut, vues **mensuelle / trimestrielle / semestrielle / annuelle**, filtre entre deux dates, échelle ajustée automatiquement à la largeur de la page sans défilement horizontal, **charge réalisée/prévue affichée sur chaque ligne**), tâches avec sous-étapes hiérarchiques, affectation à un utilisateur, commentaires, jalons, dépendances, pièces jointes intégrées à la GED. Références `PRJ-AAAA-NNNN`. Un projet dont la date de fin est dépassée passe automatiquement « En retard » ; un projet n'est jamais supprimé mais passe au statut **« Annulé »** (traçabilité conservée). Vue **Kanban** par statut ou priorité |
| **Conformité (NIS2)** | Référentiels NIS2, ISO 27001, HDS, ANSSI, CIS Controls. Évaluation par mesure (Applicable, Mis en œuvre, Partiellement, Non mis en œuvre, Non applicable), niveaux de maturité 0 à 5, gap analysis et plan de remédiation, preuves et actions rattachées |
| **Certification HAS** | Référentiel (chapitres, critères, sous-critères), évaluations Conforme / Partiellement conforme / Non conforme / Non évalué, plans d'actions, preuves. Taux de conformité calculé « conforme + 0,5 × partiellement / évalués » avec code couleur : **vert ≥ 75 %**, **jaune ≥ 50 %**, **rouge < 50 %** (KPI global et taux par chapitre) |
| **Risques** | Registre (impact × vraisemblance = criticité), scénarios brut/net consultables dans la fiche du risque, matrice heatmap, liste des risques critiques. Chaque risque déclenche des **actions d'atténuation** et des **preuves** (depuis sa fiche, avec pièces jointes vers la GED) ; les rattachements SI sont gérables dans la fiche |
| **BlueKango** *(rubrique Pilotage)* | Rubrique dédiée aux actions importées de la plateforme **BlueKango** (plan d'action qualité) : import manuel via l'API BlueKango, vues Tableau/Kanban (état, priorité), fiche détaillée par action **adossée à un projet** (tâches/sous-étapes, budget détaillé, Gantt, documents GED — exactement comme la fiche projet), preuves/PJ → GED, métadonnées BK. Le détail de la configuration et des règles d'import est dans la section « Intégration BlueKango » |
| **Suivi des projets** *(rubrique Pilotage)* | **Tableau de bord commun Projets + BlueKango** : KPI (avancement moyen, en retard, budgets, charges), **Gantt commun** (chaque projet/action = une barre ; fenêtre de 15 mois glissants par défaut, vues mensuelle/trimestrielle/semestrielle/annuelle, filtre entre deux dates, échelle ajustée à la largeur de la page, charge par ligne) et tableau de synthèse détaillée — avancement, nombre de tâches, budget prévu/engagé, charge prévue/réelle, échéances. Clic sur une ligne : ouverture de la fiche (projet ou action BlueKango). **Visibilité** : un projet BlueKango dont aucun « site concerné » ne correspond à un SI est transversal et reste visible dans tous les SI (SI actif ou périmètre restreint) ; il hérite des rattachements SI de l'action à l'import, avec auto-réparation au prochain import si le projet n'a aucun rattachement |
| **Veille CVE** | Import des bulletins de vulnérabilités du **CERT-FR** (flux RSS en un clic, ou import d'un fichier XML pour un usage 100 % hors ligne, ou saisie manuelle). Chaque bulletin (avis/alerte, référence CERTFR-…, identifiants CVE détectés automatiquement) suit un workflow : **Nouvelle → Non concerné → Concerné → En cours → Traité**, avec responsable, score CVSS, notes d'analyse, **actions** (plan d'actions, origine « Veille CVE ») et **preuves/pièces jointes** intégrées à la GED |
| **RGPD** | Registre des traitements : **AIPD** (analyse d'impact) avec risques propres et **mesures de protection** issues d'un catalogue de 19 mesures CNIL/ANSSI (ou saisie libre ; statuts prévue / en cours / mise en œuvre / non retenue), documents GED liés à l'AIPD ; **autorisations spécifiques** (IA, accès répertoires, serveurs…) avec workflow d'approbation par étapes ; **chartes** informatiques avec suivi des acceptations |
| **GED** | Documents catégorisés (HAS, NIS2, Projets, Cartographie, Procédures, Contrats, Audits, Preuves), versionning complet (auteur, date), recherche plein texte, téléchargement, archivage. La sélection d'un **dossier** dans la colonne de gauche filtre immédiatement la liste des fichiers à droite |
| **Preuves** | Pièces rattachables simultanément à un projet, un critère HAS, une mesure NIS2, un risque, un AIPD ou un audit (relations N:N), fichier + SHA-256. Colonne **Origine** (premier rattachement) avec filtre et recherche ; toutes les colonnes sont **triables** par clic sur l'en-tête |
| **Cartographie** | Applications, équipements (serveur, switch, firewall, poste, VPN) et flux (source, destination, protocole, port) — vue graphique interactive. **Import « Plan blanc numérique — Annexe 4 »** : bouton ⬆ Plan blanc (Excel) qui importe la cartographie applicative (53 lignes : éditeur, criticité mappée depuis le « Besoin en disponibilité » 1‑4, hébergement, caractéristiques techniques en description structurée) et les **contacts des éditeurs** (téléphone, mail, contrats de support/maintenance). Synchronisation par upsert : les éléments sont rapprochés par nom (aucune suppression, les données locales sont préservées). **PDF PCA / PCRA** : bouton « PCA / PCRA (PDF) » qui génère le Plan de Continuité / Restauration d'Activité (synthèse par niveau de criticité avec compteurs colorés, applications triées par criticité décroissante avec durée de remise en service, hébergement et contact support ; contacts des éditeurs avec plage d'intervention ; légende des critères de disponibilité 1‑4 ; en‑tête/pied de page avec pagination, texte des cellules renvoyé automatiquement à la ligne) |
| **Cartographie fournisseurs** | Fournisseurs/prestataires (hébergeur, éditeur, intégrateur, télécom…) avec contacts, pays d'hébergement des données (RGPD), contrats/licences/maintenances (échéances, coût annuel, tacite reconduction, alertes à 90 jours), PAS (plan de sécurisation : statut, date, prochaine révision), pièces jointes intégrées à la GED |
| **Audits** | Audits internes/externes, constats (point fort, écart, remarque), constats convertibles en actions |
| **Administration** | Utilisateurs et rôles (admin, dsi, rssi, direction, auditeur, utilisateur), périmètre SI de chaque compte, SIs, journal d'audit, sauvegardes, **intégrations** (connecteur BlueKango pour le plan d'action), **revue des habilitations (exigence NIS2)** : export PDF/CSV des comptes (rôle, activation, dernière connexion, périmètres SI) et désactivation en un clic des comptes inactifs depuis plus de N jours (90 par défaut, comptes admin et courant exclus) |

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

## Intégration BlueKango (plan d'action)

Le plan d'action étant saisi dans **BlueKango**, un connecteur de lecture seule permet de
rapatrier les actions de la BlueApp « Fiche action » dans la rubrique dédiée **« BlueKango »**
de PilotageSI.

### Configuration (une fois)

Menu **Administration → Intégrations** : URL de la plateforme (par défaut
`https://app.bluekango.com/…/`), n° de l'export BlueApp configuré côté BlueKango (par défaut
13 — le filtre « actions dont je suis pilote » est géré dans le paramétrage BlueKango, export
n° 13), compte de service et mot de passe. Le bouton **« Tester la connexion »** vérifie le
login et le nombre de saisies disponibles sans importer. Le mot de passe est **chiffré** avant
enregistrement et n'est jamais affiché.

### Rubrique dédiée « BlueKango »

Les actions importées disposent de leur propre menu **« BlueKango »** (elles n'apparaissent pas
dans le plan d'actions général), avec le même fonctionnement que les **Projets** :

- vue **Tableau** (référence, action, responsable, priorité, échéance, état, avancement) ou vue
  **Kanban** regroupée par **état** ou **priorité** — glisser une carte change immédiatement
  l'état ou la priorité ;
- filtres par état et priorité, filtre par SI actif (panneau de gauche) ;
- bouton **« Importer BlueKango »** (rôles admin/dsi) directement dans la rubrique ;
- **fiche détaillée de l'action** (clic sur une action, même fonctionnement que la fiche projet) :
  état, priorité et avancement modifiables directement dans les KPI, bouton **« Modifier »**
  (intitulé, description, priorité, état, date cible, avancement, SI concernés), carte
  **« Preuves et pièces jointes »** (fichiers intégrés automatiquement à la GED), carte
  **« Source BlueKango »** (métadonnées BK en lecture seule : n° de saisie, statut, pilotes,
  sites, journal de suivi BK) ;
- **projet lié** : chaque action importée est adossée automatiquement à un projet
  (référence `PRJ-AAAA-NNNN`, origine « bluekango ») qui apporte **exactement le même
  fonctionnement que la fiche projet** : diagramme de **Gantt**, **tâches** avec sous-étapes
  hiérarchiques, affectation, commentaires et jalons, **budget détaillé** par exercice
  (exploitation/investissement) avec pièces jointes → GED, **documents du projet (GED)**.
  Le projet est créé à l'import et **synchronisé** ensuite (intitulé, statut, priorité,
  dates, avancement à 100 % si l'action est terminée) ; une action importée avant cette
  évolution affiche un bandeau sur sa fiche avec un bouton **« Créer le projet lié »**
  (création immédiate, sans nouvel appel à l'API BlueKango) ;
- **tableau de bord commun « Suivi des projets »** (menu Pilotage, après BlueKango) : synthèse
  des projets **et** des actions BlueKango — KPI, Gantt commun, tableau détaillé avec budgets
  et charges (voir le module « Suivi des projets ») ;
- rappel : BlueKango reste la source de vérité — au prochain import, les champs mappés sont
  écrasés, mais votre traitement local (état/avancement modifiés, rattachements SI) est
  conservé tant que BK ne l'a pas changé lui-même.

### Import manuel

Bouton **« Importer BlueKango »** dans la rubrique BlueKango (visible des rôles admin/dsi) :

- **Import incrémental** (coché par défaut) : seules les saisies modifiées depuis le dernier
  import sont interrogées (paramètre `since`) ; décochez pour un import complet ;
- chaque saisie devient une action référencée `BK-n° de saisie`, origine « BlueKango » ;
- **BlueKango reste la source de vérité** : à chaque import, les champs mappés (intitulé,
  état, priorité, dates, pilote) sont **écrasés** par les valeurs BK ;
- les éléments locaux de PilotageSI sont **préservés** : rattachements SI, preuves/pièces
  jointes, avancement (sauf passage à 100 % automatique lorsque l'action devient terminée) ;
- les actions importées restent **éditables** localement (le prochain import écrase les
  champs mappés) ;
- le **pilote** BK est apparié automatiquement aux comptes PilotageSI (nom + prénom, sans
  tenir compte des accents) ; sans correspondance, l'action n'a pas de responsable (le nom BK
  reste visible dans les métadonnées de source) ;
- le **site(s) concerné(s)** BK portant le nom d'un SI crée le rattachement SI à la première
  import ;
- les statuts et priorités BK (libellés français libres) sont convertis par un mapping par
  fragments : *en cours → En cours*, *clôturée/réalisée/terminée → Terminée*, *bloquée/
  suspendue → Bloquée*, *abandonnée/annulée → Abandonnée*, *à démarrer/planifiée → À faire* ;
  *haute/forte/élevée → Haute*, *faible/basse → Basse*, *urgente/critique → Critique*
  (défaut : À faire / Moyenne) ;
- les dates acceptent les formats timestamp, `jj/mm/aaaa` et `aaaa-mm-jj`.

La fiche d'une action importée affiche un bloc **« Source BlueKango »** (lecture seule) :
n° de saisie, statut BK, pilotes, priorité, sites/services, instances, processus, éléments de
preuve, déclarant et journal de suivi BK.

## Exports

Depuis chaque module, bouton d'export vers **Excel (.xlsx)**, **PDF** ou **Word (.docx)** selon le
type d'objet (registre des risques, plan d'actions, évaluations de conformité, journaux…).

## Rapport de pilotage et historisation des KPI

- **Rapport de pilotage mensuel (PDF)** : bouton « Rapport de pilotage (PDF) » du tableau de bord.
  Document de synthèse pour la direction : bandeau d'indicateurs (projets, budgets engagés,
  retards, risques critiques, taux HAS/NIS2, CVE ouvertes), projets et actions en retard,
  top 10 des risques critiques, taux de conformité par SI, bulletins CVE en cours, contrats
  et licences à échéance ≤ 90 j, et compteurs d'alertes par catégorie.
- **Historisation des KPI** : un instantané des indicateurs est enregistré **automatiquement
  chaque jour** (à la première ouverture du tableau de bord) — le bouton « Prendre un
  instantané » force une capture immédiate. La courbe « Évolution des indicateurs » du tableau
  de bord trace les projets/actions en retard, les risques critiques et les taux HAS/NIS2 dans
  la durée (≈ 2 ans d'historique).

## Sécurité des accès

- **Verrouillage anti brute-force** : après **5 échecs de connexion** pour un même compte,
  le login est bloqué **15 minutes** (réponse HTTP 429).
- La **revue des habilitations** (Administration) répond à l'exigence NIS2 de gestion des accès :
  export PDF/CSV de tous les comptes (rôle, activation, **dernière connexion**, périmètres SI)
  et désactivation groupée des comptes inactifs (seuil paramétrable, 90 jours par défaut).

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
cd backend && python -m pytest tests/ -v          # 78 tests

# Frontend
cd frontend && npm run test                       # 31 tests
npm run build                                     # vérification TypeScript + build

# CI
# .github/workflows/ci.yml : les deux suites s'exécutent à chaque push et sur la PR
```
