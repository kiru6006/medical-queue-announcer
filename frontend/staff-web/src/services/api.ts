import { createApiClient } from "@medicall/api-client";
import { demoFetch } from "../../../../packages/demo-engine/src/index";

export const IS_DEMO_MODE = import.meta.env.VITE_DEMO_MODE === "true";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export const TV_DISPLAY_URL = IS_DEMO_MODE
  ? `${import.meta.env.BASE_URL}tv/`
  : (import.meta.env.VITE_TV_DISPLAY_URL ?? "http://localhost:5174");

export const apiClient = createApiClient(
  API_BASE_URL,
  IS_DEMO_MODE ? demoFetch : undefined,
);

export function getCsrfCookie(): string | null {
  if (IS_DEMO_MODE) return "demo-csrf-token";
  const match = document.cookie
    .split("; ")
    .find((row) => row.startsWith("mq_csrf="));
  return match ? decodeURIComponent(match.split("=")[1] ?? "") : null;
}
