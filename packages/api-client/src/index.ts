import createClient from "openapi-fetch";
import type { paths } from "./schema";

export function createApiClient(
  baseUrl: string,
  customFetch?: typeof fetch,
) {
  return createClient<paths>({
    baseUrl,
    credentials: "include",
    ...(customFetch ? { fetch: customFetch } : {}),
  });
}

export type { paths };
