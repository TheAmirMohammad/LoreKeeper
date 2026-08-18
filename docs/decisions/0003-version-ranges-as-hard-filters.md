# 0003: Version ranges are hard filters, not ranking signals

## Status
Accepted

## Context
A question about 1.2 must not be answered with 1.0 rules. Boosting the right version still lets a strong wrong-version match win.

## Decision
Every chunk has a validity range `[vf, vt]` (versions encoded as `major*1000+minor`, `vt` open-ended for current content).
The version comes from the request field or from "in 1.0"/"version 1.1" in the question. The filter is applied as a mask
before ranking, so a wrong-version chunk gets score 0 in both BM25 and dense lists and is dropped.
With no version given, the latest released version is used for tables and the contradiction rule (0004) handles prose.

## Consequences
`test_no_hit_is_ever_from_the_wrong_version` checks every golden question at every version with `k=20`.
