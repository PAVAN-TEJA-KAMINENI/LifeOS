import type { ApiErrorBody } from "../types/api";

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly code: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

function readCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const prefix = `${name}=`;
  for (const part of document.cookie.split(";")) {
    const trimmed = part.trim();
    if (trimmed.startsWith(prefix)) {
      return decodeURIComponent(trimmed.slice(prefix.length));
    }
  }
  return null;
}

export function createApiClient(
  baseUrl = import.meta.env.VITE_API_BASE_URL ?? "",
) {
  const base = baseUrl.replace(/\/$/, "");

  async function request<T>(
    method: string,
    path: string,
    options: {
      body?: unknown;
      formData?: FormData;
      signal?: AbortSignal;
    } = {},
  ): Promise<T> {
    const headers: Record<string, string> = {};
    let payload: BodyInit | undefined;

    if (options.formData !== undefined) {
      payload = options.formData;
    } else if (options.body !== undefined) {
      headers["Content-Type"] = "application/json";
      payload = JSON.stringify(options.body);
    }

    if (method !== "GET" && method !== "HEAD") {
      const csrf = readCookie("lifeos_csrf");
      if (csrf) headers["X-CSRF-Token"] = csrf;
    }

    let response: Response;
    try {
      response = await fetch(`${base}${path}`, {
        method,
        headers,
        body: payload,
        signal: options.signal,
        credentials: "include",
      });
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError")
        throw error;
      throw new ApiError("Unable to reach the API.", 0, "network_error");
    }

    if (!response.ok) {
      const body = (await response
        .json()
        .catch(() => null)) as Partial<ApiErrorBody> | null;
      throw new ApiError(
        body?.error?.message ?? `Request failed (${response.status}).`,
        response.status,
        body?.error?.code ?? "http_error",
      );
    }

    if (response.status === 204) return undefined as T;
    return (await response.json()) as T;
  }

  return {
    get<T>(path: string, signal?: AbortSignal): Promise<T> {
      return request<T>("GET", path, { signal });
    },
    post<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
      return request<T>("POST", path, { body, signal });
    },
    patch<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
      return request<T>("PATCH", path, { body, signal });
    },
    del<T>(path: string, signal?: AbortSignal): Promise<T> {
      return request<T>("DELETE", path, { signal });
    },
    postForm<T>(
      path: string,
      formData: FormData,
      signal?: AbortSignal,
    ): Promise<T> {
      return request<T>("POST", path, { formData, signal });
    },
  };
}

export const apiClient = createApiClient();
