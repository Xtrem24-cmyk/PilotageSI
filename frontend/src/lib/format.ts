export const ETATS_ACTION = ["a_faire", "en_cours", "bloquee", "terminee", "abandonnee"] as const;
export const PRIORITES = ["basse", "moyenne", "haute", "critique"] as const;
export const ORIGINES = [
  "projet", "has", "nis2", "audit", "risque", "controle_interne", "hds", "anssi", "iso27001", "cis", "rgpd", "veille", "bluekango", "manuel",
] as const;
export const STATUTS_CVE = ["nouvelle", "non_concerne", "concerne", "en_cours", "traite"] as const;
export const CLASSE_STATUT_CVE: Record<string, string> = {
  nouvelle: "bg-slate-100 text-slate-700",
  non_concerne: "bg-slate-100 text-slate-400",
  concerne: "bg-red-100 text-red-700",
  en_cours: "bg-amber-100 text-amber-700",
  traite: "bg-green-100 text-green-700",
};
export const TYPES_AUTORISATION = [
  "ia", "acces_repertoire", "acces_serveur", "acces_application", "acces_bdd", "acces_physique", "autre",
] as const;
export const STATUTS_AIPD = ["brouillon", "en_cours", "a_revoir", "validee", "refusee"] as const;
export const STATUTS_AUTORISATION = ["brouillon", "soumise", "validee", "refusee", "revoquee", "expiree"] as const;
export const RISQUES_RESIDUELS = ["faible", "moyen", "eleve"] as const;
export const STATUTS_PROJET = ["ideation", "en_cours", "en_pause", "termine", "annule", "en_retard"] as const;
export const STATUTS_EVAL_HAS = ["conforme", "partiellement_conforme", "non_conforme", "non_evalue"] as const;
export const STATUTS_EVAL_NIS2 = [
  "applicable", "non_applicable", "mis_en_oeuvre", "partiellement_mis_en_oeuvre", "non_mis_en_oeuvre",
] as const;
export const ROLES = ["admin", "dsi", "rssi", "direction", "auditeur", "utilisateur"] as const;

export function libelle(valeur: string | null | undefined): string {
  if (!valeur) return "—";
  const dict: Record<string, string> = {
    a_faire: "À faire",
    en_cours: "En cours",
    bloquee: "Bloquée",
    abandonnee: "Abandonnée",
    terminee: "Terminée",
    annulee: "Annulée",
    en_pause: "En pause",
    termine: "Terminé",
    annule: "Annulé",
    en_retard: "En retard",
    ideation: "Idéation",
    nouvelle: "Nouvelle",
    non_concerne: "Non concerné",
    concerne: "Concerné",
    traite: "Traité",
    veille: "Veille CVE",
    avis: "Avis",
    alerte: "Alerte",
    basse: "Basse",
    moyenne: "Moyenne",
    haute: "Haute",
    critique: "Critique",
    vitale: "Vitale",
    hebergeur: "Hébergeur",
    editeur: "Éditeur",
    integrateur: "Intégrateur",
    telekom: "Télécom",
    telecom: "Télécom",
    contrat: "Contrat",
    licence: "Licence",
    maintenance: "Maintenance",
    hebergement: "Hébergement",
    support: "Support",
    prestation: "Prestation",
    suspendu: "Suspendu",
    expire: "Expiré",
    resilie: "Résilié",
    actif: "Actif",
    non_lance: "PAS non lancé",
    a_reviser: "PAS à réviser",
    conforme: "Conforme",
    partiellement_conforme: "Partiellement conforme",
    non_conforme: "Non conforme",
    non_evalue: "Non évalué",
    applicable: "Applicable",
    non_applicable: "Non applicable",
    mis_en_oeuvre: "Mis en œuvre",
    partiellement_mis_en_oeuvre: "Partiellement mis en œuvre",
    non_mis_en_oeuvre: "Non mis en œuvre",
    controle_interne: "Contrôle interne",
    iso27001: "ISO 27001",
    hds: "HDS",
    anssi: "ANSSI",
    cis: "CIS Controls",
    rgpd: "RGPD",
    manuel: "Manuel",
    bluekango: "BlueKango",
    ia: "Intelligence artificielle",
    acces_repertoire: "Accès répertoires",
    acces_serveur: "Accès serveurs",
    acces_application: "Accès application",
    acces_bdd: "Accès base de données",
    acces_physique: "Accès physique",
    autre: "Autre",
    a_revoir: "À revoir",
    validee: "Validée",
    refusee: "Refusée",
    soumise: "Soumise",
    revoquee: "Révoquée",
    expiree: "Expirée",
    en_attente: "En attente",
    faible: "Faible",
    moyen: "Moyen",
    eleve: "Élevé",
    interne: "Interne",
    externe: "Externe",
    brouillon: "Brouillon",
    valide: "Validé",
    archive: "Archivé",
    supprime: "Supprimé",
    brut: "Brut",
    net: "Net",
    technique: "Technique",
    organisationnelle: "Organisationnelle",
    juridique: "Juridique",
    prevue: "Prévue",
    mise_en_oeuvre: "Mise en œuvre",
    non_retenue: "Non retenue",
  };
  return dict[valeur] ?? valeur.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());
}

export function dateFr(valeur: string | null | undefined): string {
  if (!valeur) return "—";
  const d = new Date(valeur + (valeur.length === 10 ? "T12:00:00" : ""));
  return isNaN(d.getTime()) ? valeur : d.toLocaleDateString("fr-FR");
}

export function octets(n: number | null | undefined): string {
  if (n == null) return "—";
  if (n < 1024) return `${n} o`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} ko`;
  return `${(n / 1024 / 1024).toFixed(1)} Mo`;
}

export function euros(n: number | null | undefined): string {
  if (n == null) return "—";
  return n.toLocaleString("fr-FR", { style: "currency", currency: "EUR", maximumFractionDigits: 0 });
}

export function couleurCriticite(criticite: number): string {
  if (criticite >= 16) return "bg-red-600 text-white";
  if (criticite >= 12) return "bg-orange-500 text-white";
  if (criticite >= 6) return "bg-yellow-400 text-slate-900";
  return "bg-green-500 text-white";
}

export function couleurStatutEval(statut: string): string {
  const map: Record<string, string> = {
    conforme: "bg-green-100 text-green-800",
    mis_en_oeuvre: "bg-green-100 text-green-800",
    applicable: "bg-blue-100 text-blue-800",
    partiellement_conforme: "bg-yellow-100 text-yellow-800",
    partiellement_mis_en_oeuvre: "bg-yellow-100 text-yellow-800",
    non_conforme: "bg-red-100 text-red-800",
    non_mis_en_oeuvre: "bg-red-100 text-red-800",
    non_evalue: "bg-slate-100 text-slate-600",
    non_applicable: "bg-slate-100 text-slate-600",
  };
  return map[statut] ?? "bg-slate-100 text-slate-600";
}

/** Taux de conformité pour le SI actif, ou moyenne sur tous les SI. */
export function tauxPourSi(liste: { si_id: number; taux: number }[], siActif: number | null): number | null {
  if (liste.length === 0) return null;
  if (siActif != null) {
    const ligne = liste.find((l) => l.si_id === siActif);
    return ligne ? ligne.taux : null;
  }
  return Math.round(liste.reduce((s, l) => s + (l.taux ?? 0), 0) / liste.length);
}
