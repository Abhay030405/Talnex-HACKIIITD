// The browser's way to the TalNex API (lib/proxy.ts decides what may pass).
import { env } from "@/lib/env";
import { proxy } from "@/lib/proxy";

export const dynamic = "force-dynamic";

async function handle(request: Request, { params }: { params: Promise<{ path: string[] }> }): Promise<Response> {
  const { path } = await params;
  const url = new URL(request.url);
  return proxy(request, `/v1/${path.join("/")}`, url.search, { baseUrl: env.apiBaseUrl, fetch });
}

export const GET = handle;
export const POST = handle;
