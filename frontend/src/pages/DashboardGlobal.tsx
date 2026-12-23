import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { BarChart, Bar, LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, Legend, CartesianGrid } from "recharts";
import { api, downloadFile } from "@/lib/api";
import type { GlobalDashboard, HistoriqueKpi } from "@/lib/types";
import { Button, Card, ErrorBanner, PageHeader, Spinner } from "@/components/ui";
import { libelle, tauxPourSi } from "@/lib/format";
import { useSis, siQuery } from "@/hooks/useSis";

const COULEURS = ["#0e7490", "#f59e0b", "#ef4444", "#22c55e", "#8b5cf6", "#64748b", "#e11d48", "#0ea5e9", "#84cc16"];

export default function DashboardGlobal() {
  const { siActif } = useSis();
  const [data, setData] = useState<GlobalDashboard | null>(null);
  const [historique, setHistorique] = useState<HistoriqueKpi[]>([]);
  const [erreur, setErreur] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    setErreur(null);
    api
      .get<GlobalDashboard>(`/dashboard/global${siQuery(siActif)}`)
      .then(setData)
      .catch((e) => setErreur(e.message));
    api
      .get<HistoriqueKpi[]>("/ops/kpi/historique?limite=104")
      .then(setHistorique)
      .catch(() => setHistorique([]));
  }, [siActif]);

  async function prendreInstantane() {
    setMessage(null);
    setErreur(null);
    try {
      await api.post("/ops/kpi/instantane");
      const h = await api.get<HistoriqueKpi[]>("/ops/kpi/historique?limite=104");
      setHistorique(h);
      setMessage("Instantané KPI enregistré pour aujourd'hui.");
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  if (erreur) return <ErrorBanner message={erreur} />;
  if (!data) return <Spinner />;

  const tauxHas = tauxPourSi(data.conformite_has ?? [], siActif);
  const tauxNis2 = tauxPourSi(data.conformite_nis2 ?? [], siActif);
  const parOrigine = Object.entries(data.actions?.par_origine ?? {}).map(([k, v]) => ({ nom: libelle(k), valeur: v }));
  const parEtat = Object.entries(data.actions?.par_etat ?? {}).map(([k, v]) => ({ nom: libelle(k), valeur: v }));

  const kpis = [
    { label: "Projets", valeur: data.projets?.total ?? 0, lien: "/projets", alerte: (data.projets?.en_retard ?? 0) > 0 ? `${data.projets.en_retard} en retard` : null },
    { label: "Actions ouvertes", valeur: data.actions?.ouvertes ?? 0, lien: "/actions", alerte: (data.actions?.en_retard ?? 0) > 0 ? `${data.actions.en_retard} en retard` : null },
    { label: "Risques critiques", valeur: data.risques?.critiques ?? 0, lien: "/risques", alerte: (data.risques?.critiques ?? 0) > 0 ? "Action requise" : null },
    { label: "Conformité HAS", valeur: tauxHas != null ? `${tauxHas} %` : "—", lien: "/has", alerte: null },
    { label: "Conformité NIS2", valeur: tauxNis2 != null ? `${tauxNis2} %` : "—", lien: "/conformite", alerte: null },
  ];

  return (
    <div>
      <PageHeader
        title="Tableau de bord DSI"
        subtitle="Vue consolidée du portefeuille, des actions, des risques et de la conformité"
        actions={
          <div className="flex items-center gap-2">
            <Button variant="secondary" onClick={() => downloadFile("/ops/rapport-pilotage")}>
              Rapport de pilotage (PDF)
            </Button>
            <Button variant="secondary" onClick={prendreInstantane}>Prendre un instantané</Button>
            <Link to="/direction" className="rounded-md border border-border bg-white px-3 py-2 text-sm hover:bg-slate-50">
              Vue Direction →
            </Link>
          </div>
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
      {message && <div className="mt-4 rounded-md border border-green-200 bg-green-50 px-3 py-2 text-sm text-green-700">{message}</div>}

      {historique.length >= 1 && (
        <div className="mt-6">
          <Card title="Évolution des indicateurs (historique KPI)">
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={historique}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="date" fontSize={11} tickFormatter={(v: string) => v.slice(5)} />
                <YAxis fontSize={11} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="projets_en_retard" name="Projets en retard" stroke="#ef4444" dot={false} />
                <Line type="monotone" dataKey="actions_en_retard" name="Actions en retard" stroke="#f59e0b" dot={false} />
                <Line type="monotone" dataKey="risques_critiques" name="Risques critiques" stroke="#8b5cf6" dot={false} />
                <Line type="monotone" dataKey="taux_has" name="Taux HAS (%)" stroke="#0e7490" dot={false} />
                <Line type="monotone" dataKey="taux_nis2" name="Taux NIS2 (%)" stroke="#22c55e" dot={false} />
              </LineChart>
            </ResponsiveContainer>
            <p className="mt-2 text-xs text-slate-400">
              Un instantané est enregistré automatiquement à chaque ouverture du tableau de bord (1 par jour) ;
              le bouton « Prendre un instantané » force une mise à jour immédiate.
            </p>
          </Card>
        </div>
      )}

      <div className="mt-6 grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card title="Actions par origine">
          {parOrigine.length === 0 ? (
            <div className="py-10 text-center text-sm text-slate-400">Aucune action ouverte</div>
          ) : (
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={parOrigine}>
                <XAxis dataKey="nom" fontSize={11} />
                <YAxis allowDecimals={false} fontSize={11} />
                <Tooltip />
                <Bar dataKey="valeur" fill="#0e7490" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          )}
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
