"""The ask pipeline: parse filters -> SQL tool or hybrid retrieval -> refusal / contradiction rules -> answer."""

from __future__ import annotations

import re
import threading
import time
from pathlib import Path
from typing import Any

from . import store
from .llm import LLM, StubLLM
from .retrieval import Filter, Hit, Index
from .sqltool import SqlRejected, run_readonly
from .versions import LATEST_RELEASED, OPEN_END, vkey

SYSTEM_WORDS = {
    "combat": "combat",
    "crit": "combat",
    "stamina": "combat",
    "parry": "combat",
    "crafting": "crafting",
    "salvag": "crafting",
    "enchant": "economy",
    "gold": "economy",
    "vendor": "economy",
    "auction": "economy",
    "quest": "quests",
    "item": "items",
    "drop": "items",
}
VERSION_RE = re.compile(r"(?:\bv(?:ersion)?\s*|\bpatch\s*)(\d+\.\d+)|\b(\d+\.\d+)\b", re.IGNORECASE)
MIN_COVERAGE = 0.5  # tuned on evals/golden.json (see docs/decisions/0006); small set, treat as a starting point

CHANGE_Q = re.compile(r"\b(patch|chang|changelog|added|removed|nerf|buff)", re.IGNORECASE)
NAME_RE = re.compile(r"(?<!^)(?<![.?!] )\b([A-Z][a-z]+(?: [A-Z][a-z]+)+)")
REFUSAL = "I can't answer that from the game documentation available to you."


def _unknown_name(question: str, hits: list[Hit]) -> bool:
    """A Title Case name in the question (e.g. 'Hollow Crown') that no top hit mentions => refuse.
    Blocks 'close enough' answers about entities the caller cannot see or that do not exist."""
    text = " ".join(h.chunk["text"].lower() for h in hits[:5])
    return any(n.lower() not in text for n in NAME_RE.findall(question))


def parse_version(question: str) -> str | None:
    m = VERSION_RE.search(question)
    return (m.group(1) or m.group(2)) if m else None


def parse_system(question: str) -> str | None:
    for w in re.findall(r"[a-z]+", question.lower()):
        for k, v in SYSTEM_WORDS.items():
            if w.startswith(k):
                return v
    return None


class Engine:
    def __init__(self, db_path: str | Path, llm: LLM | None = None):
        self.db_path = str(db_path)
        self.llm = llm or StubLLM()
        self.lock = threading.Lock()
        self.index = Index([])
        self.reload()

    def conn(self):
        return store.connect(self.db_path)

    def reload(self) -> None:
        c = self.conn()
        try:
            self.index = Index(store.load_chunks(c))
        finally:
            c.close()

    def ingest(self, source_type: str, content: str, source_id: str | None = None) -> dict[str, Any]:
        with self.lock:
            c = self.conn()
            try:
                res = store.ingest(c, source_type, content, source_id)
            finally:
                c.close()
            self.reload()
        return res

    def _items(self, staff: bool) -> dict[str, str]:
        c = self.conn()
        try:
            rows = c.execute(
                "SELECT DISTINCT lower(name) n, id FROM items"
                if staff
                else "SELECT DISTINCT lower(name) n, id FROM items WHERE access='public'"
            ).fetchall()
        except Exception:
            rows = []
        finally:
            c.close()
        return {r["n"]: r["id"] for r in rows}

    @staticmethod
    def _cite(h: Hit) -> dict[str, Any]:
        c = h.chunk
        return {
            "chunk_id": c["id"],
            "source_id": c["source_id"],
            "section": c["section"],
            "versions": _span(c),
            "date": c["date"],
            "score": round(h.score, 5),
        }

    def ask(
        self,
        question: str,
        version: str | None = None,
        system: str | None = None,
        doc_type: str | None = None,
        staff: bool = False,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        explicit_v = version
        version = version or parse_version(question)
        flt = Filter(version=vkey(version) if version else None, system=system, doc_type=doc_type, staff=staff)
        filters = {"version": version, "system": system, "doc_type": doc_type, "mode": "staff" if staff else "player"}
        out: dict[str, Any] = {
            "question": question,
            "answer": REFUSAL,
            "refused": True,
            "citations": [],
            "conflicts": [],
            "tool": None,
            "filters": filters,
        }

        plan = self.llm.plan(question, self._items(staff), vkey(version or LATEST_RELEASED), staff)
        if plan:
            try:
                rows = run_readonly(self.db_path, plan.sql, plan.params)
            except SqlRejected:
                rows = []
            out["tool"] = {"name": plan.tool, "sql": plan.sql, "params": plan.params, "rows": rows}
            val = rows[0].get("value") if rows else None
            if val is not None:
                v = version or f"{LATEST_RELEASED} (latest released; none given)"
                extra = f" over {rows[0]['n_rows']} drop sources" if "n_rows" in rows[0] else ""
                out.update(
                    answer=f"{plan.label} = {round(val, 4) if isinstance(val, float) else val}{extra}"
                    f" in version {v}. Computed by the SQL tool, not estimated.",
                    refused=False,
                    citations=[
                        {
                            "chunk_id": None,
                            "source_id": "table:" + _table_of(plan.sql),
                            "section": "SQL tool result",
                            "versions": v,
                            "date": "",
                            "score": 1.0,
                        }
                    ],
                )
                out["elapsed_ms"] = (time.perf_counter() - t0) * 1000
                return out
            # tool found no data (e.g. item not visible): fall through to retrieval, which may still refuse

        boost = None if system else parse_system(question)
        hits = self.index.search(question, flt, k=8, boost_system=boost)
        # changelog lines summarise a change; design docs and tables state the rule. Prefer the
        # changelog only when the question is about what changed (stable sort keeps score order).
        want_log = bool(CHANGE_Q.search(question))
        hits.sort(key=lambda h: (h.chunk["doc_type"] == "changelog") != want_log)
        if not hits or self.index.coverage(question, hits) < MIN_COVERAGE or _unknown_name(question, hits):
            out["elapsed_ms"] = (time.perf_counter() - t0) * 1000
            return out
        conflicts = [] if explicit_v or version else self._conflicts(question, hits[:6])
        out.update(
            answer=self.llm.compose(question, hits, conflicts),
            refused=False,
            conflicts=conflicts,
            citations=[self._cite(h) for h in hits[:5]],
        )
        out["elapsed_ms"] = (time.perf_counter() - t0) * 1000
        return out

    def _conflicts(self, question: str, hits: list[Hit]) -> list[dict[str, Any]]:
        # only the best hit's entity counts: a disagreement elsewhere in the top-k is off-topic noise
        top = hits[0].chunk["entity"] if hits else ""
        by: dict[str, list[dict[str, Any]]] = {}
        for h in hits:
            c = h.chunk
            if c["entity"] and c["entity"] == top:
                by.setdefault(c["entity"], []).append(c)
        out = []
        for ent, cs in by.items():
            cs = sorted(cs, key=lambda c: (c["vf"], c["date"]), reverse=True)
            for old in cs[1:]:
                new = cs[0]
                if old["text"].split("\n", 1)[-1] != new["text"].split("\n", 1)[-1] and new["vf"] != old["vf"]:
                    out.append({"entity": ent, "newer": _side(question, new), "older": _side(question, old)})
                    break
        return out


def _span(c: dict[str, Any]) -> str:
    f = f"{c['vf'] // 1000}.{c['vf'] % 1000}"
    t = "current" if c["vt"] >= OPEN_END else f"{c['vt'] // 1000}.{c['vt'] % 1000}"
    return f"{f}-{t}"


def _side(question: str, c: dict[str, Any]) -> dict[str, Any]:
    from .llm import StubLLM

    return {"chunk_id": c["id"], "date": c["date"], "versions": _span(c), "snippet": StubLLM._extract(question, c)}


def _table_of(sql: str) -> str:
    m = re.search(r"\bFROM (\w+)", sql)
    return m.group(1) if m else "unknown"
