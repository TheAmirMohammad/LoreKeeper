"""Golden-set eval: runs every case through the Engine on a fresh DB and scores it.

A case passes when the refusal decision is right, every `must_contain` string is in the answer
(case-insensitive), no `must_not_contain` string is, and (if given) `cite` is a prefix of one of the
cited chunk/source ids.
"""

from __future__ import annotations

import json
import statistics
import tempfile
from pathlib import Path
from typing import Any

from . import config, store
from .service import Engine

GOLDEN = config.ROOT / "evals" / "golden.json"
GATES = {"pass_rate": 0.9, "refusal_accuracy": 1.0}


def score(case: dict[str, Any], res: dict[str, Any]) -> list[str]:
    errs = []
    want_refuse = bool(case.get("refuse"))
    if res["refused"] != want_refuse:
        errs.append(f"refused={res['refused']} expected {want_refuse}")
    ans = res["answer"].lower()
    errs += [f"missing {s!r}" for s in case.get("must_contain", []) if s.lower() not in ans]
    errs += [f"leaked {s!r}" for s in case.get("must_not_contain", []) if s.lower() in ans]
    if "cite" in case:
        ids = [c["chunk_id"] or "" for c in res["citations"]] + [c["source_id"] for c in res["citations"]]
        if not any(i.startswith(case["cite"]) for i in ids):
            errs.append(f"no citation starting with {case['cite']!r}")
    return errs


def run(golden: Path = GOLDEN) -> dict[str, Any]:
    cases = json.loads(golden.read_text())
    with tempfile.TemporaryDirectory() as d:
        db = Path(d) / "eval.db"
        c = store.connect(db)
        store.ingest_world(c, config.world_dir())
        c.close()
        eng = Engine(db)
        rows, lat = [], []
        for case in cases:
            res = eng.ask(case["q"], case.get("version"), staff=case.get("mode") == "staff")
            lat.append(res["elapsed_ms"])
            errs = score(case, res)
            rows.append(
                {
                    "id": case["id"],
                    "category": case["category"],
                    "ok": not errs,
                    "errors": errs,
                    "answer": res["answer"][:300],
                }
            )
    cats: dict[str, list[bool]] = {}
    for r in rows:
        cats.setdefault(r["category"], []).append(r["ok"])
    refusal = [r["ok"] for r, c in zip(rows, cases, strict=True) if c.get("refuse")]
    lat_sorted = sorted(lat)
    return {
        "cases": len(rows),
        "pass_rate": round(sum(r["ok"] for r in rows) / len(rows), 4),
        "refusal_accuracy": round(sum(refusal) / len(refusal), 4) if refusal else None,
        "by_category": {k: {"n": len(v), "pass": sum(v)} for k, v in sorted(cats.items())},
        "latency_ms": {
            "p50": round(statistics.median(lat), 3),
            "p95": round(lat_sorted[max(0, int(len(lat_sorted) * 0.95) - 1)], 3),
            "max": round(lat_sorted[-1], 3),
        },
        "failures": [r for r in rows if not r["ok"]],
    }


def to_markdown(rep: dict[str, Any]) -> str:
    lines = [
        "# LoreKeeper eval (golden set, stub model)",
        "",
        f"- cases: {rep['cases']}",
        f"- pass rate: {rep['pass_rate']:.1%}",
        f"- refusal accuracy: {rep['refusal_accuracy']:.1%}",
        f"- latency ms (in-process, per question): p50 {rep['latency_ms']['p50']}, "
        f"p95 {rep['latency_ms']['p95']}, max {rep['latency_ms']['max']}",
        "",
        "| category | cases | passed |",
        "|---|---|---|",
    ]
    lines += [f"| {k} | {v['n']} | {v['pass']} |" for k, v in rep["by_category"].items()]
    if rep["failures"]:
        lines += ["", "## Failures", ""]
        lines += [f"- `{f['id']}`: {'; '.join(f['errors'])}" for f in rep["failures"]]
    return "\n".join(lines) + "\n"


def run_and_write(gate: bool = False) -> int:
    rep = run()
    out = config.eval_report()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rep, indent=2) + "\n")
    out.with_suffix(".md").write_text(to_markdown(rep))
    print(to_markdown(rep))
    missed = [k for k, t in GATES.items() if (rep[k] or 0) < t]
    if gate and missed:
        print(f"GATE FAILED: {missed}")
        return 1
    return 0
