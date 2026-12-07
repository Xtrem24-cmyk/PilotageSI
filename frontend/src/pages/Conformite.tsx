import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import type { Evaluation, Exigence, Referentiel } from "@/lib/types";
import { Badge, Button, Card, ErrorBanner, PageHeader, Select, Spinner } from "@/components/ui";
import Rattachements from "@/components/Rattachements";
import { STATUTS_EVAL_NIS2, couleurStatutEval, libelle } from "@/lib/format";
import { useSis } from "@/hooks/useSis";

const NIVEAUX_MATURITE = ["0 — Initial", "1 — Basique", "2 — Répétable", "3 — Défini", "4 — Maîtrisé", "5 — Optimisé"];

interface GapLigne {
  exigence_id: number;
  reference: string;
  libelle: string;
  statut: string | null;
  maturite: number | null;
  ecart: string | null;
}

export default function Conformite() {
  const { siActif } = useSis();
  const [refs, setRefs] = useState<Referentiel[] | null>(null);
  const [refChoisi, setRefChoisi] = useState<number | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [referentiel, setReferentiel] = useState<Referentiel | null>(null);
  const [evaluations, setEvaluations] = useState<Evaluation[]>([]);
  const [gap, setGap] = useState<GapLigne[] | null>(null);

  useEffect(() => {
    api
      .get<Referentiel[]>("/conformite/referentiels")
      .then((r) => {
        setRefs(r);
        if (r.length > 0) setRefChoisi((c) => c ?? r.find((x) => x.code.toLowerCase().startsWith("nis2"))?.id ?? r[0].id);
      })
      .catch((e) => setErreur(e.message));
  }, []);

  const charger = useCallback(() => {
    if (refChoisi == null || siActif == null) {
      setReferentiel(null);
      setEvaluations([]);
      setGap(null);
      return;
    }
    setErreur(null);
    Promise.all([
      api.get<Referentiel[]>("/conformite/referentiels?avec_exigences=true"),
      api.get<Evaluation[]>(`/conformite/evaluations/${siActif}`),
      api.get<GapLigne[]>(`/conformite/gap/${siActif}`),
    ])
      .then(([r, ev, g]) => {
        setReferentiel(r.find((x) => x.id === refChoisi) ?? null);
        setEvaluations(ev.filter((e) => g.some((l) => l.exigence_id === e.exigence_id) || true));
        setGap(g);
      })
      .catch((e) => setErreur(e.message));
  }, [refChoisi, siActif]);

  useEffect(charger, [charger]);

  const evalParExigence = useMemo(() => {
    const map = new Map<number, Evaluation>();
    for (const e of evaluations) map.set(e.exigence_id, e);
    return map;
  }, [evaluations]);

  async function evaluer(exigenceId: number, statut: string, maturite: number | null) {
    if (siActif == null) {
      setMessage("Sélectionnez un SI dans la barre latérale pour évaluer.");
      return;
    }
    if (statut === "") {
      setMessage("Choisissez d'abord un statut avant la maturité.");
      return;
    }
    try {
      await api.put("/conformite/evaluations", {
        exigence_id: exigenceId,
        si_id: siActif,
        statut,
        maturite,
        applicable: statut !== "non_applicable",
      });
      setMessage("Évaluation enregistrée. Une action de remédiation est créée si nécessaire.");
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  if (erreur && refs == null) return <ErrorBanner message={erreur} />;
  if (refs == null) return <Spinner />;

  const taux = gap && gap.length > 0
    ? Math.round((gap.filter((l) => l.statut === "mis_en_oeuvre" || l.statut === "applicable").length / gap.length) * 100)
    : null;
  const maturiteMoy = gap && gap.length > 0
    ? (gap.reduce((s, l) => s + (l.maturite ?? 0), 0) / gap.filter((l) => l.maturite != null).length).toFixed(1)
    : null;

  return (
    <div>
      <PageHeader
        title="Conformité réglementaire (NIS2, ISO 27001, HDS, ANSSI, CIS)"
        subtitle="Évaluation exigence par exigence, gap analysis et plan de remédiation automatique"
        actions={
          <Select value={refChoisi ?? ""} onChange={(e) => setRefChoisi(Number(e.target.value))} className="w-56">
            {refs.map((r) => <option key={r.id} value={r.id}>{r.code} — {r.nom}</option>)}
          </Select>
        }
      />
      <ErrorBanner message={erreur} />
      {message && <div className="mb-4 rounded-md border border-green-200 bg-green-50 px-3 py-2 text-sm text-green-700">{message}</div>}

      {siActif == null && (
        <div className="mb-4 rounded-md border border-yellow-200 bg-yellow-50 px-3 py-2 text-sm text-yellow-700">
          Sélectionnez un SI pour afficher et modifier les évaluations.
        </div>
      )}

      {taux != null && (
        <div className="mb-4 grid grid-cols-2 gap-4 md:grid-cols-4">
          <div className="kpi-card"><div className="text-xs uppercase text-slate-500">Taux de mise en œuvre</div><div className="kpi-value">{taux} %</div></div>
          <div className="kpi-card"><div className="text-xs uppercase text-slate-500">Maturité moyenne</div><div className="kpi-value">{maturiteMoy ?? "—"}</div></div>
          <div className="kpi-card"><div className="text-xs uppercase text-slate-500">Exigences évaluées</div><div className="kpi-value">{gap!.filter((l) => l.statut != null).length}/{gap!.length}</div></div>
          <div className="kpi-card"><div className="text-xs uppercase text-slate-500">Écarts ouverts</div><div className="kpi-value">{gap!.filter((l) => l.statut === "non_mis_en_oeuvre" || l.statut === "partiellement_mis_en_oeuvre").length}</div></div>
        </div>
      )}

      <Card title={`Exigences — ${referentiel?.nom ?? ""}`}>
        {!referentiel?.domaines.length && <p className="text-sm text-slate-400">Aucune exigence pour ce référentiel.</p>}
        <div className="space-y-6">
          {referentiel?.domaines.map((d) => (
            <div key={d.id}>
              <h4 className="mb-2 font-semibold text-slate-700">{d.reference} — {d.libelle}</h4>
              <div className="space-y-2">
                {(d.exigences ?? []).map((ex: Exigence) => {
                  const ev = evalParExigence.get(ex.id);
                  const gapLigne = gap?.find((l) => l.exigence_id === ex.id);
                  return (
                    <div key={ex.id} className="rounded-md border border-border p-3">
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <span className="mr-2 font-mono text-2xs text-slate-500">{ex.reference}</span>
                          <span className="text-sm font-medium">{ex.libelle}</span>
                          {ex.description && <p className="mt-1 text-xs text-slate-500">{ex.description}</p>}
                        </div>
                        {ev && <Badge className={couleurStatutEval(ev.statut)}>{libelle(ev.statut)}</Badge>}
                      </div>
                      <div className="mt-2 flex flex-wrap items-center gap-2">
                        <Select
                          className="w-56 text-xs"
                          value={ev?.statut ?? ""}
                          onChange={(e) => evaluer(ex.id, e.target.value, ev?.maturite ?? null)}
                        >
                          <option value="">— Statut —</option>
                          {STATUTS_EVAL_NIS2.map((s) => <option key={s} value={s}>{libelle(s)}</option>)}
                        </Select>
                        <Select
                          className="w-40 text-xs"
                          value={ev?.maturite ?? ""}
                          onChange={(e) => evaluer(ex.id, ev?.statut ?? "", e.target.value === "" ? null : Number(e.target.value))}
                        >
                          <option value="">— Maturité —</option>
                          {NIVEAUX_MATURITE.map((n, i) => <option key={n} value={i}>{n}</option>)}
                        </Select>
                        {gapLigne?.ecart && <span className="text-2xs text-red-600">{gapLigne.ecart}</span>}
                      </div>
                      {siActif != null && refChoisi != null && refs && (
                        <Rattachements
                          objetType="exigence"
                          objetId={ex.id}
                          origine={(refs.find((r) => r.id === refChoisi)?.code ?? "nis2").toLowerCase()}
                          siId={siActif}
                        />
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
