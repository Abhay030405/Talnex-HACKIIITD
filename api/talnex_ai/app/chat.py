"""Answers a reviewer's question about one project, from that project's claims, verdicts and test steps."""
from __future__ import annotations

import logging

from talnex_ai.app import store
from talnex_ai.app.services import Services
from talnex_ai.llm.prompts.project_chat import SYSTEM, build_user

log = logging.getLogger("talnex.chat")

MAX_QUESTION = 1000
HISTORY_TURNS = 8      # earlier questions and answers sent with a new question
RECORD_STEPS = 60      # most recent test steps sent as evidence


class ChatError(ValueError):
    """The question cannot be asked. The message is safe to show."""


def _project_text(p: store.ProjectView) -> str:
    lines = [f"Name: {p.name}", f"Live link: {p.live_url or 'none'}"]
    if p.repo_url:
        lines.append(f"Repository: {p.repo_url}")
    if p.description:
        lines.append(f"What it says it does:\n{p.description}")
    return "\n".join(lines)


def _record_text(p: store.ProjectView, steps: list[store.Message]) -> str:
    lines: list[str] = []
    if p.summary:
        lines.append(f"Summary: {p.summary}")
    for c in p.claims:
        verdict = c.verdict or ("not testable" if not c.testable else "not tested yet")
        reason = c.reason or c.untestable_reason or ""
        lines.append(f"- Claim: {c.text} | verdict: {verdict}" + (f" | why: {reason}" if reason else ""))
    for m in steps[-RECORD_STEPS:]:
        observed = (m.data or {}).get("observed")
        lines.append(f"[{m.kind}] {m.text}" + (f" -> saw: {observed}" if observed else ""))
    return "\n".join(lines)


def answer(sv: Services, project_id: str, question: str) -> str:
    """Save the question, answer it, save the answer, and return it."""
    question = (question or "").strip()
    if not question:
        raise ChatError("type a question first")
    if len(question) > MAX_QUESTION:
        raise ChatError(f"keep the question under {MAX_QUESTION} characters")
    project = store.get_project(sv.pool, project_id)
    if project is None:
        raise ChatError("this project no longer exists")

    earlier = store.messages_after(sv.pool, project_id, 0, limit=2000)
    history = [("Reviewer" if m.role == "user" else "TalNex", m.text) for m in earlier if m.role in ("user", "assistant")]
    steps = [m for m in earlier if m.role == "agent"]
    store.add_message(sv.pool, project_id, "user", "text", question)

    user = build_user(_project_text(project), _record_text(project, steps), history[-HISTORY_TURNS * 2:], question)
    try:
        reply = sv.model.chat("chat", [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
                              temperature=0.2)
        text = (reply.text or "").strip() or "I could not form an answer. Please ask again."
    except Exception as err:  # the reviewer sees a plain message, never a raw error
        log.warning("the chat answer failed: %s", err)
        text = "Sorry, I could not answer right now. Please try again in a moment."
    store.add_message(sv.pool, project_id, "assistant", "text", text)
    return text
