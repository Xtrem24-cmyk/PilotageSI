import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { api, downloadFile } from "@/lib/api";
import type { ConfigBKRead, SI, Utilisateur } from "@/lib/types";
import { Badge, Button, Card, DataTable, ErrorBanner, Field, Input, Modal, PageHeader, Select, Spinner } from "@/components/ui";
import { ROLES } from "@/lib/format";
import { useSis } from "@/hooks/useSis";
import QrCode from "@/components/QrCode";

interface Journal {
  id: number;
  action: string;
  objet_type: string | null;
  objet_id: number | null;
  details: string | null;
  ip: string | null;
  horodatage: string | null;
  utilisateur_id: number | null;
  utilisateur_nom: string | null;
}
interface Sauvegarde {
  nom_fichier: string;
  taille_octets: number;
  date: string;
}

export default function Admin() {
  const { siActif, setSiActif } = useSis();
  const [onglet, setOnglet] = useState<"si" | "utilisateurs" | "habilitations" | "sauvegardes" | "journal" | "integration">("si");
  const [sis, setSis] = useState<SI[]>([]);
  const [utilisateurs, setUtilisateurs] = useState<Utilisateur[]>([]);
  const [journal, setJournal] = useState<Journal[]>([]);
  const [sauvegardes, setSauvegardes] = useState<Sauvegarde[]>([]);
  const [erreur, setErreur] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [creationSi, setCreationSi] = useState(false);
  const [creationUtilisateur, setCreationUtilisateur] = useState(false);
  const [reinitUtilisateur, setReinitUtilisateur] = useState<Utilisateur | null>(null);
  const [editionSi, setEditionSi] = useState<SI | null>(null);
  const [editionUtilisateur, setEditionUtilisateur] = useState<Utilisateur | null>(null);
  const [mfaUtilisateur, setMfaUtilisateur] = useState<Utilisateur | null>(null);
  const [joursInactifs, setJoursInactifs] = useState("90");

  const charger = useCallback(() => {
    setErreur(null);
    const appels = [
      api.get<SI[]>("/si").then(setSis),
      api.get<Utilisateur[]>("/utilisateurs").then(setUtilisateurs).catch(() => setUtilisateurs([])),
      api.get<Journal[]>("/ops/journal").then(setJournal).catch(() => setJournal([])),
      api.get<Sauvegarde[]>("/ops/sauvegardes").then(setSauvegardes).catch(() => setSauvegardes([])),
    ];
    Promise.all(appels).catch((e) => setErreur(e.message));
  }, []);

  useEffect(charger, [charger]);

  async function creerSauvegarde() {
    setMessage(null);
    setErreur(null);
    try {
      await api.post("/ops/sauvegardes");
      setMessage("Sauvegarde créée.");
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  async function basculerUtilisateur(u: Utilisateur) {
    try {
      await api.patch(`/utilisateurs/${u.id}`, { actif: !u.actif });
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  async function desactiverMfa(u: Utilisateur) {
    setMessage(null);
    if (!window.confirm(`Désactiver le MFA de « ${u.email} » ?`)) return;
    try {
      await api.post(`/auth/mfa/desactiver/${u.id}`);
      setMessage("MFA désactivé.");
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  async function desactiverInactifs() {
    setMessage(null);
    setErreur(null);
    const jours = parseInt(joursInactifs, 10);
    if (!Number.isFinite(jours) || jours < 1) {
      setErreur("Nombre de jours invalide.");
      return;
    }
    if (!window.confirm(`Désactiver les comptes actifs sans connexion depuis ${jours} jours ? Les comptes admin et votre compte sont exclus.`)) return;
    try {
      const r = await api.post<{ desactives: string[]; jours: number }>(`/ops/desactiver-inactifs?jours=${jours}`);
      setMessage(
        r.desactives.length === 0
          ? `Aucun compte inactif depuis plus de ${jours} jours.`
          : `Comptes désactivés : ${r.desactives.join(", ")}`
      );
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  async function supprimerSi(s: SI) {
    if (!window.confirm(`Supprimer le SI « ${s.nom} » ? Les données rattachées resteront accessibles mais sans rattachement.`)) return;
    setErreur(null);
    try {
      await api.del(`/si/${s.id}`);
      if (siActif === s.id) setSiActif(null);
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  async function supprimerUtilisateur(u: Utilisateur) {
    if (!window.confirm(`Supprimer l'utilisateur « ${u.email} » ?`)) return;
    setErreur(null);
    try {
      await api.del(`/utilisateurs/${u.id}`);
      charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Erreur");
    }
  }

  return (
    <div>
      <PageHeader
        title="Administration"
        subtitle="Systèmes d'information, utilisateurs, sauvegardes et journal d'audit"
        actions={
          <Select value={onglet} onChange={(e) => setOnglet(e.target.value as typeof onglet)} className="w-56">
            <option value="si">Systèmes d'information</option>
            <option value="utilisateurs">Utilisateurs</option>
            <option value="habilitations">Revue des habilitations (NIS2)</option>
            <option value="sauvegardes">Sauvegardes</option>
            <option value="journal">Journal d'audit</option>
            <option value="integration">Intégrations</option>
          </Select>
        }
      />
      <ErrorBanner message={erreur} />
      {message && <div className="mb-4 rounded-md border border-green-200 bg-green-50 px-3 py-2 text-sm text-green-700">{message}</div>}

      {onglet === "si" && (
        <Card title={`Systèmes d'information — ${sis.length}`} actions={<Button size="sm" onClick={() => setCreationSi(true)}>+ Nouveau SI</Button>}>
          <DataTable
            columns={[
              { key: "code", header: "Code", render: (s: SI) => <span className="font-mono text-2xs">{s.code}</span> },
              { key: "nom", header: "Nom", render: (s: SI) => (
                <button className="font-medium text-primary hover:underline" onClick={() => setSiActif(s.id)}>{s.nom}</button>
              ) },
              { key: "type", header: "Type", render: (s: SI) => <Badge>{s.type}</Badge> },
              { key: "actif", header: "Actif", render: (s: SI) => (s.actif ? "Oui" : "Non") },
              { key: "actions", header: "", render: (s: SI) => (
                <div className="text-right">
                  <Button size="sm" variant="ghost" title="Modifier" onClick={() => setEditionSi(s)}>✎</Button>
                  <Button size="sm" variant="ghost" title="Supprimer" onClick={() => supprimerSi(s)}>✕</Button>
                </div>
              ) },
            ]}
            rows={sis}
            keyOf={(s) => s.id}
          />
        </Card>
      )}

      {onglet === "utilisateurs" && (
        <Card title={`Utilisateurs — ${utilisateurs.length}`} actions={<Button size="sm" onClick={() => setCreationUtilisateur(true)}>+ Nouvel utilisateur</Button>}>
          <DataTable
            columns={[
              { key: "email", header: "E-mail", render: (u: Utilisateur) => <span className="font-medium">{u.email}</span> },
              { key: "nom", header: "Nom", render: (u: Utilisateur) => `${u.prenom ?? ""} ${u.nom}`.trim() },
              { key: "role", header: "Rôle", render: (u: Utilisateur) => <Badge>{u.role}</Badge> },
              { key: "si", header: "SI", render: (u: Utilisateur) => <span className="text-2xs">{u.si_ids.join(", ") || "Tous"}</span> },
              { key: "actif", header: "Actif", render: (u: Utilisateur) => (
                <Button size="sm" variant={u.actif ? "secondary" : "ghost"} onClick={() => basculerUtilisateur(u)}>
                  {u.actif ? "Désactiver" : "Activer"}
                </Button>
              ) },
              { key: "mfa", header: "MFA", render: (u: Utilisateur) => u.otp_actif
                ? <Badge className="bg-green-100 text-green-800">Actif</Badge>
                : <span className="text-2xs text-slate-300">—</span> },
              { key: "mfaAction", header: "MFA", render: (u: Utilisateur) => u.otp_actif
                ? <Button size="sm" variant="secondary" onClick={() => desactiverMfa(u)}>Désactiver</Button>
                : <Button size="sm" variant="secondary" onClick={() => setMfaUtilisateur(u)}>Activer</Button> },
              { key: "mdp", header: "Mot de passe", render: (u: Utilisateur) => (
                <Button size="sm" variant="secondary" onClick={() => setReinitUtilisateur(u)}>
                  Réinitialiser
                </Button>
              ) },
              { key: "actions", header: "", render: (u: Utilisateur) => (
                <div className="text-right">
                  <Button size="sm" variant="ghost" title="Modifier" onClick={() => setEditionUtilisateur(u)}>✎</Button>
                  <Button size="sm" variant="ghost" title="Supprimer" onClick={() => supprimerUtilisateur(u)}>✕</Button>
                </div>
              ) },
            ]}
            rows={utilisateurs}
            keyOf={(u) => u.id}
          />
        </Card>
      )}

      {onglet === "habilitations" && (
        <div className="space-y-4">
          <Card title="Revue des habilitations (exigence NIS2)">
            <p className="mb-3 text-sm text-slate-600">
              Export de la liste des comptes : e-mail, nom, rôle, activation, dernière connexion, date de
              création et périmètres SI. À conserver comme preuve de la revue périodique des accès.
            </p>
            <div className="flex flex-wrap gap-2">
              <Button onClick={() => downloadFile("/ops/revue-habilitations?format=pdf")}>Export PDF</Button>
              <Button variant="secondary" onClick={() => downloadFile("/ops/revue-habilitations?format=csv")}>Export CSV</Button>
            </div>
          </Card>
          <Card title="Désactivation des comptes inactifs">
            <p className="mb-3 text-sm text-slate-600">
              Désactive automatiquement les comptes actifs sans connexion depuis N jours (par défaut 90,
              recommandation NIS2). Un compte jamais connecté est concerné si sa création dépasse le seuil.
              Les comptes <strong>admin</strong> et votre propre compte sont exclus.
            </p>
            <div className="flex flex-wrap items-end gap-2">
              <Field label="Seuil d'inactivité (jours)">
                <Input
                  type="number"
                  min={1}
                  max={3650}
                  value={joursInactifs}
                  onChange={(e) => setJoursInactifs(e.target.value)}
                  className="w-32"
                />
              </Field>
              <Button variant="secondary" onClick={desactiverInactifs}>Désactiver les comptes inactifs</Button>
            </div>
          </Card>
        </div>
      )}

      {onglet === "sauvegardes" && (
        <Card
          title="Sauvegardes (backup.zip)"
          actions={<Button size="sm" onClick={creerSauvegarde}>Créer une sauvegarde</Button>}
        >
          <p className="mb-3 text-2xs text-slate-400">
            La sauvegarde contient la base SQLite et les fichiers stockés. Programmez une sauvegarde automatique via le planificateur Windows.
          </p>
          <DataTable
            columns={[
              { key: "nom", header: "Fichier", render: (s: Sauvegarde) => <span className="font-mono text-2xs">{s.nom_fichier}</span> },
              { key: "taille", header: "Taille", render: (s: Sauvegarde) => `${(s.taille_octets / 1024 / 1024).toFixed(1)} Mo` },
              { key: "date", header: "Date", render: (s: Sauvegarde) => s.date },
              { key: "dl", header: "", render: (s: Sauvegarde) => (
                <Button size="sm" variant="secondary" onClick={() => downloadFile(`/ops/sauvegardes/${s.nom_fichier}/telecharger`)}>Télécharger</Button>
              ) },
            ]}
            rows={sauvegardes}
            keyOf={(s) => s.nom_fichier}
          />
        </Card>
      )}

      {onglet === "journal" && (
        <Card title={`Journal d'audit — ${journal.length} dernières entrées`}>
          <DataTable
            columns={[
              { key: "date", header: "Date", render: (j: Journal) => <span className="text-2xs whitespace-nowrap">{j.horodatage ?? "—"}</span> },
              { key: "action", header: "Action", render: (j: Journal) => <Badge>{j.action}</Badge> },
              { key: "objet", header: "Objet", render: (j: Journal) => j.objet_type ? `${j.objet_type} #${j.objet_id ?? ""}` : "—" },
              { key: "details", header: "Détails", render: (j: Journal) => <span className="text-2xs">{j.details ?? "—"}</span> },
              { key: "user", header: "Utilisateur", render: (j: Journal) => j.utilisateur_nom ?? j.utilisateur_id ?? "—" },
              { key: "ip", header: "IP", render: (j: Journal) => <span className="text-2xs text-slate-400">{j.ip ?? ""}</span> },
            ]}
            rows={journal}
            keyOf={(j) => j.id}
          />
        </Card>
      )}

      {onglet === "integration" && <OngletIntegration setMessage={setMessage} />}

      <FormulaireSI open={creationSi} onClose={() => setCreationSi(false)} onEnregistre={charger} />
      <FormulaireSI
        open={editionSi != null}
        initial={editionSi}
        onClose={() => setEditionSi(null)}
        onEnregistre={charger}
      />
      <FormulaireUtilisateur open={creationUtilisateur} onClose={() => setCreationUtilisateur(false)} onEnregistre={charger} />
      <FormulaireUtilisateur
        open={editionUtilisateur != null}
        initial={editionUtilisateur}
        onClose={() => setEditionUtilisateur(null)}
        onEnregistre={charger}
      />
      <ModaleReinitialisation utilisateur={reinitUtilisateur} onClose={() => setReinitUtilisateur(null)} />
      <ModaleMfa utilisateur={mfaUtilisateur} onClose={() => setMfaUtilisateur(null)} onEnregistre={charger} />
    </div>
  );
}

function FormulaireSI({ open, initial, onClose, onEnregistre }: { open: boolean; initial?: SI | null; onClose: () => void; onEnregistre: () => void }) {
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({ code: "", nom: "", type: "ehpad", description: "" });

  useEffect(() => {
    if (open) {
      setForm(initial
        ? { code: initial.code, nom: initial.nom, type: initial.type, description: initial.description ?? "" }
        : { code: "", nom: "", type: "ehpad", description: "" });
      setErreur(null);
    }
  }, [open, initial]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    try {
      if (initial) await api.patch(`/si/${initial.id}`, { ...form, description: form.description || null });
      else await api.post("/si", { ...form, description: form.description || null });
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={open} title={initial ? `Modifier le SI — ${initial.nom}` : "Nouveau système d'information"} onClose={onClose}>
      <ErrorBanner message={erreur} />
      <form onSubmit={soumettre} className="space-y-3">
        <div className="grid grid-cols-2 gap-3">
          <Field label="Code"><Input value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} required maxLength={50} /></Field>
          <Field label="Type">
            <Select value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value })}>
              {["direction", "ghs", "ehpad", "ssiad", "plateforme", "autre"].map((t) => <option key={t} value={t}>{t}</option>)}
            </Select>
          </Field>
        </div>
        <Field label="Nom"><Input value={form.nom} onChange={(e) => setForm({ ...form, nom: e.target.value })} required maxLength={200} /></Field>
        <Field label="Description"><Input value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit">{initial ? "Enregistrer" : "Créer"}</Button>
        </div>
      </form>
    </Modal>
  );
}

function FormulaireUtilisateur({ open, initial, onClose, onEnregistre }: { open: boolean; initial?: Utilisateur | null; onClose: () => void; onEnregistre: () => void }) {
  const { sis } = useSis();
  const [erreur, setErreur] = useState<string | null>(null);
  const [form, setForm] = useState({ email: "", nom: "", prenom: "", mot_de_passe: "", role: "utilisateur", si_ids: [] as number[] });

  useEffect(() => {
    if (open) {
      setForm(initial
        ? { email: initial.email, nom: initial.nom, prenom: initial.prenom ?? "", mot_de_passe: "", role: initial.role, si_ids: initial.si_ids }
        : { email: "", nom: "", prenom: "", mot_de_passe: "", role: "utilisateur", si_ids: [] });
      setErreur(null);
    }
  }, [open, initial]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    try {
      if (initial) {
        const payload: Record<string, unknown> = {
          email: form.email,
          nom: form.nom,
          prenom: form.prenom || null,
          role: form.role,
          si_ids: form.si_ids,
        };
        if (form.mot_de_passe) payload.mot_de_passe = form.mot_de_passe;
        await api.patch(`/utilisateurs/${initial.id}`, payload);
      } else {
        await api.post("/utilisateurs", { ...form, prenom: form.prenom || null });
      }
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={open} title={initial ? `Modifier l'utilisateur — ${initial.email}` : "Nouvel utilisateur"} onClose={onClose}>
      <ErrorBanner message={erreur} />
      <form onSubmit={soumettre} className="space-y-3">
        <div className="grid grid-cols-2 gap-3">
          <Field label="E-mail"><Input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required /></Field>
          <Field label="Rôle">
            <Select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
              {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
            </Select>
          </Field>
          <Field label="Nom"><Input value={form.nom} onChange={(e) => setForm({ ...form, nom: e.target.value })} required /></Field>
          <Field label="Prénom"><Input value={form.prenom} onChange={(e) => setForm({ ...form, prenom: e.target.value })} /></Field>
        </div>
        <Field label={initial ? "Nouveau mot de passe (optionnel — 10 caractères minimum)" : "Mot de passe (10 caractères minimum)"}>
          <Input type="password" value={form.mot_de_passe} onChange={(e) => setForm({ ...form, mot_de_passe: e.target.value })} required={!initial} minLength={initial ? undefined : 10} />
        </Field>
        <Field label="SI autorisés (aucun = tous)">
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
          <Button type="submit">{initial ? "Enregistrer" : "Créer"}</Button>
        </div>
      </form>
    </Modal>
  );
}

function ModaleReinitialisation({ utilisateur, onClose }: { utilisateur: Utilisateur | null; onClose: () => void }) {
  const [motDePasse, setMotDePasse] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);

  useEffect(() => {
    if (utilisateur) {
      setMotDePasse("");
      setErreur(null);
    }
  }, [utilisateur]);

  async function soumettre(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    if (!utilisateur) return;
    try {
      await api.patch(`/utilisateurs/${utilisateur.id}`, { mot_de_passe: motDePasse });
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    }
  }

  return (
    <Modal open={utilisateur != null} title={`Réinitialiser le mot de passe — ${utilisateur?.email ?? ""}`} onClose={onClose}>
      <form onSubmit={soumettre} className="space-y-3">
        <Field label="Nouveau mot de passe (10 caractères minimum, lettres et chiffres)">
          <Input type="password" value={motDePasse} onChange={(e) => setMotDePasse(e.target.value)} required minLength={10} />
        </Field>
        <p className="text-xs text-slate-500">
          Communiquez ce mot de passe temporaire à l'utilisateur : il pourra le modifier via
          « Mon mot de passe » dans le menu latéral.
        </p>
        {erreur && <p className="rounded bg-red-50 px-3 py-2 text-sm text-red-700">{erreur}</p>}
        <div className="flex justify-end gap-2 pt-1">
          <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
          <Button type="submit">Réinitialiser</Button>
        </div>
      </form>
    </Modal>
  );
}

function ModaleMfa({ utilisateur, onClose, onEnregistre }: {
  utilisateur: Utilisateur | null;
  onClose: () => void;
  onEnregistre: () => void;
}) {
  const [secret, setSecret] = useState("");
  const [otpauthUri, setOtpauthUri] = useState("");
  const [code, setCode] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);
  const [occupe, setOccupe] = useState(false);

  useEffect(() => {
    if (utilisateur) {
      setSecret("");
      setOtpauthUri("");
      setCode("");
      setErreur(null);
      api
        .post<{ secret: string; otpauth_uri: string }>(`/auth/mfa/activer/${utilisateur.id}`)
        .then((r) => {
          setSecret(r.secret);
          setOtpauthUri(r.otpauth_uri);
        })
        .catch((e) => setErreur(e instanceof Error ? e.message : "Erreur"));
    }
  }, [utilisateur]);

  async function confirmer(e: FormEvent) {
    e.preventDefault();
    if (!utilisateur) return;
    setErreur(null);
    setOccupe(true);
    try {
      await api.post(`/auth/mfa/confirmer/${utilisateur.id}`, { code: code.trim() });
      onEnregistre();
      onClose();
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    } finally {
      setOccupe(false);
    }
  }

  return (
    <Modal open={utilisateur != null} title={`Activer le MFA — ${utilisateur?.email ?? ""}`} onClose={onClose}>
      <ErrorBanner message={erreur} />
      {secret && (
        <div className="space-y-3">
          <p className="text-sm text-slate-600">
            Dans une application d'authentification (Google Authenticator, Aegis, Authy…), scannez ce QR code
            ou saisissez manuellement la clé :
          </p>
          <div className="flex items-center gap-4">
            <div className="rounded-md border border-border bg-white p-2">
              <QrCode value={otpauthUri} size={148} />
            </div>
            <div className="min-w-0 flex-1">
              <div className="break-all rounded-md border border-border bg-slate-50 p-2 font-mono text-sm">{secret}</div>
              <p className="mt-1 text-2xs text-slate-400">Clé (Base32) — compte : {utilisateur?.email}</p>
            </div>
          </div>
          <form onSubmit={confirmer} className="space-y-3">
            <Field label="Code à 6 chiffres généré par l'application (confirme l'activation)">
              <Input
                value={code}
                onChange={(e) => setCode(e.target.value)}
                required
                inputMode="numeric"
                maxLength={8}
                placeholder="123456"
                className="text-center font-mono tracking-widest"
              />
            </Field>
            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" variant="secondary" onClick={onClose}>Annuler</Button>
              <Button type="submit" disabled={occupe}>{occupe ? "Vérification…" : "Confirmer l'activation"}</Button>
            </div>
          </form>
        </div>
      )}
    </Modal>
  );
}

/** Onglet Intégrations : configuration du connecteur BlueKango (plan d'action). */
function OngletIntegration({ setMessage }: { setMessage: (m: string | null) => void }) {
  const [config, setConfig] = useState<ConfigBKRead | null>(null);
  const [charge, setCharge] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);
  const [occupe, setOccupe] = useState(false);
  const [form, setForm] = useState({ url: "", export_id: 13, login: "", mot_de_passe: "" });

  useEffect(() => {
    api
      .get<ConfigBKRead>("/bluekango/config")
      .then((c) => {
        setConfig(c);
        setForm({ url: c.url, export_id: c.export_id, login: c.login, mot_de_passe: "" });
      })
      .catch((e) => setErreur(e instanceof Error ? e.message : "Erreur"))
      .finally(() => setCharge(true));
  }, []);

  async function enregistrer(e: FormEvent) {
    e.preventDefault();
    setOccupe(true);
    setErreur(null);
    setMessage(null);
    try {
      const c = await api.put<ConfigBKRead>("/bluekango/config", {
        url: form.url,
        export_id: Number(form.export_id),
        login: form.login,
        mot_de_passe: form.mot_de_passe || null,
      });
      setConfig(c);
      setForm({ url: c.url, export_id: c.export_id, login: c.login, mot_de_passe: "" });
      setMessage("Configuration BlueKango enregistrée.");
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    } finally {
      setOccupe(false);
    }
  }

  async function tester() {
    setOccupe(true);
    setErreur(null);
    setMessage(null);
    try {
      const r = await api.post<{ ok: boolean; total: number | null }>("/bluekango/tester", {});
      setMessage(
        r.total != null
          ? `Connexion BlueKango réussie — ${r.total} saisie(s) disponible(s) dans l'export.`
          : "Connexion BlueKango réussie.",
      );
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur");
    } finally {
      setOccupe(false);
    }
  }

  if (!charge) return <Spinner />;
  const dernier = config?.dernier_import as Record<string, unknown> | null;

  return (
    <div className="space-y-4">
      <ErrorBanner message={erreur} />
      <Card title="BlueKango — plan d'action">
        <form onSubmit={enregistrer} className="max-w-2xl space-y-3">
          <p className="text-sm text-slate-600">
            Connecteur de lecture seule vers la plateforme BlueKango : un import manuel
            (depuis le plan d'action) rapatrie les actions de la BlueApp choisie dans le
            plan d'action de PilotageSI. Le mot de passe est chiffré avant enregistrement
            et n'est jamais affiché.
          </p>
          <Field label="URL de base de la plateforme">
            <Input value={form.url} onChange={(e) => setForm({ ...form, url: e.target.value })} placeholder="https://app.bluekango.com/…/" required maxLength={300} />
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="N° de l'export (BlueApp « Fiche action »)">
              <Input type="number" min={1} value={form.export_id} onChange={(e) => setForm({ ...form, export_id: Number(e.target.value) })} required />
            </Field>
            <Field label="Compte de service (login API)">
              <Input value={form.login} onChange={(e) => setForm({ ...form, login: e.target.value })} required maxLength={200} autoComplete="off" />
            </Field>
          </div>
          <Field label={config?.configuree ? "Mot de passe (laisser vide pour conserver l'actuel)" : "Mot de passe"}>
            <Input type="password" value={form.mot_de_passe} onChange={(e) => setForm({ ...form, mot_de_passe: e.target.value })} maxLength={300} autoComplete="new-password" />
          </Field>
          <div className="flex items-center gap-2 pt-1">
            <Button type="submit" disabled={occupe}>{occupe ? "…" : "Enregistrer"}</Button>
            <Button type="button" variant="secondary" onClick={tester} disabled={occupe || !config?.configuree}>
              Tester la connexion
            </Button>
            <Badge className={config?.configuree ? "bg-green-100 text-green-800" : "bg-slate-100 text-slate-600"}>
              {config?.configuree ? "Configurée" : "Non configurée"}
            </Badge>
          </div>
        </form>
      </Card>
      <Card title="Dernier import">
        {dernier ? (
          <div className="space-y-1 text-sm text-slate-700">
            <div>
              Le {String(dernier.quand ?? dernier.date ?? "—")} : {String(dernier.creees ?? 0)} action(s)
              créée(s), {String(dernier.mises_a_jour ?? 0)} mise(s) à jour
              {Number(dernier.ignorees ?? 0) > 0 && `, ${String(dernier.ignorees)} ignorée(s)`}
              {" "}sur {String(dernier.total ?? 0)} saisie(s).
            </div>
            <div className="text-2xs text-slate-400">
              L'import incrémental n'interroge BlueKango que sur les saisies modifiées depuis cette date.
            </div>
          </div>
        ) : (
          <p className="text-sm text-slate-500">Aucun import réalisé pour le moment.</p>
        )}
      </Card>
    </div>
  );
}
