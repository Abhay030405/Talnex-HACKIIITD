import { describe, expect, it } from "vitest";

import type { ChatMessage, Project } from "@/lib/types";
import { MAX_PASTED, batchState, errorText, fileUrl, mergeMessages, messageShot, parsePasted, tally } from "@/lib/workspace";

describe("pasted projects", () => {
  it("reads a link, a name and link, or a name, link and description per line", () => {
    const { projects, errors } = parsePasted(
      "https://a.example.com\n\n  Team B | b.example.com  \nTeam C | https://c.example.com/app | adds tasks | and lists",
    );
    expect(errors).toEqual([]);
    expect(projects).toEqual([
      { name: "", live_url: "https://a.example.com", description: "" },
      { name: "Team B", live_url: "b.example.com", description: "" },
      { name: "Team C", live_url: "https://c.example.com/app", description: "adds tasks | and lists" },
    ]);
  });

  it("names each line without a link and refuses too many", () => {
    expect(parsePasted("Team A\nhttps://b.example.com\nTeam C | no link here").errors).toEqual([
      "Line 1 has no link.",
      "Line 3 has no link.",
    ]);
    const many = Array.from({ length: MAX_PASTED + 1 }, (_, i) => `https://p${i}.example.com`).join("\n");
    expect(parsePasted(many).errors).toEqual([`Add at most ${MAX_PASTED} projects at a time.`]);
  });
});

const message = (id: number, data: Record<string, unknown> = {}): ChatMessage => ({
  id,
  test_id: null,
  role: "agent",
  kind: "step",
  text: `line ${id}`,
  data,
  created_at: "2026-12-20T00:00:00Z",
});

describe("chat lines", () => {
  it("adds new lines in order and skips ones already shown", () => {
    const shown = [message(1), message(3)];
    expect(mergeMessages(shown, [message(3), message(2)]).map((m) => m.id)).toEqual([1, 2, 3]);
    expect(mergeMessages(shown, [message(1)])).toBe(shown);
  });

  it("finds a line's screenshot and links it through the website", () => {
    expect(messageShot(message(1, { proof_key: "screens/t1/1.jpg" }))).toBe("screens/t1/1.jpg");
    expect(messageShot(message(1, { proof_key: 5 }))).toBeNull();
    expect(fileUrl("screens/t 1/a.jpg")).toBe("/api/v1/files/screens/t%201/a.jpg");
  });
});

describe("tally", () => {
  it("counts verdicts in a fixed order and leaves out empty ones", () => {
    const claim = (verdict: string | null) => ({ verdict }) as Project["claims"][number];
    const project = { claims: [claim("broken"), claim("works"), claim(null), claim("works")] } as Project;
    expect(tally(project)).toEqual([
      { verdict: "works", count: 2 },
      { verdict: "broken", count: 1 },
    ]);
  });
});

describe("error words", () => {
  it("uses the API's own words, or plain ones by status", async () => {
    expect(await errorText(Response.json({ error: "add at least one project" }, { status: 400 }))).toBe(
      "add at least one project",
    );
    expect(await errorText(new Response("busy", { status: 409 }))).toMatch(/one test runs at a time/);
    expect(await errorText(new Response("", { status: 502 }))).toMatch(/server had a problem/);
  });
});

describe("batch state", () => {
  const batch = (projects: number, tested: number, testing = 0) => ({
    id: "b", label: "x", created_at: "", projects, tested, testing, stopped: 0,
  });

  it("says where an upload stands", () => {
    expect(batchState(batch(3, 1, 1))).toEqual({ text: "Testing now", tone: "warning" });
    expect(batchState(batch(2, 2))).toEqual({ text: "All tested", tone: "success" });
    expect(batchState(batch(3, 1))).toEqual({ text: "1 of 3 tested", tone: "neutral" });
    expect(batchState(batch(3, 0))).toEqual({ text: "Not tested yet", tone: "neutral" });
  });
});

describe("batchState with a stopped test", () => {
  it("says a test stopped instead of 'Not tested yet'", () => {
    const s = batchState({ id: "b", label: "x", created_at: "", projects: 2, tested: 0, testing: 0, stopped: 1 });
    expect(s).toEqual({ text: "1 test stopped", tone: "warning" });
  });
});
