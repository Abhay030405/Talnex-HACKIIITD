import { describe, expect, it } from "vitest";

import { callApi, type ApiDeps } from "@/lib/api";

// Checks the website's API client against a running Go API. Skipped unless it is set:
//   LIVE_API_URL=http://localhost:8080 npm test -- live-api
const baseUrl = process.env.LIVE_API_URL ?? "";
const live = baseUrl ? describe : describe.skip;

live("the real API", () => {
  const deps: ApiDeps = { baseUrl, fetch };

  it("answers both sides without any sign-in", async () => {
    expect(Array.isArray(await callApi("/v1/events", {}, deps))).toBe(true);
    expect(Array.isArray(await callApi("/v1/candidates", {}, deps))).toBe(true);
  });
});
