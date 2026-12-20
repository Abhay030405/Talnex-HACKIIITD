"use client";

import { ExternalLink, Play } from "lucide-react";

import { VerdictBadge } from "@/components/ui/VerdictBadge";
import type { Project } from "@/lib/types";
import { STATUS_WORDS, VERDICT_TONE, VERDICT_WORDS, tally } from "@/lib/workspace";

/** One project: its links, where its test stands, and what each claim got. Clicking it opens its chat. */
export function ProjectBox({
  project,
  chosen,
  testing,
  locked,
  onChoose,
  onTest,
}: {
  project: Project;
  chosen: boolean;
  testing: boolean;
  locked: boolean;
  onChoose: () => void;
  onTest: () => void;
}) {
  const status = testing ? "testing" : project.status;
  const canTest = Boolean(project.live_url) && !locked;
  const why = !project.live_url
    ? "This project has no live link to test."
    : locked && !testing
      ? "Another project is being tested. Only one test runs at a time."
      : undefined;

  return (
    <article className={chosen ? "pbox pbox--chosen" : "pbox"}>
      <button type="button" className="pbox__open" onClick={onChoose} aria-pressed={chosen}>
        <span className="pbox__name">{project.name}</span>
        <span className={`pbox__status pbox__status--${status}`}>{STATUS_WORDS[status]}</span>
      </button>

      <div className="pbox__links">
        {project.live_url ? (
          <a href={project.live_url} target="_blank" rel="noreferrer noopener" className="pbox__link">
            <ExternalLink size={14} aria-hidden="true" />
            {project.live_url.replace(/^https?:\/\//, "")}
          </a>
        ) : (
          <span className="pbox__none">No live link</span>
        )}
        {project.repo_url && (
          <a href={project.repo_url} target="_blank" rel="noreferrer noopener" className="pbox__link">
            <ExternalLink size={14} aria-hidden="true" />
            Code
          </a>
        )}
      </div>

      {project.summary && <p className="pbox__summary">{project.summary}</p>}

      {chosen && project.claims.length > 0 && (
        <ul className="pbox__claims">
          {project.claims.map((c) => (
            <li key={c.id} className="pbox__claim">
              {c.verdict ? (
                <VerdictBadge kind={VERDICT_TONE[c.verdict]}>{VERDICT_WORDS[c.verdict]}</VerdictBadge>
              ) : (
                <span className="pbox__pending">Not tested</span>
              )}
              <span className="pbox__claim-text">{c.text}</span>
            </li>
          ))}
        </ul>
      )}

      {!chosen && project.claims.length > 0 && (
        <div className="pbox__tally">
          {tally(project).map((t) => (
            <VerdictBadge key={t.verdict} kind={VERDICT_TONE[t.verdict]}>
              {t.count} {VERDICT_WORDS[t.verdict].toLowerCase()}
            </VerdictBadge>
          ))}
        </div>
      )}

      <div className="pbox__foot">
        <button
          type="button"
          className="button button--primary button--sm"
          onClick={onTest}
          disabled={!canTest}
          title={why}
        >
          <Play size={14} aria-hidden="true" />
          {testing ? "Testing…" : project.status === "new" ? "Test" : "Test again"}
        </button>
        {why && !testing && <span className="pbox__why">{why}</span>}
      </div>
    </article>
  );
}
