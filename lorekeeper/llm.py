"""Model adapter. The ONLY implementation here is a deterministic, rule-based StubLLM.

It is not a language model: it plans SQL for a handful of numeric question shapes with regexes and
composes answers extractively from retrieved chunks. Any real model would implement the same
two methods (plan, compose). No network, no API key, same output every run.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Protocol

from .retrieval import STOP, tokenize

ACCESS = "(:staff=1 OR access='public')"
VER = "vf<=:v AND vt>=:v"
RARITIES = ("common", "uncommon", "rare", "epic", "legendary")
AGG = {
    "average": "AVG",
    "mean": "AVG",
    "highest": "MAX",
    "maximum": "MAX",
    "max": "MAX",
    "most expensive": "MAX",
    "lowest": "MIN",
    "minimum": "MIN",
    "min": "MIN",
    "cheapest": "MIN",
}


@dataclass
class Plan:
    tool: str
    sql: str
    params: dict[str, Any]
    label: str


class LLM(Protocol):
    def plan(self, question: str, items: dict[str, str], version: int, staff: bool) -> Plan | None: ...
    def compose(self, question: str, hits: list[Any], conflicts: list[dict[str, Any]]) -> str: ...


class StubLLM:
    def plan(self, question: str, items: dict[str, str], version: int, staff: bool) -> Plan | None:
        q = question.lower()
        base = {"v": version, "staff": int(staff)}
        if re.search(r"(average|mean) drop rate", q):
            hit = [n for n in items if n in q]
            if hit:
                name = max(hit, key=len)
                return Plan(
                    "sql",
                    f"SELECT AVG(drop_rate_pct) AS value, COUNT(*) AS n_rows FROM drops "
                    f"WHERE item_id=:item AND {VER} AND {ACCESS}",
                    {**base, "item": items[name]},
                    "average drop rate (percent)",
                )
        m = re.search(r"how many (?:(\w+) )?(items|quests|monsters)", q)
        if m:
            rar, what = m.group(1), m.group(2)
            if what == "items":
                if rar in RARITIES:
                    return Plan(
                        "sql",
                        f"SELECT COUNT(*) AS value FROM items WHERE rarity=:r AND {VER} AND {ACCESS}",
                        {**base, "r": rar},
                        f"number of {rar} items",
                    )
                if rar is None:
                    return Plan(
                        "sql", f"SELECT COUNT(*) AS value FROM items WHERE {VER} AND {ACCESS}", base, "number of items"
                    )
            if what == "quests":
                reg = re.search(r"in (?:the )?(cinderport|slag wastes|hollowmere|ashen peaks)", q)
                if reg:
                    return Plan(
                        "sql",
                        f"SELECT COUNT(*) AS value FROM quests WHERE lower(region)=:g AND {VER} AND {ACCESS}",
                        {**base, "g": reg.group(1)},
                        f"number of quests in {reg.group(1)}",
                    )
                return Plan(
                    "sql", f"SELECT COUNT(*) AS value FROM quests WHERE {VER} AND {ACCESS}", base, "number of quests"
                )
        m = re.search(
            r"(average|mean|highest|maximum|max|lowest|minimum|min|most expensive|cheapest)"
            r"(?: base)? price(?: of (?:an? )?(\w+) items?)?",
            q,
        )
        if m:
            fn = AGG[m.group(1)]
            rar = m.group(2) if m.group(2) in RARITIES else None
            where = f"{VER} AND {ACCESS}" + (" AND rarity=:r" if rar else "")
            return Plan(
                "sql",
                f"SELECT {fn}(base_price) AS value FROM items WHERE {where}",
                {**base, **({"r": rar} if rar else {})},
                f"{m.group(1)} base price" + (f" ({rar})" if rar else ""),
            )
        return None

    def compose(self, question: str, hits: list[Any], conflicts: list[dict[str, Any]]) -> str:
        if conflicts:
            c = conflicts[0]
            lines = ["The sources disagree. The newer one applies:"]
            for tag, s in (("NEWER", c["newer"]), ("OLDER", c["older"])):
                lines.append(f"- {tag} ({s['date']}, versions {s['versions']}): {s['snippet']} [{s['chunk_id']}]")
            return "\n".join(lines)
        best = hits[0].chunk
        return self._extract(question, best) + f" [{best['id']}]"

    @staticmethod
    def _extract(question: str, chunk: dict[str, Any]) -> str:
        text = chunk["text"]
        if chunk["doc_type"] in ("table", "quest-script", "changelog"):
            return text
        body = text.split("\n", 1)[1] if "\n" in text else text
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n", body) if s.strip()]
        q = set(tokenize(question)) - STOP
        scored = sorted(range(len(sents)), key=lambda i: (-len(q & set(tokenize(sents[i]))), i))
        pick = sorted(scored[:2]) if len(scored) > 1 and len(q & set(tokenize(sents[scored[1]]))) else scored[:1]
        return " ".join(sents[i] for i in pick)
