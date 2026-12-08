const TOKEN_KEY = "pilotagesi.token";

const CHAMPS_API: Record<string, string> = {
  impact: "Impact",
  vraisemblance: "Vraisemblance",
  impact_net: "Impact net",
  vraisemblance_net: "Vraisemblance nette",
};

const MSG_VALIDATION: Record<string, string> = {
  less_than_equal: "doit être au plus {le}",
  greater_than_equal: "doit être au moins {ge}",
  missing: "est obligatoire",
  string_too_short: "est trop court",
  string_too_long: "est trop long",
};

/** Transforme une erreur 422 Pydantic en message lisible. */
export function formateDetailValidation(detail: unknown): string {
  if (!Array.isArray(detail)) return JSON.stringify(detail);
  const messages = detail.map((err: { loc?: (string | number)[]; msg?: string; type?: string; ctx?: Record<string, unknown> }) => {
    const champBrut = err.loc && err.loc.length > 1 ? String(err.loc[err.loc.length - 1]) : "";
    const champ = CHAMPS_API[champBrut] ?? champBrut;
    const cle = err.type ?? "";
    const msg = MSG_VALIDATION[cle] ?? err.msg ?? "valeur invalide";
    const contexte = msg.replace(/\{(\w+)\}/g, (_m, k: string) => String(err.ctx?.[k] ?? `{${k}}`));
    return champ ? `${champ} : ${contexte}` : contexte;
  });
  return `Données invalides — ${messages.join(" ; ")}`;
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(method: string, url: string, body?: unknown, isForm = false): Promise<T> {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;
  let payload: BodyInit | undefined;
  if (body !== undefined) {
    if (isForm) {
      payload = body as FormData;
    } else {
      headers["Content-Type"] = "application/json";
      payload = JSON.stringify(body);
    }
  }
  const response = await fetch(`/api/v1${url}`, { method, headers, body: payload });
  if (response.status === 401) {
    clearToken();
    if (!url.startsWith("/auth/login")) {
      window.location.href = "/login";
    }
    throw new ApiError(401, "Session expirée ou invalide");
  }
  if (!response.ok) {
    let message = `Erreur ${response.status}`;
    try {
      const data = await response.json();
      message = typeof data.detail === "string" ? data.detail : formateDetailValidation(data.detail ?? data);
    } catch {
      /* corps non JSON */
    }
    throw new ApiError(response.status, message);
  }
  if (response.status === 204) return undefined as T;
  const contentType = response.headers.get("content-type") ?? "";
  if (contentType.includes("application/json")) return (await response.json()) as T;
  // Réponse 200 non JSON (ex. catch-all SPA renvoyant index.html pour une route
  // API inconnue) : lever une erreur claire plutôt que renvoyer un Blob qui
  // provoquait un crash « a.map is not a function » dans les composants.
  throw new ApiError(response.status, "Réponse inattendue du serveur (route API introuvable)");
}

export const api = {
  get: <T>(url: string) => request<T>("GET", url),
  post: <T>(url: string, body?: unknown, isForm = false) => request<T>("POST", url, body, isForm),
  put: <T>(url: string, body?: unknown) => request<T>("PUT", url, body),
  patch: <T>(url: string, body?: unknown) => request<T>("PATCH", url, body),
  del: <T>(url: string) => request<T>("DELETE", url),
};

export function downloadFile(url: string): void {
  const token = getToken();
  fetch(`/api/v1${url}`, token ? { headers: { Authorization: `Bearer ${token}` } } : undefined)
    .then((r) => {
      if (!r.ok) throw new Error(`Erreur ${r.status}`);
      const disposition = r.headers.get("content-disposition") ?? "";
      const match = /filename="?([^";]+)"?/.exec(disposition);
      return r.blob().then((blob) => ({ blob, name: match?.[1] ?? "export" }));
    })
    .then(({ blob, name }) => {
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = name;
      link.click();
      URL.revokeObjectURL(link.href);
    })
    .catch((e) => alert(`Échec du téléchargement : ${e.message}`));
}
