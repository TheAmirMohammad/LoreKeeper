from __future__ import annotations

import argparse
import json
import sys

from . import config, store


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="lorekeeper")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("ingest", help="load data/world into the database")
    s = sub.add_parser("serve")
    s.add_argument("--host", default="0.0.0.0")
    s.add_argument("--port", type=int, default=8000)
    e = sub.add_parser("eval", help="run the golden set, write benchmarks/eval_latest.{json,md}")
    e.add_argument("--gate", action="store_true", help="exit 1 if thresholds are missed")
    sub.add_parser("openapi", help="print the OpenAPI spec")
    a = ap.parse_args(argv)

    if a.cmd == "ingest":
        c = store.connect(config.db_path())
        print(f"ingested {store.ingest_world(c, config.world_dir())} chunks into {config.db_path()}")
    elif a.cmd == "serve":
        import uvicorn

        c = store.connect(config.db_path())
        if not c.execute("SELECT 1 FROM chunks LIMIT 1").fetchone():
            store.ingest_world(c, config.world_dir())
        c.close()
        from .api import create_app

        uvicorn.run(create_app(), host=a.host, port=a.port)
    elif a.cmd == "eval":
        from .evals import run_and_write

        return run_and_write(gate=a.gate)
    elif a.cmd == "openapi":
        from .api import create_app

        print(json.dumps(create_app().openapi(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
