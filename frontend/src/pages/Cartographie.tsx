import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { FormEvent } from "react";
import {
  Background, Controls, MiniMap, ReactFlow, type Edge, type Node,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { api, downloadFile } from "@/lib/api";
import type { Application, Equipement, Flux } from "@/lib/types";
import { Badge, Button, Card, DataTable, ErrorBanner, Field, Input, Modal, PageHeader, Select, Spinner } from "@/components/ui";
import CartographieFournisseurs from "@/components/CartographieFournisseurs";
import { useSis, siQuery } from "@/hooks/useSis";

const COULEURS_TYPE: Record<string, string> = {
  serveur: "#0e7490",
  switch: "#0284c7",
  firewall: "#dc2626",
  poste: "#64748b",
  vpn: "#7c3aed",
  imprimante: "#94a3b8",
  autre: "#475569",
};

type TypeCarto = "application" | "equipement" | "flux";

export default function Cartographie() {
  const { siActif } = useSis();
  const [applications, setApplications] = useState<Application[]>([]);
  const [equipements, setEquipements] = useState<Equipement[]>([]);
  const [flux, setFlux] = useState<Flux[]>([]);
  const [erreur, setErreur] = useState<string | null>(null);
  const [chargement, setChargement] = useState(true);
  const [onglet, setOnglet] = useState<"graphe" | "applications" | "equipements" | "flux" | "fournisseurs">("graphe");
  const [creation, setCreation] = useState<TypeCarto | null>(null);
  const [edition, setEdition] = useState<{ type: TypeCarto; objet: Application | Equipement | Flux } | null>(null);
  const [importEnCours, setImportEnCours] = useState(false);
  const [messageImport, setMessageImport] = useState<string | null>(null);
  const champFichier = useRef<HTMLInputElement>(null);

  const charger = useCallback(() => {
    setErreur(null);
    setChargement(true);
    Promise.all([
      api.get<Application[]>(`/cartographie/applications${siQuery(siActif)}`),
      api.get<Equipement[]>(`/cartographie/equipements${siQuery(siActif)}`),
      api.get<Flux[]>(`/cartographie/flux${siQuery(siActif)}`),
    ])
      .then(([a, e, f]) => {
        setApplications(a);
        setEquipements(e);
        setFlux(f);
      })
      .catch((e) => setErreur(e.message))
      .finally(() => setChargement(false));
  }, [siActif]);

  useEffect(charger, [charger]);

  const importerPlanBlanc = async (fichier: File) => {
    setImportEnCours(true);
    setMessageImport(null);
    setErreur(null);
    try {
      const donnees = new FormData();
      donnees.append("file", fichier);
      const stats = await api.post<Record<"applications_creees" | "applications_maj" | "prestataires_creees" | "prestataires_maj" | "contrats_crees", number>>(
        "/cartographie/importer-plan-blanc",
        donnees,
        true,
      );
      setMessageImport(
        `Plan blanc importé : ${stats.applications_creees} application(s) créée(s), ${stats.applications_maj} mise(s) à jour, ` +
        `${stats.prestataires_creees} éditeur(s) créé(s), ${stats.prestataires_maj} mis(es) à jour, ${stats.contrats_crees} contrat(s) créé(s)`,
      );
      charger();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur d'import du Plan blanc");
    } finally {
      setImportEnCours(false);
      if (champFichier.current) champFichier.current.value = "";
    }
  };

  const { noeuds, aretes } = useMemo(() => {
    const n: Node[] = [];
    const a: Edge[] = [];
    for (const app of applications) {
      n.push({
        id: `app-${app.id}`,
        type: "input",
        position: { x: (app.id % 5) * 220, y: 40 },
        data: { label: `${app.nom}${app.version ? `\nv${app.version}` : ""}` },
        style: { background: "#ecfeff", border: "2px solid #0e7490", borderRadius: 8, fontSize: 12, padding: 8, width: 180 },
      });
    }
    for (const eq of equipements) {
      const couleur = COULEURS_TYPE[eq.type] ?? COULEURS_TYPE.autre;
      n.push({
        id: `eq-${eq.id}`,
        position: { x: (eq.id % 6) * 200, y: 220 + (eq.id % 3) * 90 },
        data: { label: `${eq.nom}\n(${eq.type})` },
        style: { background: "#fff", border: `2px solid ${couleur}`, borderRadius: 8, fontSize: 12, padding: 8, width: 170 },
      });
    }
    for (const f of flux) {
      const source = f.source_type === "application" ? `app-${f.source_id}` : `eq-${f.source_id}`;
      const cible = f.destination_type === "application" ? `app-${f.destination_id}` : `eq-${f.destination_id}`;
      if (!noeuds.some((nd) => nd.id === source) || !noeuds.some((nd) => nd.id === cible)) continue;
      a.push({
        id: `flux-${f.id}`,
        source,
        target: cible,
        label: `${f.protocole ?? ""}${f.port ? `:${f.port}` : ""}`,
        animated: true,
        style: { stroke: "#0e7490", fontSize: 10 },
        labelStyle: { fontSize: 10 },
      });
    }
    return { noeuds: n, aretes: a };
  }, [applications, equipements, flux]);

  async function supprimer(type: TypeCarto, id: number, nom: string | null) {
    if (!window.confirm(`Supprimer « ${nom ?? id} » ?`)) return;
    const route = type === "application" ? "applications" : type === "equipement" ? "equipements" : "flux";
    try {
      await api.del(`/cartographie/${route}/${id}`);
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  function surNoeudClic(_event: unknown, node: Node) {
    const [prefixe, idStr] = node.id.split("-");
    const id = Number(idStr);
    if (prefixe === "app") {
      const app = applications.find((a) => a.id === id);
      if (app) setEdition({ type: "application", objet: app });
    } else if (prefixe === "eq") {
      const eq = equipements.find((e) => e.id === id);
      if (eq) setEdition({ type: "equipement", objet: eq });
    }
  }

  const coloneActions = (type: TypeCarto) => ({
    key: "actions",
    header: "",
    render: (o: Application | Equipement | Flux) => (
      <div className="text-right">
        <Button size="sm" variant="ghost" title="Modifier" onClick={() => setEdition({ type, objet: o })}>✎</Button>
        <Button size="sm" variant="ghost" title="Supprimer" onClick={() => supprimer(type, o.id, o.nom)}>✕</Button>
      </div>
    ),
  });

  return (
    <div>
      <PageHeader
        title="Cartographie du SI"
        subtitle="Applications, équipements, flux — vue graphique interactive et inventaires (cliquez sur un nœud pour l'éditer)"
        actions={
          <div className="flex gap-2">
            <Select value={onglet} onChange={(e) => setOnglet(e.target.value as typeof onglet)} className="w-44">
              <option value="graphe">Vue graphe</option>
              <option value="applications">Applications</option>
              <option value="equipements">Équipements</option>
              <option value="flux">Flux</option>
              <option value="fournisseurs">Fournisseurs</option>
            </Select>
            <input
              ref={champFichier}
              type="file"
              accept=".xlsx"
              className="hidden"
              onChange={(e) => { const f = e.target.files?.[0]; if (f) void importerPlanBlanc(f); }}
            />
            <Button variant="secondary" disabled={importEnCours} onClick={() => champFichier.current?.click()} title="Importer le classeur « Plan blanc numérique — Annexe 4 » (applications + contacts éditeurs)">
              {importEnCours ? "Import…" : "⬆ Plan blanc (Excel)"}
            </Button>
            <Button variant="secondary" onClick={() => downloadFile("/cartographie/plan-continuite")} title="Télécharger le Plan de Continuité / Restauration d'Activité (PCA/PCRA) en PDF">
              PCA / PCRA (PDF)
            </Button>
            <Button onClick={() => setCreation(onglet === "applications" ? "application" : onglet === "equipements" ? "equipement" : onglet === "flux" ? "flux" : "equipement")}>
              + Ajouter
            </Button>
          </div>
        }
      />
      <ErrorBanner message={erreur} />
      {messageImport && (
        <div className="mb-3 rounded-md border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800">
          {messageImport}
        </div>
      )}
      {onglet === "fournisseurs" ? (
        <CartographieFournisseurs />
      ) : chargement ? (
        <Spinner />
      ) : onglet === "graphe" ? (
        <div className="h-[560px] rounded-lg border border-border bg-white">
          <ReactFlow nodes={noeuds} edges={aretes} fitView proOptions={{ hideAttribution: true }} onNodeClick={surNoeudClic}>
            <Background />
            <Controls />
            <MiniMap pannable zoomable />
          </ReactFlow>
        </div>
      ) : onglet === "applications" ? (
        <Card title={`Applications — ${applications.length}`}>
          <DataTable
            columns={[
              { key: "nom", header: "Nom", render: (a: Application) => <span className="font-medium">{a.nom}</span> },
              { key: "editeur", header: "Éditeur", render: (a: Application) => a.editeur ?? "—" },
              { key: "version", header: "Version", render: (a: Application) => a.version ?? "—" },
              { key: "heb", header: "Hébergement", render: (a: Application) => a.hebergement ?? "—" },
              { key: "si", header: "SI", render: (a: Application) => <span className="text-2xs">{a.si_ids.join(", ") || "—"}</span> },
              coloneActions("application"),
            ]}
            rows={applications}
            keyOf={(a) => a.id}
          />
        </Card>
      ) : onglet === "equipements" ? (
        <Card title={`Équipements — ${equipements.length}`}>
          <DataTable
            columns={[
              { key: "nom", header: "Nom", render: (e: Equipement) => <span className="font-medium">{e.nom}</span> },
              { key: "type", header: "Type", render: (e: Equipement) => <Badge>{e.type}</Badge> },
              { key: "ip", header: "Adresse IP", render: (e: Equipement) => e.adresse_ip ?? "—" },
              { key: "site", header: "Localisation", render: (e: Equipement) => e.localisation ?? "—" },
              { key: "si", header: "SI", render: (e: Equipement) => <span className="text-2xs">{e.si_ids.join(", ") || "—"}</span> },
              coloneActions("equipement"),
            ]}
            rows={equipements}
            keyOf={(e) => e.id}
          />
        </Card>
      ) : (
        <Card title={`Flux — ${flux.length}`}>
          <DataTable
            columns={[
              { key: "src", header: "Source", render: (f: Flux) => `${f.source_type === "application" ? "App" : "Éq."} #${f.source_id}` },
              { key: "dst", header: "Destination", render: (f: Flux) => (f.destination_type === "application" ? "App" : "Éq.") + (f.destination_id ? ` #${f.destination_id}` : ` — ${f.destination_externe ?? "externe"}`) },
              { key: "proto", header: "Protocole", render: (f: Flux) => f.protocole ?? "—" },
              { key: "port", header: "Port", render: (f: Flux) => f.port ?? "—" },
              { key: "si", header: "SI", render: (f: Flux) => <span className="text-2xs">{f.si_ids.join(", ") || "—"}</span> },
              coloneActions("flux"),
            ]}
            rows={flux}
            keyOf={(f) => f.id}
          />
        </Card>
      )}
      <FormulaireCarto
        type={creation}
        applications={applications}
        equipements={equipements}
        onClose={() => setCreation(null)}
        onEnregistre={charger}
      />
      <FormulaireCarto
        type={edition?.type ?? null}
        initial={edition?.objet ?? null}
        applications={applications}
        equipements={equipements}
        onClose={() => setEdition(null)}
        onEnregistre={charger}
      />
    </div>
  );
}

function FormulaireCarto({ type, initial, applications, equipements, onClose, onEnregistre }: {
  type: null | TypeCarto;
  initial?: Application | Equipement | Flux | null;
  applications: Application[];
  equipements: Equipement[];
  onClose: () => void;
  onEnregistre: () => void;
}) {
  const { sis } = useSis();
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState<Record<string, string>>({});
  const [siIds, setSiIds] = useState<number[]>([]);

  useEffect(() => {
    setErreur(null);
    if (initial) {
      setForm({
        nom: initial.nom ?? "",
        editeur: ("editeur" in initial ? initial.editeur : "") ?? "",
        version: ("version" in initial ? initial.version : "") ?? "",
        hebergement: ("hebergement" in initial ? initial.hebergement : "") ?? "",
        type_equipement: ("type" in initial ? (initial as Equipement).type : "") ?? "",
        adresse_ip: ("adresse_ip" in initial ? initial.adresse_ip : "") ?? "",
        site: ("localisation" in initial ? (initial as Equipement).localisation : "") ?? "",
        source_type: ("source_type" in initial ? initial.source_type : "") ?? "",
        source_id: ("source_id" in initial ? String(initial.source_id) : "") ?? "",
        destination_type: ("destination_type" in initial ? initial.destination_type : "") ?? "",
        destination_id: ("destination_id" in initial ? String(initial.destination_id ?? "") : "") ?? "",
        protocole: ("protocole" in initial ? initial.protocole : "") ?? "",
        port: ("port" in initial ? initial.port : "") ?? "",
      });
      setSiIds(initial.si_ids ?? []);
    } else {
      setForm({});
      setSiIds([]);
    }
  }, [type, initial]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    if (!type) return;
    setErreur(null);
    const route = type === "application" ? "applications" : type === "equipement" ? "equipements" : "flux";
    try {
      if (type === "application") {
        const payload = {
          nom: form.nom, editeur: form.editeur || null, version: form.version || null,
          hebergement: form.hebergement || null, si_ids: siIds,
        };
        if (initial) await api.patch(`/cartographie/applications/${initial.id}`, payload);
        else await api.post("/cartographie/applications", payload);
      } else if (type === "equipement") {
        const payload = {
          nom: form.nom, type: form.type_equipement || "autre",
          adresse_ip: form.adresse_ip || null, localisation: form.site || null, si_ids: siIds,
        };
        if (initial) await api.patch(`/cartographie/equipements/${initial.id}`, payload);
        else await api.post("/cartographie/equipements", payload);
      } else {
        const payload = {
          source_type: form.source_type, source_id: Number(form.source_id),
          destination_type: form.destination_type, destination_id: Number(form.destination_id),
          protocole: form.protocole || null, port: form.port || null, si_ids: siIds,
        };
        if (initial) await api.patch(`/cartographie/flux/${initial.id}`, payload);
        else await api.post("/cartographie/flux", payload);
      }
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  const titres: Record<TypeCarto, string> = { application: "application", equipement: "équipement", flux: "flux" };

  return (
    <Modal open={type != null} title={initial && type ? `Modifier ${titres[type]} — ${initial.nom}` : type ? `Nouveau ${titres[type]}` : ""} onClose={onClose}>
      <ErrorBanner message={erreur} />
      <form onSubmit={soumettre} className="space-y-3">
        {type === "application" && (
          <>
            <Field label="Nom"><Input value={form.nom ?? ""} onChange={(e) => setForm({ ...form, nom: e.target.value })} required /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Éditeur"><Input value={form.editeur ?? ""} onChange={(e) => setForm({ ...form, editeur: e.target.value })} /></Field>
              <Field label="Version"><Input value={form.version ?? ""} onChange={(e) => setForm({ ...form, version: e.target.value })} /></Field>
            </div>
            <Field label="Hébergement">
              <Select value={form.hebergement ?? ""} onChange={(e) => setForm({ ...form, hebergement: e.target.value })}>
                <option value="">—</option>
                <option value="local">Local</option>
                <option value="hebergeur_sante">Hébergeur certifié HDS</option>
                <option value="cloud_public">Cloud public</option>
                <option value="editeur">Éditeur (SaaS)</option>
              </Select>
            </Field>
          </>
        )}
        {type === "equipement" && (
          <>
            <Field label="Nom"><Input value={form.nom ?? ""} onChange={(e) => setForm({ ...form, nom: e.target.value })} required /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Type">
                <Select value={form.type_equipement ?? "serveur"} onChange={(e) => setForm({ ...form, type_equipement: e.target.value })}>
                  {["serveur", "switch", "firewall", "poste", "vpn", "imprimante", "autre"].map((t) => (
                    <option key={t} value={t}>{t}</option>
                  ))}
                </Select>
              </Field>
              <Field label="Adresse IP"><Input value={form.adresse_ip ?? ""} onChange={(e) => setForm({ ...form, adresse_ip: e.target.value })} /></Field>
            </div>
            <Field label="Localisation"><Input value={form.site ?? ""} onChange={(e) => setForm({ ...form, site: e.target.value })} /></Field>
          </>
        )}
        {type === "flux" && (
          <div className="grid grid-cols-2 gap-3">
            <Field label="Source — type">
              <Select value={form.source_type ?? "equipement"} onChange={(e) => setForm({ ...form, source_type: e.target.value })}>
                <option value="equipement">Équipement</option>
                <option value="application">Application</option>
              </Select>
            </Field>
            <Field label="Source — objet">
              <Select value={form.source_id ?? ""} onChange={(e) => setForm({ ...form, source_id: e.target.value })} required>
                <option value="">—</option>
                {(form.source_type === "application" ? applications : equipements).map((o) => (
                  <option key={o.id} value={o.id}>{o.nom}</option>
                ))}
              </Select>
            </Field>
            <Field label="Destination — type">
              <Select value={form.destination_type ?? "equipement"} onChange={(e) => setForm({ ...form, destination_type: e.target.value })}>
                <option value="equipement">Équipement</option>
                <option value="application">Application</option>
              </Select>
            </Field>
            <Field label="Destination — objet">
              <Select value={form.destination_id ?? ""} onChange={(e) => setForm({ ...form, destination_id: e.target.value })} required>
                <option value="">—</option>
                {(form.destination_type === "application" ? applications : equipements).map((o) => (
                  <option key={o.id} value={o.id}>{o.nom}</option>
                ))}
              </Select>
            </Field>
            <Field label="Protocole"><Input value={form.protocole ?? ""} onChange={(e) => setForm({ ...form, protocole: e.target.value })} placeholder="HTTPS, DICOM…" /></Field>
            <Field label="Port"><Input value={form.port ?? ""} onChange={(e) => setForm({ ...form, port: e.target.value })} placeholder="443" /></Field>
          </div>
        )}
        <Field label="SI concernés">
          <div className="flex flex-wrap gap-3 rounded-md border border-border p-2">
            {sis.map((s) => (
              <label key={s.id} className="flex items-center gap-1.5 text-sm">
                <input
                  type="checkbox"
                  checked={siIds.includes(s.id)}
                  onChange={(e) => setSiIds(e.target.checked ? [...siIds, s.id] : siIds.filter((i) => i !== s.id))}
                />
                {s.nom}
              </label>
            ))}
          </div>
        </Field>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit">{initial ? "Enregistrer" : "Créer"}</Button>
        </div>
      </form>
    </Modal>
  );
}
