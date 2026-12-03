import createClient from "openapi-fetch";
import type { paths } from "./schema";

export function createApiClient(baseUrl: string) {
  return createClient<paths>({
    baseUrl,
    credentials: "include",
  });
}

export type { paths };
