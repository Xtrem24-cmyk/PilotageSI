import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { api } from "@/lib/api";
import type { Risque, Scenario } from "@/lib/types";
import { Badge, Button, Card, DataTable, ErrorBanner, Field, Input, Modal, PageHeader, Select, Spinner, Textarea } from "@/components/ui";
import Rattachements from "@/components/Rattachements";
import { couleurCriticite, libelle } from "@/lib/format";
import { useSis, siQuery } from "@/hooks/useSis";

interface Heatmap {
  niveaux: number[];
  matrice: Record<string, { count: number; risques: string[] } | number>;
  total: number;
}
interface Critique {
  scenario_id: number;
  risque_id: number;
  risque_nom: string;
  categorie: string;
  libelle: string;
  impact: number;
  vraisemblance: number;
  criticite: number;
  niveau: string;
  traitement: string | null;
}

const CATEGORIES = [
  "Disponibilité", "Intégrité", "Confidentialité", "Traçabilité", "RGPD / Données personnelles",
  "Continuité d'activité", "Cyberattaque", "Matériel", "Ressources humaines", "Prestataire", "Autre",
];

export default function Risques() {
  const { siActif } = useSis();
  const [risques, setRisques] = useState<Risque[] | null>(null);
  const [heatmap, setHeatmap] = useState<Heatmap | null>(null);
  const [critiques, setCritiques] = useState<Critique[]>([]);
  const [erreur, setErreur] = useState<string | null>(null);
  const [detail, setDetail] = useState<Risque | null>(null);
  const [creation, setCreation] = useState(false);

  const charger = useCallback(() => {
    setErreur(null);
    Promise.all([
      api.get<Risque[]>(`/risques${siQuery(siActif)}`),
      api.get<Heatmap>(`/risques/registre/heatmap${siQuery(siActif)}`),
      api.get<Critique[]>("/risques/registre/critiques"),
    ])
      .then(([r, h, c]) => {
        setRisques(r);
        setHeatmap(h);
        setCritiques(c);
      })
      .catch((e) => setErreur(e.message));
  }, [siActif]);

  useEffect(charger, [charger]);

  const colonnes = [
    { key: "nom", header: "Risque", render: (r: Risque) => (
      <button className="font-medium text-primary hover:underline" onClick={() => setDetail(r)}>{r.nom}</button>
    ) },
    { key: "categorie", header: "Catégorie", render: (r: Risque) => <Badge>{r.categorie}</Badge> },
    { key: "proprietaire", header: "Propriétaire", render: (r: Risque) => r.proprietaire ?? "—" },
    { key: "si", header: "SI", render: (r: Risque) => <span className="text-2xs">{r.si_ids.join(", ") || "—"}</span> },
  ];

  return (
    <div>
      <PageHeader
        title="Registre des risques"
        subtitle="Cotation Impact × Vraisemblance, matrice de criticité et risques critiques"
        actions={<Button onClick={() => setCreation(true)}>+ Nouveau risque</Button>}
      />
      <ErrorBanner message={erreur} />

      {heatmap && <Matrice heatmap={heatmap} />}

      <div className="mt-6 grid grid-cols-1 gap-4">
        <Card title={`Risques critiques (criticité ≥ 8) — ${critiques.length}`}>
          {critiques.length === 0 ? (
            <p className="text-sm text-slate-400">Aucun risque critique identifié.</p>
          ) : (
            <div className="space-y-2">
              {critiques.map((c) => (
                <div key={c.scenario_id} className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-red-100 bg-red-50 px-3 py-2">
                  <div>
                    <span className="text-sm font-semibold text-red-800">{c.risque_nom}</span>
                    <span className="ml-2 text-xs text-slate-600">{c.libelle}</span>
                    <span className="ml-2 text-2xs text-slate-400">({c.categorie})</span>
                  </div>
                  <Badge className={couleurCriticite(c.criticite)}>
                    Criticité {c.criticite} — I{c.impact}×V{c.vraisemblance} — {libelle(c.niveau)}
                  </Badge>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card title="Tous les risques">
          {risques == null ? <Spinner /> : <DataTable columns={colonnes} rows={risques} keyOf={(r) => r.id} />}
        </Card>
      </div>

      <FormulaireRisque open={creation} onClose={() => setCreation(false)} onEnregistre={charger} />
      <DetailRisque risque={detail} onClose={() => setDetail(null)} onEnregistre={charger} />
    </div>
  );
}

function Matrice({ heatmap }: { heatmap: Heatmap }) {
  const niveaux = heatmap.niveaux.length ? heatmap.niveaux : [1, 2, 3, 4];
  const get = (i: number, v: number) => {
    const entree = heatmap.matrice[`${i}x${v}`];
    if (entree == null) return null;
    if (typeof entree === "number") return { count: entree, risques: [] };
    return entree;
  };
  const couleur = (c: number) => (c >= 16 ? "bg-red-600" : c >= 12 ? "bg-orange-500" : c >= 6 ? "bg-yellow-400" : "bg-green-500");

  return (
    <Card title="Matrice des risques (Impact × Vraisemblance)">
      <div className="overflow-x-auto">
        <table className="border-separate border-spacing-1 text-center text-xs">
          <thead>
            <tr>
              <th className="p-1"></th>
              {niveaux.map((v) => <th key={v} className="p-1 text-slate-500">V{v}</th>)}
            </tr>
          </thead>
          <tbody>
            {[...niveaux].reverse().map((i) => (
              <tr key={i}>
                <th className="p-1 text-slate-500">I{i}</th>
                {niveaux.map((v) => {
                  const cell = get(i, v);
                  const c = i * v;
                  return (
                    <td key={v} className={`h-14 w-14 rounded ${couleur(c)} ${cell ? "opacity-100" : "opacity-20"} text-white`}>
                      {cell ? <span className="font-bold">{cell.count}</span> : ""}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-3 flex flex-wrap gap-2 text-2xs">
        <Badge className="bg-green-500 text-white">Faible (1-5)</Badge>
        <Badge className="bg-yellow-400">Modéré (6-11)</Badge>
        <Badge className="bg-orange-500 text-white">Élevé (12-15)</Badge>
        <Badge className="bg-red-600 text-white">Critique (16-20)</Badge>
        <span className="text-slate-400">Total scénarios : {heatmap.total}</span>
      </div>
    </Card>
  );
}

function FormulaireRisque({ open, onClose, onEnregistre }: { open: boolean; onClose: () => void; onEnregistre: () => void }) {
  const { sis, siActif } = useSis();
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({ nom: "", categorie: CATEGORIES[0], description: "", proprietaire: "", impact: 3, vraisemblance: 3, si_ids: [] as number[] });

  useEffect(() => {
    if (open) {
      setForm({ nom: "", categorie: CATEGORIES[0], description: "", proprietaire: "", impact: 3, vraisemblance: 3, si_ids: siActif ? [siActif] : [] });
      setErreur(null);
    }
  }, [open]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    try {
      await api.post("/risques", { ...form, description: form.description || null, proprietaire: form.proprietaire || null });
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={open} title="Nouveau risque" onClose={onClose}>
      <ErrorBanner message={erreur} />
      <form onSubmit={soumettre} className="space-y-3">
        <Field label="Nom du risque"><Input value={form.nom} onChange={(e) => setForm({ ...form, nom: e.target.value })} required /></Field>
        <Field label="Catégorie">
          <Select value={form.categorie} onChange={(e) => setForm({ ...form, categorie: e.target.value })}>
            {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
          </Select>
        </Field>
        <Field label="Description"><Textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
        <Field label="Propriétaire du risque"><Input value={form.proprietaire} onChange={(e) => setForm({ ...form, proprietaire: e.target.value })} /></Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label={`Impact : ${form.impact}`}>
            <input type="range" min={1} max={5} value={form.impact} onChange={(e) => setForm({ ...form, impact: Number(e.target.value) })} className="w-full" />
          </Field>
          <Field label={`Vraisemblance : ${form.vraisemblance}`}>
            <input type="range" min={1} max={5} value={form.vraisemblance} onChange={(e) => setForm({ ...form, vraisemblance: Number(e.target.value) })} className="w-full" />
          </Field>
        </div>
        <div className="rounded-md bg-slate-50 px-3 py-2 text-sm">
          Criticité estimée : <strong>{form.impact * form.vraisemblance}</strong>
        </div>
        <Field label="SI concernés">
          <div className="flex flex-wrap gap-3 rounded-md border border-border p-2">
            {sis.map((s) => (
              <label key={s.id} className="flex items-center gap-1.5 text-sm">
                <input
                  type="checkbox"
                  checked={form.si_ids.includes(s.id)}
                  onChange={(e) => setForm({ ...form, si_ids: e.target.checked ? [...form.si_ids, s.id] : form.si_ids.filter((i) => i !== s.id) })}
                />
                {s.nom}
              </label>
            ))}
          </div>
        </Field>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit">Créer</Button>
        </div>
      </form>
    </Modal>
  );
}

function DetailRisque({ risque, onClose, onEnregistre }: { risque: Risque | null; onClose: () => void; onEnregistre: () => void }) {
  const { siActif } = useSis();
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({ type_scenario: "brut", libelle: "", impact: 3, vraisemblance: 3, traitement: "" });

  const chargerScenarios = useCallback(() => {
    if (!risque) return;
    api
      .get<Scenario[]>(`/risques/${risque.id}/scenarios`)
      .then((s) => setScenarios(Array.isArray(s) ? s : []))
      .catch(() => setScenarios([]));
  }, [risque]);

  useEffect(() => {
    if (risque) {
      setForm({ type_scenario: "brut", libelle: "", impact: 3, vraisemblance: 3, traitement: "" });
      setErreur(null);
      chargerScenarios();
    }
  }, [risque, chargerScenarios]);

  async function ajouterScenario(e: FormEvent) {
    e.preventDefault();
    if (!risque) return;
    setErreur(null);
    try {
      await api.post(`/risques/${risque.id}/scenarios`, { ...form, traitement: form.traitement || null });
      setForm({ type_scenario: "brut", libelle: "", impact: 3, vraisemblance: 3, traitement: "" });
      chargerScenarios();
      onEnregistre();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  async function supprimerScenario(id: number) {
    try {
      await api.del(`/risques/scenarios/${id}`);
      setScenarios((s) => s.filter((x) => x.id !== id));
      onEnregistre();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  return (
    <Modal open={risque != null} title={`Risque — ${risque?.nom ?? ""}`} onClose={onClose} wide>
      <ErrorBanner message={erreur} />
      {risque && (
        <>
          <p className="mb-3 text-sm text-slate-600">{risque.description ?? "Pas de description."}</p>
          <h4 className="mb-2 font-semibold">Scénarios de risque</h4>
          <table className="mb-4 w-full text-sm">
            <thead>
              <tr className="border-b border-border text-left text-xs uppercase text-slate-500">
                <th className="px-2 py-1">Phase</th>
                <th className="px-2 py-1">Scénario</th>
                <th className="px-2 py-1">I</th>
                <th className="px-2 py-1">V</th>
                <th className="px-2 py-1">Criticité</th>
                <th className="px-2 py-1"></th>
              </tr>
            </thead>
            <tbody>
              {scenarios.length === 0 && <tr><td colSpan={6} className="py-3 text-center text-slate-400">Aucun scénario</td></tr>}
              {scenarios.map((s) => (
                <tr key={s.id} className="border-b border-slate-100">
                  <td className="px-2 py-1.5">{libelle(s.phase)}</td>
                  <td className="px-2 py-1.5">{s.libelle}</td>
                  <td className="px-2 py-1.5">{s.impact}</td>
                  <td className="px-2 py-1.5">{s.vraisemblance}</td>
                  <td className="px-2 py-1.5"><Badge className={couleurCriticite(s.criticite)}>{s.criticite}</Badge></td>
                  <td className="px-2 py-1.5 text-right">
                    <Button size="sm" variant="ghost" onClick={() => supprimerScenario(s.id)}>✕</Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <form onSubmit={ajouterScenario} className="space-y-3 rounded-md border border-border p-3">
            <div className="grid grid-cols-4 gap-2">
              <Field label="Phase">
                <Select value={form.type_scenario} onChange={(e) => setForm({ ...form, type_scenario: e.target.value })}>
                  <option value="brut">Brut</option>
                  <option value="net">Net</option>
                </Select>
              </Field>
              <Field label={`Impact : ${form.impact}`}>
                <input type="range" min={1} max={5} value={form.impact} onChange={(e) => setForm({ ...form, impact: Number(e.target.value) })} className="w-full" />
              </Field>
              <Field label={`Vraisemblance : ${form.vraisemblance}`}>
                <input type="range" min={1} max={5} value={form.vraisemblance} onChange={(e) => setForm({ ...form, vraisemblance: Number(e.target.value) })} className="w-full" />
              </Field>
              <Field label="Traitement">
                <Select value={form.traitement} onChange={(e) => setForm({ ...form, traitement: e.target.value })}>
                  <option value="">—</option>
                  <option value="reduire">Réduire</option>
                  <option value="accepter">Accepter</option>
                  <option value="transferer">Transférer</option>
                  <option value="eviter">Éviter</option>
                </Select>
              </Field>
            </div>
            <Field label="Libellé du scénario"><Input value={form.libelle} onChange={(e) => setForm({ ...form, libelle: e.target.value })} required /></Field>
            <div className="text-right">
              <Button type="submit" size="sm">Ajouter le scénario (criticité {form.impact * form.vraisemblance})</Button>
            </div>
          </form>
          <Rattachements objetType="risque" objetId={risque.id} origine="risque" siId={siActif} />
        </>
      )}
    </Modal>
  );
}
