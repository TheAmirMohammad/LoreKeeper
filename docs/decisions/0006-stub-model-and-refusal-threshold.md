# 0006: Deterministic stub model and a coverage-based refusal rule

## Status
Accepted

## Context
The service, tests and CI must run without an API key, and refusals must be predictable.

## Decision
`llm.py` defines an `LLM` protocol (`plan`, `compose`); `StubLLM` is extractive: it picks the sentences of the top chunks
that overlap the question and cites them. The service refuses when:
- query-term coverage of the top hits is below `MIN_COVERAGE = 0.5`, or
- the question names a Title Case entity (e.g. "Hollow Crown") that no top hit mentions. In player mode, internal chunks are
  filtered out first, so unreleased content looks exactly like content that does not exist.

`MIN_COVERAGE` was tuned on `evals/golden.json`. There is no held-out set, so the 100% eval score is a regression gate,
not a quality claim.

## Consequences
Answers are deterministic and cheap. A real model would write better prose; the refusal rule and filters stay in the service.
