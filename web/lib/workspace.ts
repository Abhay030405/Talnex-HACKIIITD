// Plain helpers for the workspace: reading pasted links, words for verdicts and statuses, and file links.
import type { BatchSummary, ChatMessage, Project, ProjectStatus, Verdict } from "@/lib/types";

/** The website's own address for the API (app/api/v1/[...path]/route.ts passes it on). */
export const API = "/api/v1";

export const MAX_PASTED = 50;

export interface PastedProject {
  name: string;
  live_url: string;
  description: string;
}

/**
 * One project per line: `link`, `name | link` or `name | link | what it should do`.
 * Empty lines are skipped. A line without a link is an error, named by its line number.
 */
export function parsePasted(text: string): { projects: PastedProject[]; errors: string[] } {
  const projects: PastedProject[] = [];
  const errors: string[] = [];
  text.split(/\r?\n/).forEach((raw, index) => {
    const line = raw.trim();
    if (!line) return;
    const parts = line.split("|").map((p) => p.trim());
    const linkAt = parts.findIndex(looksLikeLink);
    if (linkAt < 0) {
      errors.push(`Line ${index + 1} has no link.`);
      return;
    }
    const name = parts.slice(0, linkAt).join(" ").trim();
    const description = parts.slice(linkAt + 1).join(" | ").trim();
    projects.push({ name, live_url: parts[linkAt], description });
  });
  if (projects.length > MAX_PASTED) errors.push(`Add at most ${MAX_PASTED} projects at a time.`);
  return { projects, errors };
}

function looksLikeLink(value: string): boolean {
  return /^(https?:\/\/)?[^\s/|]+\.[^\s|]{2,}$/i.test(value);
}

export const VERDICT_WORDS: Record<Verdict, string> = {
  works: "Works",
  partly_works: "Partly works",
  broken: "Doesn't work",
  could_not_test: "Could not test",
};

export const VERDICT_TONE: Record<Verdict, "works" | "partly" | "broken" | "untested"> = {
  works: "works",
  partly_works: "partly",
  broken: "broken",
  could_not_test: "untested",
};

export const STATUS_WORDS: Record<ProjectStatus, string> = {
  new: "Not tested",
  testing: "Testing now",
  done: "Tested",
  failed: "Test stopped",
};

/** How many claims got each verdict, in a fixed order, for the box's small tally. */
export function tally(project: Project): { verdict: Verdict; count: number }[] {
  const order: Verdict[] = ["works", "partly_works", "broken", "could_not_test"];
  return order
    .map((verdict) => ({ verdict, count: project.claims.filter((c) => c.verdict === verdict).length }))
    .filter((t) => t.count > 0);
}

/** The address of a stored screenshot, through the website. */
export function fileUrl(key: string): string {
  return `${API}/files/${key.split("/").map(encodeURIComponent).join("/")}`;
}

/** The screenshot a chat line carries, if any. */
export function messageShot(message: ChatMessage): string | null {
  const key = message.data?.proof_key;
  return typeof key === "string" && key ? key : null;
}

/** Adds newly arrived chat lines, keeping order and dropping any already shown. */
export function mergeMessages(shown: ChatMessage[], arrived: ChatMessage[]): ChatMessage[] {
  if (!arrived.length) return shown;
  const seen = new Set(shown.map((m) => m.id));
  const fresh = arrived.filter((m) => !seen.has(m.id));
  if (!fresh.length) return shown;
  return [...shown, ...fresh].sort((a, b) => a.id - b.id);
}

/** Words from an API error answer, or a plain fallback. */
export async function errorText(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as { error?: unknown };
    if (typeof data.error === "string" && data.error) return data.error;
  } catch {
    // not JSON
  }
  if (response.status === 409) return "Another project is being tested. Only one test runs at a time.";
  if (response.status >= 500) return "The TalNex server had a problem. Try again.";
  return "That did not work. Try again.";
}

/** Where an upload or list stands, in words, with the badge tone that shows it. */
export function batchState(batch: BatchSummary): { text: string; tone: "success" | "warning" | "neutral" } {
  if (batch.testing > 0) return { text: "Testing now", tone: "warning" };
  if (batch.projects > 0 && batch.tested === batch.projects) return { text: "All tested", tone: "success" };
  if (batch.tested > 0) return { text: `${batch.tested} of ${batch.projects} tested`, tone: "neutral" };
  if (batch.stopped > 0) return { text: `${batch.stopped} test${batch.stopped === 1 ? "" : "s"} stopped`, tone: "warning" };
  return { text: "Not tested yet", tone: "neutral" };
}
