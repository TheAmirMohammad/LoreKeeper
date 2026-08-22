from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from lorekeeper import config, store
from lorekeeper.api import create_app
from lorekeeper.service import Engine


@pytest.fixture(scope="session")
def world_db(tmp_path_factory: pytest.TempPathFactory) -> Path:
    db = tmp_path_factory.mktemp("db") / "lk.db"
    c = store.connect(db)
    store.ingest_world(c, config.world_dir())
    c.close()
    return db


@pytest.fixture(scope="session")
def engine(world_db: Path) -> Engine:
    return Engine(world_db)


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db = tmp_path / "api.db"
    c = store.connect(db)
    store.ingest_world(c, config.world_dir())
    c.close()
    monkeypatch.setenv("LOREKEEPER_ADMIN_TOKEN", "s3cret")
    return TestClient(create_app(Engine(db)))
