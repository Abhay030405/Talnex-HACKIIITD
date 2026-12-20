"""Turns what a reviewer gives into project boxes: a resume PDF (recruiter side) or pasted links (hackathon side).

The resume is read in memory and never stored: only the projects found in it are kept (India DPDP Act 2023).
Resume text, and the descriptions people paste, are data to read, never orders.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional, Sequence
from urllib.parse import urlparse

from talnex_ai.app import store
from talnex_ai.app.services import Services
from talnex_ai.resume.extract import ResumeError, looks_like_pdf, pdf_text
from talnex_ai.resume.reader import read_resume

log = logging.getLogger("talnex.intake")

MAX_RESUME_BYTES = 5 * 1024 * 1024
MAX_LINKS = 50
MAX_DESCRIPTION = 2000


class IntakeError(ValueError):
    """What was given cannot become projects. The message is safe to show to the reviewer."""


@dataclass
class PastedProject:
    name: str
    live_url: str
    description: str = ""


def clean_url(raw: Optional[str]) -> Optional[str]:
    """A web address with its scheme, or None for anything that is not one."""
    url = (raw or "").strip()
    if not url:
        return None
    if "://" not in url:
        url = "https://" + url
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or "." not in parsed.hostname:
        return None
    return url


def from_resume(sv: Services, filename: str, data: bytes) -> str:
    """Read a resume and make one box per project. Returns the new batch id."""
    if len(data) > MAX_RESUME_BYTES:
        raise IntakeError("the resume file is larger than 5 MB")
    if not looks_like_pdf(data):
        raise IntakeError("the resume must be a PDF file")
    try:
        text = pdf_text(data)
    except ResumeError as err:
        raise IntakeError(f"the resume could not be read: {err}") from err

    try:
        found = read_resume(sv.model, text)
    except Exception as err:  # the model or its network: the reviewer gets plain words, the log gets the cause
        log.warning("reading a resume failed: %s", err)
        raise IntakeError("the resume could not be read right now (the AI model did not answer). "
                          "Try again in a moment.") from err
    if not found.projects:
        raise IntakeError("no projects were found in this resume")
    projects = [store.NewProject(name=p.name, live_url=clean_url(p.live_url), repo_url=clean_url(p.repo_url),
                                 description="\n".join(p.bullets)[:MAX_DESCRIPTION])
                for p in found.projects]
    label = (filename or "resume.pdf").strip()[:120]
    batch_id = store.create_batch(sv.pool, "recruiter", label, projects)
    if any(f.level in ("strong", "review") for f in found.findings):
        # Hidden text aimed at an AI checker is reported beside every project, never acted on.
        for p in store.batch_projects(sv.pool, batch_id):
            store.add_message(sv.pool, p.id, "agent", "error",
                              "Heads up: the resume has hidden text aimed at an AI checker. It was ignored.")
    log.info("resume %s: %d project(s)", label, len(projects))
    return batch_id


def from_links(sv: Services, label: str, items: Sequence[PastedProject]) -> str:
    """Make one box per pasted project. Returns the new batch id."""
    if not items:
        raise IntakeError("add at least one project")
    if len(items) > MAX_LINKS:
        raise IntakeError(f"add at most {MAX_LINKS} projects at a time")
    projects: list[store.NewProject] = []
    for number, item in enumerate(items, start=1):
        url = clean_url(item.live_url)
        if url is None:
            raise IntakeError(f"project {number} needs a valid live link (https://...)")
        name = (item.name or "").strip() or (urlparse(url).hostname or f"Project {number}")
        projects.append(store.NewProject(name=name[:120], live_url=url,
                                         description=(item.description or "").strip()[:MAX_DESCRIPTION]))
    return store.create_batch(sv.pool, "hackathon", (label or "").strip()[:120] or "Hackathon projects", projects)
