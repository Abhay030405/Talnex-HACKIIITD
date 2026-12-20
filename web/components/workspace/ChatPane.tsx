"use client";

import { Bot, Send, User } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { VerdictBadge } from "@/components/ui/VerdictBadge";
import type { ChatMessage, Project, Verdict } from "@/lib/types";
import { API, VERDICT_TONE, errorText, fileUrl, mergeMessages, messageShot } from "@/lib/workspace";

const LABELS: Partial<Record<ChatMessage["kind"], string>> = {
  claim: "Claim",
  step: "Step",
  check: "Second check",
  summary: "Result",
  error: "Note",
};

/** The chosen project's chat: its test, step by step as it happens, then questions about it and their answers. */
export function ChatPane({ project, testing }: { project: Project | null; testing: boolean }) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const end = useRef<HTMLDivElement>(null);
  const projectId = project?.id ?? null;

  // The live stream sends every saved line, then each new one as it is written.
  useEffect(() => {
    setMessages([]);
    setProblem(null);
    if (!projectId) return;
    const source = new EventSource(`${API}/projects/${projectId}/stream`);
    source.addEventListener("message", (event) => {
      try {
        const message = JSON.parse((event as MessageEvent<string>).data) as ChatMessage;
        setMessages((shown) => mergeMessages(shown, [message]));
      } catch {
        // a broken line is skipped; the next ones still come
      }
    });
    return () => source.close();
  }, [projectId]);

  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [messages.length, asking]);

  async function ask(event: React.FormEvent) {
    event.preventDefault();
    const text = question.trim();
    if (!text || !projectId || asking) return;
    setAsking(true);
    setProblem(null);
    try {
      const response = await fetch(`${API}/projects/${projectId}/messages`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      if (!response.ok) setProblem(await errorText(response));
      else setQuestion("");
    } catch {
      setProblem("Cannot reach the TalNex server.");
    } finally {
      setAsking(false);
    }
  }

  if (!project) {
    return (
      <div className="chat-pane chat-pane--empty">
        <Bot size={28} aria-hidden="true" />
        <p className="chat-pane__hint">Pick a project on the right. Its test shows here step by step, and you can ask about it.</p>
      </div>
    );
  }

  return (
    <div className="chat-pane">
      <header className="chat-pane__head">
        <span className="chat-pane__title">{project.name}</span>
        {testing && <VerdictBadge kind="testing">Testing now</VerdictBadge>}
      </header>

      <div className="chat-pane__thread" aria-live="polite">
        {messages.length === 0 && (
          <p className="chat-pane__hint">
            {project.status === "new" ? "Press Test on this project to start. Each step will show here." : "Loading…"}
          </p>
        )}
        {messages.map((m) => (
          <Line key={m.id} message={m} />
        ))}
        {asking && <p className="chat-line chat-line--assistant chat-line--waiting">Thinking…</p>}
        <div ref={end} />
      </div>

      {problem && (
        <p className="form-error" role="alert">
          {problem}
        </p>
      )}

      <form className="chat-pane__compose" onSubmit={ask}>
        <label className="sr-only" htmlFor="chat-question">
          Ask about {project.name}
        </label>
        <textarea
          id="chat-question"
          className="input chat-pane__input"
          rows={2}
          maxLength={1000}
          placeholder={`Ask about ${project.name}…`}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              e.currentTarget.form?.requestSubmit();
            }
          }}
        />
        <button type="submit" className="button button--primary chat-pane__send" disabled={asking || !question.trim()}>
          <Send size={16} aria-hidden="true" />
          <span className="sr-only">Send</span>
        </button>
      </form>
    </div>
  );
}

function Line({ message }: { message: ChatMessage }) {
  if (message.role === "user") {
    return (
      <div className="chat-line chat-line--user">
        <User size={14} aria-hidden="true" />
        <p className="chat-line__text">{message.text}</p>
      </div>
    );
  }
  if (message.role === "assistant") {
    return (
      <div className="chat-line chat-line--assistant">
        <p className="chat-line__text">{message.text}</p>
      </div>
    );
  }
  const shot = messageShot(message);
  const verdict = message.data?.verdict as Verdict | undefined;
  const label = LABELS[message.kind];
  return (
    <div className={`chat-line chat-line--agent chat-line--${message.kind}`}>
      {verdict && VERDICT_TONE[verdict] ? (
        <VerdictBadge kind={VERDICT_TONE[verdict]} />
      ) : (
        label && <span className="chat-line__label">{label}</span>
      )}
      <p className="chat-line__text">{verdict ? message.text.replace(/^[^:]+:\s*/, "") : message.text}</p>
      {typeof message.data?.observed === "string" && message.data.observed && (
        <p className="chat-line__seen">Saw: {message.data.observed}</p>
      )}
      {shot && (
        <a href={fileUrl(shot)} target="_blank" rel="noreferrer" className="chat-line__shot">
          {/* eslint-disable-next-line @next/next/no-img-element -- a stored screenshot, served through the API */}
          <img src={fileUrl(shot)} alt={`Screenshot: ${message.text}`} loading="lazy" />
        </a>
      )}
    </div>
  );
}
