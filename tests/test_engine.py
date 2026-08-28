import json
import sqlite3
from pathlib import Path

import pytest

from lorekeeper.retrieval import Filter
from lorekeeper.service import Engine
from lorekeeper.sqltool import SqlRejected, run_readonly
from lorekeeper.versions import vkey

GOLDEN = Path(__file__).parent.parent / "evals" / "golden.json"


def test_version_filter_excludes_other_versions(engine: Engine) -> None:
    hits = engine.index.search("critical hit chance cap", Filter(version=vkey("1.0")))
    ids = [h.chunk["id"] for h in hits]
    assert "combat-rules-1.0#critical-hits" in ids
    assert not any(i.startswith("combat-rules-1.2") for i in ids)


def test_player_filter_never_returns_internal_chunks(engine: Engine) -> None:
    hits = engine.index.search("Hollow Regent Hollow Crown Void Rift", Filter(staff=False), k=50)
    assert hits and all(h.chunk["access"] == "public" for h in hits)


def test_contradiction_shows_both_with_dates_and_newer_first(engine: Engine) -> None:
    r = engine.ask("What is the crit chance cap?")
    assert r["conflicts"], r
    c = r["conflicts"][0]
    assert c["newer"]["date"] > c["older"]["date"]
    assert "40 percent" in r["answer"] and "50 percent" in r["answer"]
    assert r["answer"].index("NEWER") < r["answer"].index("OLDER")


def test_explicit_version_suppresses_contradiction(engine: Engine) -> None:
    r = engine.ask("What is the crit chance cap?", version="1.0")
    assert not r["conflicts"] and "50 percent" in r["answer"]


def test_numeric_question_uses_sql_tool(engine: Engine) -> None:
    r = engine.ask("What is the average drop rate of the Emberfang Blade?")
    assert r["tool"] and r["tool"]["name"] == "sql"
    # 1.2 rows: 4.0 (Cinder Wolf), 2.5 (Ash Wraith), 4.5 (Magma Golem)
    assert "3.6667" in r["answer"]


def test_sql_tool_hides_internal_items_from_players(engine: Engine) -> None:
    assert engine.ask("What is the average drop rate of the Hollow Crown?")["refused"]
    r = engine.ask("What is the average drop rate of the Hollow Crown?", version="1.3", staff=True)
    assert not r["refused"] and "0.5" in r["answer"]


@pytest.mark.parametrize("q", ["Who won the 2018 World Cup?", "What does the Hollow Regent drop?"])
def test_refuses_off_topic_and_invisible_entities(engine: Engine, q: str) -> None:
    r = engine.ask(q)
    assert r["refused"] and not r["citations"]


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM items",
        "SELECT * FROM chunks",
        "SELECT content FROM sources",
        "SELECT 1; DROP TABLE items",
        "WITH x AS (SELECT 1) SELECT * FROM x; ATTACH 'y' AS y",
    ],
)
def test_sql_tool_rejects_writes_and_private_tables(world_db: Path, sql: str) -> None:
    with pytest.raises(SqlRejected):
        run_readonly(world_db, sql)


def test_sql_tool_reads_game_tables(world_db: Path) -> None:
    rows = run_readonly(world_db, "SELECT COUNT(*) AS n FROM items WHERE rarity=:r", {"r": "legendary"})
    assert rows[0]["n"] >= 2


def test_ingest_replaces_source_and_reindexes(tmp_path: Path, world_db: Path) -> None:
    db = tmp_path / "x.db"
    db.write_bytes(world_db.read_bytes())
    e = Engine(db)
    doc = (
        '---\nid: fishing\ntitle: Fishing\nsystem: world\nversion_from: "1.0"\naccess: public\n---\n'
        "# Fishing\n## Bait\nGlowworm bait catches emberfish at dusk.\n"
    )
    assert e.ingest("markdown", doc)["chunks"] == 1
    r = e.ask("What bait catches emberfish?")
    assert not r["refused"] and "Glowworm" in r["answer"]


@pytest.mark.parametrize("version", ["1.0", "1.1", "1.2", "1.3"])
def test_no_hit_is_ever_from_the_wrong_version(engine: Engine, version: str) -> None:
    v = vkey(version)
    questions = [h["q"] for h in json.loads(GOLDEN.read_text())]
    for q in questions:
        for h in engine.index.search(q, Filter(version=v, staff=True), k=20):
            assert h.chunk["vf"] <= v <= h.chunk["vt"], (q, h.chunk["id"])


@pytest.mark.parametrize("item", ["emberfang-blade", "stormcaller-bow", "cinder-ring"])
def test_sql_answer_matches_direct_query(engine: Engine, world_db: Path, item: str) -> None:
    v = vkey("1.2")
    with sqlite3.connect(world_db) as c:
        name, avg = c.execute(
            "SELECT item_name, AVG(drop_rate_pct) FROM drops WHERE item_id=? AND vf<=? AND vt>=?", (item, v, v)
        ).fetchone()
    r = engine.ask(f"What is the average drop rate of the {name}?")
    assert r["tool"]["name"] == "sql"
    assert f"{avg:.4f}".rstrip("0").rstrip(".") in r["answer"]
