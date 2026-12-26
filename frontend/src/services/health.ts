import { apiClient } from "./api";
import type { HealthResponse } from "../types/api";

export function getLiveness(signal?: AbortSignal) {
  return apiClient.get<HealthResponse>("/health/live", signal);
}
