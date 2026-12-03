import { createApiClient } from "@medicall/api-client";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export const apiClient = createApiClient(API_BASE_URL);

export function getCsrfCookie(): string | null {
  const match = document.cookie
    .split("; ")
    .find((row) => row.startsWith("mq_csrf="));
  return match ? decodeURIComponent(match.split("=")[1] ?? "") : null;
}
