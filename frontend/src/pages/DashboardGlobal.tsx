import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, Legend } from "recharts";
import { api } from "@/lib/api";
import type { GlobalDashboard } from "@/lib/types";
import { Card, ErrorBanner, PageHeader, Spinner } from "@/components/ui";
import { libelle } from "@/lib/format";
import { useSis, siQuery } from "@/hooks/useSis";

const COULEURS = ["#0e7490", "#f59e0b", "#ef4444", "#22c55e", "#8b5cf6", "#64748b", "#e11d48", "#0ea5e9", "#84cc16"];

export default function DashboardGlobal() {
  const { siActif } = useSis();
  const [data, setData] = useState<GlobalDashboard | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);

  useEffect(() => {
    setErreur(null);
    api
      .get<GlobalDashboard>(`/dashboard/global${siQuery(siActif)}`)
      .then(setData)
      .catch((e) => setErreur(e.message));
  }, [siActif]);

  if (erreur) return <ErrorBanner message={erreur} />;
  if (!data) return <Spinner />;

  const kpis = [
    { label: "Projets", valeur: data.projets.total, lien: "/projets", alerte: data.projets.en_retard > 0 ? `${data.projets.en_retard} en retard` : null },
    { label: "Actions ouvertes", valeur: data.actions.ouvertes, lien: "/actions", alerte: data.actions.en_retard > 0 ? `${data.actions.en_retard} en retard` : null },
    { label: "Risques critiques", valeur: data.risques.critiques, lien: "/risques", alerte: data.risques.critiques > 0 ? "Action requise" : null },
    { label: "Conformité HAS", valeur: data.conformite.has != null ? `${data.conformite.has} %` : "—", lien: "/has", alerte: null },
    { label: "Conformité NIS2", valeur: data.conformite.nis2 != null ? `${data.conformite.nis2} %` : "—", lien: "/conformite", alerte: null },
  ];

  const parEtat = Object.entries(data.actions.par_etat).map(([k, v]) => ({ nom: libelle(k), valeur: v }));

  return (
    <div>
      <PageHeader
        title="Tableau de bord DSI"
        subtitle="Vue consolidée du portefeuille, des actions, des risques et de la conformité"
        actions={
          <Link to="/direction" className="rounded-md border border-border bg-white px-3 py-2 text-sm hover:bg-slate-50">
            Vue Direction →
          </Link>
        }
      />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        {kpis.map((k) => (
          <Link key={k.label} to={k.lien} className="kpi-card hover:border-primary">
            <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{k.label}</div>
            <div className="kpi-value">{k.valeur}</div>
            {k.alerte && <div className="mt-1 text-2xs font-semibold text-red-600">{k.alerte}</div>}
          </Link>
        ))}
      </div>
      <div className="mt-6 grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card title="Actions par origine">
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={data.par_origine.map((o) => ({ ...o, origine: libelle(o.origine) }))}>
              <XAxis dataKey="origine" fontSize={11} />
              <YAxis allowDecimals={false} fontSize={11} />
              <Tooltip />
              <Bar dataKey="total" fill="#0e7490" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </Card>
        <Card title="Actions par état">
          {parEtat.length === 0 ? (
            <div className="py-10 text-center text-sm text-slate-400">Aucune action</div>
          ) : (
            <ResponsiveContainer width="100%" height={280}>
              <PieChart>
                <Pie data={parEtat} dataKey="valeur" nameKey="nom" innerRadius={60} outerRadius={100} label>
                  {parEtat.map((_, i) => (
                    <Cell key={i} fill={COULEURS[i % COULEURS.length]} />
                  ))}
                </Pie>
                <Legend />
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          )}
        </Card>
      </div>
    </div>
  );
}
