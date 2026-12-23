import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bell, ClipboardList, Bug, FileSignature, HardDriveDownload, ListChecks, Network, Scale, FolderKanban } from "lucide-react";
import { api } from "@/lib/api";
import type { ReponseAlertes } from "@/lib/types";
import { Card, ErrorBanner, PageHeader, Spinner } from "@/components/ui";

const CATEGORIES: { cle: string; titre: string; Icone: React.ComponentType<{ className?: string }> }[] = [
  { cle: "projets", titre: "Projets en retard", Icone: FolderKanban },
  { cle: "actions", titre: "Actions en retard", Icone: ListChecks },
  { cle: "contrats", titre: "Contrats et licences à échéance", Icone: ClipboardList },
  { cle: "pas", titre: "PAS à réviser", Icone: Network },
  { cle: "cve", titre: "Veille CVE à traiter", Icone: Bug },
  { cle: "autorisations", titre: "Autorisations RGPD en attente", Icone: Scale },
  { cle: "sauvegarde", titre: "Sauvegardes", Icone: HardDriveDownload },
];

const CLASSE_URGENCE: Record<string, string> = {
  haute: "border-l-red-500 bg-red-50",
  moyenne: "border-l-amber-400 bg-amber-50",
  faible: "border-l-slate-300 bg-slate-50",
};

const LIBELLE_URGENCE: Record<string, string> = { haute: "Haute", moyenne: "Moyenne", faible: "Faible" };

export default function Alertes() {
  const [data, setData] = useState<ReponseAlertes | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);

  useEffect(() => {
    api
      .get<ReponseAlertes>("/alertes")
      .then(setData)
      .catch((e) => setErreur(e.message));
  }, []);

  if (erreur) return <ErrorBanner message={erreur} />;
  if (!data) return <Spinner />;

  return (
    <div>
      <PageHeader
        title="Mes alertes"
        subtitle={
          data.total === 0
            ? "Aucune alerte ouverte : tout est sous contrôle"
            : `${data.total} alerte${data.total > 1 ? "s" : ""} à traiter (contrats ≤ 90 j, retards, CVE, RGPD, sauvegardes)`
        }
        actions={
          <span className="inline-flex items-center gap-2 rounded-md border border-border bg-white px-3 py-2 text-sm text-slate-600">
            <Bell className="h-4 w-4" /> Actualisé à l'ouverture de la page
          </span>
        }
      />

      {data.total === 0 && (
        <Card title="Aucune alerte">
          <p className="py-6 text-center text-sm text-slate-500">
            Aucun projet ou action en retard, aucun contrat à échéance proche, aucune CVE à traiter,
            aucune autorisation RGPD en attente et la sauvegarde est récente.
          </p>
        </Card>
      )}

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        {CATEGORIES.map(({ cle, titre, Icone }) => {
          const alertes = data.categories[cle] ?? [];
          if (alertes.length === 0) return null;
          return (
            <Card key={cle} title={titre} actions={<span className="text-sm font-semibold text-slate-500">{alertes.length}</span>}>
              <ul className="space-y-2">
                {alertes.map((a, i) => (
                  <li key={i} className={`rounded-md border border-border border-l-4 p-3 ${CLASSE_URGENCE[a.urgence] ?? CLASSE_URGENCE.faible}`}>
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex min-w-0 items-start gap-2">
                        <Icone className="mt-0.5 h-4 w-4 shrink-0 text-slate-500" />
                        <div className="min-w-0">
                          <div className="text-sm font-semibold text-slate-800 break-words">{a.titre}</div>
                          <div className="text-xs text-slate-600 break-words">{a.detail}</div>
                        </div>
                      </div>
                      <span
                        className={`shrink-0 rounded px-1.5 py-0.5 text-2xs font-semibold uppercase ${
                          a.urgence === "haute" ? "bg-red-100 text-red-700" : a.urgence === "moyenne" ? "bg-amber-100 text-amber-700" : "bg-slate-100 text-slate-600"
                        }`}
                      >
                        {LIBELLE_URGENCE[a.urgence] ?? a.urgence}
                      </span>
                    </div>
                    <Link to={a.lien} className="mt-2 inline-block text-xs font-medium text-primary hover:underline">
                      Traiter →
                    </Link>
                  </li>
                ))}
              </ul>
            </Card>
          );
        })}
      </div>

      {data.total > 0 && (
        <p className="mt-4 text-xs text-slate-400">
          <FileSignature className="mr-1 inline h-3 w-3" />
          Les alertes proviennent directement des données de l'outil : projets, plan d'actions, cartographie fournisseurs, PAS, veille CVE, RGPD et sauvegardes.
        </p>
      )}
    </div>
  );
}
