import type { TokenResponse } from "@/lib/types";

const RAW_API_URL = (process.env.NEXT_PUBLIC_API_URL || "").trim();
const API_BASE_URL = (
  RAW_API_URL ||
  (process.env.NODE_ENV === "production" ? "" : "http://127.0.0.1:8000")
).replace(/\/+$/, "");

function requireApiBaseUrl(): string {
  if (!API_BASE_URL) {
    throw new ApiError(
      0,
      "NEXT_PUBLIC_API_URL muhit o‘zgaruvchisi sozlanmagan. Vercel sozlamalarida backend manzilini kiriting."
    );
  }
  return API_BASE_URL;
}

const ACCESS_TOKEN_KEY = "mm_access_token";
const REFRESH_TOKEN_KEY = "mm_refresh_token";

export class ApiError extends Error {
  status: number;
  detail: string;
  errors?: unknown;

  constructor(status: number, detail: string, errors?: unknown) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    this.errors = errors;
  }
}

export function getStoredTokens(): {
  accessToken: string | null;
  refreshToken: string | null;
} {
  if (typeof window === "undefined") {
    return { accessToken: null, refreshToken: null };
  }
  return {
    accessToken: window.localStorage.getItem(ACCESS_TOKEN_KEY),
    refreshToken: window.localStorage.getItem(REFRESH_TOKEN_KEY),
  };
}

export function saveStoredTokens(accessToken: string, refreshToken: string): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(ACCESS_TOKEN_KEY, accessToken);
  window.localStorage.setItem(REFRESH_TOKEN_KEY, refreshToken);
}

export function clearStoredTokens(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(ACCESS_TOKEN_KEY);
  window.localStorage.removeItem(REFRESH_TOKEN_KEY);
}

type LogoutListener = () => void;
const logoutListeners = new Set<LogoutListener>();

export function subscribeAuthLogout(listener: LogoutListener): () => void {
  logoutListeners.add(listener);
  return () => {
    logoutListeners.delete(listener);
  };
}

function notifyAuthLogout(): void {
  clearStoredTokens();
  logoutListeners.forEach((listener) => listener());
}

function parseFastApiError(status: number, body: unknown): ApiError {
  if (body && typeof body === "object") {
    const obj = body as Record<string, unknown>;
    if (typeof obj.detail === "string" && obj.detail.trim()) {
      return new ApiError(status, obj.detail, obj.errors);
    }
    if (Array.isArray(obj.detail)) {
      const firstMsg = obj.detail
        .map((item) => {
          if (item && typeof item === "object" && "msg" in item) {
            return String((item as Record<string, unknown>).msg);
          }
          return "";
        })
        .filter(Boolean)
        .join("; ");
      if (firstMsg) {
        return new ApiError(status, `Ma'lumotlar xato kiritildi: ${firstMsg}`, obj.detail);
      }
    }
    if (Array.isArray(obj.errors)) {
      const msgs = obj.errors
        .map((e) => {
          if (e && typeof e === "object") {
            const rec = e as Record<string, unknown>;
            const loc = Array.isArray(rec.loc) ? rec.loc.slice(-1)[0] : "";
            return loc ? `${String(loc)}: ${String(rec.msg ?? "")}` : String(rec.msg ?? "");
          }
          return "";
        })
        .filter(Boolean)
        .join("; ");
      if (msgs) {
        return new ApiError(status, `Tekshiruv xatoligi: ${msgs}`, obj.errors);
      }
    }
  }

  if (status === 401) {
    return new ApiError(status, "Sessiya muddati tugagan. Iltimos, qayta kiring.");
  }
  if (status === 403) {
    return new ApiError(status, "Bu amalni bajarish uchun sizda ruxsat yo'q.");
  }
  if (status === 404) {
    return new ApiError(status, "So'ralgan ma'lumot topilmadi.");
  }
  if (status === 429) {
    return new ApiError(status, "So'rovlar soni oshib ketdi. Birozdan so'ng urinib ko'ring.");
  }
  return new ApiError(status, "Server bilan ishlashda xatolik yuz berdi.");
}

let inflightRefresh: Promise<string | null> | null = null;

async function refreshAccessTokenSingleFlight(): Promise<string | null> {
  if (inflightRefresh) return inflightRefresh;

  inflightRefresh = (async () => {
    const { refreshToken } = getStoredTokens();
    if (!refreshToken) {
      notifyAuthLogout();
      return null;
    }

    try {
      const response = await fetch(`${requireApiBaseUrl()}/api/v1/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });

      if (!response.ok) {
        notifyAuthLogout();
        return null;
      }

      const data = (await response.json()) as TokenResponse;
      saveStoredTokens(data.access_token, data.refresh_token);
      return data.access_token;
    } catch {
      notifyAuthLogout();
      return null;
    } finally {
      inflightRefresh = null;
    }
  })();

  return inflightRefresh;
}

interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  query?: Record<string, string | number | boolean | null | undefined>;
  skipAuth?: boolean;
}

function buildUrl(
  path: string,
  query?: Record<string, string | number | boolean | null | undefined>
): string {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = new URL(`${requireApiBaseUrl()}${normalizedPath}`);
  if (query) {
    Object.entries(query).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== "") {
        url.searchParams.set(key, String(value));
      }
    });
  }
  return url.toString();
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {}
): Promise<T> {
  const { method = "GET", body, query, skipAuth = false } = options;
  const url = buildUrl(path, query);

  const execute = async (token: string | null): Promise<Response> => {
    const headers: Record<string, string> = {
      Accept: "application/json",
    };
    if (body !== undefined) {
      headers["Content-Type"] = "application/json";
    }
    if (!skipAuth && token) {
      headers["Authorization"] = `Bearer ${token}`;
    }

    try {
      return await fetch(url, {
        method,
        headers,
        body: body !== undefined ? JSON.stringify(body) : undefined,
      });
    } catch {
      throw new ApiError(
        0,
        "Serverga ulanib bo'lmadi. Internet aloqasini va server ishlayotganini tekshiring."
      );
    }
  };

  const { accessToken } = getStoredTokens();
  let response = await execute(accessToken);

  if (response.status === 401 && !skipAuth && !path.includes("/auth/refresh")) {
    const newAccessToken = await refreshAccessTokenSingleFlight();
    if (newAccessToken) {
      response = await execute(newAccessToken);
    } else {
      throw new ApiError(401, "Sessiya muddati tugadi. Iltimos, tizimga qayta kiring.");
    }
  }

  const contentType = response.headers.get("content-type") || "";
  const isJson = contentType.includes("application/json");
  const parsedBody = isJson ? await response.json().catch(() => null) : await response.text().catch(() => "");

  if (!response.ok) {
    throw parseFastApiError(response.status, parsedBody);
  }

  return parsedBody as T;
}

export async function apiDownloadCsv(
  path: string,
  query?: Record<string, string | number | boolean | null | undefined>,
  fallbackFilename = "mening_maktabim_hisobot.csv"
): Promise<void> {
  const url = buildUrl(path, query);

  const fetchCsv = async (token: string | null): Promise<Response> => {
    const headers: Record<string, string> = {};
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
    try {
      return await fetch(url, { method: "GET", headers });
    } catch {
      throw new ApiError(0, "Hisobotni yuklab olishda serverga ulanib bo'lmadi.");
    }
  };

  const { accessToken } = getStoredTokens();
  let response = await fetchCsv(accessToken);

  if (response.status === 401) {
    const refreshed = await refreshAccessTokenSingleFlight();
    if (refreshed) {
      response = await fetchCsv(refreshed);
    } else {
      throw new ApiError(401, "Sessiya tugagan. Qayta kiring.");
    }
  }

  if (!response.ok) {
    const errBody = await response.json().catch(() => null);
    throw parseFastApiError(response.status, errBody);
  }

  const blob = await response.blob();
  const disposition = response.headers.get("content-disposition") || "";
  const match = disposition.match(/filename="?([^"]+)"?/i);
  const filename = match?.[1] || fallbackFilename;

  const objectUrl = window.URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.URL.revokeObjectURL(objectUrl);
}
