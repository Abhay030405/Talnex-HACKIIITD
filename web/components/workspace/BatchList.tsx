import Link from "next/link";

import { ArrowIcon, PlusIcon } from "@/components/ui/Icons";
import { PageHeader } from "@/components/ui/PageHeader";
import { StatTile } from "@/components/ui/StatTile";
import { formatDate, readApi } from "@/lib/server-api";
import { homePath, newPath, type BatchSummary, type Side } from "@/lib/types";
import { batchState } from "@/lib/workspace";

const WORDS: Record<Side, { title: string; lead: string; item: string; items: string; add: string; empty: string }> = {
  recruiter: {
    title: "Candidates",
    lead: "Every check shows its proof.",
    item: "Resume",
    items: "resumes",
    add: "New check",
    empty: "No checks yet. Upload a resume to test the projects on it.",
  },
  hackathon: {
    title: "Events",
    lead: "Check every submission before judging starts.",
    item: "Event",
    items: "events",
    add: "New event",
    empty: "No events yet. Paste your teams' project links to start checking them.",
  },
};

/** A side's home: numbers at the top, then every upload (recruiter) or pasted list (hackathon), newest first. */
export async function BatchList({ side }: { side: Side }) {
  const words = WORDS[side];
  const { data, problem } = await readApi<BatchSummary[]>(`/v1/${side}/batches`, `your ${words.items}`);
  const batches = data ?? [];
  const sum = (key: "projects" | "tested" | "testing" | "stopped") => batches.reduce((n, b) => n + b[key], 0);

  return (
    <div className="stack">
      <PageHeader
        title={words.title}
        lead={words.lead}
        actions={
          <Link href={newPath(side)} className="button button--primary">
            <PlusIcon size={16} />
            {words.add}
          </Link>
        }
      />

      {problem ? (
        <p className="form-error" role="alert">
          {problem}
        </p>
      ) : (
        <>
          <div className="stats">
            <StatTile label={words.item === "Resume" ? "Resumes" : "Events"} value={batches.length} hint="Uploaded or pasted" />
            <StatTile label="Projects" value={sum("projects")} hint="One box each" />
            <StatTile label="Tested" value={sum("tested")} hint="Verdicts ready" />
            <StatTile label="Testing now" value={sum("testing")} hint="One at a time" highlight={sum("testing") > 0} />
          </div>

          <section className="panel" aria-labelledby="all-batches">
            <div className="panel__head">
              <h2 className="panel__title" id="all-batches">
                All {words.items}
              </h2>
              <span className="meta">{batches.length} total</span>
            </div>
            {batches.length === 0 ? (
              <div className="panel__empty">
                <p>{words.empty}</p>
                <Link href={newPath(side)} className="button button--soft">
                  <PlusIcon size={16} />
                  {words.add}
                </Link>
              </div>
            ) : (
              <div className="table__wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">{words.item}</th>
                      <th scope="col">Projects</th>
                      <th scope="col">Status</th>
                      <th scope="col">Added</th>
                      <th scope="col">
                        <span className="sr-only">Open</span>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {batches.map((batch) => {
                      const state = batchState(batch);
                      const href = `${homePath(side)}/${batch.id}`;
                      return (
                        <tr key={batch.id}>
                          <td>
                            <Link href={href} className="table__link">
                              {batch.label}
                            </Link>
                          </td>
                          <td>{batch.projects}</td>
                          <td>
                            <span className={`badge badge--${state.tone}`}>{state.text}</span>
                          </td>
                          <td>{formatDate(batch.created_at)}</td>
                          <td className="table__end">
                            <Link href={href} className="table__open" aria-label={`Open ${batch.label}`}>
                              <ArrowIcon size={16} />
                            </Link>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
