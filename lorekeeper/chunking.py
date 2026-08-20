"""Parsers: one per source type, each producing self-contained, structure-aware chunks.

- markdown: split by heading; every chunk carries 'Title > Heading' so it stands alone.
- csv: ONE ROW = ONE CHUNK, rendered with its column names (a bare row loses its meaning).
- quests json: a quest and all its steps stay in one chunk.
- changelog: one chunk per bullet, valid only at the version it was released in.
"""

from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from typing import Any

import yaml

from .versions import LATEST_RELEASED, OPEN_END, RELEASES, vkey

MAX_CHARS = 900


@dataclass
class Chunk:
    id: str
    source_id: str
    section: str
    entity: str
    system: str
    doc_type: str
    text: str
    vf: int
    vt: int
    date: str
    access: str
    extra: dict[str, Any] = field(default_factory=dict)


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def parse_markdown(content: str, default_id: str = "doc") -> list[Chunk]:
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", content, re.DOTALL)
    if not m:
        raise ValueError("markdown source needs YAML front matter (id, system, version_from, ...)")
    fm = yaml.safe_load(m.group(1)) or {}
    body = m.group(2)
    did = str(fm.get("id", default_id))
    title = str(fm.get("title", did))
    topic = str(fm.get("topic", did))
    vf, vt = vkey(fm.get("version_from"), 0), vkey(fm.get("version_to"))
    base: dict[str, Any] = dict(
        source_id=did,
        system=str(fm.get("system", "general")),
        doc_type=str(fm.get("doc_type", "design")),
        vf=vf,
        vt=vt,
        date=str(fm.get("date", "")),
        access=str(fm.get("access", "public")),
    )
    out: list[Chunk] = []
    parts = re.split(r"^##+ +(.+)$", body, flags=re.MULTILINE)
    # parts: [preamble, heading1, text1, heading2, text2, ...]
    for heading, text in zip(parts[1::2], parts[2::2], strict=False):
        text = text.strip()
        if not text:
            continue
        paras, cur, pieces = text.split("\n\n"), "", []
        for p in paras:
            if cur and len(cur) + len(p) > MAX_CHARS:
                pieces.append(cur)
                cur = ""
            cur = f"{cur}\n\n{p}".strip()
        pieces.append(cur)
        for n, piece in enumerate(pieces):
            cid = f"{did}#{slug(heading)}" + (f".{n + 1}" if n else "")
            out.append(
                Chunk(
                    id=cid,
                    section=heading.strip(),
                    entity=f"{topic}#{slug(heading)}",
                    text=f"{title} > {heading.strip()}\n{piece}",
                    **base,
                )
            )
    return out


# columns identifying a row across versions (used for contradiction detection)
KEY_COLS = {"drops": ["item_id", "monster"]}
TABLE_SYSTEM = {"items": "items", "drops": "items", "monsters": "world", "quests": "quests"}
CTRL_COLS = {"version_from", "version_to", "access"}


def parse_csv(table: str, content: str) -> tuple[list[Chunk], list[str], list[dict[str, Any]]]:
    rows = list(csv.DictReader(io.StringIO(content)))
    if not rows:
        return [], [], []
    cols = list(rows[0].keys())
    keys = KEY_COLS.get(table, [cols[0]])
    out: list[Chunk] = []
    for r in rows:
        vf, vt = vkey(r.get("version_from"), 0), vkey(r.get("version_to"))
        ent = f"{table}:" + "/".join(r[k] for k in keys)
        facts = "; ".join(f"{c}: {r[c]}" for c in cols if c not in CTRL_COLS)
        span = f"{r.get('version_from') or '1.0'} to {r.get('version_to') or 'current'}"
        text = f"{table} table row (valid versions {span}): {facts}"
        out.append(
            Chunk(
                id=f"table:{table}#{'/'.join(r[k] for k in keys)}@{r.get('version_from') or '1.0'}",
                source_id=f"table:{table}",
                section=f"{table} row {'/'.join(r[k] for k in keys)}",
                entity=ent,
                system=TABLE_SYSTEM.get(table, "general"),
                doc_type="table",
                text=text,
                vf=vf,
                vt=vt,
                date=RELEASES.get(r.get("version_from") or "1.0", ""),
                access=r.get("access") or "public",
                extra={"row": r},
            )
        )
    return out, cols, rows


def parse_quests(content: str) -> list[Chunk]:
    out = []
    for q in json.loads(content):
        vf, vt = vkey(q.get("version_from"), 0), vkey(q.get("version_to"))
        steps = "\n".join(f"  {i}. {s}" for i, s in enumerate(q["steps"], 1))
        text = (
            f"Quest script: {q['title']} (region: {q['region']}, level {q['level']})\nSteps:\n{steps}\n"
            f"Reward: {q['reward']}"
        )
        out.append(
            Chunk(
                id=f"quests#{q['id']}",
                source_id="quests",
                section=q["title"],
                entity=f"quest:{q['id']}",
                system="quests",
                doc_type="quest-script",
                text=text,
                vf=vf,
                vt=vt,
                date=RELEASES.get(q.get("version_from") or "1.0", ""),
                access=q.get("access", "public"),
            )
        )
    return out


def quest_rows(content: str) -> tuple[list[str], list[dict[str, Any]]]:
    cols = ["id", "title", "region", "level", "step_count", "reward", "version_from", "version_to", "access"]
    rows = [
        {**{k: q.get(k, "") for k in cols if k != "step_count"}, "step_count": len(q["steps"])}
        for q in json.loads(content)
    ]
    return cols, rows


def parse_changelog(content: str) -> list[Chunk]:
    out: list[Chunk] = []
    for m in re.finditer(
        r"^## +(\d+\.\d+) +\((\d{4}-\d{2}-\d{2})\)\n(.*?)(?=^## |\Z)", content, re.DOTALL | re.MULTILINE
    ):
        ver, date, body = m.groups()
        k = vkey(ver)
        access = "public" if k <= vkey(LATEST_RELEASED) else "internal"
        for n, line in enumerate(x[2:].strip() for x in body.splitlines() if x.startswith("- ")):
            out.append(
                Chunk(
                    id=f"changelog#{ver}-{n + 1}",
                    source_id="changelog",
                    section=f"Patch {ver}",
                    entity="",
                    system="patch",
                    doc_type="changelog",
                    text=f"Patch {ver} ({date}): {line}",
                    vf=k,
                    vt=k,
                    date=date,
                    access=access,
                )
            )
    return out


__all__ = ["OPEN_END", "Chunk", "parse_changelog", "parse_csv", "parse_markdown", "parse_quests", "quest_rows"]
