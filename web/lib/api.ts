// Calls the Go API from the website's server. The browser never talks to the API directly. There is no sign-in:
// TalNex is one shared website, and the API runs every call as its one shared account.
import "server-only";

import { env } from "@/lib/env";

/** A call the API refused or could not answer. `message` is safe to show to the person. */
export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export interface ApiRequest {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  /** Sent as JSON. The API refuses fields it does not know, so send exactly its shape. */
  body?: unknown;
  /** Sent as a multipart form, for file uploads. */
  form?: FormData;
  /** Gives up after this long. Uploads may need longer than the default. */
  timeoutMs?: number;
  /** Extra headers. */
  headers?: Record<string, string>;
}

export interface ApiDeps {
  baseUrl: string;
  fetch: typeof fetch;
}

export const DEFAULT_TIMEOUT_MS = 20_000;

const defaultDeps = (): ApiDeps => ({ baseUrl: env.apiBaseUrl, fetch });

/**
 * One call to the API. Returns the parsed JSON, or null for an empty answer.
 * Every failure becomes an ApiError with words a person can read, never a raw parse or network error.
 */
export async function callApi<T>(
  path: string,
  request: ApiRequest = {},
  deps: ApiDeps = defaultDeps(),
): Promise<T> {
  if (!path.startsWith("/")) throw new Error(`API paths start with "/": ${path}`);
  const headers: Record<string, string> = { ...request.headers, Accept: "application/json" };
  // A form upload sets its own content type, with the boundary, so only JSON bodies get one here.
  if (request.body !== undefined && !request.form) headers["Content-Type"] = "application/json";

  let response: Response;
  try {
    response = await deps.fetch(`${deps.baseUrl}${path}`, {
      method: request.method ?? (request.body !== undefined || request.form ? "POST" : "GET"),
      headers,
      body: request.form ?? (request.body === undefined ? undefined : JSON.stringify(request.body)),
      cache: "no-store",
      signal: AbortSignal.timeout(request.timeoutMs ?? DEFAULT_TIMEOUT_MS),
    });
  } catch (e) {
    const timedOut = e instanceof Error && e.name === "TimeoutError";
    throw new ApiError(
      timedOut ? "The TalNex server took too long to answer. Try again." : "Cannot reach the TalNex server.",
      timedOut ? 504 : 503,
    );
  }

  const text = await response.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      // Not JSON: a proxy error page or similar. Only the status means anything then.
      if (response.ok) throw new ApiError("The TalNex server sent an answer that could not be read.", 502);
    }
  }
  if (!response.ok) throw new ApiError(errorMessage(data, response.status), response.status);
  return data as T;
}

/** A call to the API. Failures throw ApiError for the page to show. */
export async function apiFetch<T>(path: string, request: ApiRequest = {}): Promise<T> {
  return callApi<T>(path, request);
}

function errorMessage(data: unknown, status: number): string {
  if (data && typeof data === "object" && typeof (data as { error?: unknown }).error === "string") {
    return (data as { error: string }).error;
  }
  if (status === 404) return "Not found.";
  if (status >= 500) return `The TalNex server had a problem (error ${status}). Try again.`;
  return `The request was refused (error ${status}).`;
}

/**
 * For the website's own server routes: turns a failed API call into a JSON answer the browser can show. Next's own
 * redirects still go on, and the browser only ever gets plain words, never internal details.
 */
export async function apiErrorResponse(error: unknown): Promise<Response> {
  const { unstable_rethrow } = await import("next/navigation");
  unstable_rethrow(error);
  if (error instanceof ApiError) return Response.json({ error: error.message }, { status: error.status });
  return Response.json({ error: "Something went wrong. Please try again." }, { status: 502 });
}
