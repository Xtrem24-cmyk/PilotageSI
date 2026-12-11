import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import type { Preuve } from "@/lib/types";
import { Badge, Button, Card, DataTable, ErrorBanner, Field, Input, Modal, PageHeader, Select, Spinner, Textarea } from "@/components/ui";
import { octets } from "@/lib/format";
import { useSis, siQuery } from "@/hooks/useSis";

const TYPES_OBJET = [
  { value: "projet", label: "Projet" },
  { value: "critere_has", label: "Critère HAS" },
  { value: "sous_critere_has", label: "Sous-critère HAS" },
  { value: "exigence", label: "Exigence (NIS2/ISO…)" },
  { value: "risque", label: "Risque" },
  { value: "audit", label: "Audit" },
  { value: "action", label: "Action" },
  { value: "document", label: "Document" },
  { value: "aipd", label: "AIPD" },
  { value: "prestataire", label: "Prestataire" },
  { value: "cve", label: "CVE / Veille" },
];

const LIBELLE_ORIGINE: Record<string, string> = Object.fromEntries(TYPES_OBJET.map((t) => [t.value, t.label]));
const libelleOrigine = (o: string | null | undefined) => (o ? LIBELLE_ORIGINE[o] ?? o : null);

export default function Preuves() {
  const { siActif } = useSis();
  const [preuves, setPreuves] = useState<Preuve[] | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [creation, setCreation] = useState(false);
  const [detail, setDetail] = useState<Preuve | null>(null);
  const [recherche, setRecherche] = useState("");
  const [filtreOrigine, setFiltreOrigine] = useState("");
  const [tri, setTri] = useState<{ cle: string; dir: "asc" | "desc" }>({ cle: "nom", dir: "asc" });

  const charger = useCallback(() => {
    setErreur(null);
    api.get<Preuve[]>(`/preuves${siQuery(siActif)}`).then(setPreuves).catch((e) => setErreur(e.message));
  }, [siActif]);

  useEffect(charger, [charger]);

  function basculerTri(cle: string) {
    setTri((t) => (t.cle === cle ? { cle, dir: t.dir === "asc" ? "desc" : "asc" } : { cle, dir: "asc" }));
  }

  const valeurTri: Record<string, (p: Preuve) => string | number> = {
    nom: (p) => p.nom.toLowerCase(),
    origine: (p) => libelleOrigine(p.origine) ?? "",
    fichier: (p) => p.nom_fichier ?? "",
    taille: (p) => p.taille_octets ?? 0,
    si: (p) => p.si_ids.join(","),
  };

  const preuvesFiltrees = useMemo(() => {
    let liste = preuves ?? [];
    if (filtreOrigine === "sans") liste = liste.filter((p) => !p.origine);
    else if (filtreOrigine) liste = liste.filter((p) => p.origine === filtreOrigine);
    const q = recherche.trim().toLowerCase();
    if (q) liste = liste.filter((p) => `${p.nom} ${p.description ?? ""} ${p.nom_fichier ?? ""}`.toLowerCase().includes(q));
    const acces = valeurTri[tri.cle] ?? valeurTri.nom;
    return [...liste].sort((a, b) => {
      const va = acces(a);
      const vb = acces(b);
      const cmp = va < vb ? -1 : va > vb ? 1 : 0;
      return tri.dir === "asc" ? cmp : -cmp;
    });
  }, [preuves, filtreOrigine, recherche, tri]);

  const colonnes = [
    { key: "nom", header: "Preuve", render: (p: Preuve) => (
      <button className="font-medium text-primary hover:underline" onClick={() => setDetail(p)}>{p.nom}</button>
    ) },
    { key: "origine", header: "Origine", render: (p: Preuve) =>
      p.origine ? <Badge>{libelleOrigine(p.origine)}</Badge> : <span className="text-2xs text-slate-400">Libre</span> },
    { key: "fichier", header: "Fichier", render: (p: Preuve) => p.nom_fichier ?? "—" },
    { key: "taille", header: "Taille", render: (p: Preuve) => octets(p.taille_octets) },
    { key: "si", header: "SI", render: (p: Preuve) => <span className="text-2xs">{p.si_ids.join(", ") || "—"}</span> },
  ];

  return (
    <div>
      <PageHeader
        title="Preuves d'audit"
        subtitle="Chaque preuve peut être rattachée simultanément à un projet, un critère HAS, une mesure NIS2, un risque ou un audit"
        actions={<Button onClick={() => setCreation(true)}>+ Nouvelle preuve</Button>}
      />
      <ErrorBanner message={erreur} />
      <Card className="mb-4">
        <div className="flex flex-wrap items-end gap-3">
          <Field label="Recherche">
            <Input value={recherche} onChange={(e) => setRecherche(e.target.value)} placeholder="Nom, description, fichier…" className="w-56" />
          </Field>
          <Field label="Origine">
            <Select value={filtreOrigine} onChange={(e) => setFiltreOrigine(e.target.value)} className="w-48">
              <option value="">Toutes</option>
              {TYPES_OBJET.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
              <option value="sans">Sans rattachement</option>
            </Select>
          </Field>
          <span className="pb-2 text-2xs text-slate-400">{preuvesFiltrees.length} preuve(s) sur {preuves?.length ?? 0}</span>
        </div>
      </Card>
      <Card>
        {preuves == null ? (
          <Spinner />
        ) : (
          <DataTable
            columns={colonnes}
            rows={preuvesFiltrees}
            keyOf={(p) => p.id}
            tri={tri.cle}
            direction={tri.dir}
            onTri={basculerTri}
          />
        )}
      </Card>
      <FormulairePreuve open={creation} onClose={() => setCreation(false)} onEnregistre={charger} />
      <DetailPreuve preuve={detail} onClose={() => setDetail(null)} />
    </div>
  );
}

function FormulairePreuve({ open, onClose, onEnregistre }: { open: boolean; onClose: () => void; onEnregistre: () => void }) {
  const { sis, siActif } = useSis();
  const [erreur, setErreur] = useState<string | null>(null);
  const [fichier, setFichier] = useState<File | null>(null);
  const [form, setForm] = useState({ nom: "", description: "", objet_type: "", objet_id: "", si_ids: [] as number[] });

  useEffect(() => {
    if (open) {
      setFichier(null);
      setForm({ nom: "", description: "", objet_type: "", objet_id: "", si_ids: siActif ? [siActif] : [] });
      setErreur(null);
    }
  }, [open]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    if (!form.nom) {
      setErreur("Le nom est requis.");
      return;
    }
    setErreur(null);
    const data = new FormData();
    if (fichier) data.append("fichier", fichier);
    try {
      const params = new URLSearchParams({ nom: form.nom });
      if (form.description) params.set("description", form.description);
      if (form.objet_type && form.objet_id) {
        params.set("objet_type", form.objet_type);
        params.set("objet_id", form.objet_id);
      }
      const cree = await api.post<Preuve>(`/preuves?${params.toString()}`, data, true);
      if (form.si_ids.length > 0) {
        await api.patch(`/preuves/${cree.id}`, { si_ids: form.si_ids });
      }
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={open} title="Nouvelle preuve" onClose={onClose}>
      <ErrorBanner message={erreur} />
      <form onSubmit={soumettre} className="space-y-3">
        <Field label="Nom de la preuve"><Input value={form.nom} onChange={(e) => setForm({ ...form, nom: e.target.value })} required /></Field>
        <Field label="Description"><Textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
        <Field label="Fichier (capture, rapport, attestation…)"><Input type="file" onChange={(e) => setFichier(e.target.files?.[0] ?? null)} /></Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Rattachement (optionnel)">
            <Select value={form.objet_type} onChange={(e) => setForm({ ...form, objet_type: e.target.value })}>
              <option value="">— Aucun —</option>
              {TYPES_OBJET.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
            </Select>
          </Field>
          <Field label="Identifiant de l'objet">
            <Input type="number" min={1} value={form.objet_id} onChange={(e) => setForm({ ...form, objet_id: e.target.value })} disabled={!form.objet_type} />
          </Field>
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

function DetailPreuve({ preuve, onClose }: { preuve: Preuve | null; onClose: () => void }) {
  const [liens, setLiens] = useState<{ objet_type: string; objet_id: number }[]>([]);
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({ objet_type: "projet", objet_id: "" });

  useEffect(() => {
    if (preuve) {
      setForm({ objet_type: "projet", objet_id: "" });
      setErreur(null);
      api.get<{ liens: { objet_type: string; objet_id: number }[] }>(`/preuves/${preuve.id}`)
        .then((r) => setLiens(r.liens ?? []))
        .catch(() => setLiens([]));
    }
  }, [preuve]);

  async function ajouterLien(e: FormEvent) {
    e.preventDefault();
    if (!preuve || !form.objet_id) return;
    setErreur(null);
    try {
      await api.post(`/preuves/${preuve.id}/liens`, { objet_type: form.objet_type, objet_id: Number(form.objet_id) });
      const r = await api.get<{ liens: { objet_type: string; objet_id: number }[] }>(`/preuves/${preuve.id}`);
      setLiens(r.liens ?? []);
      setForm({ ...form, objet_id: "" });
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={preuve != null} title={`Preuve — ${preuve?.nom ?? ""}`} onClose={onClose}>
      <ErrorBanner message={erreur} />
      {preuve && (
        <>
          <p className="mb-2 text-sm text-slate-600">{preuve.description ?? "Pas de description."}</p>
          <p className="mb-4 text-2xs text-slate-400">
            Fichier : {preuve.nom_fichier ?? "aucun"} · {octets(preuve.taille_octets)}
            {preuve.document_id && (
              <Link to="/ged" className="ml-2 text-primary hover:underline">Voir dans la GED</Link>
            )}
          </p>
          <h4 className="mb-2 font-semibold">Objets rattachés</h4>
          <div className="mb-3 flex flex-wrap gap-2">
            {liens.length === 0 && <span className="text-sm text-slate-400">Aucun rattachement.</span>}
            {liens.map((l) => (
              <Badge key={`${l.objet_type}-${l.objet_id}`}>
                {TYPES_OBJET.find((t) => t.value === l.objet_type)?.label ?? l.objet_type} #{l.objet_id}
              </Badge>
            ))}
          </div>
          <form onSubmit={ajouterLien} className="flex items-end gap-2 rounded-md border border-border p-3">
            <Field label="Type d'objet">
              <Select value={form.objet_type} onChange={(e) => setForm({ ...form, objet_type: e.target.value })} className="w-48">
                {TYPES_OBJET.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
              </Select>
            </Field>
            <Field label="Identifiant">
              <Input type="number" min={1} value={form.objet_id} onChange={(e) => setForm({ ...form, objet_id: e.target.value })} className="w-28" />
            </Field>
            <Button type="submit" size="sm">Lier</Button>
          </form>
        </>
      )}
    </Modal>
  );
}
