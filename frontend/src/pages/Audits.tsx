import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { api } from "@/lib/api";
import type { Audit } from "@/lib/types";
import { Badge, Button, Card, DataTable, ErrorBanner, Field, Input, Modal, PageHeader, Select, Spinner, Textarea } from "@/components/ui";
import { dateFr, libelle } from "@/lib/format";
import { useSis, siQuery } from "@/hooks/useSis";

interface Constat {
  id: number;
  libelle: string;
  type_constat: string;
  description: string | null;
  action_id: number | null;
}

export default function Audits() {
  const { siActif } = useSis();
  const [audits, setAudits] = useState<Audit[] | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [creation, setCreation] = useState(false);
  const [detail, setDetail] = useState<Audit | null>(null);

  const charger = useCallback(() => {
    setErreur(null);
    api.get<Audit[]>(`/audits${siQuery(siActif)}`).then(setAudits).catch((e) => setErreur(e.message));
  }, [siActif]);

  useEffect(charger, [charger]);

  const colonnes = [
    { key: "nom", header: "Audit", render: (a: Audit) => (
      <button className="font-medium text-primary hover:underline" onClick={() => setDetail(a)}>{a.nom}</button>
    ) },
    { key: "type", header: "Type", render: (a: Audit) => <Badge>{libelle(a.type_audit)}</Badge> },
    { key: "periode", header: "Période", render: (a: Audit) => <span className="text-2xs">{dateFr(a.date_debut)} → {dateFr(a.date_fin)}</span> },
    { key: "statut", header: "Statut", render: (a: Audit) => <Badge>{libelle(a.statut)}</Badge> },
  ];

  return (
    <div>
      <PageHeader
        title="Audits"
        subtitle="Audits internes et externes, constats et génération automatique des actions"
        actions={<Button onClick={() => setCreation(true)}>+ Nouvel audit</Button>}
      />
      <ErrorBanner message={erreur} />
      <Card>
        {audits == null ? <Spinner /> : <DataTable columns={colonnes} rows={audits} keyOf={(a) => a.id} />}
      </Card>
      <FormulaireAudit open={creation} onClose={() => setCreation(false)} onEnregistre={charger} />
      <DetailAudit audit={detail} onClose={() => setDetail(null)} onEnregistre={charger} />
    </div>
  );
}

function FormulaireAudit({ open, onClose, onEnregistre }: { open: boolean; onClose: () => void; onEnregistre: () => void }) {
  const { sis } = useSis();
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({ nom: "", type_audit: "interne", date_debut: "", date_fin: "", statut: "planifie", si_id: "" });

  useEffect(() => {
    if (open) {
      setForm({ nom: "", type_audit: "interne", date_debut: "", date_fin: "", statut: "planifie", si_id: "" });
      setErreur(null);
    }
  }, [open]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    try {
      await api.post("/audits", {
        nom: form.nom,
        type_audit: form.type_audit,
        date_debut: form.date_debut || null,
        date_fin: form.date_fin || null,
        statut: form.statut,
        si_id: form.si_id ? Number(form.si_id) : null,
      });
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={open} title="Nouvel audit" onClose={onClose}>
      <ErrorBanner message={erreur} />
      <form onSubmit={soumettre} className="space-y-3">
        <Field label="Nom"><Input value={form.nom} onChange={(e) => setForm({ ...form, nom: e.target.value })} required /></Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Type">
            <Select value={form.type_audit} onChange={(e) => setForm({ ...form, type_audit: e.target.value })}>
              <option value="interne">Interne</option>
              <option value="externe">Externe</option>
              <option value="has">HAS</option>
              <option value="certification">Certification</option>
            </Select>
          </Field>
          <Field label="Statut">
            <Select value={form.statut} onChange={(e) => setForm({ ...form, statut: e.target.value })}>
              <option value="planifie">Planifié</option>
              <option value="en_cours">En cours</option>
              <option value="termine">Terminé</option>
            </Select>
          </Field>
          <Field label="Début"><Input type="date" value={form.date_debut} onChange={(e) => setForm({ ...form, date_debut: e.target.value })} /></Field>
          <Field label="Fin"><Input type="date" value={form.date_fin} onChange={(e) => setForm({ ...form, date_fin: e.target.value })} /></Field>
        </div>
        <Field label="SI concerné">
          <Select value={form.si_id} onChange={(e) => setForm({ ...form, si_id: e.target.value })}>
            <option value="">—</option>
            {sis.map((s) => <option key={s.id} value={s.id}>{s.nom}</option>)}
          </Select>
        </Field>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit">Créer</Button>
        </div>
      </form>
    </Modal>
  );
}

function DetailAudit({ audit, onClose, onEnregistre }: { audit: Audit | null; onClose: () => void; onEnregistre: () => void }) {
  const [constats, setConstats] = useState<Constat[]>([]);
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({ libelle: "", type_constat: "ecart_mineur", description: "" });

  const chargerConstats = useCallback(() => {
    if (!audit) return;
    api.get<Constat[]>(`/audits/${audit.id}/constats`).then(setConstats).catch(() => setConstats([]));
  }, [audit]);

  useEffect(() => {
    if (audit) {
      setForm({ libelle: "", type_constat: "ecart_mineur", description: "" });
      setErreur(null);
      chargerConstats();
    }
  }, [audit, chargerConstats]);

  async function ajouterConstat(e: FormEvent) {
    e.preventDefault();
    if (!audit) return;
    setErreur(null);
    try {
      await api.post(`/audits/${audit.id}/constats`, { ...form, description: form.description || null });
      setForm({ libelle: "", type_constat: "ecart_mineur", description: "" });
      chargerConstats();
      onEnregistre();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={audit != null} title={`Audit — ${audit?.nom ?? ""}`} onClose={onClose} wide>
      <ErrorBanner message={erreur} />
      {audit && (
        <>
          <h4 className="mb-2 font-semibold">Constats</h4>
          <div className="mb-4 space-y-2">
            {constats.length === 0 && <p className="text-sm text-slate-400">Aucun constat enregistré.</p>}
            {constats.map((c) => (
              <div key={c.id} className="rounded-md border border-border px-3 py-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-medium">{c.libelle}</span>
                  <Badge className={c.type_constat === "ecart_majeur" ? "bg-red-100 text-red-800" : "bg-yellow-100 text-yellow-800"}>
                    {libelle(c.type_constat)}
                  </Badge>
                </div>
                {c.description && <p className="mt-1 text-xs text-slate-500">{c.description}</p>}
                {c.action_id && (
                  <p className="mt-1 text-2xs text-primary">
                    Action corrective #{c.action_id} générée automatiquement.
                  </p>
                )}
              </div>
            ))}
          </div>
          <form onSubmit={ajouterConstat} className="space-y-3 rounded-md border border-border p-3">
            <h4 className="font-semibold">Ajouter un constat</h4>
            <Field label="Libellé"><Input value={form.libelle} onChange={(e) => setForm({ ...form, libelle: e.target.value })} required /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Type">
                <Select value={form.type_constat} onChange={(e) => setForm({ ...form, type_constat: e.target.value })}>
                  <option value="ecart_mineur">Écart mineur</option>
                  <option value="ecart_majeur">Écart majeur</option>
                  <option value="point_fort">Point fort</option>
                  <option value="recommandation">Recommandation</option>
                </Select>
              </Field>
              <Field label="Description"><Textarea rows={1} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
            </div>
            <div className="text-right">
              <Button type="submit" size="sm">Ajouter</Button>
            </div>
          </form>
        </>
      )}
    </Modal>
  );
}
