# 0001: SQLite + in-process index instead of PostgreSQL/pgvector and Redis

## Status
Accepted

## Context
The proposal lists PostgreSQL with pgvector and Redis. The corpus is a few hundred chunks (10 design docs, 4 tables, a changelog).
The interesting problems here are chunking, version filters, contradictions and access control, not vector storage at scale.

## Decision
Store sources, chunks and the game tables in one SQLite file. Build the BM25 postings and the embedding matrix in memory
at startup and on every ingest. No Redis: there is nothing to cache that takes longer than a millisecond to recompute.

## Consequences
- `uv sync && lorekeeper serve` runs with no other service; tests use a temp DB file.
- The SQL tool runs over the same file through a read-only connection (`mode=ro`).
- Index rebuild is O(corpus) per ingest. Fine for thousands of chunks, not for millions.
- Moving to Postgres/pgvector means swapping `store.py` and the dense half of `retrieval.py`; the filters already map to SQL `WHERE` clauses.
