import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def db_path() -> str:
    return os.environ.get("LOREKEEPER_DB", str(ROOT / "data" / "lorekeeper.db"))


def world_dir() -> str:
    return os.environ.get("LOREKEEPER_WORLD_DIR", str(ROOT / "data" / "world"))


def admin_token() -> str:
    return os.environ.get("LOREKEEPER_ADMIN_TOKEN", "")


def eval_report() -> Path:
    return Path(os.environ.get("LOREKEEPER_EVAL_REPORT", str(ROOT / "benchmarks" / "eval_latest.json")))
