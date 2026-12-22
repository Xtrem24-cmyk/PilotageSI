import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "@/lib/api";
import type { SuiviProjet, Tache } from "@/lib/types";
import { Badge, Card, DataTable, ErrorBanner, PageHeader, Select, Spinner } from "@/components/ui";
import Gantt from "@/components/Gantt";
import { STATUTS_PROJET, dateFr, euros, libelle } from "@/lib/format";
import { useSis, siQuery } from "@/hooks/useSis";

const COULEUR_STATUT: Record<string, string> = {
  en_cours: "bg-blue-100 text-blue-800",
  en_retard: "bg-red-100 text-red-800",
  termine: "bg-green-100 text-green-800",
  en_pause: "bg-yellow-100 text-yellow-800",
  ideation: "bg-slate-100 text-slate-600",
  annule: "bg-slate-100 text-slate-400",
};

const COULEUR_PRIORITE: Record<string, string> = {
  basse: "bg-slate-100 text-slate-600",
  moyenne: "bg-blue-100 text-blue-800",
  haute: "bg-orange-100 text-orange-800",
  critique: "bg-red-100 text-red-800",
};

/** Tableau de bord commun Projets + BlueKango : synthèse du suivi des projets
 * (avancement, budgets, charges, tâches), tableau consolidé et Gantt commun. */
export default function SuiviProjets() {
  const { siActif } = useSis();
  const navigate = useNavigate();
  const [lignes, setLignes] = useState<SuiviProjet[] | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [origineFiltre, setOrigineFiltre] = useState("");
  const [statutFiltre, setStatutFiltre] = useState("");

  const charger = useCallback(() => {
    setErreur(null);
    api
      .get<SuiviProjet[]>(`/projets/synthese${siQuery(siActif)}`)
      .then(setLignes)
      .catch((e) => setErreur(e instanceof Error ? e.message : "Erreur de chargement"));
  }, [siActif]);

  useEffect(charger, [charger]);

  const filtrees = useMemo(
    () =>
      (lignes ?? []).filter(
        (l) =>
          (!origineFiltre || l.origine === origineFiltre) &&
          (!statutFiltre || l.statut === statutFiltre),
      ),
    [lignes, origineFiltre, statutFiltre],
  );

  const kpi = useMemo(() => {
    const liste = lignes ?? [];
    const actifs = liste.filter((l) => l.statut !== "termine" && l.statut !== "annule");
    const moyen = actifs.length
      ? Math.round(actifs.reduce((s, l) => s + l.avancement, 0) / actifs.length)
      : 0;
    return {
      total: liste.length,
      bk: liste.filter((l) => l.origine === "bluekango").length,
      enRetard: liste.filter((l) => l.en_retard || l.statut === "en_retard").length,
      avancementMoyen: moyen,
      budgetPrevu: liste.reduce((s, l) => s + l.budget_prevu, 0),
      budgetEngage: liste.reduce((s, l) => s + l.budget_engage, 0),
      chargePrevue: liste.reduce((s, l) => s + l.charge_prevue, 0),
      chargeReelle: liste.reduce((s, l) => s + l.charge_reelle, 0),
    };
  }, [lignes]);

  // Chaque projet devient une barre du Gantt commun (pseudo-tâche portant les
  // dates / avancement du projet) ; clic → ouverture de la fiche.
  const ganttTaches: Tache[] = useMemo(
    () =>
      filtrees
        .filter((l) => l.date_debut || l.date_fin)
        .map((l) => ({
          id: l.id,
          projet_id: l.id,
          parent_id: null,
          libelle: `${l.code ? `${l.code} · ` : ""}${l.nom}`,
          description: null,
          date_debut: l.date_debut,
          date_fin: l.date_fin,
          charge_prevue: l.charge_prevue,
          charge_reelle: l.charge_reelle,
          avancement: l.avancement,
          est_jalon: false,
          couleur: null,
          ordre: 0,
          affecte_a_id: null,
          affecte_a_nom: null,
        })),
    [filtrees],
  );

  function lienFiche(l: SuiviProjet): string {
    return l.origine === "bluekango" && l.action_id ? `/bluekango/${l.action_id}` : `/projets/${l.id}`;
  }

  if (erreur) return <ErrorBanner message={erreur} />;
  if (!lignes) return <Spinner />;

  const colonnes = [
    {
      key: "origine",
      header: "Origine",
      render: (l: SuiviProjet) =>
        l.origine === "bluekango" ? (
          <Badge className="bg-violet-100 text-violet-800">BlueKango</Badge>
        ) : (
          <Badge className="bg-cyan-100 text-cyan-800">Projet</Badge>
        ),
    },
    {
      key: "code",
      header: "Code",
      render: (l: SuiviProjet) => <span className="font-mono text-2xs">{l.code}</span>,
    },
    {
      key: "nom",
      header: "Projet / action",
      render: (l: SuiviProjet) => (
        <Link className="font-medium text-primary hover:underline" to={lienFiche(l)}>
          {l.nom}
        </Link>
      ),
    },
    {
      key: "statut",
      header: "Statut",
      render: (l: SuiviProjet) => (
        <div className="flex items-center gap-1">
          <Badge className={COULEUR_STATUT[l.statut] ?? ""}>{libelle(l.statut)}</Badge>
          {l.en_retard && l.statut !== "en_retard" && (
            <Badge className="bg-red-100 text-red-700">échéance dépassée</Badge>
          )}
        </div>
      ),
    },
    {
      key: "priorite",
      header: "Priorité",
      render: (l: SuiviProjet) => (
        <Badge className={COULEUR_PRIORITE[l.priorite] ?? ""}>{libelle(l.priorite)}</Badge>
      ),
    },
    {
      key: "echeance",
      header: "Échéance",
      render: (l: SuiviProjet) => (
        <span className="text-xs">
          {dateFr(l.date_debut)} → {dateFr(l.date_fin)}
        </span>
      ),
    },
    {
      key: "avancement",
      header: "Avancement",
      render: (l: SuiviProjet) => (
        <div className="flex items-center gap-2">
          <div className="h-1.5 w-16 overflow-hidden rounded-full bg-slate-200">
            <div className="h-full bg-cyan-600" style={{ width: `${l.avancement}%` }} />
          </div>
          <span className="text-xs">{l.avancement} %</span>
        </div>
      ),
    },
    {
      key: "taches",
      header: "Tâches",
      render: (l: SuiviProjet) => <span className="text-xs">{l.nb_taches}</span>,
    },
    {
      key: "budget",
      header: "Budget prévu / engagé",
      render: (l: SuiviProjet) => (
        <span className="text-xs">
          {euros(l.budget_prevu)} / {euros(l.budget_engage)}
        </span>
      ),
    },
    {
      key: "charges",
      header: "Charge prévue / réelle",
      render: (l: SuiviProjet) => (
        <span className="text-xs">
          {l.charge_prevue} j / {l.charge_reelle} j
        </span>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Suivi des projets"
        subtitle="Tableau de bord commun : projets et actions BlueKango (avancement, budgets, tâches, Gantt)"
      />

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-6">
        <div className="kpi-card">
          <div className="text-xs uppercase text-slate-500">Projets & actions</div>
          <div className="kpi-value">{kpi.total}</div>
          <div className="text-2xs text-slate-500">dont {kpi.bk} BlueKango</div>
        </div>
        <div className="kpi-card">
          <div className="text-xs uppercase text-slate-500">En retard</div>
          <div className={`kpi-value ${kpi.enRetard > 0 ? "text-red-600" : ""}`}>{kpi.enRetard}</div>
        </div>
        <div className="kpi-card">
          <div className="text-xs uppercase text-slate-500">Avancement moyen</div>
          <div className="kpi-value">{kpi.avancementMoyen} %</div>
        </div>
        <div className="kpi-card">
          <div className="text-xs uppercase text-slate-500">Budget prévu</div>
          <div className="text-sm font-semibold">{euros(kpi.budgetPrevu)}</div>
          <div className="text-2xs text-slate-500">engagé : {euros(kpi.budgetEngage)}</div>
        </div>
        <div className="kpi-card">
          <div className="text-xs uppercase text-slate-500">Charge prévue</div>
          <div className="kpi-value">{kpi.chargePrevue} j</div>
        </div>
        <div className="kpi-card">
          <div className="text-xs uppercase text-slate-500">Charge réelle</div>
          <div className="kpi-value">{kpi.chargeReelle} j</div>
        </div>
      </div>

      <div className="mt-6">
        <Card
          title="Diagramme de Gantt commun (projets et actions BlueKango)"
          actions={
            <div className="flex items-center gap-2">
              <Select className="w-40 text-xs" value={origineFiltre} onChange={(e) => setOrigineFiltre(e.target.value)}>
                <option value="">Toutes origines</option>
                <option value="manuel">Projets</option>
                <option value="bluekango">BlueKango</option>
              </Select>
              <Select className="w-40 text-xs" value={statutFiltre} onChange={(e) => setStatutFiltre(e.target.value)}>
                <option value="">Tous statuts</option>
                {STATUTS_PROJET.map((s) => (
                  <option key={s} value={s}>{libelle(s)}</option>
                ))}
              </Select>
            </div>
          }
        >
          <Gantt taches={ganttTaches} onSelection={(t) => navigate(`/projets/${t.projet_id}`)} />
        </Card>
      </div>

      <div className="mt-4">
        <Card title="Synthèse détaillée (cliquer sur une ligne pour ouvrir la fiche)">
          <DataTable
            columns={colonnes}
            rows={filtrees}
            keyOf={(l) => l.id}
            onRowClick={(l) => navigate(lienFiche(l))}
          />
        </Card>
      </div>
    </div>
  );
}
