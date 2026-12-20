"""The TalNex API (FastAPI). The website's server calls it; there is no sign-in.

  GET  /healthz                            alive?
  GET  /v1/{side}/batches                  the uploads (recruiter) or link lists (hackathon), newest first
  POST /v1/recruiter/batches               a resume PDF in (form field "resume") -> one box per project
  POST /v1/hackathon/batches               pasted projects in (JSON) -> one box per project
  GET  /v1/batches/{id}                    one batch with its project boxes, claims and verdicts
  GET  /v1/projects/{id}                   one project box
  POST /v1/projects/{id}/test              test the project (409 while another test runs)
  GET  /v1/tests/running                   the test running now, or null
  GET  /v1/projects/{id}/messages          the chat so far (after=<id> for newer ones)
  GET  /v1/projects/{id}/stream            the chat as a live stream (Server-Sent Events)
  POST /v1/projects/{id}/messages          ask a question about the project
  GET  /v1/files/{key}                     a screenshot or live-screen frame

Run with: uvicorn talnex_ai.app.main:app --host 0.0.0.0 --port 8000
"""
from __future__ import annotations

import asyncio
import json
import logging
import uuid
from contextlib import asynccontextmanager
from typing import Any, Optional

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, Field

from talnex_ai.app import chat, check, intake, store
from talnex_ai.app.services import Services

log = logging.getLogger("talnex.api")

STREAM_POLL_SECONDS = 0.7
STREAM_KEEPALIVE_SECONDS = 15
FILE_PREFIXES = ("screens/", "live/")  # the only stored files the API hands out


class PastedProjectIn(BaseModel):
    name: str = Field(default="", max_length=120)
    live_url: str = Field(max_length=500)
    description: str = Field(default="", max_length=intake.MAX_DESCRIPTION)


class HackathonBatchIn(BaseModel):
    label: str = Field(default="", max_length=120)
    projects: list[PastedProjectIn] = Field(max_length=intake.MAX_LINKS)


class QuestionIn(BaseModel):
    text: str = Field(max_length=chat.MAX_QUESTION)


def _message(m: store.Message) -> dict[str, Any]:
    return {"id": m.id, "test_id": m.test_id, "role": m.role, "kind": m.kind, "text": m.text, "data": m.data,
            "created_at": m.created_at.isoformat()}


def _uuid(value: str, what: str) -> str:
    try:
        return str(uuid.UUID(value))
    except ValueError:
        raise HTTPException(404, f"{what} not found") from None


def create_app(services: Optional[Services] = None) -> FastAPI:
    """The app. Tests pass ready-made services; otherwise they are built from the settings when the app starts."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        pool = None
        if services is None:
            from talnex_ai import settings as settings_module
            from talnex_ai.app.services import build_services
            from talnex_ai.db import open_pool
            from talnex_ai.db.migrate import migrate

            cfg = settings_module.load()
            pool = open_pool(cfg.database_url)
            migrate(pool)
            app.state.sv = build_services(pool, cfg)
        else:
            app.state.sv = services
        stopped = store.stop_abandoned_tests(app.state.sv.pool)
        if stopped:
            log.warning("stopped %d test(s) left running by an earlier process", stopped)
        yield
        if pool is not None:
            pool.close()

    app = FastAPI(title="TalNex API", lifespan=lifespan)

    def sv(request: Request) -> Services:
        return request.app.state.sv

    def side_of(side: str) -> str:
        if side not in store.SIDES:
            raise HTTPException(404, "unknown side")
        return side

    def project_or_404(request: Request, project_id: str) -> store.ProjectView:
        project = store.get_project(sv(request).pool, _uuid(project_id, "project"))
        if project is None:
            raise HTTPException(404, "project not found")
        return project

    @app.exception_handler(HTTPException)
    async def plain_error(_request: Request, exc: HTTPException):
        return JSONResponse({"error": str(exc.detail)}, status_code=exc.status_code)

    @app.exception_handler(Exception)
    async def unexpected_error(_request: Request, exc: Exception):
        log.exception("unexpected error", exc_info=exc)
        return JSONResponse({"error": "Something went wrong on the TalNex server. Try again."}, status_code=500)

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    @app.get("/v1/{side}/batches")
    def list_batches(request: Request, side: str):
        return store.list_batches(sv(request).pool, side_of(side))

    @app.post("/v1/recruiter/batches", status_code=201)
    def upload_resume(request: Request, resume: UploadFile = File(...)):
        data = resume.file.read(intake.MAX_RESUME_BYTES + 1)
        try:
            batch_id = intake.from_resume(sv(request), resume.filename or "resume.pdf", data)
        except intake.IntakeError as err:
            raise HTTPException(400, str(err)) from None
        return {"batch_id": batch_id}

    @app.post("/v1/hackathon/batches", status_code=201)
    def paste_links(request: Request, body: HackathonBatchIn):
        items = [intake.PastedProject(p.name, p.live_url, p.description) for p in body.projects]
        try:
            batch_id = intake.from_links(sv(request), body.label, items)
        except intake.IntakeError as err:
            raise HTTPException(400, str(err)) from None
        return {"batch_id": batch_id}

    @app.get("/v1/batches/{batch_id}")
    def get_batch(request: Request, batch_id: str):
        pool = sv(request).pool
        batch_id = _uuid(batch_id, "batch")
        side = store.batch_side(pool, batch_id)
        if side is None:
            raise HTTPException(404, "batch not found")
        return {"id": batch_id, "side": side, "projects": store.batch_projects(pool, batch_id)}

    @app.get("/v1/projects/{project_id}")
    def get_project(request: Request, project_id: str):
        return project_or_404(request, project_id)

    @app.post("/v1/projects/{project_id}/test", status_code=202)
    def test_project(request: Request, project_id: str):
        project = project_or_404(request, project_id)
        try:
            test_id = check.start(sv(request), project.id)
        except store.Busy as err:
            raise HTTPException(409, str(err)) from None
        return {"test_id": test_id}

    @app.get("/v1/tests/running")
    def running(request: Request):
        return store.running_test(sv(request).pool)

    @app.get("/v1/projects/{project_id}/messages")
    def messages(request: Request, project_id: str, after: int = Query(0, ge=0)):
        project = project_or_404(request, project_id)
        return [_message(m) for m in store.messages_after(sv(request).pool, project.id, after)]

    @app.post("/v1/projects/{project_id}/messages")
    def ask(request: Request, project_id: str, body: QuestionIn):
        project = project_or_404(request, project_id)
        try:
            text = chat.answer(sv(request), project.id, body.text)
        except chat.ChatError as err:
            raise HTTPException(400, str(err)) from None
        return {"answer": text}

    @app.get("/v1/projects/{project_id}/stream")
    async def stream(request: Request, project_id: str, after: int = Query(0, ge=0)):
        project = project_or_404(request, project_id)
        pool = sv(request).pool
        resume_from = request.headers.get("last-event-id", "")
        if resume_from.isdigit():  # a browser that reconnects carries on where it stopped
            after = max(after, int(resume_from))

        async def events():
            last, quiet = after, 0.0
            yield "retry: 2000\n\n"
            while not await request.is_disconnected():
                new = await asyncio.to_thread(store.messages_after, pool, project.id, last)
                for m in new:
                    last = m.id
                    yield f"id: {m.id}\nevent: message\ndata: {json.dumps(_message(m))}\n\n"
                quiet = 0.0 if new else quiet + STREAM_POLL_SECONDS
                if quiet >= STREAM_KEEPALIVE_SECONDS:
                    quiet = 0.0
                    yield ": keep-alive\n\n"
                await asyncio.sleep(STREAM_POLL_SECONDS)

        return StreamingResponse(events(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"})

    @app.get("/v1/files/{key:path}")
    def file(request: Request, key: str):
        if not key.startswith(FILE_PREFIXES) or ".." in key:
            raise HTTPException(404, "file not found")
        try:
            data = sv(request).files.get_bytes(key)
        except Exception:
            raise HTTPException(404, "file not found") from None
        return Response(data, media_type="image/jpeg", headers={"Cache-Control": "no-store"})

    return app


def _make_default_app() -> FastAPI:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    return create_app()


app = _make_default_app()
