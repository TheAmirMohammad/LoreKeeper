from __future__ import annotations

import hmac
import json
import time
from pathlib import Path
from typing import Any, Literal

import structlog
from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import HTMLResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, Field

from . import config, metrics, store
from .service import Engine

log = structlog.get_logger()
STATIC = Path(__file__).parent / "static"


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    version: str | None = Field(None, pattern=r"^\d+\.\d+$", description="Game version, e.g. 1.2")
    system: str | None = Field(None, description="combat, crafting, economy, quests, items, world, patch")
    doc_type: str | None = Field(None, description="design, wiki, table, quest-script, changelog")
    mode: Literal["player", "staff"] = Field("player", description="staff needs X-Admin-Token")


class IngestIn(BaseModel):
    source_type: Literal["markdown", "csv", "quests_json", "changelog"]
    content: str = Field(min_length=1, max_length=2_000_000)
    source_id: str | None = Field(None, description="required for csv: 'table:<name>'")


def _authorized(token: str | None) -> bool:
    expected = config.admin_token()
    return bool(expected) and token is not None and hmac.compare_digest(token, expected)


def create_app(engine: Engine | None = None) -> FastAPI:
    app = FastAPI(
        title="LoreKeeper",
        version="0.1.0",
        description="RAG assistant for game design docs with version-aware retrieval and a SQL tool.",
    )
    state: dict[str, Any] = {}

    def eng() -> Engine:
        if "e" not in state:
            e = engine or Engine(config.db_path())
            state["e"] = e
            metrics.CHUNKS.set(len(e.index.chunks))
        return state["e"]

    @app.middleware("http")
    async def _count(request: Request, call_next):
        resp = await call_next(request)
        route = getattr(request.scope.get("route"), "path", "unmatched")
        metrics.HTTP.labels(route, str(resp.status_code)).inc()
        return resp

    @app.get("/healthz")
    def healthz() -> dict[str, Any]:
        return {"status": "ok", "chunks": len(eng().index.chunks)}

    @app.get("/metrics")
    def prom() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def page() -> str:
        return (STATIC / "chat.html").read_text()

    @app.post("/ask")
    def ask(body: AskIn, x_admin_token: str | None = Header(None)) -> dict[str, Any]:
        staff = body.mode == "staff"
        if staff and not _authorized(x_admin_token):
            raise HTTPException(403, "staff mode requires a valid X-Admin-Token")
        t0 = time.perf_counter()
        res = eng().ask(body.question, body.version, body.system, body.doc_type, staff)
        metrics.ASK_SECONDS.observe(time.perf_counter() - t0)
        metrics.ASK.labels("refused" if res["refused"] else "answered", body.mode).inc()
        if res["tool"]:
            metrics.SQL_TOOL.labels("hit" if not res["refused"] else "empty").inc()
        log.info(
            "ask",
            refused=res["refused"],
            tool=bool(res["tool"]),
            filters=res["filters"],
            ms=round(res["elapsed_ms"], 2),
        )
        return res

    @app.post("/ingest")
    def ingest(body: IngestIn, x_admin_token: str | None = Header(None)) -> dict[str, Any]:
        if not _authorized(x_admin_token):
            raise HTTPException(403, "ingest requires a valid X-Admin-Token (and LOREKEEPER_ADMIN_TOKEN set)")
        try:
            res = eng().ingest(body.source_type, body.content, body.source_id)
        except (ValueError, KeyError) as e:
            raise HTTPException(422, str(e)) from e
        metrics.INGEST.labels(body.source_type).inc()
        metrics.CHUNKS.set(len(eng().index.chunks))
        return res

    @app.get("/sources/{source_id:path}")
    def source(source_id: str, x_admin_token: str | None = Header(None)) -> dict[str, Any]:
        c = eng().conn()
        try:
            s = store.get_source(c, source_id)
        finally:
            c.close()
        staff = _authorized(x_admin_token)
        if s is None or (s["access"] != "public" and not staff):
            raise HTTPException(404, "unknown source")
        if not staff:
            if any(ch["access"] != "public" for ch in s["chunks"]):
                s.pop("content")  # raw text would leak the internal parts (e.g. unreleased changelog entries)
            s["chunks"] = [ch for ch in s["chunks"] if ch["access"] == "public"]
        return s

    @app.get("/evals/latest")
    def evals_latest() -> Any:
        p = config.eval_report()
        if not p.exists():
            raise HTTPException(404, "no eval report yet: run `lorekeeper eval`")
        return json.loads(p.read_text())

    return app
