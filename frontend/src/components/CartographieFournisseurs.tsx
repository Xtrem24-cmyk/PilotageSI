import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { api } from "@/lib/api";
import type { ContratPrestataire, Prestataire } from "@/lib/types";
import { Badge, Button, Card, DataTable, ErrorBanner, Field, Input, Modal, Select, Spinner, Textarea } from "@/components/ui";
import Rattachements from "@/components/Rattachements";
import { euros, libelle } from "@/lib/format";
import { useSis, siQuery } from "@/hooks/useSis";

const TYPES_PRESTATAIRE = ["hebergeur", "editeur", "integrateur", "maintenance", "telecom", "autre"];
const TYPES_CONTRAT = ["contrat", "licence", "maintenance", "hebergement", "support", "prestation", "autre"];
const STATUTS_PAS = ["non_lance", "en_cours", "valide", "a_reviser"];
const STATUTS_CONTRAT = ["actif", "suspendu", "expire", "resilie"];

const COULEUR_PAS: Record<string, string> = {
  non_lance: "bg-slate-100 text-slate-600",
  en_cours: "bg-blue-100 text-blue-800",
  valide: "bg-green-100 text-green-800",
  a_reviser: "bg-orange-100 text-orange-800",
};

const COULEUR_CONTRAT: Record<string, string> = {
  actif: "bg-green-100 text-green-800",
  suspendu: "bg-yellow-100 text-yellow-800",
  expire: "bg-slate-100 text-slate-500",
  resilie: "bg-slate-100 text-slate-400",
};

export default function CartographieFournisseurs() {
  const { sis, siActif } = useSis();
  const [prestataires, setPrestataires] = useState<Prestataire[] | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [detail, setDetail] = useState<Prestataire | null>(null);
  const [formulaire, setFormulaire] = useState<Prestataire | null | "nouveau">(null);

  const charger = useCallback(() => {
    setErreur(null);
    api.get<Prestataire[]>(`/cartographie/prestataires${siQuery(siActif)}`).then(setPrestataires).catch((e) => setErreur(e.message));
  }, [siActif]);

  useEffect(charger, [charger]);

  function classeEcheance(jours: number | null | undefined): string {
    if (jours == null) return "";
    if (jours < 0) return "bg-red-100 text-red-800";
    if (jours <= 30) return "bg-orange-100 text-orange-800";
    if (jours <= 90) return "bg-yellow-100 text-yellow-800";
    return "";
  }

  const colonnes = [
    { key: "nom", header: "Fournisseur", render: (p: Prestataire) => (
      <button className="font-medium text-primary hover:underline" onClick={() => setDetail(p)}>{p.nom}</button>
    ) },
    { key: "type", header: "Type", render: (p: Prestataire) => <Badge>{libelle(p.type)}</Badge> },
    { key: "contact", header: "Contact", render: (p: Prestataire) => (
      <span className="text-2xs">{p.contact_nom ?? "—"}{p.contact_email ? <><br />{p.contact_email}</> : null}</span>
    ) },
    { key: "pays", header: "Pays (données)", render: (p: Prestataire) => p.pays ?? "—" },
    { key: "contrats", header: "Contrats", render: (p: Prestataire) => (
      <span className="text-2xs">
        {p.nb_contrats} contrat(s) · {p.nb_licences} licence(s) · {p.nb_maintenances} maint.
      </span>
    ) },
    { key: "montant", header: "Coût annuel", render: (p: Prestataire) => euros(p.montant_annuel_total) },
    { key: "pas", header: "PAS", render: (p: Prestataire) => <Badge className={COULEUR_PAS[p.pas_statut] ?? ""}>{libelle(p.pas_statut)}</Badge> },
    { key: "alertes", header: "Échéances", render: (p: Prestataire) => p.alertes.length === 0
      ? <span className="text-2xs text-slate-300">—</span>
      : (
        <Badge className={p.alertes.some((a) => (a.jours_restants ?? 1) < 0) ? "bg-red-100 text-red-800" : "bg-yellow-100 text-yellow-800"}>
          ⚠ {p.alertes.length}
        </Badge>
      ) },
    { key: "ops", header: "", render: (p: Prestataire) => (
      <div className="flex gap-1">
        <Button size="sm" variant="secondary" onClick={() => setFormulaire(p)}>Modifier</Button>
        <Button size="sm" variant="ghost" onClick={() => setDetail(p)}>Détail</Button>
      </div>
    ) },
  ];

  const totalContrats = prestataires?.reduce((acc, p) => acc + p.nb_contrats, 0) ?? 0;
  const nbAlertes = prestataires?.filter((p) => p.alertes.length > 0).length ?? 0;

  return (
    <div>
      <ErrorBanner message={erreur} />
      <div className="mb-3 flex flex-wrap gap-2 text-2xs">
        <Badge className="bg-blue-100 text-blue-800">{prestataires?.length ?? 0} fournisseur(s)</Badge>
        <Badge className="bg-slate-100 text-slate-600">{totalContrats} contrat(s)/licence(s) actifs</Badge>
        {nbAlertes > 0 && <Badge className="bg-yellow-100 text-yellow-800">⚠ {nbAlertes} fournisseur(s) avec échéance ≤ 90 j</Badge>}
      </div>
      <Card>
        {prestataires == null ? (
          <Spinner />
        ) : (
          <DataTable columns={colonnes} rows={prestataires} keyOf={(p) => p.id} />
        )}
      </Card>
      <div className="mt-3">
        <Button onClick={() => setFormulaire("nouveau")}>+ Nouveau fournisseur</Button>
      </div>

      <FormulairePrestataire
        open={formulaire != null}
        initial={typeof formulaire === "object" ? formulaire : null}
        sis={sis}
        siActif={siActif}
        onClose={() => setFormulaire(null)}
        onEnregistre={charger}
      />
      <DetailPrestataire prestataire={detail} onClose={() => setDetail(null)} onEnregistre={charger} />
    </div>
  );
}

function FormulairePrestataire({ open, initial, sis, siActif, onClose, onEnregistre }: {
  open: boolean;
  initial: Prestataire | null;
  sis: { id: number; nom: string }[];
  siActif: number | null;
  onClose: () => void;
  onEnregistre: () => void;
}) {
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({
    nom: "", type: "autre", contact_nom: "", contact_email: "", contact_tel: "",
    pays: "", criticite: "moyenne", pas_statut: "non_lance", pas_date: "",
    pas_prochaine_revision: "", pas_notes: "", notes: "", si_ids: [] as number[],
  });

  useEffect(() => {
    if (open) {
      setForm(initial
        ? {
            nom: initial.nom, type: initial.type, contact_nom: initial.contact_nom ?? "",
            contact_email: initial.contact_email ?? "", contact_tel: initial.contact_tel ?? "",
            pays: initial.pays ?? "", criticite: initial.criticite, pas_statut: initial.pas_statut,
            pas_date: initial.pas_date ?? "", pas_prochaine_revision: initial.pas_prochaine_revision ?? "",
            pas_notes: initial.pas_notes ?? "", notes: initial.notes ?? "", si_ids: initial.si_ids,
          }
        : {
            nom: "", type: "autre", contact_nom: "", contact_email: "", contact_tel: "",
            pays: "France", criticite: "moyenne", pas_statut: "non_lance", pas_date: "",
            pas_prochaine_revision: "", pas_notes: "", notes: "", si_ids: siActif ? [siActif] : [],
          });
      setErreur(null);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    const payload = {
      ...form,
      contact_nom: form.contact_nom || null,
      contact_email: form.contact_email || null,
      contact_tel: form.contact_tel || null,
      pays: form.pays || null,
      pas_date: form.pas_date || null,
      pas_prochaine_revision: form.pas_prochaine_revision || null,
      pas_notes: form.pas_notes || null,
      notes: form.notes || null,
    };
    try {
      if (initial) await api.patch(`/cartographie/prestataires/${initial.id}`, payload);
      else await api.post("/cartographie/prestataires", payload);
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={open} title={initial ? `Modifier ${initial.nom}` : "Nouveau fournisseur"} onClose={onClose} wide>
      <ErrorBanner message={erreur} />
      <form onSubmit={soumettre} className="space-y-3">
        <div className="grid grid-cols-2 gap-3">
          <Field label="Nom du fournisseur"><Input value={form.nom} onChange={(e) => setForm({ ...form, nom: e.target.value })} required /></Field>
          <Field label="Type">
            <Select value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value })}>
              {TYPES_PRESTATAIRE.map((t) => <option key={t} value={t}>{libelle(t)}</option>)}
            </Select>
          </Field>
          <Field label="Contact (nom)"><Input value={form.contact_nom} onChange={(e) => setForm({ ...form, contact_nom: e.target.value })} /></Field>
          <Field label="Contact (e-mail)"><Input type="email" value={form.contact_email} onChange={(e) => setForm({ ...form, contact_email: e.target.value })} /></Field>
          <Field label="Téléphone"><Input value={form.contact_tel} onChange={(e) => setForm({ ...form, contact_tel: e.target.value })} /></Field>
          <Field label="Pays (localisation des données — RGPD)"><Input value={form.pays} onChange={(e) => setForm({ ...form, pays: e.target.value })} /></Field>
        </div>
        <Field label={`Criticité : ${libelle(form.criticite)}`}>
          <Select value={form.criticite} onChange={(e) => setForm({ ...form, criticite: e.target.value })}>
            {["basse", "moyenne", "haute", "vitale"].map((c) => <option key={c} value={c}>{libelle(c)}</option>)}
          </Select>
        </Field>

        <div className="rounded-md border border-border p-3">
          <h4 className="mb-2 text-sm font-semibold">PAS — Plan de sécurisation du fournisseur</h4>
          <div className="grid grid-cols-3 gap-3">
            <Field label="Statut">
              <Select value={form.pas_statut} onChange={(e) => setForm({ ...form, pas_statut: e.target.value })}>
                {STATUTS_PAS.map((s) => <option key={s} value={s}>{libelle(s)}</option>)}
              </Select>
            </Field>
            <Field label="Date du PAS"><Input type="date" value={form.pas_date} onChange={(e) => setForm({ ...form, pas_date: e.target.value })} /></Field>
            <Field label="Prochaine révision"><Input type="date" value={form.pas_prochaine_revision} onChange={(e) => setForm({ ...form, pas_prochaine_revision: e.target.value })} /></Field>
          </div>
          <Field label="Notes PAS"><Textarea rows={2} value={form.pas_notes} onChange={(e) => setForm({ ...form, pas_notes: e.target.value })} /></Field>
        </div>

        <Field label="Notes générales"><Textarea rows={2} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} /></Field>

        <Field label="SI concernés">
          <div className="flex flex-wrap gap-3 rounded-md border border-border p-2">
            {sis.map((s) => (
              <label key={s.id} className="flex items-center gap-1.5 text-sm">
                <input
                  type="checkbox"
                  checked={form.si_ids.includes(s.id)}
                  onChange={(e) =>
                    setForm({ ...form, si_ids: e.target.checked ? [...form.si_ids, s.id] : form.si_ids.filter((i) => i !== s.id) })
                  }
                />
                {s.nom}
              </label>
            ))}
          </div>
        </Field>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit">Enregistrer</Button>
        </div>
      </form>
    </Modal>
  );
}

function DetailPrestataire({ prestataire, onClose, onEnregistre }: {
  prestataire: Prestataire | null;
  onClose: () => void;
  onEnregistre: () => void;
}) {
  const { siActif } = useSis();
  const [contrats, setContrats] = useState<ContratPrestataire[]>([]);
  const [erreur, setErreur] = useState<string | null>(null);
  const [contratEdite, setContratEdite] = useState<ContratPrestataire | null>(null);
  const [contratNouveau, setContratNouveau] = useState(false);

  const chargerContrats = useCallback(() => {
    if (!prestataire) return;
    api.get<ContratPrestataire[]>(`/cartographie/prestataires/${prestataire.id}/contrats`).then(setContrats).catch(() => setContrats([]));
  }, [prestataire]);

  useEffect(() => {
    if (prestataire) {
      setErreur(null);
      chargerContrats();
    }
  }, [prestataire, chargerContrats]);

  async function supprimerContrat(c: ContratPrestataire) {
    if (!confirm(`Supprimer « ${c.libelle} » ?`)) return;
    try {
      await api.del(`/cartographie/contrats/${c.id}`);
      chargerContrats();
      onEnregistre();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  return (
    <Modal open={prestataire != null} title={`Fournisseur — ${prestataire?.nom ?? ""}`} onClose={onClose} wide>
      <ErrorBanner message={erreur} />
      {prestataire && (
        <>
          <div className="mb-3 flex flex-wrap items-center gap-2 text-sm">
            <Badge>{libelle(prestataire.type)}</Badge>
            <Badge className={prestataire.criticite === "vitale" ? "bg-red-100 text-red-800" : "bg-slate-100 text-slate-600"}>
              Criticité {libelle(prestataire.criticite)}
            </Badge>
            {prestataire.pays && <Badge className="bg-purple-100 text-purple-700">Données : {prestataire.pays}</Badge>}
            <Badge className={COULEUR_PAS[prestataire.pas_statut] ?? ""}>{libelle(prestataire.pas_statut)}</Badge>
            {prestataire.pas_prochaine_revision && (
              <span className="text-2xs text-slate-500">Révision PAS : {prestataire.pas_prochaine_revision}</span>
            )}
          </div>
          {prestataire.contact_nom && (
            <p className="text-sm text-slate-600">
              Contact : {prestataire.contact_nom}{prestataire.contact_email ? ` — ${prestataire.contact_email}` : ""}
              {prestataire.contact_tel ? ` — ${prestataire.contact_tel}` : ""}
            </p>
          )}
          {prestataire.notes && <p className="whitespace-pre-wrap text-sm text-slate-600">{prestataire.notes}</p>}

          <div className="mt-4 mb-2 flex items-center justify-between">
            <h4 className="font-semibold">Contrats, licences et maintenances ({contrats.length})</h4>
            <Button size="sm" onClick={() => { setContratEdite(null); setContratNouveau(true); }}>+ Ajouter</Button>
          </div>
          <table className="mb-4 w-full text-sm">
            <thead>
              <tr className="border-b border-border text-left text-xs uppercase text-slate-500">
                <th className="px-2 py-1">Libellé</th>
                <th className="px-2 py-1">Type</th>
                <th className="px-2 py-1">N°</th>
                <th className="px-2 py-1">Échéance</th>
                <th className="px-2 py-1">Coût annuel</th>
                <th className="px-2 py-1">Statut</th>
                <th className="px-2 py-1"></th>
              </tr>
            </thead>
            <tbody>
              {contrats.length === 0 && <tr><td colSpan={7} className="py-3 text-center text-slate-400">Aucun contrat</td></tr>}
              {contrats.map((c) => (
                <tr key={c.id} className="border-b border-slate-100">
                  <td className="px-2 py-1.5">
                    {c.libelle}
                    {c.renouvellement_auto && <span className="ml-1 text-2xs text-slate-400">(tacite reconduction)</span>}
                  </td>
                  <td className="px-2 py-1.5"><Badge>{libelle(c.type)}</Badge></td>
                  <td className="px-2 py-1.5 text-2xs">{c.numero ?? "—"}</td>
                  <td className="px-2 py-1.5">
                    {c.date_fin ?? "—"}
                    {c.date_fin && c.statut === "actif" && c.jours_restants != null && c.jours_restants <= 90 && (
                      <Badge className={`ml-1 ${c.jours_restants < 0 ? "bg-red-100 text-red-800" : c.jours_restants <= 30 ? "bg-orange-100 text-orange-800" : "bg-yellow-100 text-yellow-800"}`}>
                        {c.jours_restants < 0 ? `expiré depuis ${-c.jours_restants} j` : `${c.jours_restants} j`}
                      </Badge>
                    )}
                  </td>
                  <td className="px-2 py-1.5">{euros(c.montant_annuel)}</td>
                  <td className="px-2 py-1.5"><Badge className={COULEUR_CONTRAT[c.statut] ?? ""}>{libelle(c.statut)}</Badge></td>
                  <td className="px-2 py-1.5 text-right">
                    <Button size="sm" variant="ghost" onClick={() => setContratEdite(c)}>✎</Button>
                    <Button size="sm" variant="ghost" onClick={() => supprimerContrat(c)}>✕</Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          {prestataire.pas_notes && (
            <div className="mb-3 rounded-md bg-slate-50 p-3 text-sm">
              <span className="font-medium">Notes PAS : </span>
              <span className="whitespace-pre-wrap text-slate-600">{prestataire.pas_notes}</span>
            </div>
          )}

          <Rattachements objetType="prestataire" objetId={prestataire.id} origine="manuel" siId={siActif} />
        </>
      )}

      <FormulaireContrat
        open={contratNouveau || contratEdite != null}
        contrat={contratEdite}
        prestataireId={prestataire?.id ?? 0}
        onClose={() => { setContratNouveau(false); setContratEdite(null); }}
        onEnregistre={() => { chargerContrats(); onEnregistre(); }}
      />
    </Modal>
  );
}

function FormulaireContrat({ open, contrat, prestataireId, onClose, onEnregistre }: {
  open: boolean;
  contrat: ContratPrestataire | null;
  prestataireId: number;
  onClose: () => void;
  onEnregistre: () => void;
}) {
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({
    libelle: "", type: "contrat", numero: "", date_debut: "", date_fin: "",
    renouvellement_auto: false, montant_annuel: 0, statut: "actif", notes: "",
  });

  useEffect(() => {
    if (open) {
      setForm(contrat
        ? {
            libelle: contrat.libelle, type: contrat.type, numero: contrat.numero ?? "",
            date_debut: contrat.date_debut ?? "", date_fin: contrat.date_fin ?? "",
            renouvellement_auto: contrat.renouvellement_auto, montant_annuel: contrat.montant_annuel,
            statut: contrat.statut, notes: contrat.notes ?? "",
          }
        : { libelle: "", type: "contrat", numero: "", date_debut: "", date_fin: "", renouvellement_auto: false, montant_annuel: 0, statut: "actif", notes: "" });
      setErreur(null);
    }
  }, [open, contrat]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    const payload = {
      ...form,
      numero: form.numero || null,
      date_debut: form.date_debut || null,
      date_fin: form.date_fin || null,
      notes: form.notes || null,
    };
    try {
      if (contrat) await api.patch(`/cartographie/contrats/${contrat.id}`, payload);
      else await api.post(`/cartographie/prestataires/${prestataireId}/contrats`, payload);
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={open} title={contrat ? `Modifier « ${contrat.libelle} »` : "Nouveau contrat / licence / maintenance"} onClose={onClose}>
      <ErrorBanner message={erreur} />
      <form onSubmit={soumettre} className="space-y-3">
        <Field label="Libellé"><Input value={form.libelle} onChange={(e) => setForm({ ...form, libelle: e.target.value })} required /></Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Type">
            <Select value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value })}>
              {TYPES_CONTRAT.map((t) => <option key={t} value={t}>{libelle(t)}</option>)}
            </Select>
          </Field>
          <Field label="Numéro / référence"><Input value={form.numero} onChange={(e) => setForm({ ...form, numero: e.target.value })} /></Field>
          <Field label="Date de début"><Input type="date" value={form.date_debut} onChange={(e) => setForm({ ...form, date_debut: e.target.value })} /></Field>
          <Field label="Date de fin / échéance"><Input type="date" value={form.date_fin} onChange={(e) => setForm({ ...form, date_fin: e.target.value })} /></Field>
          <Field label="Coût annuel (€)">
            <Input type="number" min={0} step="0.01" value={form.montant_annuel} onChange={(e) => setForm({ ...form, montant_annuel: Number(e.target.value) })} />
          </Field>
          <Field label="Statut">
            <Select value={form.statut} onChange={(e) => setForm({ ...form, statut: e.target.value })}>
              {STATUTS_CONTRAT.map((s) => <option key={s} value={s}>{libelle(s)}</option>)}
            </Select>
          </Field>
        </div>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={form.renouvellement_auto} onChange={(e) => setForm({ ...form, renouvellement_auto: e.target.checked })} />
          Renouvellement automatique (tacite reconduction)
        </label>
        <Field label="Notes"><Textarea rows={2} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} /></Field>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit">Enregistrer</Button>
        </div>
      </form>
    </Modal>
  );
}
