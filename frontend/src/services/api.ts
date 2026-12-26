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

export function createApiClient(
  baseUrl = import.meta.env.VITE_API_BASE_URL ?? "",
) {
  const base = baseUrl.replace(/\/$/, "");
  return {
    async get<T>(path: string, signal?: AbortSignal): Promise<T> {
      let response: Response;
      try {
        response = await fetch(`${base}${path}`, {
          method: "GET",
          signal,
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
      return (await response.json()) as T;
    },
  };
}

export const apiClient = createApiClient();
