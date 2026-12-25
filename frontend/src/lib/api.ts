const TOKEN_STORAGE_KEY = "repolearn_jwt_token";
const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api";

export class ApiError extends Error {
  status: number;
  code?: string;
  feature?: string;

  constructor(status: number, message: string, code?: string, feature?: string) {
    super(message);
    this.status = status;
    this.code = code;
    this.feature = feature;
  }
}

export function getApiBase(): string {
  return API_BASE;
}

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

let onUnauthorizedHandler: (() => void) | null = null;
export function registerUnauthorizedHandler(handler: () => void): void {
  onUnauthorizedHandler = handler;
}

let onProRequiredHandler: ((info: { feature?: string; message: string }) => void) | null = null;
export function registerProRequiredHandler(handler: (info: { feature?: string; message: string }) => void): void {
  onProRequiredHandler = handler;
}

export async function apiFetchWithHeaders<T>(
  path: string,
  options: RequestInit = {},
  { skipAuth = false }: { skipAuth?: boolean } = {},
): Promise<{ data: T; headers: Headers }> {
  const headers = new Headers(options.headers);
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  if (!skipAuth) {
    const token = getStoredToken();
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (response.status === 401 && !skipAuth && onUnauthorizedHandler) {
    onUnauthorizedHandler();
  }

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    let code: string | undefined;
    let feature: string | undefined;
    try {
      const payload = (await response.json()) as {
        detail?: string | { msg?: string }[] | { code?: string; feature?: string; message?: string };
      };
      if (typeof payload.detail === "string") {
        detail = payload.detail;
      } else if (Array.isArray(payload.detail) && payload.detail[0]?.msg) {
        detail = payload.detail[0].msg;
      } else if (payload.detail && typeof payload.detail === "object") {
        const obj = payload.detail as { code?: string; feature?: string; message?: string };
        if (obj.message) detail = obj.message;
        code = obj.code;
        feature = obj.feature;
      }
    } catch {
      const text = await response.text().catch(() => "");
      if (text) detail = text;
    }
    if (code === "PRO_REQUIRED" && onProRequiredHandler) {
      onProRequiredHandler({ feature, message: detail });
    }
    throw new ApiError(response.status, detail, code, feature);
  }

  if (response.status === 204) {
    return { data: undefined as T, headers: response.headers };
  }
  return { data: (await response.json()) as T, headers: response.headers };
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  cfg: { skipAuth?: boolean } = {},
): Promise<T> {
  const res = await apiFetchWithHeaders<T>(path, options, cfg);
  return res.data;
}

export async function apiDownloadBlob(path: string, filename: string): Promise<void> {
  const headers = new Headers();
  const token = getStoredToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(`${API_BASE}${path}`, { headers });
  if (!response.ok) {
    let msg = `Download failed (${response.status})`;
    try {
      const payload = await response.json();
      if (payload?.detail?.code === "PRO_REQUIRED" && onProRequiredHandler) {
        onProRequiredHandler({ feature: payload.detail.feature, message: payload.detail.message });
      }
      msg = typeof payload?.detail === "string" ? payload.detail : payload?.detail?.message ?? msg;
    } catch {
      // ignore parse failure
    }
    throw new ApiError(response.status, msg);
  }

  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
