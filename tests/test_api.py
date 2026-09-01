import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from lorekeeper import evals

ADMIN = {"X-Admin-Token": "s3cret"}


def test_healthz_and_metrics(client: TestClient) -> None:
    h = client.get("/healthz").json()
    assert h["status"] == "ok" and h["chunks"] > 200
    client.post("/ask", json={"question": "What is the auction house tax?"})
    m = client.get("/metrics").text
    assert 'lorekeeper_ask_total{mode="player",outcome="answered"}' in m
    assert "lorekeeper_ask_seconds_bucket" in m


def test_ask_returns_answer_with_citations(client: TestClient) -> None:
    r = client.post("/ask", json={"question": "How much is the auction house tax?"}).json()
    assert not r["refused"] and "5 percent" in r["answer"]
    assert r["citations"][0]["source_id"] == "economy-design"


def test_ask_validates_input(client: TestClient) -> None:
    assert client.post("/ask", json={"question": "hi"}).status_code == 422
    assert client.post("/ask", json={"question": "crit cap?", "version": "latest"}).status_code == 422


def test_staff_mode_requires_token(client: TestClient) -> None:
    body = {"question": "What does the Hollow Regent drop?", "mode": "staff"}
    assert client.post("/ask", json=body).status_code == 403
    assert client.post("/ask", json=body, headers={"X-Admin-Token": "wrong"}).status_code == 403
    r = client.post("/ask", json=body, headers=ADMIN).json()
    assert "Hollow Crown" in r["answer"]


def test_ingest_requires_token_and_then_answers(client: TestClient) -> None:
    body = {"source_type": "changelog", "content": "## 1.2 (2026-05-20)\n- Fishing added at Cinderport docks.\n"}
    assert client.post("/ingest", json=body).status_code == 403
    assert client.post("/ingest", json=body, headers=ADMIN).json()["chunks"] == 1
    r = client.post("/ask", json={"question": "What changed about fishing in patch 1.2?"}).json()
    assert "Cinderport docks" in r["answer"]


def test_ingest_rejects_bad_csv_source_id(client: TestClient) -> None:
    body = {"source_type": "csv", "content": "a,b\n1,2\n", "source_id": "items"}
    assert client.post("/ingest", json=body, headers=ADMIN).status_code == 422


def test_sources_hide_internal_content_from_players(client: TestClient) -> None:
    assert client.get("/sources/rift-expansion-internal").status_code == 404
    assert client.get("/sources/rift-expansion-internal", headers=ADMIN).status_code == 200
    log = client.get("/sources/changelog").json()
    assert "content" not in log and all(c["access"] == "public" for c in log["chunks"])
    assert "Hollow Regent" in client.get("/sources/changelog", headers=ADMIN).json()["content"]


def test_evals_latest(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    p = tmp_path / "r.json"
    monkeypatch.setenv("LOREKEEPER_EVAL_REPORT", str(p))
    assert client.get("/evals/latest").status_code == 404
    p.write_text(json.dumps({"pass_rate": 1.0}))
    assert client.get("/evals/latest").json()["pass_rate"] == 1.0


def test_openapi_spec_file_is_current(client: TestClient) -> None:
    committed = json.loads((Path(__file__).parent.parent / "docs" / "openapi.json").read_text())
    assert committed == json.loads(json.dumps(client.app.openapi(), sort_keys=True))  # type: ignore[attr-defined]


def test_eval_scoring_catches_wrong_answers() -> None:
    res = {"refused": False, "answer": "Cap is 50 percent.", "citations": [{"chunk_id": "a#b", "source_id": "a"}]}
    assert evals.score({"must_contain": ["50 percent"], "cite": "a#"}, res) == []
    assert evals.score({"refuse": True}, res)
    assert evals.score({"must_not_contain": ["50"]}, res)
    assert evals.score({"cite": "z"}, res)
