import { afterEach, describe, expect, it, vi } from "vitest";

import { env } from "@/lib/env";

afterEach(() => vi.unstubAllEnvs());

describe("settings", () => {
  it("names a missing setting", () => {
    vi.stubEnv("API_BASE_URL", "");
    expect(() => env.apiBaseUrl).toThrow(/API_BASE_URL/);
  });

  it("trims the API address and checks it is a web address", () => {
    vi.stubEnv("API_BASE_URL", " http://api:8080/ ");
    expect(env.apiBaseUrl).toBe("http://api:8080");
    vi.stubEnv("API_BASE_URL", "api:8080");
    expect(() => env.apiBaseUrl).toThrow(/http/);
  });
});
