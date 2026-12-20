import { describe, expect, it } from "vitest";

import { SIDES, homePath, isSide, sideOfPath } from "@/lib/types";

describe("sides", () => {
  it("knows the two sides and where each one lives", () => {
    expect(SIDES).toEqual(["recruiter", "hackathon"]);
    expect(isSide("hackathon")).toBe(true);
    for (const other of ["organizer", "", "Recruiter", undefined, null, 1]) expect(isSide(other)).toBe(false);
    expect(homePath("recruiter")).toBe("/recruiter");
    expect(homePath("hackathon")).toBe("/hackathon");
  });

  it("finds the side from the page address", () => {
    expect(sideOfPath("/recruiter")).toBe("recruiter");
    expect(sideOfPath("/hackathon/x")).toBe("hackathon");
    expect(sideOfPath("/hackathons")).toBeNull();
    expect(sideOfPath("/")).toBeNull();
    expect(sideOfPath("/about")).toBeNull();
  });
});
