"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { ChatPane } from "@/components/workspace/ChatPane";
import { IntakeForm } from "@/components/workspace/IntakeForm";
import { LiveScreen } from "@/components/workspace/LiveScreen";
import { ProjectBox } from "@/components/workspace/ProjectBox";
import type { Batch, BatchSummary, RunningTest, Side } from "@/lib/types";
import { API, errorText } from "@/lib/workspace";

const RUNNING_POLL_MS = 2000;

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API}${path}`, { cache: "no-store" });
  if (!response.ok) throw new Error(await errorText(response));
  return (await response.json()) as T;
}

/**
 * One side's workspace. Right: add a resume or links, then one box per project; click Test on a box to test it.
 * Left: the chosen project's chat, where its test shows live and questions about it are answered.
 * Only one project is tested at a time, across the whole site.
 */
export function Workspace({ side }: { side: Side }) {
  const [batches, setBatches] = useState<BatchSummary[]>([]);
  const [batch, setBatch] = useState<Batch | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [running, setRunning] = useState<RunningTest | null>(null);
  const [adding, setAdding] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [loaded, setLoaded] = useState(false);
  const lastRunning = useRef<string | null>(null);

  const openBatch = useCallback(async (id: string) => {
    try {
      const found = await getJson<Batch>(`/batches/${id}`);
      setBatch(found);
      setSelected((current) =>
        current && found.projects.some((p) => p.id === current) ? current : (found.projects[0]?.id ?? null),
      );
    } catch (e) {
      setProblem((e as Error).message);
    }
  }, []);

  const loadBatches = useCallback(
    async (open?: string) => {
      try {
        const list = await getJson<BatchSummary[]>(`/${side}/batches`);
        setBatches(list);
        const target = open ?? list[0]?.id;
        if (target) await openBatch(target);
        else setAdding(true);
      } catch (e) {
        setProblem((e as Error).message);
      } finally {
        setLoaded(true);
      }
    },
    [side, openBatch],
  );

  useEffect(() => {
    void loadBatches();
  }, [loadBatches]);

  // Which test runs now. When one ends, the open batch is read again so its box shows the result.
  useEffect(() => {
    let stop = false;
    const tick = async () => {
      try {
        const now = await getJson<RunningTest | null>("/tests/running");
        if (stop) return;
        setRunning(now);
        const id = now?.id ?? null;
        if (lastRunning.current && lastRunning.current !== id && batch) void openBatch(batch.id);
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
  }, [batch, openBatch]);

  async function startTest(projectId: string) {
    setProblem(null);
    setSelected(projectId);
    const response = await fetch(`${API}/projects/${projectId}/test`, { method: "POST" });
    if (!response.ok) {
      setProblem(await errorText(response));
      return;
    }
    if (batch) await openBatch(batch.id);
    try {
      setRunning(await getJson<RunningTest | null>("/tests/running"));
    } catch {
      // the poll catches up
    }
  }

  const project = batch?.projects.find((p) => p.id === selected) ?? null;
  const intakeTitle = side === "recruiter" ? "Upload a resume" : "Paste project links";

  return (
    <div className="ws">
      <section className="ws__chat" aria-label="Chat">
        <ChatPane project={project} testing={running?.project_id === project?.id} />
      </section>

      <section className="ws__work" aria-label="Projects">
        <div className="ws__bar">
          <h1 className="ws__title">{side === "recruiter" ? "Resume projects" : "Hackathon projects"}</h1>
          <div className="ws__bar-tools">
            {batches.length > 0 && (
              <label className="ws__picker">
                <span className="sr-only">Choose an earlier {side === "recruiter" ? "resume" : "list"}</span>
                <select
                  className="input ws__select"
                  value={batch?.id ?? ""}
                  onChange={(e) => {
                    setAdding(false);
                    void openBatch(e.target.value);
                  }}
                >
                  {batches.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.label} · {b.projects} {b.projects === 1 ? "project" : "projects"}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <button type="button" className="button button--ghost button--sm" onClick={() => setAdding((a) => !a)}>
              {adding ? "Close" : side === "recruiter" ? "New resume" : "New links"}
            </button>
          </div>
        </div>

        {problem && (
          <p className="form-error" role="alert">
            {problem}
          </p>
        )}

        {adding && (
          <div className="panel ws__intake">
            <h2 className="panel__title">{intakeTitle}</h2>
            <IntakeForm
              side={side}
              onDone={(batchId) => {
                setAdding(false);
                setProblem(null);
                void loadBatches(batchId);
              }}
            />
          </div>
        )}

        {running && <LiveScreen running={running} />}

        {loaded && !adding && !batch && (
          <p className="ws__empty">
            {side === "recruiter"
              ? "Upload a resume to see its projects here."
              : "Paste your projects' links to see them here."}
          </p>
        )}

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
