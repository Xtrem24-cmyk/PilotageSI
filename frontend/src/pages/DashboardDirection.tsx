import { useEffect, useState } from "react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, RadialBarChart, RadialBar, PolarAngleAxis } from "recharts";
import { api } from "@/lib/api";
import type { DirectionDashboard } from "@/lib/types";
import { Card, ErrorBanner, PageHeader, Spinner } from "@/components/ui";
import { tauxPourSi } from "@/lib/format";
import { useSis, siQuery } from "@/hooks/useSis";

export default function DashboardDirection() {
  const { siActif } = useSis();
  const [data, setData] = useState<DirectionDashboard | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);

  useEffect(() => {
    setErreur(null);
    api
      .get<DirectionDashboard>(`/dashboard/direction${siQuery(siActif)}`)
      .then(setData)
      .catch((e) => setErreur(e.message));
  }, [siActif]);

  if (erreur) return <ErrorBanner message={erreur} />;
  if (!data) return <Spinner />;

  const tauxHas = tauxPourSi(data.conformite_has ?? [], siActif);
  const tauxNis2 = tauxPourSi(data.conformite_nis2 ?? [], siActif);
  const jauge = [
    { nom: "HAS", valeur: tauxHas ?? 0, fill: "#22c55e" },
    { nom: "NIS2", valeur: tauxNis2 ?? 0, fill: "#0e7490" },
  ];
  const kpi = (nom: string): string | number => data.kpis?.find((k) => k.nom === nom)?.valeur ?? "—";

  return (
    <div>
      <PageHeader title="Synthèse Direction" subtitle="Indicateurs clés pour la gouvernance des établissements" />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {(data.kpis ?? []).map((k) => (
          <div key={k.nom} className="kpi-card">
            <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{k.nom}</div>
            <div className="kpi-value">{k.valeur}</div>
          </div>
        ))}
      </div>
      <div className="mt-6 grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card title="Taux de conformité">
          <ResponsiveContainer width="100%" height={220}>
            <RadialBarChart data={jauge} innerRadius="35%" outerRadius="100%" startAngle={90} endAngle={-270}>
              <PolarAngleAxis type="number" domain={[0, 100]} tick={false} />
              <RadialBar dataKey="valeur" background cornerRadius={8} />
              <Tooltip formatter={(v: number) => `${v} %`} />
            </RadialBarChart>
          </ResponsiveContainer>
          <div className="flex justify-center gap-6 text-sm">
            {jauge.map((j) => (
              <span key={j.nom} className="flex items-center gap-1.5">
                <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: j.fill }} />
                {j.nom}
              </span>
            ))}
          </div>
        </Card>
        <Card title="Avancement des projets">
          <ResponsiveContainer width="100%" height={220}>
            <RadialBarChart
              data={[{ nom: "Avancement", valeur: data.avancement_projets_moyen ?? 0, fill: "#0e7490" }]}
              innerRadius="35%"
              outerRadius="100%"
              startAngle={90}
              endAngle={-270}
            >
              <PolarAngleAxis type="number" domain={[0, 100]} tick={false} />
              <RadialBar dataKey="valeur" background cornerRadius={8} fill="#0e7490" />
              <Tooltip formatter={(v: number) => `${v} %`} />
            </RadialBarChart>
          </ResponsiveContainer>
          <div className="text-center text-sm text-slate-500">
            Avancement moyen : {data.avancement_projets_moyen ?? 0} %
          </div>
        </Card>
        <Card title="Points d'attention">
          <ul className="space-y-3 text-sm">
            <li className="flex items-center justify-between rounded-md bg-red-50 px-3 py-2 text-red-700">
              <span>Risques critiques</span>
              <span className="text-lg font-bold">{kpi("Risques critiques")}</span>
            </li>
            <li className="flex items-center justify-between rounded-md bg-orange-50 px-3 py-2 text-orange-700">
              <span>Actions ouvertes</span>
              <span className="text-lg font-bold">{kpi("Actions ouvertes")}</span>
            </li>
            <li className="flex items-center justify-between rounded-md bg-yellow-50 px-3 py-2 text-yellow-700">
              <span>Actions en retard</span>
              <span className="text-lg font-bold">{kpi("Actions en retard")}</span>
            </li>
          </ul>
        </Card>
      </div>
    </div>
  );
}
