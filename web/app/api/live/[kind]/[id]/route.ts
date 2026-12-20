// The live view's stream. The browser opens this route; the website's server opens the Go API's stream and passes it
// straight through. There is no sign-in: anyone may watch.
import { env } from "@/lib/env";
import { isLiveKind } from "@/lib/live";
import { proxyLive } from "@/lib/live-proxy";

export const dynamic = "force-dynamic";

export async function GET(request: Request, { params }: { params: Promise<{ kind: string; id: string }> }) {
  const { kind, id } = await params;
  if (!isLiveKind(kind) || !id) return Response.json({ error: "Unknown live view." }, { status: 400 });
  return proxyLive(kind, id, request.signal, { baseUrl: env.apiBaseUrl, fetch });
}
