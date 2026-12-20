// Reads from the TalNex API on the website's server, for pages rendered there. There is no sign-in.
import "server-only";

import { env } from "@/lib/env";

/** The parsed answer, or plain words for the page to show when the API cannot answer. */
export async function readApi<T>(path: string, what: string): Promise<{ data: T | null; problem: string | null }> {
  try {
    const response = await fetch(`${env.apiBaseUrl}${path}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(15_000),
    });
    if (!response.ok) return { data: null, problem: `Could not load ${what} (error ${response.status}).` };
    return { data: (await response.json()) as T, problem: null };
  } catch {
    return { data: null, problem: `Could not load ${what}: the TalNex server did not answer.` };
  }
}

/** A date as people read it, for example "20 Dec 2026". */
export function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}
