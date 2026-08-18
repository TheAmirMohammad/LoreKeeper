# 0005: Numeric questions go through a read-only SQL tool

## Status
Accepted

## Context
Averages and counts across table rows cannot be read off a single chunk, and a model will guess.

## Decision
The model adapter's `plan()` maps aggregate questions (average, count, min/max) on known entities to a parameterised SQL query.
`sqltool.run_readonly` is defence in depth: the statement must start with `SELECT`, the connection is opened with `mode=ro`,
a SQLite authorizer denies every action except SELECT/READ/FUNCTION (so no writes, `ATTACH`, `PRAGMA`), `execute()` runs a
single statement, and the `sources`/`chunks`/`sqlite_*` tables are refused because they hold raw internal text.
Every planned query carries the version filter and the access filter (`:staff=1 OR access='public'`) in its `WHERE`.
The answer states it came from the SQL tool and cites the table.

## Consequences
Tests compare the tool's answer to a direct `AVG()` query. The stub planner only knows a handful of question shapes;
a real model would emit the SQL, and the same guard would still apply.
