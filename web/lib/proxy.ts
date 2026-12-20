// Passes the browser's calls on to the TalNex API: the browser only ever talks to the website, and only to the API
// paths listed here. Live chat streams and screenshots go straight through, unbuffered. There is no sign-in.
import "server-only";

export interface ProxyDeps {
  baseUrl: string;
  fetch: typeof fetch;
}

/** The biggest body passed on: a 5 MB resume plus room for the form around it. */
export const MAX_BODY_BYTES = 6 * 1024 * 1024;

const ALLOWED: { method: "GET" | "POST"; path: RegExp }[] = [
  { method: "GET", path: /^\/v1\/(recruiter|hackathon)\/batches$/ },
  { method: "POST", path: /^\/v1\/(recruiter|hackathon)\/batches$/ },
  { method: "GET", path: /^\/v1\/batches\/[\w-]+$/ },
  { method: "GET", path: /^\/v1\/projects\/[\w-]+$/ },
  { method: "POST", path: /^\/v1\/projects\/[\w-]+\/test$/ },
  { method: "GET", path: /^\/v1\/tests\/running$/ },
  { method: "GET", path: /^\/v1\/projects\/[\w-]+\/(messages|stream)$/ },
  { method: "POST", path: /^\/v1\/projects\/[\w-]+\/messages$/ },
  { method: "GET", path: /^\/v1\/files\/(screens|live)\/[\w./-]+$/ },
];

/** Whether the browser may make this call. Anything else is refused before it reaches the API. */
export function isAllowed(method: string, path: string): boolean {
  if (path.includes("..")) return false;
  return ALLOWED.some((a) => a.method === method && a.path.test(path));
}

const plain = (error: string, status: number) => Response.json({ error }, { status });

const PASSED_HEADERS = ["content-type", "accept", "last-event-id"];

/** One call passed on. `path` starts with /v1/, `search` is the query string (with its "?", or empty). */
export async function proxy(request: Request, path: string, search: string, deps: ProxyDeps): Promise<Response> {
  const method = request.method.toUpperCase();
  if (!isAllowed(method, path)) return plain("Not found.", 404);

  const headers = new Headers();
  for (const name of PASSED_HEADERS) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  let body: ArrayBuffer | undefined;
  if (method === "POST") {
    const size = Number(request.headers.get("content-length") ?? "0");
    if (size > MAX_BODY_BYTES) return plain("That file is too big. The limit is 5 MB.", 413);
    body = await request.arrayBuffer();
    if (body.byteLength > MAX_BODY_BYTES) return plain("That file is too big. The limit is 5 MB.", 413);
  }

  let upstream: Response;
  try {
    upstream = await deps.fetch(`${deps.baseUrl}${path}${search}`, {
      method,
      headers,
      body,
      cache: "no-store",
      signal: request.signal,
    });
  } catch {
    return plain("Cannot reach the TalNex server.", 503);
  }
  const out = new Headers();
  for (const name of ["content-type", "cache-control"]) {
    const value = upstream.headers.get(name);
    if (value) out.set(name, value);
  }
  if (out.get("content-type")?.startsWith("text/event-stream")) {
    out.set("Cache-Control", "no-cache, no-transform");
    out.set("X-Accel-Buffering", "no");
  }
  return new Response(upstream.body, { status: upstream.status, headers: out });
}
