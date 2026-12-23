export interface SI {
  id: number;
  code: string;
  nom: string;
  type: string;
  description: string | null;
  parent_id: number | null;
  actif: boolean;
}

export interface Utilisateur {
  id: number;
  email: string;
  nom: string;
  prenom: string | null;
  role: string;
  actif: boolean;
  otp_actif: boolean;
  dernier_login: string | null;
  si_ids: number[];
}

export interface Projet {
  id: number;
  code: string | null;
  nom: string;
  description: string | null;
  responsable_id: number | null;
  date_debut: string | null;
  date_fin: string | null;
  budget_prevu: number;
  budget_engage: number;
  priorite: string;
  statut: string;
  avancement: number;
  origine?: string;
  objet_origine_id?: number | null;
  si_ids: number[];
}

/** Ligne du tableau de bord commun Projets + BlueKango (GET /projets/synthese) */
export interface SuiviProjet {
  id: number;
  code: string | null;
  nom: string;
  origine: string;
  statut: string;
  priorite: string;
  date_debut: string | null;
  date_fin: string | null;
  avancement: number;
  budget_prevu: number;
  budget_engage: number;
  charge_prevue: number;
  charge_reelle: number;
  nb_taches: number;
  en_retard: boolean;
  /** Pour un projet d'origine bluekango : id de l'action liée (fiche BK) */
  action_id?: number | null;
}

export interface BudgetLigne {
  id: number;
  projet_id: number;
  libelle: string;
  annee: number | null;
  nature: string;
  montant_prevu: number;
  montant_engage: number;
  montant_realise: number;
}

export interface Tache {
  id: number;
  projet_id: number;
  parent_id: number | null;
  libelle: string;
  description: string | null;
  date_debut: string | null;
  date_fin: string | null;
  charge_prevue: number;
  charge_reelle: number;
  avancement: number;
  est_jalon: boolean;
  couleur: string | null;
  ordre: number;
  affecte_a_id: number | null;
  affecte_a_nom: string | null;
}

export interface TacheCommentaire {
  id: number;
  tache_id: number;
  auteur_id: number | null;
  auteur_nom: string | null;
  contenu: string;
  cree_le: string;
}

export interface UtilisateurAffectable {
  id: number;
  nom_complet: string;
  email: string;
}

export interface DocumentProjet {
  id: number;
  titre: string;
  description: string | null;
  categorie_id: number | null;
  statut: string;
  version_courante: number;
  projet_id: number | null;
  projet_titre: string | null;
}

export interface Action {
  id: number;
  reference: string;
  libelle: string;
  description: string | null;
  origine: string;
  responsable_id: number | null;
  si_id: number | null;
  priorite: string;
  date_cible: string | null;
  etat: string;
  avancement: number;
  objet_type: string | null;
  objet_id: number | null;
  si_ids: number[];
  responsable_nom?: string | null;
  /** Données brutes de la saisie BlueKango d'origine (JSON), actions importées uniquement */
  source_data?: string | null;
  projet_id?: number | null;
}

export interface ConfigBKRead {
  url: string;
  export_id: number;
  login: string;
  configuree: boolean;
  dernier_import: Record<string, unknown> | null;
}

export interface ResultatImportBK {
  creees: number;
  mises_a_jour: number;
  ignorees: number;
  total: number;
  erreurs: string[];
}

export interface Referentiel {
  id: number;
  code: string;
  nom: string;
  description: string | null;
  domaines: Domaine[];
}

export interface Domaine {
  id: number;
  reference: string;
  libelle: string;
  exigences?: Exigence[];
}

export interface Exigence {
  id: number;
  reference: string;
  libelle: string;
  description: string | null;
}

export interface Evaluation {
  id: number;
  exigence_id: number;
  si_id: number;
  statut: string;
  maturite: number | null;
  applicable: boolean;
  commentaire: string | null;
}

export interface Risque {
  id: number;
  nom: string;
  categorie: string;
  description: string | null;
  proprietaire: string | null;
  si_ids: number[];
}

export interface Scenario {
  id: number;
  risque_id: number;
  phase: string;
  libelle: string;
  impact: number;
  vraisemblance: number;
  criticite: number;
  traitement: string | null;
}

export interface DocumentGed {
  id: number;
  titre: string;
  description: string | null;
  categorie_id: number | null;
  statut: string;
  version_courante: number;
  projet_id: number | null;
  projet_titre: string | null;
  si_ids: number[];
}

export interface DocumentVersion {
  id: number;
  numero: number;
  nom_original: string;
  taille_octets: number;
  sha256: string;
  auteur_id: number | null;
  commentaire: string | null;
  date_version: string | null;
}

export interface Preuve {
  id: number;
  nom: string;
  description: string | null;
  date_obtention?: string | null;
  nom_fichier: string | null;
  taille_octets: number | null;
  document_id: number | null;
  document_titre: string | null;
  si_ids: number[];
  /** Origine de la preuve : type du premier objet rattaché (projet, critere_has, exigence, risque…) */
  origine?: string | null;
}

export interface Application {
  id: number;
  nom: string;
  editeur: string | null;
  version: string | null;
  hebergement: string | null;
  criticite: string | null;
  si_ids: number[];
}

export interface Equipement {
  id: number;
  nom: string;
  type: string;
  adresse_ip: string | null;
  localisation: string | null;
  systeme: string | null;
  statut: string;
  notes: string | null;
  si_ids: number[];
}

export interface AlerteContrat {
  contrat_id: number;
  libelle: string;
  type: string;
  date_fin: string | null;
  jours_restants: number | null;
}

export interface Prestataire {
  id: number;
  nom: string;
  type: string;
  contact_nom: string | null;
  contact_email: string | null;
  contact_tel: string | null;
  pays: string | null;
  criticite: string;
  pas_statut: string;
  pas_date: string | null;
  pas_prochaine_revision: string | null;
  pas_notes: string | null;
  notes: string | null;
  si_ids: number[];
  nb_contrats: number;
  nb_licences: number;
  nb_maintenances: number;
  montant_annuel_total: number;
  alertes: AlerteContrat[];
}

export interface ContratPrestataire {
  id: number;
  prestataire_id: number;
  libelle: string;
  type: string;
  numero: string | null;
  date_debut: string | null;
  date_fin: string | null;
  renouvellement_auto: boolean;
  montant_annuel: number;
  statut: string;
  notes: string | null;
  jours_restants: number | null;
}

export interface Flux {
  id: number;
  nom: string | null;
  source_type: string;
  source_id: number;
  destination_type: string;
  destination_id: number | null;
  destination_externe: string | null;
  protocole: string | null;
  port: string | null;
  chiffre: boolean;
  description: string | null;
  si_ids: number[];
}

export interface Audit {
  id: number;
  nom: string;
  type_audit: string;
  date_debut: string | null;
  date_fin: string | null;
  statut: string;
  si_id: number | null;
}

export interface TauxParSi {
  si_id: number;
  taux: number;
  maturite?: number | null;
}

export interface GlobalDashboard {
  projets: { total: number; en_retard: number; en_cours: number; avancement_moyen: number; budget_prevu_total: number };
  actions: { ouvertes: number; en_retard: number; critiques: number; par_origine: Record<string, number>; par_etat: Record<string, number> };
  risques: { total: number; critiques: number; majeurs: number };
  conformite_has: TauxParSi[];
  conformite_nis2: TauxParSi[];
  ged: { documents: number };
  audits: { en_cours: number };
}

export interface DirectionDashboard {
  kpis: { nom: string; valeur: number | string }[];
  conformite_has: TauxParSi[];
  conformite_nis2: TauxParSi[];
  avancement_projets_moyen: number;
}

// ------------------------------------------------------------------ RGPD

export interface AipdMesure {
  id: number;
  aipd_id: number;
  libelle: string;
  type: string;
  statut: string;
  description: string | null;
  responsable: string | null;
}

export interface AipdRisque {
  id: number;
  aipd_id: number;
  nom: string;
  description: string | null;
  gravite: number;
  vraisemblance: number;
  criticite: number;
  mesures_prevues: string | null;
  mesures_appliquees: string | null;
  gravite_residuelle: number | null;
  vraisemblance_residuelle: number | null;
  criticite_residuelle: number | null;
}

export interface Aipd {
  id: number;
  titre: string;
  traitement: string | null;
  description: string | null;
  responsable_id: number | null;
  responsable_nom: string | null;
  statut: string;
  risque_residuel: string | null;
  consultation_cnil: boolean;
  mesures: string | null;
  date_validation: string | null;
  document_id: number | null;
  document_titre: string | null;
  nb_risques: number;
  criticite_max: number;
  si_ids: number[];
}

export interface AutorisationEtape {
  id: number;
  autorisation_id: number;
  ordre: number;
  nom: string;
  statut: string;
  valideur_id: number | null;
  valideur_nom: string | null;
  commentaire: string | null;
  traite_le: string | null;
}

export interface Autorisation {
  id: number;
  titre: string;
  type: string;
  description: string | null;
  beneficiaire: string | null;
  demandeur_id: number | null;
  demandeur_nom: string | null;
  statut: string;
  date_expiration: string | null;
  valideur_id: number | null;
  commentaire_decision: string | null;
  date_decision: string | null;
  etapes: AutorisationEtape[];
  si_ids: number[];
}

export interface Charte {
  id: number;
  titre: string;
  version: string;
  description: string | null;
  obligatoire: boolean;
  date_application: string | null;
  document_id: number | null;
  document_titre: string | null;
  nb_acceptations: number;
  si_ids: number[];
}

export interface CharteAcceptation {
  id: number;
  charte_id: number;
  utilisateur_id: number;
  utilisateur_nom: string | null;
  accepte_le: string;
}

export interface Cve {
  id: number;
  reference: string;
  titre: string;
  type_avis: string;
  date_publication: string | null;
  cve_ids: string | null;
  score: number | null;
  description: string | null;
  lien: string | null;
  source: string;
  statut: string;
  notes: string | null;
  responsable_id: number | null;
  date_traitement: string | null;
  si_ids: number[];
}

export interface ResultatImport {
  importes: number;
  ignores: number;
  total: number;
}

// ------------------------------------------------------------------ Pilotage

export interface Alerte {
  categorie: string;
  titre: string;
  detail: string;
  lien: string;
  urgence: "haute" | "moyenne" | "faible";
}

export interface ReponseAlertes {
  total: number;
  categories: Record<string, Alerte[]>;
  alertes: Alerte[];
}

export type ValeursKpi = {
  projets_total: number;
  projets_en_cours: number;
  projets_en_retard: number;
  avancement_moyen: number;
  budget_prevu: number;
  budget_engage: number;
  actions_ouvertes: number;
  actions_en_retard: number;
  risques_total: number;
  risques_critiques: number;
  taux_has: number | null;
  taux_nis2: number | null;
  maturite_nis2: number | null;
  cve_ouvertes: number;
  documents: number;
  preuves: number;
  audits_en_cours: number;
};

export type HistoriqueKpi = { date: string } & Partial<ValeursKpi>;
