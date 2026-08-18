# 0002: One chunk per section, per table row, per quest

## Status
Accepted

## Context
Fixed-size chunking cuts tables into rows with no headers ("42, rare, 1.0") and splits quest steps across chunks.

## Decision
- Markdown: one chunk per `##` section, prefixed with the document title (`Combat Rules > Critical hits`).
  Long sections are split on paragraphs and keep the same prefix.
- CSV: one chunk per row, rendered as `column: value` pairs with the table name and version span, so the row is readable alone.
- Quests: one chunk per quest with all numbered steps.
- Changelog: one chunk per bullet with patch number and date.

Every chunk carries `vf`/`vt` (version range), `system`, `doc_type`, `entity`, `date` and `access`.

## Consequences
Retrieval returns a row that already says what each number means, and the citation points to the exact row or section.
