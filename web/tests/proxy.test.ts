import { describe, expect, it, vi } from "vitest";

import { MAX_BODY_BYTES, isAllowed, proxy } from "@/lib/proxy";

describe("what the browser may call", () => {
  it("allows the workspace's own calls", () => {
    expect(isAllowed("GET", "/v1/recruiter/batches")).toBe(true);
    expect(isAllowed("POST", "/v1/hackathon/batches")).toBe(true);
    expect(isAllowed("POST", "/v1/projects/abc-1/test")).toBe(true);
    expect(isAllowed("GET", "/v1/projects/abc-1/stream")).toBe(true);
    expect(isAllowed("GET", "/v1/files/screens/t1/1.jpg")).toBe(true);
  });

  it("refuses anything else", () => {
    expect(isAllowed("GET", "/v1/organizer/batches")).toBe(false);
    expect(isAllowed("DELETE", "/v1/projects/abc")).toBe(false);
    expect(isAllowed("GET", "/v1/files/uploads/resume.pdf")).toBe(false);
    expect(isAllowed("GET", "/v1/files/screens/../uploads/x")).toBe(false);
    expect(isAllowed("POST", "/v1/tests/running")).toBe(false);
  });
});

describe("passing a call on", () => {
  const deps = (answer: Response | Error) => ({
    baseUrl: "http://api:8080",
    fetch: vi.fn(async () => {
      if (answer instanceof Error) throw answer;
      return answer;
    }),
  });

  it("sends the call to the API with its query and passes the answer back", async () => {
    const d = deps(Response.json({ ok: true }, { status: 201 }));
    const request = new Request("http://web/api/v1/hackathon/batches", {
      method: "POST",
      headers: { "content-type": "application/json", cookie: "x=1" },
      body: JSON.stringify({ projects: [] }),
    });
    const response = await proxy(request, "/v1/hackathon/batches", "?a=1", d);
    expect(response.status).toBe(201);
    expect(await response.json()).toEqual({ ok: true });
    const [url, init] = d.fetch.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("http://api:8080/v1/hackathon/batches?a=1");
    expect((init.headers as Headers).get("content-type")).toBe("application/json");
    expect((init.headers as Headers).get("cookie")).toBeNull();
  });

  it("refuses unknown paths before calling the API", async () => {
    const d = deps(Response.json({}));
    const response = await proxy(new Request("http://web/x"), "/v1/admin", "", d);
    expect(response.status).toBe(404);
    expect(d.fetch).not.toHaveBeenCalled();
  });

  it("refuses a body over the limit", async () => {
    const d = deps(Response.json({}));
    const request = new Request("http://web/api/v1/recruiter/batches", {
      method: "POST",
      body: new Uint8Array(MAX_BODY_BYTES + 1),
    });
    expect((await proxy(request, "/v1/recruiter/batches", "", d)).status).toBe(413);
  });

  it("keeps a live stream unbuffered", async () => {
    const stream = new Response("data: {}\n\n", { headers: { "content-type": "text/event-stream" } });
    const response = await proxy(new Request("http://web/s"), "/v1/projects/p1/stream", "", deps(stream));
    expect(response.headers.get("content-type")).toBe("text/event-stream");
    expect(response.headers.get("x-accel-buffering")).toBe("no");
  });

  it("says plainly when the API cannot be reached", async () => {
    const response = await proxy(new Request("http://web/r"), "/v1/tests/running", "", deps(new Error("down")));
    expect(response.status).toBe(503);
    expect(await response.json()).toEqual({ error: "Cannot reach the TalNex server." });
  });
});
