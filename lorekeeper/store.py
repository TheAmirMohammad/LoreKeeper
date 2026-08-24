"""SQLite store: sources, chunks, and loaded game tables (for the read-only SQL tool)."""

from __future__ import annotations

import json
import re
import sqlite3
import time
from pathlib import Path
from typing import Any

from .chunking import Chunk, parse_changelog, parse_csv, parse_markdown, parse_quests, quest_rows
from .versions import vkey

SOURCE_TYPES = ("markdown", "csv", "quests_json", "changelog")
_TABLE = re.compile(r"^[a-z][a-z0-9_]{0,30}$")

SCHEMA = """
CREATE TABLE IF NOT EXISTS sources(id TEXT PRIMARY KEY, source_type TEXT, title TEXT, content TEXT,
  access TEXT, ingested_at REAL);
CREATE TABLE IF NOT EXISTS chunks(id TEXT PRIMARY KEY, source_id TEXT, section TEXT, entity TEXT,
  system TEXT, doc_type TEXT, text TEXT, vf INT, vt INT, date TEXT, access TEXT);
CREATE INDEX IF NOT EXISTS chunks_source ON chunks(source_id);
"""


def connect(path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def _load_table(conn: sqlite3.Connection, table: str, cols: list[str], rows: list[dict[str, Any]]) -> None:
    if not _TABLE.match(table):
        raise ValueError(f"bad table name {table!r}")
    conn.execute(f'DROP TABLE IF EXISTS "{table}"')

    # text columns stay text; numeric-looking values are stored numeric so AVG/MAX work
    def conv(v: Any) -> Any:
        if isinstance(v, (int, float)) or v is None:
            return v
        try:
            return int(v)
        except ValueError:
            try:
                return float(v)
            except ValueError:
                return v

    allc = [*cols, "vf", "vt"]
    conn.execute(f'CREATE TABLE "{table}"(' + ",".join(f'"{c}"' for c in allc) + ")")
    for r in rows:
        vals = [conv(r.get(c)) if c not in ("version_from", "version_to", "access") else (r.get(c) or "") for c in cols]
        vals += [vkey(r.get("version_from"), 0), vkey(r.get("version_to"))]
        conn.execute(f'INSERT INTO "{table}" VALUES ({",".join("?" * len(allc))})', vals)


def ingest(conn: sqlite3.Connection, source_type: str, content: str, source_id: str | None = None) -> dict[str, Any]:
    """Add or replace one source. Returns {source_id, chunks}."""
    if source_type not in SOURCE_TYPES:
        raise ValueError(f"source_type must be one of {SOURCE_TYPES}")
    chunks: list[Chunk]
    title = ""
    if source_type == "markdown":
        chunks = parse_markdown(content, source_id or "doc")
        sid = chunks[0].source_id if chunks else (source_id or "doc")
        title = chunks[0].text.split(" > ")[0] if chunks else sid
    elif source_type == "csv":
        if not source_id or not source_id.startswith("table:"):
            raise ValueError("csv source_id must look like 'table:<name>'")
        table = source_id.split(":", 1)[1]
        chunks, cols, rows = parse_csv(table, content)
        sid, title = source_id, table
        _load_table(conn, table, cols, rows)
    elif source_type == "quests_json":
        sid, title = "quests", "quests"
        chunks = parse_quests(content)
        cols, rows = quest_rows(content)
        _load_table(conn, "quests", cols, rows)
    else:
        sid, title = "changelog", "changelog"
        chunks = parse_changelog(content)
    conn.execute("DELETE FROM chunks WHERE source_id=?", (sid,))
    conn.executemany(
        "INSERT INTO chunks VALUES(?,?,?,?,?,?,?,?,?,?,?)",
        [
            (c.id, c.source_id, c.section, c.entity, c.system, c.doc_type, c.text, c.vf, c.vt, c.date, c.access)
            for c in chunks
        ],
    )
    access = "internal" if chunks and all(c.access != "public" for c in chunks) else "public"
    conn.execute(
        "INSERT OR REPLACE INTO sources VALUES(?,?,?,?,?,?)", (sid, source_type, title, content, access, time.time())
    )
    conn.commit()
    return {"source_id": sid, "chunks": len(chunks)}


def ingest_world(conn: sqlite3.Connection, world: str | Path) -> int:
    w = Path(world)
    n = 0
    for p in sorted((w / "docs").glob("*.md")):
        n += ingest(conn, "markdown", p.read_text(), p.stem)["chunks"]
    for p in sorted((w / "tables").glob("*.csv")):
        n += ingest(conn, "csv", p.read_text(), f"table:{p.stem}")["chunks"]
    n += ingest(conn, "quests_json", (w / "quests" / "quests.json").read_text())["chunks"]
    n += ingest(conn, "changelog", (w / "changelog.md").read_text())["chunks"]
    return n


def load_chunks(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [dict(r) for r in conn.execute("SELECT * FROM chunks ORDER BY id")]


def get_source(conn: sqlite3.Connection, sid: str) -> dict[str, Any] | None:
    r = conn.execute("SELECT * FROM sources WHERE id=?", (sid,)).fetchone()
    if r is None:
        return None
    d = dict(r)
    d["chunks"] = [dict(c) for c in conn.execute("SELECT * FROM chunks WHERE source_id=? ORDER BY id", (sid,))]
    return d


__all__ = ["SOURCE_TYPES", "connect", "get_source", "ingest", "ingest_world", "json", "load_chunks"]
