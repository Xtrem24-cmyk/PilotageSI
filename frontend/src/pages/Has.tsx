import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Badge, Card, ErrorBanner, PageHeader, Select, Spinner } from "@/components/ui";
import Rattachements from "@/components/Rattachements";
import { STATUTS_EVAL_HAS, couleurStatutEval, libelle } from "@/lib/format";
import { useSis } from "@/hooks/useSis";

interface Critere {
  id: number;
  reference: string;
  libelle: string;
  sous_criteres: { id: number; reference: string; libelle: string }[];
}
interface Chapitre {
  id: number;
  reference: string;
  libelle: string;
  criteres: Critere[];
}
interface ReferentielHas {
  id: number;
  nom: string;
  chapitres: Chapitre[];
}
interface EvalHas {
  id: number;
  critere_id: number | null;
  sous_critere_id: number | null;
  statut: string;
  commentaire: string | null;
}
interface Taux {
  si_id: number;
  taux: number | null;
  conforme: number;
  partiellement_conforme: number;
  non_conforme: number;
  non_evalue: number;
}

/** Taux de conformité HAS : (conforme + 0,5 × partiel) / évalués × 100. */
export function tauxHas(statuts: (string | undefined)[]): number | null {
  const evalues = statuts.filter(
    (s): s is string => s === "conforme" || s === "partiellement_conforme" || s === "non_conforme",
  );
  if (evalues.length === 0) return null;
  const score = evalues.reduce(
    (acc, s) => acc + (s === "conforme" ? 1 : s === "partiellement_conforme" ? 0.5 : 0),
    0,
  );
  return Math.round((score / evalues.length) * 100);
}

/** Couleur vert / jaune / rouge selon le taux. */
export function couleurTaux(t: number): string {
  return t >= 75 ? "text-green-600" : t >= 50 ? "text-yellow-600" : "text-red-600";
}

function badgeTaux(t: number | null) {
  if (t == null) return <Badge className="bg-slate-100 text-slate-500">Non évalué</Badge>;
  const classe = t >= 75 ? "bg-green-100 text-green-800" : t >= 50 ? "bg-yellow-100 text-yellow-800" : "bg-red-100 text-red-800";
  return <Badge className={classe}>{t} %</Badge>;
}

export default function Has() {
  const { siActif } = useSis();
  const [refs, setRefs] = useState<ReferentielHas[] | null>(null);
  const [refChoisi, setRefChoisi] = useState<number | null>(null);
  const [evaluations, setEvaluations] = useState<EvalHas[]>([]);
  const [taux, setTaux] = useState<Taux[]>([]);
  const [erreur, setErreur] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const charger = useCallback(() => {
    setErreur(null);
    const appels: Promise<void>[] = [
      api.get<ReferentielHas[]>("/has/referentiel").then((r) => {
        setRefs(r);
        setRefChoisi((c) => c ?? r[0]?.id ?? null);
      }),
      api.get<Taux[]>("/has/taux").then(setTaux),
    ];
    if (siActif != null) {
      appels.push(api.get<EvalHas[]>(`/has/evaluations/${siActif}`).then(setEvaluations));
    } else {
      setEvaluations([]);
    }
    Promise.all(appels).catch((e) => setErreur(e.message));
  }, [siActif]);

  useEffect(charger, [charger]);

  async function evaluer(critereId: number | null, sousCritereId: number | null, statut: string) {
    if (siActif == null) {
      setMessage("Sélectionnez un SI pour évaluer.");
      return;
    }
    try {
      await api.put("/has/evaluations", { si_id: siActif, critere_id: critereId, sous_critere_id: sousCritereId, statut });
      setMessage("Évaluation HAS enregistrée.");
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  if (refs == null) return <Spinner />;

  const ref = refs.find((r) => r.id === refChoisi) ?? null;
  const tauxCourant = siActif != null ? taux.find((t) => t.si_id === siActif) ?? null : null;
  // Deux maps séparées : les ids de critere_has et sous_critere_has proviennent de
  // tables distinctes et se chevauchent — une map commune provoquait l'affichage du
  // statut d'un sous-critère sur le critère portant le même id (et inversement).
  const evalParCritere = new Map<number, EvalHas>();
  const evalParSousCritere = new Map<number, EvalHas>();
  for (const e of evaluations) {
    if (e.critere_id) evalParCritere.set(e.critere_id, e);
    if (e.sous_critere_id) evalParSousCritere.set(e.sous_critere_id, e);
  }

  return (
    <div>
      <PageHeader
        title="Certification HAS"
        subtitle="Référentiel, évaluation des critères et taux de conformité"
        actions={
          ref && (
            <Select value={refChoisi ?? ""} onChange={(e) => setRefChoisi(Number(e.target.value))} className="w-72">
              {refs.map((r) => <option key={r.id} value={r.id}>{r.nom}</option>)}
            </Select>
          )
        }
      />
      <ErrorBanner message={erreur} />
      {message && <div className="mb-4 rounded-md border border-green-200 bg-green-50 px-3 py-2 text-sm text-green-700">{message}</div>}

      {tauxCourant && (
        <div className="mb-4 grid grid-cols-2 gap-4 md:grid-cols-5">
          <div className="kpi-card">
            <div className="text-xs uppercase text-slate-500">Taux de conformité</div>
            <div className={`kpi-value ${tauxCourant.taux == null ? "text-slate-400" : couleurTaux(tauxCourant.taux)}`}>
              {tauxCourant.taux == null ? "—" : `${tauxCourant.taux} %`}
            </div>
            <div className="mt-1 h-1.5 w-full overflow-hidden rounded bg-slate-200">
              <div
                className={tauxCourant.taux != null && tauxCourant.taux < 50 ? "h-full bg-red-500" : tauxCourant.taux != null && tauxCourant.taux < 75 ? "h-full bg-yellow-400" : "h-full bg-green-500"}
                style={{ width: `${tauxCourant.taux ?? 0}%` }}
              />
            </div>
          </div>
          <div className="kpi-card"><div className="text-xs uppercase text-slate-500">Conformes</div><div className="kpi-value text-green-600">{tauxCourant.conforme}</div></div>
          <div className="kpi-card"><div className="text-xs uppercase text-slate-500">Partiels</div><div className="kpi-value text-yellow-600">{tauxCourant.partiellement_conforme}</div></div>
          <div className="kpi-card"><div className="text-xs uppercase text-slate-500">Non conformes</div><div className="kpi-value text-red-600">{tauxCourant.non_conforme}</div></div>
          <div className="kpi-card"><div className="text-xs uppercase text-slate-500">Non évalués</div><div className="kpi-value text-slate-400">{tauxCourant.non_evalue}</div></div>
        </div>
      )}

      <Card title={`Référentiel — ${ref?.nom ?? ""}`}>
        {siActif == null && (
          <div className="mb-4 rounded-md border border-yellow-200 bg-yellow-50 px-3 py-2 text-sm text-yellow-700">
            Sélectionnez un SI pour évaluer les critères.
          </div>
        )}
        <div className="space-y-6">
          {ref?.chapitres.map((ch) => (
            <div key={ch.id}>
              <h4 className="mb-2 flex flex-wrap items-center gap-2 font-semibold text-slate-700">
                <span>{ch.reference} — {ch.libelle}</span>
                {badgeTaux(tauxHas(ch.criteres.flatMap((cr) => [
                  evalParCritere.get(cr.id)?.statut,
                  ...cr.sous_criteres.map((sc) => evalParSousCritere.get(sc.id)?.statut),
                ])))}
              </h4>
              <div className="space-y-2">
                {ch.criteres.map((cr) => {
                  const ev = evalParCritere.get(cr.id);
                  return (
                    <div key={cr.id} className="rounded-md border border-border p-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <span className="mr-2 font-mono text-2xs text-slate-500">{cr.reference}</span>
                          <span className="text-sm font-medium">{cr.libelle}</span>
                        </div>
                        <div className="flex items-center gap-2">
                          {ev && <Badge className={couleurStatutEval(ev.statut)}>{libelle(ev.statut)}</Badge>}
                          <Select
                            className="w-56 text-xs"
                            value={ev?.statut ?? ""}
                            onChange={(e) => evaluer(cr.id, null, e.target.value)}
                          >
                            <option value="">— Évaluer —</option>
                            {STATUTS_EVAL_HAS.map((s) => <option key={s} value={s}>{libelle(s)}</option>)}
                          </Select>
                        </div>
                      </div>
                      {siActif != null && (
                        <Rattachements objetType="critere_has" objetId={cr.id} origine="has" siId={siActif} />
                      )}
                      {cr.sous_criteres.length > 0 && (
                        <div className="mt-2 space-y-1.5 border-l-2 border-slate-100 pl-3">
                          {cr.sous_criteres.map((sc) => {
                            const evSc = evalParSousCritere.get(sc.id);
                            return (
                              <div key={sc.id}>
                                <div className="flex flex-wrap items-center justify-between gap-2">
                                  <div className="text-xs text-slate-600">
                                    <span className="mr-1.5 font-mono text-2xs text-slate-400">{sc.reference}</span>
                                    {sc.libelle}
                                  </div>
                                  <div className="flex items-center gap-2">
                                    {evSc && <Badge className={couleurStatutEval(evSc.statut)}>{libelle(evSc.statut)}</Badge>}
                                    <Select
                                      className="w-48 text-2xs"
                                      value={evSc?.statut ?? ""}
                                      onChange={(e) => evaluer(null, sc.id, e.target.value)}
                                    >
                                      <option value="">— Évaluer —</option>
                                      {STATUTS_EVAL_HAS.map((s) => <option key={s} value={s}>{libelle(s)}</option>)}
                                    </Select>
                                  </div>
                                </div>
                                {siActif != null && (
                                  <Rattachements objetType="sous_critere_has" objetId={sc.id} origine="has" siId={siActif} />
                                )}
                              </div>
                            );
                          })}
                        </div>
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
