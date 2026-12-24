"use client";

import { useState } from "react";

import type { Side } from "@/lib/types";
import { API, MAX_PASTED, errorText, parsePasted } from "@/lib/workspace";

const MAX_RESUME_BYTES = 5 * 1024 * 1024;

/** Recruiter: a resume PDF. Hackathon: one project per line. Either way, each project becomes a box. */
export function IntakeForm({ side, onDone, startLines = "" }: {
  side: Side;
  onDone: (batchId: string) => void;
  startLines?: string;
}) {
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [label, setLabel] = useState("");
  const [lines, setLines] = useState(startLines);

  async function send(request: RequestInit, path: string) {
    setBusy(true);
    setProblem(null);
    try {
      const response = await fetch(`${API}${path}`, { method: "POST", ...request });
      if (!response.ok) {
        setProblem(await errorText(response));
        return;
      }
      const { batch_id } = (await response.json()) as { batch_id: string };
      onDone(batch_id);
    } catch {
      setProblem("Cannot reach the TalNex server.");
    } finally {
      setBusy(false);
    }
  }

  function uploadResume(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const file = new FormData(event.currentTarget).get("resume");
    if (!(file instanceof File) || !file.size) return setProblem("Choose a resume PDF first.");
    if (file.size > MAX_RESUME_BYTES) return setProblem("The resume is larger than 5 MB.");
    const form = new FormData();
    form.append("resume", file);
    void send({ body: form }, "/recruiter/batches");
  }

  function pasteLinks(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const { projects, errors } = parsePasted(lines);
    if (errors.length) return setProblem(errors.join(" "));
    if (!projects.length) return setProblem("Add at least one project link.");
    void send(
      { headers: { "Content-Type": "application/json" }, body: JSON.stringify({ label, projects }) },
      "/hackathon/batches",
    );
  }

  if (side === "recruiter") {
    return (
      <form className="stack" onSubmit={uploadResume}>
        <div className="field">
          <label className="field__label" htmlFor="resume">
            Resume (PDF, up to 5 MB)
          </label>
          <input id="resume" name="resume" type="file" accept="application/pdf,.pdf" className="input input--file" required />
          <p className="field__hint">
            TalNex reads the projects and their links. The file itself is not kept.
          </p>
        </div>
        {problem && (
          <p className="form-error" role="alert">
            {problem}
          </p>
        )}
        <button type="submit" className="button button--primary" disabled={busy}>
          {busy ? "Reading the resume…" : "Find the projects"}
        </button>
      </form>
    );
  }

  return (
    <form className="stack" onSubmit={pasteLinks}>
      <div className="field">
        <label className="field__label" htmlFor="batch-label">
          Name of this list (optional)
        </label>
        <input
          id="batch-label"
          className="input"
          maxLength={120}
          placeholder="Spring hackathon"
          value={label}
          onChange={(e) => setLabel(e.target.value)}
        />
      </div>
      <div className="field">
        <label className="field__label" htmlFor="links">
          Projects, one per line (up to {MAX_PASTED})
        </label>
        <textarea
          id="links"
          className="input textarea"
          rows={7}
          required
          placeholder={"Team Falcon | https://falcon.example.com | Users can add and search tasks\nhttps://another-team.example.com"}
          value={lines}
          onChange={(e) => setLines(e.target.value)}
        />
        <p className="field__hint">
          Write <code>name | link | what it should do</code>, or only the link. Without a description, TalNex reads the
          claims from the live site.
        </p>
      </div>
      {problem && (
        <p className="form-error" role="alert">
          {problem}
        </p>
      )}
      <button type="submit" className="button button--primary" disabled={busy}>
        {busy ? "Adding…" : "Add the projects"}
      </button>
    </form>
  );
}
