import { describe, expect, it } from "vitest";

import config from "@/next.config";
import pkg from "@/package.json";

describe("next config", () => {
  it("builds the standalone server the Dockerfile copies", () => {
    expect(config.output).toBe("standalone");
  });

  it("sends the old addresses to the two sides", async () => {
    const redirects = await config.redirects!();
    expect(redirects.map((r) => [r.source, r.destination])).toEqual([
      ["/login/recruiter", "/recruiter"],
      ["/login/organizer", "/hackathon"],
      ["/organizer", "/hackathon"],
    ]);
  });

  it("does not announce the framework in every answer", () => {
    expect(config.poweredByHeader).toBe(false);
  });
});

describe("package", () => {
  it("pins the framework exactly", () => {
    for (const name of ["next", "react", "react-dom"] as const) {
      expect(pkg.dependencies[name]).toMatch(/^\d/);
    }
  });

  it("has the scripts the team runs", () => {
    expect(Object.keys(pkg.scripts)).toEqual(expect.arrayContaining(["dev", "build", "start", "typecheck", "test"]));
  });
});
