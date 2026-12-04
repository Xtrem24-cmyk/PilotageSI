import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { api, downloadFile } from "@/lib/api";
import type { Action, Preuve } from "@/lib/types";
import { Badge, Button, Field, Input, Modal, Select, Spinner, Textarea } from "@/components/ui";
import { dateFr, libelle, octets, PRIORITES } from "@/lib/format";

/**
 * Bloc réutilisable « Preuves, pièces jointes et actions » rattaché à un objet
 * (critère HAS, sous-critère HAS, exigence NIS2/ISO…). Les fichiers joints sont
 * automatiquement intégrés à la GED côté backend (catégorie PREUVES).
 */
export default function Rattachements({ objetType, objetId, origine, siId }: {
  objetType: string;
  objetId: number;
  origine: string;
  siId: number | null;
}) {
  const [ouvert, setOuvert] = useState(false);
  const [preuves, setPreuves] = useState<Preuve[] | null>(null);
  const [actions, setActions] = useState<Action[] | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [preuveOuverte, setPreuveOuverte] = useState(false);
  const [actionOuverte, setActionOuverte] = useState(false);

  const charger = useCallback(() => {
    setErreur(null);
    const appels = [
      api.get<Preuve[]>(`/preuves?objet_type=${objetType}&objet_id=${objetId}`).then(setPreuves),
      api.get<Action[]>(`/actions?origine=${origine}&objet_origine_id=${objetId}`).then(setActions),
    ];
    Promise.all(appels).catch((e) => setErreur(e instanceof Error ? e.message : "Erreur"));
  }, [objetType, objetId, origine]);

  useEffect(() => {
    if (ouvert && preuves === null) charger();
  }, [ouvert, preuves, charger]);

  function basculer() {
    setOuvert((o) => !o);
    if (!ouvert && preuves === null) charger();
  }

  return (
    <div className="mt-2 border-t border-slate-100 pt-2">
      <div className="flex flex-wrap items-center gap-2">
        <Button size="sm" variant="ghost" onClick={() => setPreuveOuverte(true)}>📎 Preuve / PJ</Button>
        <Button size="sm" variant="ghost" onClick={() => setActionOuverte(true)}>+ Action</Button>
        <Button size="sm" variant="ghost" onClick={basculer}>
          {ouvert ? "▾ Masquer" : `▸ Preuves (${preuves?.length ?? "…"}) et actions (${actions?.length ?? "…"})`}
        </Button>
      </div>
      {erreur && <p className="mt-1 text-2xs text-red-600">{erreur}</p>}
      {ouvert && (
        <div className="mt-2 space-y-1.5 rounded-md bg-slate-50 p-2">
          {(preuves === null || actions === null) && <Spinner label="Chargement…" />}
          {preuves?.length === 0 && actions?.length === 0 && (
            <p className="text-2xs text-slate-400">Aucune preuve ni action rattachée.</p>
          )}
          {preuves?.map((p) => (
            <div key={`p-${p.id}`} className="flex items-center justify-between gap-2 text-xs">
              <span>📎 {p.nom}{p.nom_fichier ? ` — ${p.nom_fichier} (${octets(p.taille_octets ?? 0)})` : ""}</span>
              {p.nom_fichier && (
                <button className="text-primary hover:underline" onClick={() => downloadFile(`/preuves/${p.id}/telecharger`)}>
                  Télécharger
                </button>
              )}
            </div>
          ))}
          {actions?.map((a) => (
            <div key={`a-${a.id}`} className="flex items-center justify-between gap-2 text-xs">
              <span>
                ✔ {a.reference ? `${a.reference} — ` : ""}{a.libelle}
                <Badge className="ml-2 bg-slate-100 text-slate-600">{libelle(a.etat)}</Badge>
              </span>
              <span className="text-2xs text-slate-400">cible : {dateFr(a.date_cible)}</span>
            </div>
          ))}
        </div>
      )}
      <FormulairePreuveRapide
        open={preuveOuverte}
        objetType={objetType}
        objetId={objetId}
        siId={siId}
        onClose={() => setPreuveOuverte(false)}
        onEnregistre={() => { setPreuves(null); if (ouvert) charger(); }}
      />
      <FormulaireActionRapide
        open={actionOuverte}
        origine={origine}
        objetOrigineId={objetId}
        siId={siId}
        onClose={() => setActionOuverte(false)}
        onEnregistre={() => { setActions(null); if (ouvert) charger(); }}
      />
    </div>
  );
}

function FormulairePreuveRapide({ open, objetType, objetId, siId, onClose, onEnregistre }: {
  open: boolean;
  objetType: string;
  objetId: number;
  siId: number | null;
  onClose: () => void;
  onEnregistre: () => void;
}) {
  const [erreur, setErreur] = useState<string | null>(null);
  const [nom, setNom] = useState("");
  const [description, setDescription] = useState("");
  const [fichier, setFichier] = useState<File | null>(null);
  const [envoi, setEnvoi] = useState(false);

  useEffect(() => {
    if (open) {
      setNom("");
      setDescription("");
      setFichier(null);
      setErreur(null);
      setEnvoi(false);
    }
  }, [open]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    setEnvoi(true);
    const params = new URLSearchParams({ nom, objet_type: objetType, objet_id: String(objetId) });
    if (description.trim()) params.set("description", description.trim());
    const data = new FormData();
    if (fichier) data.append("fichier", fichier);
    try {
      const preuve = await api.post<Preuve>(`/preuves?${params.toString()}`, data, true);
      if (siId != null) await api.patch(`/preuves/${preuve.id}`, { si_ids: [siId] });
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    } finally {
      setEnvoi(false);
    }
  }

  return (
    <Modal open={open} title="Nouvelle preuve / pièce jointe" onClose={onClose}>
      <ErrorBannerInline message={erreur} />
      <form onSubmit={soumettre} className="space-y-3">
        <Field label="Nom"><Input value={nom} onChange={(e) => setNom(e.target.value)} required maxLength={300} /></Field>
        <Field label="Description"><Textarea rows={2} value={description} onChange={(e) => setDescription(e.target.value)} /></Field>
        <Field label="Fichier (optionnel — intégré automatiquement à la GED)">
          <Input type="file" onChange={(e) => setFichier(e.target.files?.[0] ?? null)} />
        </Field>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit" disabled={envoi}>{envoi ? "Envoi…" : "Créer"}</Button>
        </div>
      </form>
    </Modal>
  );
}

function FormulaireActionRapide({ open, origine, objetOrigineId, siId, onClose, onEnregistre }: {
  open: boolean;
  origine: string;
  objetOrigineId: number;
  siId: number | null;
  onClose: () => void;
  onEnregistre: () => void;
}) {
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({ libelle: "", description: "", priorite: "moyenne", date_cible: "" });

  useEffect(() => {
    if (open) {
      setForm({ libelle: "", description: "", priorite: "moyenne", date_cible: "" });
      setErreur(null);
    }
  }, [open]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    try {
      await api.post("/actions", {
        libelle: form.libelle,
        description: form.description || null,
        origine,
        objet_origine_id: objetOrigineId,
        priorite: form.priorite,
        date_cible: form.date_cible || null,
        si_ids: siId != null ? [siId] : [],
      });
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={open} title="Nouvelle action liée" onClose={onClose}>
      <ErrorBannerInline message={erreur} />
      <form onSubmit={soumettre} className="space-y-3">
        <Field label="Libellé"><Input value={form.libelle} onChange={(e) => setForm({ ...form, libelle: e.target.value })} required maxLength={300} /></Field>
        <Field label="Description"><Textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Priorité">
            <Select value={form.priorite} onChange={(e) => setForm({ ...form, priorite: e.target.value })}>
              {PRIORITES.map((p) => <option key={p} value={p}>{libelle(p)}</option>)}
            </Select>
          </Field>
          <Field label="Date cible"><Input type="date" value={form.date_cible} onChange={(e) => setForm({ ...form, date_cible: e.target.value })} /></Field>
        </div>
        <p className="text-2xs text-slate-400">L'action apparaîtra également dans le plan d'actions central (origine : {libelle(origine)}).</p>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit">Créer</Button>
        </div>
      </form>
    </Modal>
  );
}

function ErrorBannerInline({ message }: { message: string | null }) {
  return message ? (
    <div className="mb-3 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{message}</div>
  ) : null;
}
