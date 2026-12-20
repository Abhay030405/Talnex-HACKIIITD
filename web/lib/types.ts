// The shapes the TalNex API sends (api/talnex_ai/app/main.py), and the two sides of the website.

export type Side = "recruiter" | "hackathon";

export const SIDES: readonly Side[] = ["recruiter", "hackathon"];

export function isSide(value: unknown): value is Side {
  return value === "recruiter" || value === "hackathon";
}

/** The workspace page of a side. */
export function homePath(side: Side): string {
  return `/${side}`;
}

export const SIDE_NAMES: Record<Side, string> = { recruiter: "Recruiter", hackathon: "Hackathon" };

/** The page where a side starts a new check: the two-pane screen with the input form. */
export function newPath(side: Side): string {
  return `/new/${side}`;
}

/** Which side of the website a page belongs to, from its address, or null for a public page. */
export function sideOfPath(path: string): Side | null {
  for (const side of SIDES) {
    for (const base of [homePath(side), newPath(side)]) {
      if (path === base || path.startsWith(`${base}/`)) return side;
    }
  }
  return null;
}

/** One upload (recruiter) or one list of pasted links (hackathon). */
export interface BatchSummary {
  id: string;
  label: string;
  created_at: string;
  projects: number;
  /** Projects with a finished test, being tested now, and whose last test stopped. */
  tested: number;
  testing: number;
  stopped: number;
}

export type Verdict = "works" | "partly_works" | "broken" | "could_not_test";

export interface ClaimView {
  id: string;
  text: string;
  claim_group: string;
  importance: number;
  testable: boolean;
  untestable_reason: string | null;
  verdict: Verdict | null;
  confidence: string | null;
  reason: string | null;
  proof_keys: string[];
}

export type ProjectStatus = "new" | "testing" | "done" | "failed";

/** One project box. */
export interface Project {
  id: string;
  batch_id: string;
  name: string;
  live_url: string | null;
  repo_url: string | null;
  description: string;
  status: ProjectStatus;
  summary: string | null;
  claims: ClaimView[];
}

export interface Batch {
  id: string;
  side: Side;
  label: string;
  created_at: string;
  projects: Project[];
}

/** The one test running now, across the whole site. */
export interface RunningTest {
  id: string;
  project_id: string;
  project_name: string;
  side: Side;
  live_key: string | null;
  started_at: string;
}

export type MessageKind = "text" | "claim" | "step" | "check" | "verdict" | "summary" | "error";

/** One line of a project's chat: the agent's steps, and the reviewer's questions and their answers. */
export interface ChatMessage {
  id: number;
  test_id: string | null;
  role: "agent" | "user" | "assistant";
  kind: MessageKind;
  text: string;
  data: Record<string, unknown>;
  created_at: string;
}
