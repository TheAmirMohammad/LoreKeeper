import json

import pytest

from lorekeeper.chunking import parse_changelog, parse_csv, parse_markdown, parse_quests
from lorekeeper.versions import OPEN_END, vkey

DOC = """---
id: combat
title: Combat Rules
system: combat
version_from: "1.0"
version_to: "1.1"
date: 2026-01-10
access: public
---
# Combat Rules
## Crits
Cap is 50 percent.

## Stamina
Regen is 10.
"""


def test_vkey_compares_numerically() -> None:
    assert vkey("1.10") > vkey("1.9")
    assert vkey("") == OPEN_END
    assert vkey(None, 0) == 0
    with pytest.raises(ValueError):
        vkey("one")


def test_markdown_one_chunk_per_section_with_metadata() -> None:
    chunks = parse_markdown(DOC)
    assert [c.id for c in chunks] == ["combat#crits", "combat#stamina"]
    c = chunks[0]
    assert c.text.startswith("Combat Rules > Crits")
    assert (c.vf, c.vt, c.system, c.access) == (vkey("1.0"), vkey("1.1"), "combat", "public")


def test_csv_row_is_self_contained_with_column_names() -> None:
    csv = "id,name,attack,version_from,version_to,access\nblade,Blade,42,1.0,1.1,public\n"
    chunks, _cols, rows = parse_csv("items", csv)
    assert len(chunks) == 1 and rows[0]["attack"] == "42"
    assert "name: Blade" in chunks[0].text and "attack: 42" in chunks[0].text
    assert chunks[0].vt == vkey("1.1")


def test_quest_keeps_all_steps_in_one_chunk() -> None:
    q = [
        {
            "id": "q1",
            "title": "T",
            "region": "R",
            "level": 5,
            "steps": ["a", "b", "c"],
            "reward": "x",
            "version_from": "1.0",
            "version_to": "",
            "access": "public",
        }
    ]
    chunks = parse_quests(json.dumps(q))
    assert len(chunks) == 1
    assert all(s in chunks[0].text for s in ("1. a", "2. b", "3. c"))


def test_changelog_marks_unreleased_versions_internal() -> None:
    log = "## 1.2 (2026-05-20)\n- Parry added.\n\n## 1.3 (2026-09-01)\n- Secret boss.\n"
    chunks = parse_changelog(log)
    assert {c.id: c.access for c in chunks} == {"changelog#1.2-1": "public", "changelog#1.3-1": "internal"}
