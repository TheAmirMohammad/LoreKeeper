"""Read-only SQL over the loaded game tables. Defence in depth: ro connection + authorizer + SELECT-only."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any


class SqlRejected(Exception):
    pass


_ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}


def _auth(action: int, *_: Any) -> int:
    return sqlite3.SQLITE_OK if action in _ALLOWED else sqlite3.SQLITE_DENY


def run_readonly(db_path: str | Path, sql: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    if not sql.lstrip().lower().startswith("select"):
        raise SqlRejected("only SELECT is allowed")
    conn = sqlite3.connect(f"file:{Path(db_path).resolve()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.set_authorizer(_auth)
    try:
        # sources/chunks hold raw text incl. internal docs: the tool may only see game tables
        if any(t in sql.lower() for t in ("sources", "chunks", "sqlite_")):
            raise SqlRejected("table not available to the SQL tool")
        return [dict(r) for r in conn.execute(sql, params or {}).fetchmany(200)]
    except sqlite3.DatabaseError as e:
        raise SqlRejected(str(e)) from e
    finally:
        conn.close()
