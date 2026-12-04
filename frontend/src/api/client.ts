const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

export class ApiError extends Error {
  status: number;
  detail: unknown;

  constructor(status: number, message: string, detail?: unknown) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

export function getStoredToken(): string | null {
  return localStorage.getItem("rcms_token");
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem("rcms_token", token);
  } else {
    localStorage.removeItem("rcms_token");
  }
}

async function parseErrorMessage(response: Response): Promise<{ message: string; detail: unknown }> {
  try {
    const data = await response.json();
    const detail = data?.detail ?? data;
    if (typeof detail === "string") {
      return { message: detail, detail };
    }
    if (detail && typeof detail === "object" && "message" in detail) {
      return { message: String((detail as { message: unknown }).message), detail };
    }
    if (Array.isArray(detail) && detail[0]?.msg) {
      return { message: detail.map((d: { msg: string }) => d.msg).join("; "), detail };
    }
    return { message: `Request failed (${response.status})`, detail };
  } catch {
    return { message: `Request failed with HTTP ${response.status}`, detail: null };
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (!headers.has("Content-Type") && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    const { message, detail } = await parseErrorMessage(response);
    throw new ApiError(response.status, message, detail);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export async function downloadCsvFile(path: string, filename: string): Promise<void> {
  const token = getStoredToken();
  const headers: HeadersInit = token ? { Authorization: `Bearer ${token}` } : {};
  const response = await fetch(`${API_BASE}${path}`, { headers });
  if (!response.ok) {
    const { message, detail } = await parseErrorMessage(response);
    throw new ApiError(response.status, message, detail);
  }
  const blob = await response.blob();
  const url = window.URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.URL.revokeObjectURL(url);
}
