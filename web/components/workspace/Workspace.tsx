"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import { BackIcon, PlusIcon } from "@/components/ui/Icons";
import { ChatPane } from "@/components/workspace/ChatPane";
import { IntakeForm } from "@/components/workspace/IntakeForm";
import { LiveScreen } from "@/components/workspace/LiveScreen";
import { ProjectBox } from "@/components/workspace/ProjectBox";
import { homePath, newPath, type Batch, type RunningTest, type Side } from "@/lib/types";
import { API, errorText } from "@/lib/workspace";

const RUNNING_POLL_MS = 2000;

class LoadError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API}${path}`, { cache: "no-store" });
  if (!response.ok) throw new LoadError(await errorText(response), response.status);
  return (await response.json()) as T;
}

/**
 * The two-pane screen. Without `batchId` it is a new check: the input form on the right. With one, it opens that
 * upload (recruiter) or list (hackathon): one box per project on the right, each with a Test button, and the chosen
 * project's chat on the left, where its test shows live. Only one project is tested at a time, across the whole site.
 */
export function Workspace({ side, batchId, startLines }: { side: Side; batchId?: string; startLines?: string }) {
  const router = useRouter();
  const [batch, setBatch] = useState<Batch | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [running, setRunning] = useState<RunningTest | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [missing, setMissing] = useState(false);
  const lastRunning = useRef<string | null>(null);

  const openBatch = useCallback(async (id: string) => {
    try {
      const found = await getJson<Batch>(`/batches/${id}`);
      setBatch(found);
      setSelected((current) =>
        current && found.projects.some((p) => p.id === current) ? current : (found.projects[0]?.id ?? null),
      );
    } catch (e) {
      if (e instanceof LoadError && e.status === 404) setMissing(true);
      else setProblem((e as Error).message);
    }
  }, []);

  useEffect(() => {
    if (batchId) void openBatch(batchId);
  }, [batchId, openBatch]);

  // Which test runs now. When one ends, the open batch is read again so its box shows the result.
  useEffect(() => {
    let stop = false;
    const tick = async () => {
      try {
        const now = await getJson<RunningTest | null>("/tests/running");
        if (stop) return;
        setRunning(now);
        const id = now?.id ?? null;
        if (lastRunning.current && lastRunning.current !== id && batchId) void openBatch(batchId);
        lastRunning.current = id;
      } catch {
        // the next tick tries again
      }
    };
    void tick();
    const timer = setInterval(tick, RUNNING_POLL_MS);
    return () => {
      stop = true;
      clearInterval(timer);
    };
  }, [batchId, openBatch]);

  async function startTest(projectId: string) {
    setProblem(null);
    setSelected(projectId);
    const response = await fetch(`${API}/projects/${projectId}/test`, { method: "POST" });
    if (!response.ok) {
      setProblem(await errorText(response));
      return;
    }
    if (batchId) await openBatch(batchId);
    try {
      setRunning(await getJson<RunningTest | null>("/tests/running"));
    } catch {
      // the poll catches up
    }
  }

  const project = batch?.projects.find((p) => p.id === selected) ?? null;
  const backLabel = side === "recruiter" ? "All candidates" : "All events";
  const title = batchId
    ? (batch?.label ?? (missing ? "Not found" : "Loading…"))
    : side === "recruiter"
      ? "New recruiter check"
      : "New event";

  return (
    <div className="ws">
      <section className="ws__chat" aria-label="Chat">
        <ChatPane project={project} testing={running?.project_id === project?.id} />
      </section>

      <section className="ws__work" aria-label="Projects">
        <div className="ws__bar">
          <div className="stack stack--tight">
            <Link href={homePath(side)} className="back-link">
              <BackIcon />
              {backLabel}
            </Link>
            <h1 className="ws__title">{title}</h1>
          </div>
          {batchId && (
            <Link href={newPath(side)} className="button button--ghost button--sm">
              <PlusIcon size={14} />
              {side === "recruiter" ? "New check" : "New event"}
            </Link>
          )}
        </div>

        {missing && (
          <p className="ws__note" role="status">
            {side === "recruiter" ? "This upload" : "This list"} doesn&apos;t exist. It may have been removed, or the
            link is wrong. Go back to {backLabel.toLowerCase()} to pick another.
          </p>
        )}
        {problem && (
          <p className="form-error" role="alert">
            {problem}
          </p>
        )}

        {!batchId && (
          <div className="panel ws__intake">
            <h2 className="panel__title">{side === "recruiter" ? "Upload a resume" : "Paste project links"}</h2>
            <IntakeForm side={side} startLines={startLines} onDone={(id) => router.push(`${homePath(side)}/${id}`)} />
          </div>
        )}

        {running && <LiveScreen running={running} />}

        {batch && (
          <ul className="ws__boxes">
            {batch.projects.map((p) => (
              <li key={p.id}>
                <ProjectBox
                  project={p}
                  chosen={p.id === selected}
                  testing={running?.project_id === p.id}
                  locked={running !== null}
                  onChoose={() => setSelected(p.id)}
                  onTest={() => void startTest(p.id)}
                />
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
